import { calculateGrade, demoAssignment, getAssignmentById, isAssignmentPastDueDate, workflowSubmissions } from "../data/workflowData.js";
import { apiRequest, setAuthToken } from "../api/client.js";

const STUDENT_SESSION_KEY = "evalai_student_session";

// Demo access password — used by seeded demo student accounts.
export const DEMO_STUDENT_PASSWORD = "student123";

// Seeded student directory (mirrors backend/app/seed.py and existing Node tests).
export const students = [
  { id: "stu-rahul", name: "Rahul Patil", roll: "ET202-041", branch: "ENTC", division: "TE ENTC – A", password: DEMO_STUDENT_PASSWORD },
  { id: "stu-sneha", name: "Sneha Kulkarni", roll: "ET202-089", branch: "ENTC", division: "TE ENTC – A", password: DEMO_STUDENT_PASSWORD },
  { id: "stu-aarav", name: "Aarav Sharma", roll: "ET202-012", branch: "ENTC", division: "TE ENTC – A", password: DEMO_STUDENT_PASSWORD },
  { id: "stu-priya", name: "Priya Deshmukh", roll: "ET202-056", branch: "ENTC", division: "TE ENTC – A", password: DEMO_STUDENT_PASSWORD },
  { id: "stu-rohan", name: "Rohan Jadhav", roll: "ET202-102", branch: "ENTC", division: "TE ENTC – A", password: DEMO_STUDENT_PASSWORD },
  { id: "stu-ananya", name: "Ananya Kulkarni", roll: "ET202-077", branch: "ENTC", division: "TE ENTC – A", password: DEMO_STUDENT_PASSWORD },
  { id: "stu-aditya", name: "Aditya Shinde", roll: "ET202-034", branch: "ENTC", division: "TE ENTC – A", password: DEMO_STUDENT_PASSWORD },
  { id: "stu-vikram", name: "Vikram Joshi", roll: "ET202-095", branch: "ENTC", division: "TE ENTC – A", password: DEMO_STUDENT_PASSWORD },
];

const normalizeRoll = (value) =>
  String(value || "").trim().toUpperCase().replace(/[^A-Z0-9]/g, "");

export const getStudentByRoll = (roll) => {
  const normalized = normalizeRoll(roll);
  return students.find((student) => normalizeRoll(student.roll) === normalized) || null;
};

let memoryStudentSession = null;

const getStorage = () => {
  if (typeof window !== "undefined" && window.sessionStorage) {
    return window.sessionStorage;
  }
  if (typeof sessionStorage !== "undefined") {
    return sessionStorage;
  }
  return {
    getItem: (key) => memoryStudentSession ? JSON.stringify(memoryStudentSession) : null,
    setItem: (key, val) => { memoryStudentSession = JSON.parse(val); },
    removeItem: (key) => { memoryStudentSession = null; },
  };
};

function saveStudentSession(sessionData, accessToken = null) {
  try {
    getStorage().setItem(STUDENT_SESSION_KEY, JSON.stringify(sessionData));
  } catch (e) {}
  if (accessToken) {
    setAuthToken(accessToken);
  }
}

/**
 * Authenticate student against the FastAPI backend (scrypt + signed JWT).
 */
export async function loginStudentAsync(roll, password) {
  try {
    const res = await apiRequest("/api/auth/student/login", {
      method: "POST",
      body: JSON.stringify({ roll: (roll || "").trim(), password: password || "" }),
    });
    const sessionData = {
      id: res.user.id,
      studentId: res.user.id,
      name: res.user.name,
      roll: res.user.roll,
      branch: res.user.branch,
      division: res.user.division,
      backendAuthenticated: true,
    };
    saveStudentSession(sessionData, res.accessToken);
    return { success: true, student: sessionData, accessToken: res.accessToken };
  } catch (err) {
    return { success: false, error: err.message || "Invalid roll number or password." };
  }
}

/**
 * Register a new student account on the FastAPI backend.
 */
export async function registerStudentAsync({ name, roll, password, branch, division, email }) {
  try {
    const res = await apiRequest("/api/auth/student/register", {
      method: "POST",
      body: JSON.stringify({ name, roll, password, branch, division, email }),
    });
    const sessionData = {
      id: res.user.id,
      studentId: res.user.id,
      name: res.user.name,
      roll: res.user.roll,
      branch: res.user.branch,
      division: res.user.division,
      backendAuthenticated: true,
    };
    saveStudentSession(sessionData, res.accessToken);
    return { success: true, student: sessionData, accessToken: res.accessToken };
  } catch (err) {
    return { success: false, error: err.message || "Registration failed." };
  }
}

// Synchronous helper preserved for existing Node.js regression tests.
export const loginStudent = (roll, password) => {
  const student = getStudentByRoll(roll);
  if (!student || password !== DEMO_STUDENT_PASSWORD) {
    return null;
  }
  const sessionData = { id: student.id, name: student.name, roll: student.roll, branch: student.branch, division: student.division };
  saveStudentSession(sessionData);
  return student;
};

export const getCurrentStudent = () => {
  try {
    const raw = getStorage().getItem(STUDENT_SESSION_KEY);
    if (!raw) return null;
    const session = JSON.parse(raw);
    const found = students.find(
      (student) => student.id === session.id || normalizeRoll(student.roll) === normalizeRoll(session.roll)
    );
    if (session.backendAuthenticated) {
      return session;
    }
    return (
      found || {
        id: session.id || `stu-${normalizeRoll(session.roll)}`,
        name: session.name || "Student",
        roll: session.roll,
        branch: session.branch || "ENTC",
        division: session.division || "TE ENTC – A",
      }
    );
  } catch {
    return null;
  }
};

export const logoutStudent = () => {
  try {
    getStorage().removeItem(STUDENT_SESSION_KEY);
  } catch (e) {}
  setAuthToken(null);
  if (typeof fetch !== "undefined" && typeof window !== "undefined") {
    apiRequest("/api/auth/logout", { method: "POST" }).catch(() => {});
  }
};

import { getStudentSubmission } from "../data/workflowData.js";
export { getStudentSubmission };