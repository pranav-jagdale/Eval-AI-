import { useEffect, useState } from "react";
import { apiRequest, getAuthToken, getAuthenticatedFileUrl, subscribeToRealtimeEvents } from "./client.js";
import {
  assignmentPublishState,
  createdAssessments,
  studentNotifications,
  workflowSubmissions,
} from "../data/workflowData.js";

const listeners = new Set();
let syncVersion = 0;

function emitSync() {
  syncVersion += 1;
  listeners.forEach((cb) => {
    try { cb(syncVersion); } catch { /* ignore */ }
  });
}

function normalizeServerPdf(pdf) {
  if (!pdf) return null;
  const authUrl = getAuthenticatedFileUrl(pdf);
  return {
    ...pdf,
    url: authUrl,
    data: authUrl,
    serverStored: true,
  };
}

function normalizeServerAssessment(a) {
  const qp = normalizeServerPdf(a.questionPaperPdf);
  const ref = normalizeServerPdf(a.referenceAnswerPdf);
  return {
    ...a,
    id: a.id,
    assignmentId: a.id,
    questionPaperPdf: qp,
    assignmentPdf: qp,
    referenceAnswerPdf: ref,
    questions: a.rubric || a.questions || [],
    backendSynced: true,
  };
}

function normalizeServerSubmission(s) {
  const activeDiff = s.activeDifficulty || "moderate";
  const evalResults = s.evaluationResults || {};
  const activeEval = evalResults[activeDiff] || (s.score !== null && s.score !== undefined ? {
    difficulty: activeDiff,
    score: s.score,
    obtainedMarks: s.score,
    totalMarks: s.totalMarks,
    percentage: s.percentage,
    grade: s.grade,
    overallFeedback: s.teacherFeedback || "",
    questionWiseResults: s.questionWiseResults || [],
    engine: s.evaluationEngine || null,
    model: s.evaluationModel || null,
  } : null);

  const answerPdf = normalizeServerPdf(s.answerPdf);

  return {
    ...s,
    id: s.id,
    submissionId: s.id,
    assignmentId: s.assignmentId,
    studentId: s.studentId,
    studentName: s.studentName,
    studentRoll: s.studentRoll || s.roll,
    roll: s.studentRoll || s.roll,
    file: answerPdf ? { ...answerPdf } : null,
    answerPdf,
    pdfUrl: answerPdf?.url || "",
    extractedAnswerText: s.extractedText || "",
    evaluation: activeEval ? {
      ...activeEval,
      obtainedMarks: activeEval.score ?? activeEval.obtainedMarks ?? s.score,
      totalMarks: activeEval.totalMarks ?? s.totalMarks,
    } : null,
    evaluationResults: evalResults,
    published: Boolean(s.resultPublished),
    backendSynced: true,
  };
}

function normalizeServerNotification(n) {
  return {
    id: n.id,
    assignmentId: n.assessmentId,
    assessmentId: n.assessmentId,
    type: n.kind,
    kind: n.kind,
    assignmentTitle: n.title,
    assessmentTitle: n.title,
    message: n.message,
    targetPath: n.targetPath,
    dueDate: n.dueDate,
    dueTime: n.dueTime,
    read: Boolean(n.isRead),
    isRead: Boolean(n.isRead),
    createdAt: n.createdAt,
    backendSynced: true,
  };
}

/**
 * Pull live assessments, submissions, and notifications from the FastAPI backend
 * into the existing in-memory stores WITHOUT writing large Base64 blobs to localStorage.
 */
export async function hydrateFromBackend() {
  if (!getAuthToken()) return false;
  try {
    const [asgRes, subRes, notifRes] = await Promise.all([
      apiRequest("/api/assessments"),
      apiRequest("/api/submissions"),
      apiRequest("/api/notifications"),
    ]);

    const assessments = (asgRes?.assessments || []).map(normalizeServerAssessment);
    const submissions = (subRes?.submissions || []).map(normalizeServerSubmission);
    const notifications = (notifRes?.notifications || []).map(normalizeServerNotification);

    // Replace backend-synced items in place so existing imports see live data.
    createdAssessments.splice(0, createdAssessments.length, ...assessments);

    for (const a of assessments) {
      if (a.resultsPublished) {
        assignmentPublishState[a.id] = { published: true, publishedAt: a.resultsPublishedAt || new Date().toISOString() };
      }
    }

    workflowSubmissions.splice(0, workflowSubmissions.length, ...submissions);
    studentNotifications.splice(0, studentNotifications.length, ...notifications);

    emitSync();
    return true;
  } catch (err) {
    console.warn("Backend sync skipped:", err.message);
    return false;
  }
}

export function subscribeSyncUpdates(callback) {
  listeners.add(callback);
  return () => listeners.delete(callback);
}

let activeUnsubSse = null;
let sseRefCount = 0;
let sseToken = null;
let sseConnectedState = false;
const statusListeners = new Set();

function setSseConnected(value) {
  sseConnectedState = Boolean(value);
  statusListeners.forEach((cb) => {
    try { cb(sseConnectedState); } catch { /* ignore */ }
  });
}

function retainSseConnection() {
  const currentToken = getAuthToken();
  if (!currentToken) return () => {};

  if (activeUnsubSse && sseToken !== currentToken) {
    activeUnsubSse();
    activeUnsubSse = null;
    sseRefCount = 0;
  }

  if (!activeUnsubSse) {
    sseToken = currentToken;
    activeUnsubSse = subscribeToRealtimeEvents((evt) => {
      if (evt?.type === "connected") {
        setSseConnected(true);
        return;
      }
      if (evt?.type === "disconnected") {
        setSseConnected(false);
        return;
      }
      if (evt?.type && evt.type !== "keepalive") {
        hydrateFromBackend();
      }
    });
  }
  sseRefCount += 1;

  return () => {
    sseRefCount = Math.max(0, sseRefCount - 1);
    if (sseRefCount === 0 && activeUnsubSse) {
      activeUnsubSse();
      activeUnsubSse = null;
      sseToken = null;
      setSseConnected(false);
    }
  };
}

/**
 * React hook that keeps the active component synchronized with the backend
 * via initial hydration + a single shared real-time SSE connection.
 */
export function useBackendSync() {
  const [version, setVersion] = useState(syncVersion);
  const [connected, setConnected] = useState(sseConnectedState);

  useEffect(() => {
    const unsubLocal = subscribeSyncUpdates((v) => setVersion(v));
    const onStatus = (val) => setConnected(val);
    statusListeners.add(onStatus);
    setConnected(sseConnectedState);

    if (!getAuthToken()) {
      return () => {
        statusListeners.delete(onStatus);
        unsubLocal();
      };
    }

    hydrateFromBackend();
    const releaseSse = retainSseConnection();

    return () => {
      statusListeners.delete(onStatus);
      unsubLocal();
      releaseSse();
    };
  }, []);

  return { version, connected, refresh: hydrateFromBackend };
}
