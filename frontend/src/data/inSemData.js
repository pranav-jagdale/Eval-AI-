// ===== IN-SEM EXAMINATION DATA (Phase 3B) =====
// This module contains all In-Sem Examination data and business logic.
// It is intentionally separate from the Assignment workflow (Phase 3A)
// so the Assignment flow is never modified.
import { evaluateAssessmentSubmission, hasValidAnswerText } from "./workflowData.js";

export const inSemExam = {
  id: "insem-01",
  assessmentType: "in-sem",
  title: "In-Sem Examination — Digital Signal Processing",
  shortTitle: "In-Sem Exam — DSP",
  course: "Digital Signal Processing",
  courseCode: "ET305",
  subject: "Digital Signal Processing",
  topic: "Sampling Theorem, Aliasing & Filter Design",
  division: "TE ENTC – A",
  teacher: "Prof. A. Deshmukh",
  examDate: "20 Aug 2026, 10:00 AM",
  totalMarks: 30,
  duration: "1 Hour",
  description:
    "In-Semester examination covering sampling theorem, aliasing, and digital filter design. Answer all questions.",
  questions: [
    { id: 1, text: "State and explain the sampling theorem with the Nyquist condition.", marks: 8 },
    { id: 2, text: "Describe aliasing and how an anti-aliasing filter prevents it.", marks: 7 },
    { id: 3, text: "Design a simple low-pass FIR filter and explain its frequency response.", marks: 8 },
    { id: 4, text: "Compare analog and digital filters with suitable examples.", marks: 7 },
  ],
  questionPaperPdf: { name: "DSP_InSem_QuestionPaper.pdf", size: 245760, type: "application/pdf" },
  referenceAnswerPdf: { name: "DSP_InSem_ReferenceAnswer.pdf", size: 198000, type: "application/pdf" },
  referenceAnswer:
    "Sampling converts a continuous-time signal into a discrete-time sequence. The sampling frequency must be at least twice the highest signal frequency to prevent aliasing. An anti-aliasing low-pass filter removes frequency components above the Nyquist frequency before sampling. A low-pass FIR filter has a finite impulse response and a linear phase response, making it suitable for applications requiring phase preservation.",
};

// Answer sheets uploaded by the teacher, each mapped to a specific student.
// Every answer sheet is tied to exactly one student — never shared.
export const inSemSubmissions = [
  {
    id: "insem-sub-001",
    assessmentId: "insem-01",
    assessmentType: "in-sem",
    studentId: "stu-rahul",
    studentName: "Rahul Patil",
    rollNumber: "ET202-041",
    questionPaperId: "insem-01",
    referenceAnswerId: "insem-01",
    answerSheetId: "insem-ans-001",
    fileName: "RahulPatil_InSem_AnswerSheet.pdf",
    evaluationId: "insem-eval-rahul",
    status: "Under Evaluation",
    score: "—",
    evaluation: {
      score: 25,
      totalMarks: 30,
      grade: "Grade A",
      confidence: "93%",
      semanticRelevance: "88%",
      evaluationDifficulty: "moderate",
      answerText:
        "Sampling is the process of converting a continuous signal into discrete values. According to the Nyquist theorem, the sampling frequency should be at least twice the maximum frequency of the input signal. If it is lower, aliasing occurs. A low-pass filter is used before sampling to remove unwanted high-frequency components. A low-pass FIR filter has a finite impulse response and provides linear phase, which is important for preserving signal shape.",
      referenceAnswer:
        "Sampling converts a continuous-time signal into a discrete-time sequence. The sampling frequency must be at least twice the highest signal frequency to prevent aliasing. An anti-aliasing low-pass filter removes frequency components above the Nyquist frequency before sampling. A low-pass FIR filter has a finite impulse response and a linear phase response, making it suitable for applications requiring phase preservation.",
      rubric: [
        { name: "Concept Understanding", score: 7, max: 8, confidence: "High", reason: "Correctly explains sampling and the Nyquist condition with good clarity." },
        { name: "Technical Accuracy", score: 6, max: 7, confidence: "High", reason: "Nyquist condition stated correctly; anti-aliasing role explained well." },
        { name: "Filter Design", score: 6, max: 8, confidence: "Medium", reason: "FIR filter concept explained, but design steps could be more detailed." },
        { name: "Explanation & Reasoning", score: 6, max: 7, confidence: "Medium", reason: "Good reasoning with clear examples, though comparison could be deeper." },
      ],
      feedback: {
        strengths: "Strong understanding of sampling theorem and FIR filter characteristics.",
        improvements: "Provide more mathematical detail in the FIR filter design steps.",
        missing: "Detailed comparison of analog vs digital filter trade-offs.",
      },
    },
  },
  {
    id: "insem-sub-002",
    assessmentId: "insem-01",
    assessmentType: "in-sem",
    studentId: "stu-sneha",
    studentName: "Sneha Kulkarni",
    rollNumber: "ET202-089",
    questionPaperId: "insem-01",
    referenceAnswerId: "insem-01",
    answerSheetId: "insem-ans-002",
    fileName: "SnehaKulkarni_InSem_AnswerSheet.pdf",
    evaluationId: "insem-eval-sneha",
    status: "Under Evaluation",
    score: "—",
    evaluation: {
      score: 22,
      totalMarks: 30,
      grade: "Grade B",
      confidence: "90%",
      semanticRelevance: "83%",
      evaluationDifficulty: "moderate",
      answerText:
        "Sampling converts a continuous signal into discrete samples at regular intervals. The Nyquist theorem requires the sampling rate to be at least twice the highest frequency component. If sampling is too slow, aliasing distorts the signal. A low-pass filter is applied before sampling to remove high-frequency components. FIR filters have a finite impulse response and are always stable.",
      referenceAnswer:
        "Sampling converts a continuous-time signal into a discrete-time sequence. The sampling frequency must be at least twice the highest signal frequency to prevent aliasing. An anti-aliasing low-pass filter removes frequency components above the Nyquist frequency before sampling. A low-pass FIR filter has a finite impulse response and a linear phase response, making it suitable for applications requiring phase preservation.",
      rubric: [
        { name: "Concept Understanding", score: 6, max: 8, confidence: "High", reason: "Good understanding of sampling, but misses some nuance about discrete-time representation." },
        { name: "Technical Accuracy", score: 5, max: 7, confidence: "Medium", reason: "Nyquist condition stated correctly, but anti-aliasing explanation is incomplete." },
        { name: "Filter Design", score: 5, max: 8, confidence: "Medium", reason: "FIR filter mentioned, but design details and frequency response are missing." },
        { name: "Explanation & Reasoning", score: 6, max: 7, confidence: "Medium", reason: "Clear reasoning with adequate examples, though mathematical detail is limited." },
      ],
      feedback: {
        strengths: "Good understanding of the sampling process and FIR filter stability.",
        improvements: "Elaborate on the FIR filter design procedure and frequency response.",
        missing: "Detailed comparison of analog vs digital filters with examples.",
      },
    },
  },
];

// Publish state for the In-Sem exam
export const inSemPublishState = {
  [inSemExam.id]: {
    published: false,
    publishedAt: null,
  },
};

// Student notifications for In-Sem exam results
export const inSemNotifications = [];

const normalizeRoll = (val) => String(val || "").trim().toUpperCase().replace(/[^A-Z0-9]/g, "");

const INSEM_STORAGE_KEY = "evalai_insem_submissions";
const INSEM_PUBLISH_STORAGE_KEY = "evalai_insem_publish_state";

export const persistInSemState = () => {
  if (typeof window === "undefined" || !window.localStorage) return;
  try {
    window.localStorage.setItem(
      INSEM_STORAGE_KEY,
      JSON.stringify(
        inSemSubmissions.map((s) => ({
          id: s.id,
          status: s.status,
          score: s.score,
          evaluationStatus: s.evaluationStatus,
          evaluationError: s.evaluationError,
          evaluation: s.evaluation,
          fileName: s.fileName,
          mappingStatus: s.mappingStatus,
        }))
      )
    );
    window.localStorage.setItem(
      INSEM_PUBLISH_STORAGE_KEY,
      JSON.stringify(inSemPublishState)
    );
  } catch (e) {
    // Silent catch
  }
};

const hydrateInSemState = () => {
  if (typeof window === "undefined" || !window.localStorage) return;
  try {
    const savedSubs = JSON.parse(window.localStorage.getItem(INSEM_STORAGE_KEY) || "[]");
    savedSubs.forEach((record) => {
      const submission = inSemSubmissions.find((item) => item.id === record.id);
      if (submission) {
        Object.assign(submission, record);
      } else {
        inSemSubmissions.push(record);
      }
    });
    const savedPublish = JSON.parse(window.localStorage.getItem(INSEM_PUBLISH_STORAGE_KEY) || "{}");
    if (savedPublish && typeof savedPublish === "object") {
      Object.assign(inSemPublishState, savedPublish);
    }
  } catch {
    // Ignore hydration errors
  }
};
hydrateInSemState();

// ===== LOOKUP HELPERS =====

export const getInSemExam = () => inSemExam;

export const getInSemSubmissions = () => inSemSubmissions;

export const getInSemSubmissionById = (id) =>
  inSemSubmissions.find((item) => item.id === id) || null;

export const getInSemSubmissionByEvaluationId = (evaluationId) =>
  inSemSubmissions.find((item) => item.evaluationId === evaluationId) || null;

export const getInSemSubmissionByStudent = (student) => {
  if (!student) return null;
  const targetRoll = normalizeRoll(student.roll || student.rollNumber);
  return (
    inSemSubmissions.find(
      (item) =>
        (student.id && item.studentId === student.id) ||
        (targetRoll && normalizeRoll(item.rollNumber || item.roll) === targetRoll) ||
        (student.name && (item.studentName === student.name || item.student === student.name)),
    ) || null
  );
};

// Check if an assessment is an In-Sem Examination
export const isInSemAssessment = (assessment) =>
  Boolean(assessment && assessment.assessmentType === "in-sem");

// ===== TEACHER: MAP ANSWER SHEET TO STUDENT =====
// Maps a teacher-uploaded answer sheet PDF to a specific student.
// Every answer sheet is tied to exactly one student — never shared.
export const mapAnswerSheetToStudent = (student, file, options = {}) => {
  if (!student) return { error: "Please select a student to map the answer sheet." };
  if (!file) return { error: "Please upload the student's answer sheet PDF first." };

  // Find or create the submission for this student
  let submission = inSemSubmissions.find(
    (item) => item.studentId === student.id || item.rollNumber === student.roll,
  );

  if (submission && options.replace === false && submission.fileName) {
    return { error: `${student.name} already has an answer sheet. Choose Replace Existing to replace it.` };
  }

  if (!submission) {
    submission = {
      id: `insem-sub-${Date.now()}`,
      assessmentId: inSemExam.id,
      assessmentType: "in-sem",
      studentId: student.id,
      studentName: student.name,
      rollNumber: student.roll,
      questionPaperId: inSemExam.id,
      referenceAnswerId: inSemExam.id,
      answerSheetId: `insem-ans-${Date.now()}`,
      fileName: file.name,
      evaluationId: `insem-eval-${student.id}`,
      uploadDate: new Date().toISOString(),
      mappingStatus: "MATCHED",
      evaluationStatus: "PENDING",
      status: "Under Evaluation",
      score: "—",
      evaluation: null,
    };
    inSemSubmissions.push(submission);
  } else {
    // Update the existing submission with the new answer sheet
    submission.fileName = file.name;
    submission.answerSheetId = `insem-ans-${Date.now()}`;
    submission.uploadDate = new Date().toISOString();
    submission.mappingStatus = "MATCHED";
    submission.evaluationStatus = "PENDING";
    submission.status = "Under Evaluation";
    submission.score = "—";
  }

  persistInSemState();
  return { success: true, submission };
};

// ===== TEACHER: START AI EVALUATION =====
// AI evaluation starts ONLY when the teacher clicks "Start AI Evaluation".
// It is never triggered automatically after upload.
export const startInSemEvaluation = (submissionId, difficulty = "moderate") => {
  const submission = inSemSubmissions.find((item) => item.id === submissionId);
  if (!submission) return null;
  const rawText = submission.evaluation?.answerText || submission.answerText || submission.extractedText;
  if (!hasValidAnswerText(rawText)) {
    submission.evaluation = null;
    submission.evaluationStatus = "Evaluation Failed";
    submission.evaluationError = "Unable to extract answer text from this PDF. Please verify that the PDF contains readable text.";
    submission.status = "Evaluation Failed";
    submission.score = "—";
    persistInSemState();
    return submission;
  }
  const questionWiseEvaluation = evaluateAssessmentSubmission(submission, inSemExam, difficulty);
  if (questionWiseEvaluation.error) {
    submission.evaluation = null;
    submission.evaluationStatus = "Evaluation Failed";
    submission.evaluationError = questionWiseEvaluation.error;
    submission.status = "Evaluation Failed";
    submission.score = "—";
    persistInSemState();
    return submission;
  }
  if (!submission.evaluationResults || typeof submission.evaluationResults !== "object") {
    submission.evaluationResults = {};
  }
  submission.evaluationResults[difficulty] = questionWiseEvaluation;
  submission.activeDifficulty = difficulty;
  submission.evaluation = questionWiseEvaluation;
  submission.evaluationDifficulty = difficulty;
  submission.evaluationStatus = "Needs Teacher Review";
  submission.status = "Evaluation Completed";
  submission.score = `${questionWiseEvaluation.obtainedMarks} / ${questionWiseEvaluation.totalMarks}`;
  persistInSemState();
  return submission;

  // Reuse the existing difficulty-aware evaluation logic
  const config = {
    easy: { label: "Easy", toleranceFactor: 0.3, confidenceAdjustment: 2, semanticAdjustment: 3 },
    moderate: { label: "Moderate", toleranceFactor: 0, confidenceAdjustment: 0, semanticAdjustment: 0 },
    hard: { label: "Hard", toleranceFactor: -0.35, confidenceAdjustment: -2, semanticAdjustment: -3 },
  }[difficulty] || { label: "Moderate", toleranceFactor: 0, confidenceAdjustment: 0, semanticAdjustment: 0 };

  const base = submission.evaluation || {
    score: 0,
    totalMarks: inSemExam.totalMarks,
    grade: "Grade D",
    confidence: "—",
    semanticRelevance: "—",
    answerText: "No extracted answer text available for this answer sheet.",
    referenceAnswer: inSemExam.referenceAnswer,
    rubric: [],
    feedback: { strengths: "", improvements: "", missing: "" },
  };

  // Apply difficulty at the rubric/criterion level (proportional)
  const rubric = base.rubric.map((item) => {
    const max = item.max || 0;
    const baseItemScore = item.score || 0;
    const gap = max - baseItemScore;
    const proportionalAdjustment = baseItemScore > 0 ? gap * (config.toleranceFactor || 0) : 0;
    const adjustedItemScore = Math.max(0, Math.min(max, baseItemScore + proportionalAdjustment));
    return {
      ...item,
      score: adjustedItemScore,
      confidence: difficulty === "easy" ? "High" : difficulty === "hard" ? (item.confidence === "High" ? "Medium" : "Low") : item.confidence,
      reason: difficulty === "easy"
        ? `${item.reason} (Evaluated with easy standard — minor gaps tolerated.)`
        : difficulty === "hard"
          ? `${item.reason} (Evaluated with hard standard — technical precision required.)`
          : item.reason,
    };
  });

  const rubricSum = rubric.reduce((sum, item) => sum + item.score, 0);
  const adjustedScore = rubric.length > 0
    ? Math.round(rubricSum)
    : Math.round(base.score + (inSemExam.totalMarks - base.score) * (config.toleranceFactor || 0));
  const clampedScore = Math.max(0, Math.min(inSemExam.totalMarks, adjustedScore));

  const grade = clampedScore >= inSemExam.totalMarks * 0.9 ? "Grade A+" : clampedScore >= inSemExam.totalMarks * 0.8 ? "Grade A" : clampedScore >= inSemExam.totalMarks * 0.7 ? "Grade B" : clampedScore >= inSemExam.totalMarks * 0.6 ? "Grade C" : "Grade D";

  const baseConfidence = parseInt(base.confidence, 10) || 90;
  const baseSemantic = parseInt(base.semanticRelevance, 10) || 80;
  const confidence = `${Math.max(70, Math.min(99, baseConfidence + config.confidenceAdjustment))}%`;
  const semanticRelevance = `${Math.max(55, Math.min(98, baseSemantic + config.semanticAdjustment))}%`;

  const feedback = {
    strengths: base.feedback.strengths,
    improvements: base.feedback.improvements,
    missing: base.feedback.missing,
    difficultyNote: difficulty === "easy"
      ? "Your answer demonstrates the core concept correctly. Minor explanation gaps can be improved."
      : difficulty === "hard"
        ? "The core concept is present, but the answer lacks required technical details and complete reasoning."
        : "Your answer demonstrates the main concept, but some technical details and explanation need improvement.",
  };

  submission.evaluation = {
    ...base,
    score: clampedScore,
    totalMarks: inSemExam.totalMarks,
    grade,
    confidence,
    semanticRelevance,
    evaluationDifficulty: difficulty,
    rubric,
    feedback,
  };
  submission.status = "Evaluation Completed";
  submission.evaluationStatus = "COMPLETED";
  submission.score = `${clampedScore} / ${inSemExam.totalMarks}`;

  persistInSemState();
  return submission;
};

// ===== TEACHER: RE-EVALUATE =====
export const reEvaluateInSemSubmission = (submissionId, difficulty = "moderate") => {
  const submission = inSemSubmissions.find((item) => item.id === submissionId);
  if (!submission) return null;
  return startInSemEvaluation(submissionId, difficulty);
};

// ===== EVALUATION PROGRESS =====
export const getInSemEvaluationProgress = () => {
  const total = inSemSubmissions.length;
  const evaluated = inSemSubmissions.filter(
    (item) =>
      Boolean(item.evaluation) ||
      item.status === "Evaluation Completed" ||
      item.status === "Approved" ||
      item.status === "Result Published" ||
      item.evaluationStatus === "Approved" ||
      item.evaluationStatus === "COMPLETED" ||
      item.evaluationStatus === "PUBLISHED",
  ).length;
  return {
    total,
    evaluated,
    pending: total - evaluated,
    allEvaluated: total > 0 && evaluated === total,
    percentage: total > 0 ? Math.round((evaluated / total) * 100) : 0,
  };
};

// ===== PUBLISH RESULTS =====
export const isInSemResultsPublished = () => {
  return inSemPublishState[inSemExam.id]?.published || false;
};

export const publishInSemResults = () => {
  const state = inSemPublishState[inSemExam.id] || { published: false, publishedAt: null };

  if (state.published) {
    return { alreadyPublished: true, notifications: [] };
  }

  const progress = getInSemEvaluationProgress();
  if (!progress.allEvaluated) {
    return { alreadyPublished: false, notifications: [], incomplete: true };
  }

  state.published = true;
  state.publishedAt = new Date().toISOString();
  inSemPublishState[inSemExam.id] = state;

  // Generate one notification per student
  const newNotifications = inSemSubmissions.map((submission) => {
    const evaluation = submission.evaluation || null;
    return {
      id: `insem-notif-${submission.id}-${Date.now()}`,
      studentId: submission.studentId,
      studentName: submission.studentName,
      roll: submission.rollNumber,
      assessmentId: inSemExam.id,
      assessmentTitle: inSemExam.title,
      message: `Your In-Sem Examination result for ${inSemExam.title} is now available.`,
      score: evaluation ? `${evaluation.score} / ${evaluation.totalMarks}` : "—",
      grade: evaluation?.grade || "—",
      evaluationId: submission.evaluationId,
      read: false,
      createdAt: new Date().toISOString(),
    };
  });

  inSemNotifications.push(...newNotifications);

  // Update submission statuses
  inSemSubmissions.forEach((submission) => {
    submission.status = "Result Published";
    submission.evaluationStatus = "PUBLISHED";
  });

  persistInSemState();
  return { alreadyPublished: false, notifications: newNotifications };
};

// ===== STUDENT NOTIFICATIONS =====
export const getInSemStudentNotifications = (studentId) => {
  return inSemNotifications.filter((notification) => notification.studentId === studentId);
};

export const markInSemNotificationRead = (notificationId) => {
  const notification = inSemNotifications.find((item) => item.id === notificationId);
  if (notification) {
    notification.read = true;
  }
  return notification;
};

// ===== STUDENT RESULT =====
// Returns the student's own In-Sem result only if published.
// Strict data isolation — never returns another student's data.
export const getInSemStudentResult = (student) => {
  if (!student) return null;
  const submission = getInSemSubmissionByStudent(student);
  if (!submission) return null;
  if (!isInSemResultsPublished()) return null;
  return submission;
};

// ===== TEACHER: APPROVE & EDIT EVALUATION =====
export const approveInSemEvaluation = (submissionId, teacherName = "Prof. A. Deshmukh") => {
  const submission = inSemSubmissions.find((item) => item.id === submissionId || item.submissionId === submissionId);
  if (!submission?.evaluation) return { error: "Unable to approve evaluation. Evaluation data is missing." };
  submission.evaluation.evaluationStatus = "Approved";
  submission.evaluation.approvedBy = teacherName;
  submission.evaluation.approvedAt = new Date().toISOString();
  submission.evaluationStatus = "Approved";
  submission.status = "Approved";
  persistInSemState();
  return { success: true, submission };
};

export const saveInSemTeacherReview = (submissionId, changes = {}) => {
  const submission = inSemSubmissions.find((item) => item.id === submissionId || item.submissionId === submissionId);
  if (!submission?.evaluation) return { error: "Unable to save evaluation changes. Evaluation data is missing." };
  const evaluation = submission.evaluation;
  if (Array.isArray(changes.questionWiseResults)) {
    evaluation.questionWiseResults = changes.questionWiseResults;
    const obtainedMarks = Math.round(changes.questionWiseResults.reduce((sum, q) => sum + Number(q.awardedMarks || 0), 0) * 100) / 100;
    evaluation.obtainedMarks = obtainedMarks;
    evaluation.score = obtainedMarks;
    evaluation.percentage = Math.round((obtainedMarks / evaluation.totalMarks) * 100);
    submission.score = `${obtainedMarks} / ${evaluation.totalMarks}`;
  }
  if (changes.feedback) {
    evaluation.teacherFeedback = changes.feedback;
    evaluation.feedback = { ...(evaluation.feedback || {}), ...changes.feedback };
  }
  evaluation.teacherEditedAt = new Date().toISOString();
  persistInSemState();
  return { success: true, submission };
};

// ===== STUDENT-FACING STATUS =====
export const getInSemStudentStatus = (student) => {
  if (!student) return { label: "Not Available", key: "not-available" };
  const submission = getInSemSubmissionByStudent(student);
  if (!submission) return { label: "Not Available", key: "not-available" };

  const published = isInSemResultsPublished();
  if (published) return { label: "Result Published", key: "result-published" };
  if (submission.status === "Evaluation Completed") {
    return { label: "Results Pending Publication", key: "results-pending" };
  }
  if (submission.status === "Under Evaluation") {
    return { label: "Under Evaluation", key: "under-evaluation" };
  }
  const statusStr = typeof submission?.status === "string"
    ? submission.status
    : (submission?.status?.label || submission?.status?.status || "Status Unavailable");
  return { label: statusStr, key: statusStr.toLowerCase().replaceAll(" ", "-") };
};
