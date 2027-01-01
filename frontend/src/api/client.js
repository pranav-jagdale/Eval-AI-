const TOKEN_KEY = "evalai_auth_token";
const API_BASE = (typeof import.meta !== "undefined" && import.meta.env && import.meta.env.VITE_API_BASE_URL) || "";

let memoryToken = null;

function getTokenStorage() {
  if (typeof window !== "undefined" && window.sessionStorage) {
    return window.sessionStorage;
  }
  return {
    getItem: () => memoryToken,
    setItem: (_k, v) => { memoryToken = v; },
    removeItem: () => { memoryToken = null; },
  };
}

export function getAuthToken() {
  try {
    return getTokenStorage().getItem(TOKEN_KEY) || null;
  } catch {
    return memoryToken;
  }
}

export function setAuthToken(token) {
  try {
    if (token) {
      getTokenStorage().setItem(TOKEN_KEY, token);
      memoryToken = token;
    } else {
      getTokenStorage().removeItem(TOKEN_KEY);
      memoryToken = null;
    }
  } catch {
    memoryToken = token || null;
  }
}

export function buildApiUrl(path) {
  if (!path) return API_BASE;
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  return `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
}

/**
 * Append the JWT token as a query parameter when embedding authenticated PDF URLs
 * in <iframe> or download links (since browsers do not send custom headers there).
 */
export function getAuthenticatedFileUrl(fileOrUrl, { download = false } = {}) {
  const rawUrl = typeof fileOrUrl === "string" ? fileOrUrl : fileOrUrl?.url;
  if (!rawUrl) return "";
  if (rawUrl.startsWith("data:") || rawUrl.startsWith("blob:")) return rawUrl;
  const sep = rawUrl.includes("?") ? "&" : "?";
  const token = getAuthToken();
  const params = [];
  if (token) params.push(`token=${encodeURIComponent(token)}`);
  if (download) params.push("download=true");
  return `${buildApiUrl(rawUrl)}${params.length ? `${sep}${params.join("&")}` : ""}`;
}

export async function apiRequest(path, options = {}) {
  const token = getAuthToken();
  const headers = { ...(options.headers || {}) };
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
  if (!isFormData && options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (token && !headers.Authorization) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(buildApiUrl(path), {
    ...options,
    headers,
    credentials: "include",
  });

  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const data = isJson ? await response.json().catch(() => null) : null;

  if (!response.ok) {
    const errMsg = data?.detail || data?.message || `Request failed (${response.status})`;
    const error = new Error(errMsg);
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
}

export async function uploadPdfToBackend(file, purpose = "question_paper") {
  const form = new FormData();
  form.append("file", file);
  form.append("purpose", purpose);
  const res = await apiRequest("/api/files/upload", { method: "POST", body: form });
  return res.file;
}

export async function checkBackendHealth() {
  try {
    const res = await apiRequest("/api/system/status");
    return { reachable: true, status: res };
  } catch (err) {
    return { reachable: false, error: err.message };
  }
}

/**
 * Subscribe to the authenticated SSE event stream (/api/events) for real-time updates.
 * Returns an unsubscribe function.
 */
export function subscribeToRealtimeEvents(onEvent) {
  if (typeof window === "undefined" || typeof EventSource === "undefined") {
    return () => {};
  }
  const token = getAuthToken();
  if (!token) return () => {};

  const url = `${buildApiUrl("/api/events")}?token=${encodeURIComponent(token)}`;
  const source = new EventSource(url);

  const notifyConnected = () => {
    if (typeof onEvent === "function") onEvent({ type: "connected", payload: {} });
  };

  source.onopen = notifyConnected;

  source.onmessage = (evt) => {
    try {
      const parsed = JSON.parse(evt.data);
      if (typeof onEvent === "function") onEvent(parsed);
    } catch {
      // ignore keepalive / malformed chunk
    }
  };

  source.onerror = () => {
    if (source.readyState === EventSource.OPEN) {
      notifyConnected();
      return;
    }
    if (typeof onEvent === "function") onEvent({ type: "disconnected", payload: {} });
    // EventSource reconnects automatically.
  };

  const stateTimer = window.setInterval(() => {
    if (source.readyState === EventSource.OPEN) {
      notifyConnected();
    }
  }, 1500);

  return () => {
    window.clearInterval(stateTimer);
    try {
      source.close();
    } catch {
      // ignore
    }
  };
}
