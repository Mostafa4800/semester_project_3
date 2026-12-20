"""Configuration read from environment variables (and an optional .env file).

No python-dotenv: the brief forbids extra libraries, so .env is parsed here.
Real environment variables always win over values in .env.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_dotenv(path: str) -> None:
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(os.path.join(BASE_DIR, ".env"))
os.environ.setdefault("FLASK_SKIP_DOTENV", "1")  # .env already parsed above


def _required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value or value.startswith("change-me"):
        raise RuntimeError(f"Environment variable {name} is missing or still a placeholder (see .env.example)")
    return value


def _path(name: str, default: str) -> str:
    value = os.environ.get(name, default)
    return value if os.path.isabs(value) else os.path.join(BASE_DIR, value)


class Config:
    SECRET_KEY = _required("SECRET_KEY")
    JWT_SECRET = _required("JWT_SECRET")
    JWT_ALGORITHM = "HS256"
    JWT_EXP_MINUTES = int(os.environ.get("JWT_EXP_MINUTES", "30"))

    CPR_DB_PATH = _path("CPR_DB_PATH", "cpr_synthetic.db")
    USERS_DB_PATH = _path("USERS_DB_PATH", "users.db")

    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", "8002"))

    ADMIN_CPR = os.environ.get("ADMIN_CPR", "")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

    # Session cookie hardening
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = JWT_EXP_MINUTES * 60
    MAX_CONTENT_LENGTH = 64 * 1024  # forms only; reject large bodies
    DEBUG = False
    TESTING = False
