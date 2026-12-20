"""Configuration loaded from environment variables (.env via python-dotenv)."""
import os

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _path(name, default):
    value = os.getenv(name, default)
    return value if os.path.isabs(value) else os.path.join(BASE_DIR, value)


class Config:
    # Empty values mean "generate and persist in users.db" (see app/__init__.py).
    SECRET_KEY = os.getenv("SECRET_KEY", "")
    JWT_SECRET = os.getenv("JWT_SECRET", "")
    JWT_ALGORITHM = "HS256"
    JWT_EXP_MINUTES = int(os.getenv("JWT_EXP_MINUTES", "30"))
    SESSION_MINUTES = int(os.getenv("SESSION_MINUTES", "30"))

    CPR_DB_PATH = _path("CPR_DB_PATH", "cpr_synthetic.db")
    USERS_DB_PATH = _path("USERS_DB_PATH", "users.db")

    ADMIN_CPR = os.getenv("ADMIN_CPR", "")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", "8002"))

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
