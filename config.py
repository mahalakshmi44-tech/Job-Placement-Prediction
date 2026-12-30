import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))
IS_VERCEL = bool(os.getenv("VERCEL", "").strip())
IS_RENDER = bool(os.getenv("RENDER", "").strip())


def _build_database_uri() -> str:
    """Resolve database URI from DATABASE_URL, MySQL env vars, or optional SQLite fallback."""
    explicit_url = os.getenv("DATABASE_URL", "").strip()
    if explicit_url:
        return explicit_url

    use_sqlite = os.getenv("USE_SQLITE_FALLBACK", "false").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    if use_sqlite or ((IS_VERCEL or IS_RENDER) and not os.getenv("DB_HOST", "").strip()):
        default_sqlite = "/tmp/job_placement.db" if IS_VERCEL else "instance/job_placement.db"
        sqlite_rel = os.getenv("SQLITE_PATH", default_sqlite).strip()
        if IS_VERCEL and not sqlite_rel.startswith("/tmp"):
            sqlite_rel = "/tmp/job_placement.db"
        sqlite_abs = (
            sqlite_rel
            if os.path.isabs(sqlite_rel)
            else os.path.join(BASE_DIR, sqlite_rel)
        )
        os.makedirs(os.path.dirname(sqlite_abs), exist_ok=True)
        return f"sqlite:///{sqlite_abs.replace(os.sep, '/')}"

    db_user = os.getenv("DB_USER", "root").strip()
    db_password = quote_plus(os.getenv("DB_PASSWORD", ""))
    db_host = os.getenv("DB_HOST", "127.0.0.1").strip()
    db_port = os.getenv("DB_PORT", "3306").strip()
    db_name = os.getenv("DB_NAME", "job_placement_db").strip()
    return f"mysql+pymysql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}?charset=utf8mb4"


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me-in-env-9482716")
    SQLALCHEMY_DATABASE_URI = _build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Security & session settings
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600
    # Allow cryptographic CSRF tokens across reverse-proxy domains (e.g., Vercel -> Render)
    WTF_CSRF_SSL_STRICT = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() in (
        "1",
        "true",
        "yes",
    )
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # File upload settings (5 MB max PDF locally; /tmp on read-only Vercel serverless)
    UPLOAD_FOLDER = (
        "/tmp/uploads"
        if IS_VERCEL
        else os.path.join(BASE_DIR, os.getenv("UPLOAD_FOLDER", "uploads"))
    )
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))
    ALLOWED_EXTENSIONS = {"pdf"}

    # Optional LLM API settings for unknown skills
    LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
    LLM_API_URL = os.getenv(
        "LLM_API_URL", "https://api.openai.com/v1/chat/completions"
    ).strip()
    LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()
    LLM_TIMEOUT_SECONDS = int(os.getenv("LLM_TIMEOUT_SECONDS", 25))

    # ML artifacts
    ML_MODEL_PATH = os.path.join(
        BASE_DIR, os.getenv("ML_MODEL_PATH", "ml/artifacts/placement_model.joblib")
    )
    ML_DATASET_PATH = os.path.join(
        BASE_DIR, os.getenv("ML_DATASET_PATH", "ml/placement_dataset.csv")
    )
    ML_MODEL_IS_DEMO = os.getenv("ML_MODEL_IS_DEMO", "true").lower() in (
        "1",
        "true",
        "yes",
    )


class TestingConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "tests", "tmp_uploads")
    SECRET_KEY = "test-secret-key"
    LLM_API_KEY = ""
