"""Configuration read from environment variables / .env (no extra library)."""
import os
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(BASE_DIR, ".env")


def _load_env_file():
    """Read KEY=VALUE lines from .env into os.environ (existing env wins)."""
    if not os.path.exists(ENV_FILE):
        return
    with open(ENV_FILE, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if value.strip():
                os.environ.setdefault(key.strip(), value.strip())


def _ensure_secret(name, value=None):
    """Create a random secret and save it to .env if it is missing."""
    if os.environ.get(name):
        return
    if value is None:
        value = secrets.token_hex(32)
    with open(ENV_FILE, "a", encoding="utf-8") as fh:
        fh.write("{}={}\n".format(name, value))
    os.environ[name] = value


def _path(name, default):
    value = os.environ.get(name, default)
    return value if os.path.isabs(value) else os.path.join(BASE_DIR, value)


_load_env_file()
_ensure_secret("SECRET_KEY")
_ensure_secret("JWT_SECRET")
_ensure_secret("ADMIN_PASSWORD", secrets.token_urlsafe(16))


class Config:
    SECRET_KEY = os.environ["SECRET_KEY"]
    JWT_SECRET = os.environ["JWT_SECRET"]
    JWT_EXP_MINUTES = int(os.environ.get("JWT_EXP_MINUTES", "30"))
    CPR_DB_PATH = _path("CPR_DB_PATH", "data/cpr_synthetic.db")
    USERS_DB_PATH = _path("USERS_DB_PATH", "data/users.db")
    ADMIN_CPR = os.environ.get("ADMIN_CPR", "000000-0000")
    ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]
    HOST = os.environ.get("HOST", "0.0.0.0")
    PORT = int(os.environ.get("PORT", "8002"))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
