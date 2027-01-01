import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _resolve_database_url() -> str:
    raw = (os.getenv("DATABASE_URL") or "").strip()
    if not raw:
        return f"sqlite:///{BACKEND_DIR / 'evalai.db'}"
    if raw.startswith("postgres://"):
        raw = raw.replace("postgres://", "postgresql://", 1)
    if raw.startswith("sqlite:///./"):
        rel = raw[len("sqlite:///./"):]
        return f"sqlite:///{BACKEND_DIR / rel}"
    return raw


def _resolve_upload_dir() -> Path:
    raw = (os.getenv("UPLOAD_DIR") or "./uploads").strip()
    path = Path(raw)
    if not path.is_absolute():
        path = (BACKEND_DIR / path).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _load_jwt_secret() -> str:
    env_secret = (os.getenv("JWT_SECRET") or "").strip()
    if env_secret:
        return env_secret
    # Persist an auto-generated secret locally so restarts keep sessions valid.
    secret_file = BACKEND_DIR / ".jwt_secret"
    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    generated = secrets.token_urlsafe(48)
    try:
        secret_file.write_text(generated, encoding="utf-8")
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return generated


class Settings:
    DATABASE_URL: str = _resolve_database_url()
    UPLOAD_DIR: Path = _resolve_upload_dir()
    MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB") or "25")
    MAX_UPLOAD_BYTES: int = MAX_UPLOAD_MB * 1024 * 1024

    JWT_SECRET: str = _load_jwt_secret()
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES") or "720")

    GEMINI_API_KEY: str = (os.getenv("GEMINI_API_KEY") or "").strip()
    GEMINI_MODEL: str = (os.getenv("GEMINI_MODEL") or "gemini-2.0-flash").strip()

    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in (
            os.getenv("CORS_ORIGINS")
            or "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
        ).split(",")
        if o.strip()
    ]

    SEED_DEMO_ACCOUNTS: bool = (os.getenv("SEED_DEMO_ACCOUNTS") or "true").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )

    @property
    def db_dialect(self) -> str:
        return self.DATABASE_URL.split(":", 1)[0].split("+", 1)[0]


settings = Settings()
