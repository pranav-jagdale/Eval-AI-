import { useEffect, useState } from "react";
import {
  CheckCircle2,
  Cpu,
  Database,
  HardDrive,
  RefreshCw,
  ScanText,
  ShieldCheck,
  Wifi,
  AlertTriangle,
} from "lucide-react";
import { checkBackendHealth } from "../api/client";
import { useBackendSync } from "../api/syncService";

function StatusCard({ icon: Icon, title, badge, badgeTone = "ok", rows }) {
  const toneStyles = {
    ok: { background: "#dcfce7", color: "#166534", border: "1px solid #bbf7d0" },
    warn: { background: "#fef9c3", color: "#854d0e", border: "1px solid #fde047" },
    err: { background: "#fee2e2", color: "#991b1b", border: "1px solid #fecaca" },
  };
  return (
    <div style={{
      background: "#ffffff",
      border: "1px solid #e2e8f0",
      borderRadius: 12,
      padding: 20,
      display: "flex",
      flexDirection: "column",
      gap: 14,
      boxShadow: "0 1px 2px rgba(15, 23, 42, 0.04)",
    }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{
            width: 38,
            height: 38,
            borderRadius: 10,
            background: "#eff6ff",
            color: "#2563eb",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}>
            <Icon size={20} />
          </div>
          <h3 style={{ margin: 0, fontSize: 16, fontWeight: 600, color: "#0f172a" }}>{title}</h3>
        </div>
        <span style={{
          ...toneStyles[badgeTone],
          fontSize: 12,
          fontWeight: 600,
          padding: "4px 10px",
          borderRadius: 999,
          display: "inline-flex",
          alignItems: "center",
          gap: 5,
          whiteSpace: "nowrap",
          flexShrink: 0,
        }}>
          {badgeTone === "ok" ? <CheckCircle2 size={13} /> : <AlertTriangle size={13} />}
          {badge}
        </span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {rows.map(([label, value]) => (
          <div key={label} style={{ display: "flex", justifyContent: "space-between", fontSize: 13, gap: 12 }}>
            <span style={{ color: "#64748b" }}>{label}</span>
            <strong style={{ color: "#0f172a", textAlign: "right", wordBreak: "break-word" }}>{value}</strong>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function SystemStatusPage() {
  const { connected: sseConnected } = useBackendSync();
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);

  const refresh = async () => {
    setLoading(true);
    const res = await checkBackendHealth();
    setHealth(res);
    setLoading(false);
  };

  useEffect(() => {
    refresh();
  }, []);

  const st = health?.status;

  return (
    <div style={{ padding: "28px 32px", maxWidth: 1120, margin: "0 auto" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 16, marginBottom: 24, flexWrap: "wrap" }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 26, fontWeight: 700, color: "#0f172a" }}>System Infrastructure & Settings</h1>
          <p style={{ margin: "6px 0 0", color: "#64748b", fontSize: 14 }}>
            Live diagnostics for persistent database, disk PDF storage, Tesseract OCR, Gemini AI evaluation, SSE sync, and JWT security.
          </p>
        </div>
        <button
          type="button"
          onClick={refresh}
          disabled={loading}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            padding: "9px 16px",
            borderRadius: 8,
            border: "1px solid #cbd5e1",
            background: "#fff",
            color: "#0f172a",
            fontWeight: 600,
            fontSize: 13,
            cursor: loading ? "wait" : "pointer",
          }}
        >
          <RefreshCw size={15} className={loading ? "spin" : ""} />
          {loading ? "Checking..." : "Refresh Status"}
        </button>
      </div>

      {!health?.reachable && !loading && (
        <div style={{
          padding: 16,
          background: "#fef2f2",
          border: "1px solid #fecaca",
          borderRadius: 10,
          color: "#991b1b",
          fontSize: 14,
          marginBottom: 20,
        }}>
          Backend API is unreachable ({health?.error || "connection refused"}). Start it with{" "}
          <code>python -m uvicorn main:app --reload</code> inside <code>backend/</code>.
        </div>
      )}

      {st && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 18 }}>
          <StatusCard
            icon={Database}
            title="Relational Database"
            badge={st.database?.connected ? "Connected" : "Offline"}
            badgeTone={st.database?.connected ? "ok" : "err"}
            rows={[
              ["Engine / Dialect", (st.database?.dialect || "unknown").toUpperCase()],
              ["Users", String(st.database?.users ?? 0)],
              ["Assessments", String(st.database?.assessments ?? 0)],
              ["Submissions", String(st.database?.submissions ?? 0)],
              ["Stored PDF Records", String(st.database?.storedFiles ?? 0)],
            ]}
          />

          <StatusCard
            icon={HardDrive}
            title="PDF Binary Storage"
            badge="Server Disk"
            badgeTone="ok"
            rows={[
              ["Stored PDFs", String(st.storage?.file_count ?? 0)],
              ["Disk Usage", `${st.storage?.total_mb ?? 0} MB`],
              ["Max Upload Size", `${st.storage?.max_upload_mb ?? 25} MB / PDF`],
              ["localStorage Limit", "Bypassed (binary on disk)"],
            ]}
          />

          <StatusCard
            icon={ScanText}
            title="OCR Pipeline"
            badge={st.ocr?.ocr_ready ? "OCR Ready" : "Text Layer Only"}
            badgeTone={st.ocr?.ocr_ready ? "ok" : "warn"}
            rows={[
              ["Tesseract Binary", st.ocr?.tesseract_installed ? `v${st.ocr?.tesseract_version || "installed"}` : "Not installed"],
              ["PyMuPDF Renderer", st.ocr?.pymupdf_installed ? "Installed" : "Missing"],
              ["pypdf Fallback", st.ocr?.pypdf_installed ? "Installed" : "Missing"],
              ["Scanned PDFs", st.ocr?.ocr_ready ? "Supported automatically" : "Install tesseract-ocr"],
            ]}
          />

          <StatusCard
            icon={Cpu}
            title="AI Evaluation Engine"
            badge={st.llm?.gemini_configured ? "Gemini Live" : "Fallback Mode"}
            badgeTone={st.llm?.gemini_configured ? "ok" : "warn"}
            rows={[
              ["Active Provider", st.llm?.provider || "unknown"],
              ["Model", st.llm?.model || "Deterministic rubric scorer"],
              ["Mode", st.llm?.mode || "unknown"],
              ["Setup", st.llm?.gemini_configured ? "API key active" : "Set GEMINI_API_KEY in backend/.env"],
            ]}
          />

          <StatusCard
            icon={Wifi}
            title="Real-Time Sync (SSE)"
            badge={sseConnected ? "Connected" : "Idle / Reconnecting"}
            badgeTone={sseConnected ? "ok" : "warn"}
            rows={[
              ["Protocol", (st.realtime?.protocol || "sse").toUpperCase()],
              ["Endpoint", st.realtime?.endpoint || "/api/events"],
              ["Active Clients", String(st.realtime?.connectedClients ?? 0)],
              ["Scope", "Multi-tab & multi-device"],
            ]}
          />

          <StatusCard
            icon={ShieldCheck}
            title="Security & Isolation"
            badge="Server-Enforced"
            badgeTone="ok"
            rows={[
              ["Authentication", st.security?.auth || "JWT + scrypt"],
              ["Authorization", st.security?.rbac || "RBAC"],
              ["Reference Answers", st.security?.referenceAnswerProtection || "Stripped for students"],
            ]}
          />
        </div>
      )}
    </div>
  );
}
