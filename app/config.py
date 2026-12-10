"""Configuration, read from environment variables (and an optional .env file).

No python-dotenv: the brief forbids extra libraries, so .env is parsed here.
"""
import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def load_env_file(path):
    """Load KEY=VALUE lines from a .env file without overriding real env vars."""
    path = Path(path)
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def _path(name, default):
    value = Path(os.environ.get(name) or default)
    if not value.is_absolute():
        value = BASE_DIR / value
    return value


def _flag(name, default="0"):
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes")


class Config:
    """Built once by build_config() after the .env file is loaded."""

    def __init__(self):
        # Empty secrets are filled from the stored_secrets table in create_app().
        self.SECRET_KEY = os.environ.get("FLASK_SECRET_KEY") or None
        self.JWT_SECRET = os.environ.get("JWT_SECRET") or None
        self.JWT_ALGORITHM = "HS256"
        self.JWT_EXPIRES_MINUTES = int(os.environ.get("JWT_EXPIRES_MINUTES", "30"))

        self.CPR_DB_PATH = _path("CPR_DB_PATH", "data/cpr_synthetic.db")
        self.USERS_DB_PATH = _path("USERS_DB_PATH", "instance/users.db")

        self.APP_HOST = os.environ.get("APP_HOST", "127.0.0.1")
        self.APP_PORT = int(os.environ.get("APP_PORT", "8002"))

        self.ADMIN_CPR = os.environ.get("ADMIN_CPR", "")
        self.ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

        # Cookie and request hardening (no extra library needed)
        self.SESSION_COOKIE_HTTPONLY = True
        self.SESSION_COOKIE_SAMESITE = "Lax"
        self.SESSION_COOKIE_SECURE = _flag("SESSION_COOKIE_SECURE")
        self.MAX_CONTENT_LENGTH = 64 * 1024  # small forms only, no uploads
        # Session cookie lives as long as the JWT inside it
        self.PERMANENT_SESSION_LIFETIME = timedelta(minutes=self.JWT_EXPIRES_MINUTES)
        # Login throttling: max failed attempts per (CPR, IP) inside the window
        self.LOGIN_MAX_ATTEMPTS = 5
        self.LOGIN_WINDOW_SECONDS = 15 * 60
        # Guardian links: child must live at the guardian's address (same street
        # + postal code) - the only household signal in the read-only data.
        self.GUARDIAN_REQUIRE_SAME_ADDRESS = _flag("GUARDIAN_REQUIRE_SAME_ADDRESS", "1")
        self.GUARDIAN_MAX_PER_CHILD = 2
        self.ADMIN_PAGE_SIZE = 50
        self.DEBUG = False  # Werkzeug 2.3.7 debugger has a known RCE; never on


def build_config():
    load_env_file(BASE_DIR / ".env")
    return Config()
