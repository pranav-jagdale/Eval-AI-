"""AI evaluation service: Google Gemini API with transparent deterministic rubric fallback."""
import json
import math
import re
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from ..config import settings

STOP_WORDS = {
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were", "have", "has",
    "had", "not", "but", "can", "will", "into", "their", "there", "about", "which", "when",
    "what", "where", "while", "also", "then", "than", "each", "both", "such", "more", "some",
    "been", "being", "using", "used", "use", "explain", "describe", "define", "write", "give",
    "all", "any", "its", "our", "your", "they", "them", "these", "those", "very", "just",
}

DIFFICULTY_PROFILES: dict[str, dict[str, Any]] = {
    "easy": {
        "label": "Easy",
        "multiplier": 1.12,
        "base_floor": 0.42,
        "length_target": 25,
        "instruction": (
            "Grading mode: EASY (lenient). Award generous partial credit whenever core concepts "
            "or intent are present, even if explanations are concise or slightly informal."
        ),
    },
    "moderate": {
        "label": "Moderate",
        "multiplier": 0.96,
        "base_floor": 0.25,
        "length_target": 45,
        "instruction": (
            "Grading mode: MODERATE (balanced). Require accurate technical terminology, logical "
            "structure, and coverage of key points from the reference answer and rubric."
        ),
    },
    "hard": {
        "label": "Hard",
        "multiplier": 0.78,
        "base_floor": 0.08,
        "length_target": 70,
        "instruction": (
            "Grading mode: HARD (strict). Demand exact technical precision, complete derivations "
            "or step-by-step reasoning, edge cases, and strong alignment with the reference answer."
        ),
    },
}


def calculate_grade(percentage: float) -> str:
    if percentage >= 90:
        return "A+"
    if percentage >= 80:
        return "A"
    if percentage >= 70:
        return "B"
    if percentage >= 60:
        return "C"
    if percentage >= 50:
        return "D"
    return "F"


def get_llm_status() -> dict[str, Any]:
    configured = bool(settings.GEMINI_API_KEY)
    return {
        "provider": "google-gemini" if configured else "rule-based-fallback",
        "gemini_configured": configured,
        "model": settings.GEMINI_MODEL if configured else None,
        "mode": "live-llm" if configured else "deterministic-fallback",
    }


def _extract_keywords(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9_+-]{2,}", (text or "").lower())
    seen: set[str] = set()
    keywords: list[str] = []
    for tok in tokens:
        if tok in STOP_WORDS or tok.isdigit():
            continue
        if tok not in seen:
            seen.add(tok)
            keywords.append(tok)
    return keywords


def _normalize_rubric(rubric: list[dict[str, Any]], total_marks: int) -> list[dict[str, Any]]:
    if rubric:
        items = []
        for i, r in enumerate(rubric):
            items.append(
                {
                    "id": r.get("id") or i + 1,
                    "name": str(r.get("name") or f"Criterion {i + 1}").strip(),
                    "description": str(r.get("description") or "").strip(),
                    "marks": float(r.get("marks") or 0),
                }
            )
        if sum(x["marks"] for x in items) > 0:
            return items
    # Fallback even split if rubric is absent
    half = round(total_marks / 2, 2)
    return [
        {"id": 1, "name": "Concept Understanding", "description": "Coverage of core concepts.", "marks": half},
        {"id": 2, "name": "Technical Accuracy", "description": "Precision and completeness of answer.", "marks": round(total_marks - half, 2)},
    ]


def _rule_based_evaluate(
    *,
    student_text: str,
    reference_text: str,
    rubric: list[dict[str, Any]],
    total_marks: int,
    difficulty: str,
    fallback_reason: Optional[str] = None,
) -> dict[str, Any]:
    diff_key = difficulty if difficulty in DIFFICULTY_PROFILES else "moderate"
    profile = DIFFICULTY_PROFILES[diff_key]
    clean_student = (student_text or "").strip()
    student_tokens = set(_extract_keywords(clean_student))
    student_word_count = len(clean_student.split())
    ref_keywords = _extract_keywords(reference_text)

    items = _normalize_rubric(rubric, total_marks)
    q_results: list[dict[str, Any]] = []
    awarded_total = 0.0

    for item in items:
        max_m = float(item["marks"])
        if not clean_student:
            awarded = 0.0
            fb = "No readable answer text was extracted from the submitted PDF."
            matched = []
            missing = _extract_keywords(f"{item['name']} {item['description']}")[:6]
        else:
            crit_keywords = _extract_keywords(f"{item['name']} {item['description']}")
            target_keywords = list(dict.fromkeys(crit_keywords + ref_keywords))[:30]
            if target_keywords:
                matched = [k for k in target_keywords if k in student_tokens]
                missing = [k for k in target_keywords if k not in student_tokens][:6]
                coverage = len(matched) / len(target_keywords)
            else:
                matched = []
                missing = []
                coverage = 0.55

            length_factor = min(1.0, student_word_count / max(1, profile["length_target"]))
            raw_ratio = profile["base_floor"] + (coverage * 0.52) + (length_factor * 0.28)
            adjusted_ratio = max(0.0, min(1.0, raw_ratio * profile["multiplier"]))
            # Keep hard < moderate < easy clearly separated when text is meaningful
            if diff_key == "moderate":
                adjusted_ratio = min(adjusted_ratio, 0.90)
            elif diff_key == "hard":
                adjusted_ratio = min(adjusted_ratio, 0.78)

            awarded = round(max_m * adjusted_ratio, 2)
            awarded = max(0.0, min(max_m, awarded))

            pct = (awarded / max_m * 100) if max_m else 0
            fb_parts = [f"Evaluated in {profile['label']} mode ({pct:.0f}%)."]
            if matched:
                fb_parts.append(f"Matched key concepts: {', '.join(matched[:5])}.")
            if missing and pct < 90:
                fb_parts.append(f"Consider expanding on: {', '.join(missing[:4])}.")
            if student_word_count < 15:
                fb_parts.append("Submission is very brief; more explanation is recommended.")
            fb = " ".join(fb_parts)

        awarded_total += awarded
        q_results.append(
            {
                "criterionId": item["id"],
                "question": item["name"],
                "criterionName": item["name"],
                "description": item["description"],
                "maxMarks": max_m,
                "awardedMarks": awarded,
                "feedback": fb,
                "matchedKeywords": matched[:8] if clean_student else [],
                "missingKeywords": missing[:6],
            }
        )

    score = round(min(float(total_marks), awarded_total), 2)
    percentage = round((score / total_marks) * 100, 2) if total_marks > 0 else 0.0
    grade = calculate_grade(percentage)

    overall = (
        f"{profile['label']}-mode rubric evaluation completed using the server-side deterministic fallback engine. "
        f"Score: {score}/{total_marks} ({percentage:.1f}%, Grade {grade})."
    )
    if fallback_reason:
        overall += f" Note: {fallback_reason}"

    return {
        "difficulty": diff_key,
        "engine": "rule-based-fallback",
        "model": None,
        "fallbackReason": fallback_reason,
        "score": score,
        "totalMarks": total_marks,
        "percentage": percentage,
        "grade": grade,
        "overallFeedback": overall,
        "strengths": [q["criterionName"] for q in q_results if q["maxMarks"] > 0 and q["awardedMarks"] / q["maxMarks"] >= 0.7][:4],
        "improvements": [q["criterionName"] for q in q_results if q["maxMarks"] > 0 and q["awardedMarks"] / q["maxMarks"] < 0.6][:4],
        "questionWiseResults": q_results,
        "evaluatedAt": datetime.now(timezone.utc).isoformat(),
    }


def _call_gemini_evaluate(
    *,
    title: str,
    subject: str,
    student_text: str,
    reference_text: str,
    rubric: list[dict[str, Any]],
    total_marks: int,
    difficulty: str,
) -> dict[str, Any]:
    diff_key = difficulty if difficulty in DIFFICULTY_PROFILES else "moderate"
    profile = DIFFICULTY_PROFILES[diff_key]
    items = _normalize_rubric(rubric, total_marks)

    prompt = f"""You are EvalAI, an expert academic grader. Evaluate the student's answer strictly against the rubric and reference answer.

Assessment: {title} ({subject})
Total Marks: {total_marks}
{profile['instruction']}

Rubric Criteria (JSON):
{json.dumps(items, indent=2)}

Reference Answer:
{reference_text[:12000] if reference_text else "(No reference answer text provided; evaluate against rubric criteria and domain accuracy.)"}

Student Submission (extracted from PDF / OCR):
{student_text[:16000]}

Return ONLY a valid JSON object with this exact schema:
{{
  "overallFeedback": "2-4 sentence constructive summary",
  "strengths": ["short strength point"],
  "improvements": ["short improvement suggestion"],
  "questionWiseResults": [
    {{
      "criterionId": <criterion id>,
      "criterionName": "<exact rubric name>",
      "maxMarks": <number>,
      "awardedMarks": <number between 0 and maxMarks>,
      "feedback": "<specific, fair justification referencing student answer>"
    }}
  ]
}}"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.15,
            "responseMimeType": "application/json",
        },
    }

    with httpx.Client(timeout=45.0) as client:
        resp = client.post(url, params={"key": settings.GEMINI_API_KEY}, json=body)
        resp.raise_for_status()
        data = resp.json()

    candidates = data.get("candidates") or []
    if not candidates:
        raise ValueError("Gemini returned no candidates.")
    text_out = candidates[0]["content"]["parts"][0]["text"]
    parsed = json.loads(text_out)

    raw_items = parsed.get("questionWiseResults") or []
    q_results: list[dict[str, Any]] = []
    awarded_total = 0.0

    for idx, crit in enumerate(items):
        matched_raw = None
        for r in raw_items:
            if str(r.get("criterionId")) == str(crit["id"]) or str(r.get("criterionName", "")).strip().lower() == crit["name"].lower():
                matched_raw = r
                break
        if matched_raw is None and idx < len(raw_items):
            matched_raw = raw_items[idx]

        max_m = float(crit["marks"])
        raw_award = float((matched_raw or {}).get("awardedMarks") or 0.0)
        if not math.isfinite(raw_award):
            raw_award = 0.0
        awarded = round(max(0.0, min(max_m, raw_award)), 2)
        awarded_total += awarded
        q_results.append(
            {
                "criterionId": crit["id"],
                "question": crit["name"],
                "criterionName": crit["name"],
                "description": crit["description"],
                "maxMarks": max_m,
                "awardedMarks": awarded,
                "feedback": str((matched_raw or {}).get("feedback") or "Evaluated by Gemini AI."),
            }
        )

    score = round(min(float(total_marks), awarded_total), 2)
    percentage = round((score / total_marks) * 100, 2) if total_marks > 0 else 0.0
    grade = calculate_grade(percentage)

    return {
        "difficulty": diff_key,
        "engine": "gemini",
        "model": settings.GEMINI_MODEL,
        "fallbackReason": None,
        "score": score,
        "totalMarks": total_marks,
        "percentage": percentage,
        "grade": grade,
        "overallFeedback": str(parsed.get("overallFeedback") or f"Evaluated by {settings.GEMINI_MODEL} ({profile['label']} mode)."),
        "strengths": [str(x) for x in (parsed.get("strengths") or [])[:5]],
        "improvements": [str(x) for x in (parsed.get("improvements") or [])[:5]],
        "questionWiseResults": q_results,
        "evaluatedAt": datetime.now(timezone.utc).isoformat(),
    }


def evaluate_submission_content(
    *,
    title: str,
    subject: str,
    student_text: str,
    reference_text: str,
    rubric: list[dict[str, Any]],
    total_marks: int,
    difficulty: str = "moderate",
) -> dict[str, Any]:
    diff_key = (difficulty or "moderate").strip().lower()
    if diff_key not in DIFFICULTY_PROFILES:
        diff_key = "moderate"

    if not settings.GEMINI_API_KEY:
        return _rule_based_evaluate(
            student_text=student_text,
            reference_text=reference_text,
            rubric=rubric,
            total_marks=total_marks,
            difficulty=diff_key,
            fallback_reason="GEMINI_API_KEY is not configured; set it in backend/.env for live Gemini grading.",
        )

    if not (student_text or "").strip():
        return _rule_based_evaluate(
            student_text="",
            reference_text=reference_text,
            rubric=rubric,
            total_marks=total_marks,
            difficulty=diff_key,
            fallback_reason="No readable text was extracted from the student submission PDF.",
        )

    try:
        return _call_gemini_evaluate(
            title=title,
            subject=subject,
            student_text=student_text,
            reference_text=reference_text,
            rubric=rubric,
            total_marks=total_marks,
            difficulty=diff_key,
        )
    except Exception as exc:
        return _rule_based_evaluate(
            student_text=student_text,
            reference_text=reference_text,
            rubric=rubric,
            total_marks=total_marks,
            difficulty=diff_key,
            fallback_reason=f"Gemini API call failed ({exc}); fell back to rule-based grading.",
        )
