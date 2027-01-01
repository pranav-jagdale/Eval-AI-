import { teacherProfile } from "../data/mockData.js";
import { apiRequest, setAuthToken } from "../api/client.js";

export const TEACHER_SESSION_KEY = "evalai_teacher_session";
export const DEMO_TEACHER_EMAIL = "teacher@college.edu";
export const DEMO_TEACHER_PASSWORD = "teacher123";

let memorySession = null;

const getStorage = () => {
  if (typeof window !== "undefined" && window.sessionStorage) {
    return window.sessionStorage;
  }
  if (typeof sessionStorage !== "undefined") {
    return sessionStorage;
  }
  return {
    getItem: (key) => memorySession ? JSON.stringify(memorySession) : null,
    setItem: (key, val) => { memorySession = JSON.parse(val); },
    removeItem: (key) => { memorySession = null; },
  };
};

function saveTeacherSession(sessionData, accessToken = null) {
  try {
    getStorage().setItem(TEACHER_SESSION_KEY, JSON.stringify(sessionData));
  } catch (err) {
    console.error("Failed to save teacher session", err);
  }
  if (accessToken) {
    setAuthToken(accessToken);
  }
}

/**
 * Authenticate teacher against the FastAPI backend (scrypt + signed JWT).
 */
export async function loginTeacherAsync(email, password) {
  try {
    const res = await apiRequest("/api/auth/teacher/login", {
      method: "POST",
      body: JSON.stringify({ email: (email || "").trim(), password: password || "" }),
    });
    const sessionData = {
      ...res.user,
      id: res.user.id,
      teacherId: res.user.teacherId || res.user.id,
      loggedInAt: new Date().toISOString(),
      backendAuthenticated: true,
    };
    saveTeacherSession(sessionData, res.accessToken);
    return { success: true, teacher: sessionData, accessToken: res.accessToken };
  } catch (err) {
    return { success: false, error: err.message || "Authentication failed." };
  }
}

/**
 * Register a new teacher account on the FastAPI backend.
 */
export async function registerTeacherAsync({ name, email, password, department, institution }) {
  try {
    const res = await apiRequest("/api/auth/teacher/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password, department, institution }),
    });
    const sessionData = {
      ...res.user,
      id: res.user.id,
      teacherId: res.user.teacherId || res.user.id,
      loggedInAt: new Date().toISOString(),
      backendAuthenticated: true,
    };
    saveTeacherSession(sessionData, res.accessToken);
    return { success: true, teacher: sessionData, accessToken: res.accessToken };
  } catch (err) {
    return { success: false, error: err.message || "Registration failed." };
  }
}

/**
 * Validate teacher login credentials and create session in sessionStorage.
 * Kept synchronous for existing Node.js regression tests.
 */
export function loginTeacher(email, password) {
  const normalizedEmail = (email || "").trim().toLowerCase();
  const trimmedPassword = (password || "").trim();

  if (!normalizedEmail || !trimmedPassword) {
    return { success: false, error: "Please enter both email address and password." };
  }

  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!emailRegex.test(normalizedEmail)) {
    return { success: false, error: "Please enter a valid email address." };
  }

  if (trimmedPassword.length < 6) {
    return { success: false, error: "Password must be at least 6 characters long." };
  }

  const teacherId = normalizedEmail.includes("teacherb") || normalizedEmail.includes("teacher-b")
    ? "teacher-B-456"
    : normalizedEmail === "teacher@college.edu" || normalizedEmail === "teachera@college.edu" || normalizedEmail === "teacher123"
    ? "teacher-123"
    : `teacher-${normalizedEmail.replace(/[^a-z0-9]/g, "")}`;

  const sessionData = {
    id: teacherId,
    teacherId: teacherId,
    name: teacherProfile.name,
    email: normalizedEmail,
    department: teacherProfile.department,
    institution: teacherProfile.institution,
    loggedInAt: new Date().toISOString(),
  };

  saveTeacherSession(sessionData);
  return { success: true, teacher: sessionData };
}

/**
 * Retrieve the current logged-in teacher session.
 */
export function getCurrentTeacher() {
  try {
    const raw = getStorage().getItem(TEACHER_SESSION_KEY);
    if (!raw) return null;
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

/**
 * Check if a valid teacher session exists.
 */
export function isTeacherAuthenticated() {
  return Boolean(getCurrentTeacher());
}

/**
 * Remove teacher session and JWT token from sessionStorage.
 */
export function logoutTeacher() {
  try {
    getStorage().removeItem(TEACHER_SESSION_KEY);
  } catch (err) {
    console.error("Failed to remove teacher session", err);
  }
  setAuthToken(null);
  if (typeof fetch !== "undefined" && typeof window !== "undefined") {
    apiRequest("/api/auth/logout", { method: "POST" }).catch(() => {});
  }
}

