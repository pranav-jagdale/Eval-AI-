"""Comprehensive end-to-end test suite verifying all 5 fixed limitations in EvalAI backend."""
import io
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

# Isolate test DB and uploads before importing app
tmp_dir = tempfile.mkdtemp(prefix="evalai_e2e_")
os.environ["DATABASE_URL"] = f"sqlite:///{tmp_dir}/test_evalai.db"
os.environ["UPLOAD_DIR"] = f"{tmp_dir}/uploads"
os.environ["JWT_SECRET"] = "test-secret-key-for-evalai-e2e-suite-123456"
os.environ["GEMINI_API_KEY"] = ""  # verify honest fallback first
os.environ["SEED_DEMO_ACCOUNTS"] = "true"

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fitz  # PyMuPDF
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from main import app


def make_text_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 72), text, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


def make_scanned_image_pdf(text_lines: list[str]) -> bytes:
    """Create a genuine image-only PDF with ZERO text layer to prove Tesseract OCR works."""
    img = Image.new("RGB", (1400, 600), "white")
    draw = ImageDraw.Draw(img)
    font = None
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if os.path.exists(candidate):
            font = ImageFont.truetype(candidate, 36)
            break
    if font is None:
        font = ImageFont.load_default()
    y = 60
    for line in text_lines:
        draw.text((60, y), line, fill="black", font=font)
        y += 70

    png_buf = io.BytesIO()
    img.save(png_buf, format="PNG")
    doc = fitz.open()
    page = doc.new_page(width=700, height=300)
    page.insert_image(page.rect, stream=png_buf.getvalue())
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def run_tests() -> None:
    with TestClient(app) as client:
        # 1. System status check
        st = client.get("/api/system/status")
        assert st.status_code == 200, st.text
        status_json = st.json()
        assert status_json["database"]["connected"] is True
        assert status_json["ocr"]["ocr_ready"] is True, f"OCR not ready: {status_json['ocr']}"
        print("[PASS] 1. System status: DB connected, Tesseract OCR ready")

        # 2. Unauthenticated requests rejected with 401
        assert client.get("/api/assessments").status_code == 401
        assert client.get("/api/submissions").status_code == 401
        assert client.get("/api/analytics").status_code == 401
        assert client.get("/api/notifications").status_code == 401
        print("[PASS] 2. Unauthenticated endpoints return 401")

        # 3. Wrong password rejected with 401
        bad = client.post("/api/auth/teacher/login", json={"email": "teacher@college.edu", "password": "wrong"})
        assert bad.status_code == 401
        bad_stu = client.post("/api/auth/student/login", json={"roll": "ET202-041", "password": "wrong"})
        assert bad_stu.status_code == 401
        print("[PASS] 3. Invalid credentials rejected (401)")

        # 4. Login Teacher A, Teacher B, Student Rahul (ENTC-A), Student Neha (CS-B)
        ta = client.post("/api/auth/teacher/login", json={"email": "teacher@college.edu", "password": "teacher123"})
        assert ta.status_code == 200, ta.text
        ta_headers = {"Authorization": f"Bearer {ta.json()['accessToken']}"}

        tb = client.post("/api/auth/teacher/login", json={"email": "teacherb@college.edu", "password": "teacher123"})
        assert tb.status_code == 200, tb.text
        tb_headers = {"Authorization": f"Bearer {tb.json()['accessToken']}"}

        rahul = client.post("/api/auth/student/login", json={"roll": "ET202-041", "password": "student123"})
        assert rahul.status_code == 200, rahul.text
        rahul_headers = {"Authorization": f"Bearer {rahul.json()['accessToken']}"}

        neha = client.post("/api/auth/student/login", json={"roll": "CS202-015", "password": "student123"})
        assert neha.status_code == 200, neha.text
        neha_headers = {"Authorization": f"Bearer {neha.json()['accessToken']}"}
        print("[PASS] 4. JWT authentication succeeds for Teacher A, Teacher B, Rahul (ENTC-A), Neha (CS-B)")

        # 5. Upload Question Paper (text-layer) & Reference Answer (text-layer)
        qp_bytes = make_text_pdf("Question 1: Explain Nyquist sampling theorem and aliasing in Digital Signal Processing.")
        ref_bytes = make_text_pdf("Nyquist sampling theorem states fs >= 2*fmax to prevent aliasing and allow reconstruction.")

        qp_up = client.post(
            "/api/files/upload",
            headers=ta_headers,
            files={"file": ("DSP_QP.pdf", qp_bytes, "application/pdf")},
            data={"purpose": "question_paper"},
        )
        assert qp_up.status_code == 201, qp_up.text
        qp_file = qp_up.json()["file"]
        assert qp_file["extractionMethod"] == "text-layer"

        ref_up = client.post(
            "/api/files/upload",
            headers=ta_headers,
            files={"file": ("DSP_Reference_Key.pdf", ref_bytes, "application/pdf")},
            data={"purpose": "reference_answer"},
        )
        assert ref_up.status_code == 201, ref_up.text
        ref_file = ref_up.json()["file"]

        # Reject invalid non-PDF upload
        bad_pdf = client.post(
            "/api/files/upload",
            headers=ta_headers,
            files={"file": ("fake.pdf", b"not actually a pdf", "application/pdf")},
            data={"purpose": "question_paper"},
        )
        assert bad_pdf.status_code == 400
        print("[PASS] 5. Binary PDF storage + magic-byte validation + text-layer extraction verified")

        # 6. Teacher A creates & publishes targeted assignment for ENTC / TE ENTC – A
        asg_res = client.post(
            "/api/assessments",
            headers=ta_headers,
            json={
                "title": "DSP Sampling Theorem",
                "subjectName": "Digital Signal Processing",
                "courseCode": "ET305",
                "branch": "ENTC",
                "division": "TE ENTC – A",
                "totalMarks": 20,
                "dueDate": "2027-01-30",
                "dueTime": "23:59",
                "description": "Explain sampling theorem and aliasing.",
                "rubric": [
                    {"id": 1, "name": "Concept Understanding", "description": "Nyquist theorem and aliasing.", "marks": 10},
                    {"id": 2, "name": "Technical Accuracy", "description": "Sampling rate fs >= 2*fmax and reconstruction.", "marks": 10},
                ],
                "questionPaperFileId": qp_file["id"],
                "referenceAnswerFileId": ref_file["id"],
                "publish": True,
            },
        )
        assert asg_res.status_code == 201, asg_res.text
        asg = asg_res.json()["assessment"]
        assert asg_res.json()["notifiedCount"] >= 8
        asg_id = asg["id"]
        print(f"[PASS] 6. Assignment published & {asg_res.json()['notifiedCount']} targeted ENTC-A students notified")

        # 7. RBAC, ownership, targeting & reference answer stripping checks
        assert client.post("/api/assessments", headers=rahul_headers, json={"title": "x", "subjectName": "x", "courseCode": "x", "branch": "ENTC", "division": "TE ENTC – A", "totalMarks": 10, "dueDate": "2027-01-01"}).status_code == 403
        assert client.get(f"/api/assessments/{asg_id}", headers=tb_headers).status_code == 403
        assert client.get(f"/api/assessments/{asg_id}", headers=neha_headers).status_code == 403
        assert neha.json()["user"]["id"] and client.get("/api/assessments", headers=neha_headers).json()["assessments"] == []

        rahul_asg = client.get(f"/api/assessments/{asg_id}", headers=rahul_headers).json()["assessment"]
        assert "referenceAnswer" not in rahul_asg
        assert "referenceAnswerPdf" not in rahul_asg
        assert client.get(f"/api/files/{ref_file['id']}", headers=rahul_headers).status_code == 403
        assert client.get(f"/api/files/{qp_file['id']}", headers=rahul_headers).status_code == 200
        assert client.get(f"/api/files/{qp_file['id']}", headers=neha_headers).status_code == 403
        assert client.get("/api/analytics", headers=rahul_headers).status_code == 403
        print("[PASS] 7. Server-side RBAC, teacher ownership, branch/division targeting, and reference answer protection verified")

        # 8. Check Rahul received targeted notification
        notifs = client.get("/api/notifications", headers=rahul_headers).json()
        assert notifs["unreadCount"] == 1
        assert any(n["assessmentId"] == asg_id for n in notifs["notifications"])
        print("[PASS] 8. Student notification delivery verified")

        # 9. REAL TESSERACT OCR TEST: Upload an IMAGE-ONLY scanned PDF as student answer!
        scanned_pdf = make_scanned_image_pdf([
            "Nyquist sampling theorem states that the sampling",
            "frequency fs must be at least twice fmax to avoid",
            "aliasing and allow accurate signal reconstruction.",
        ])
        # Verify the generated PDF truly has NO embedded text layer
        check_doc = fitz.open(stream=scanned_pdf, filetype="pdf")
        assert check_doc[0].get_text("text").strip() == ""
        check_doc.close()

        sub_res = client.post(
            "/api/submissions/upload",
            headers=rahul_headers,
            files={"file": ("rahul_scanned_answer.pdf", scanned_pdf, "application/pdf")},
            data={"assessmentId": asg_id},
        )
        assert sub_res.status_code == 201, sub_res.text
        sub = sub_res.json()["submission"]
        sub_id = sub["id"]
        assert sub["extractionMethod"] == "ocr", f"Expected OCR, got {sub['extractionMethod']}"

        # Verify teacher sees OCR-extracted text
        t_sub = client.get(f"/api/submissions/{sub_id}", headers=ta_headers).json()["submission"]
        assert "nyquist" in t_sub["extractedText"].lower(), f"OCR text missing keyword: {t_sub['extractedText']}"
        assert "aliasing" in t_sub["extractedText"].lower(), f"OCR text missing keyword: {t_sub['extractedText']}"
        print(f"[PASS] 9. Tesseract OCR extracted real text from image-only scanned PDF: {t_sub['extractedText'][:90]!r}...")

        # 10. Evaluate in Easy / Moderate / Hard modes (fallback engine) and verify cache isolation
        e_easy = client.post(f"/api/evaluations/{sub_id}/evaluate", headers=ta_headers, json={"difficulty": "easy"}).json()["evaluation"]
        e_mod = client.post(f"/api/evaluations/{sub_id}/evaluate", headers=ta_headers, json={"difficulty": "moderate"}).json()["evaluation"]
        e_hard = client.post(f"/api/evaluations/{sub_id}/evaluate", headers=ta_headers, json={"difficulty": "hard"}).json()["evaluation"]
        assert e_easy["engine"] == "rule-based-fallback"
        assert e_easy["score"] > e_mod["score"] > e_hard["score"], (e_easy["score"], e_mod["score"], e_hard["score"])

        saved_sub = client.get(f"/api/submissions/{sub_id}", headers=ta_headers).json()["submission"]
        assert set(saved_sub["evaluationResults"].keys()) == {"easy", "moderate", "hard"}
        print(f"[PASS] 10. Isolated difficulty modes verified (Easy {e_easy['score']} > Moderate {e_mod['score']} > Hard {e_hard['score']})")

        # 11. Verify Gemini live LLM path using mocked Gemini API response
        class FakeResp:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "candidates": [{
                        "content": {
                            "parts": [{
                                "text": '{"overallFeedback":"Strong Nyquist answer.","strengths":["Accurate condition"],"improvements":["Add diagram"],"questionWiseResults":[{"criterionId":1,"criterionName":"Concept Understanding","maxMarks":10,"awardedMarks":9,"feedback":"Clear explanation."},{"criterionId":2,"criterionName":"Technical Accuracy","maxMarks":10,"awardedMarks":8.5,"feedback":"Correct formula."}]}'
                            }]
                        }
                    }]
                }

        class FakeClient:
            def __init__(self, *args, **kwargs):
                pass
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def post(self, *args, **kwargs):
                return FakeResp()

        from app import config as app_config
        with patch.object(app_config.settings, "GEMINI_API_KEY", "fake-test-key"), patch("app.services.evaluator.httpx.Client", FakeClient):
            gem_res = client.post(f"/api/evaluations/{sub_id}/evaluate", headers=ta_headers, json={"difficulty": "moderate", "force": True})
            assert gem_res.status_code == 200, gem_res.text
            gem = gem_res.json()["evaluation"]
            assert gem["engine"] == "gemini"
            assert gem["score"] == 17.5
            assert gem["grade"] == "A"
        print("[PASS] 11. Google Gemini structured JSON evaluation path verified")

        # 12. Teacher approves & publishes results -> Rahul sees published result + CSV grade sheet works
        assert client.post(f"/api/evaluations/{sub_id}/approve", headers=ta_headers).status_code == 200
        pub = client.post(f"/api/evaluations/assessments/{asg_id}/publish-results", headers=ta_headers)
        assert pub.status_code == 200 and pub.json()["publishedCount"] == 1

        rahul_sub = client.get(f"/api/submissions/{sub_id}", headers=rahul_headers).json()["submission"]
        assert rahul_sub["resultPublished"] is True
        assert rahul_sub["score"] == 17.5

        analytics = client.get(f"/api/analytics?assessmentId={asg_id}", headers=ta_headers).json()
        assert analytics["kpis"]["evaluatedCount"] == 1
        assert analytics["kpis"]["classAverage"] == 17.5

        csv_res = client.get(f"/api/reports/gradesheet/{asg_id}/csv", headers=ta_headers)
        assert csv_res.status_code == 200
        assert "ET202-041" in csv_res.text and "17.5" in csv_res.text
        print("[PASS] 12. Publish results, student result visibility, analytics, and CSV grade sheet export verified")

    print("\nALL 12 END-TO-END BACKEND CHECKS PASSED!")


if __name__ == "__main__":
    run_tests()
