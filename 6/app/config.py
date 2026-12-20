"""Configuration read from the environment (and an optional .env file).

No python-dotenv: the brief forbids extra libraries, so a tiny loader is used.
Values already present in the real environment always win over .env.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path = BASE_DIR / ".env") -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def _abs(path_str: str) -> str:
    p = Path(path_str)
    return str(p if p.is_absolute() else BASE_DIR / p)


def _bool(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "on")


class Config:
    """Built once by the app factory, after load_dotenv()."""

    def __init__(self) -> None:
        env = os.environ.get
        self.SECRET_KEY = env("SECRET_KEY", "")
        self.JWT_SECRET = env("JWT_SECRET", "")
        self.JWT_ALGORITHM = "HS256"
        self.JWT_EXPIRES_MINUTES = int(env("JWT_EXPIRES_MINUTES", "30"))
        self.DATA_ENCRYPTION_KEY = env("DATA_ENCRYPTION_KEY", "")

        self.CPR_DB_PATH = _abs(env("CPR_DB_PATH", "data/cpr_synthetic.db"))
        self.USERS_DB_PATH = _abs(env("USERS_DB_PATH", "data/users.db"))

        self.HOST = env("HOST", "127.0.0.1")
        self.PORT = int(env("PORT", "8002"))

        self.ADMIN_CPR = env("ADMIN_CPR", "")
        self.ADMIN_PASSWORD = env("ADMIN_PASSWORD", "")

        self.LOGIN_MAX_ATTEMPTS = int(env("LOGIN_MAX_ATTEMPTS", "5"))
        self.LOGIN_LOCKOUT_MINUTES = int(env("LOGIN_LOCKOUT_MINUTES", "15"))

        # Flask settings
        self.SESSION_COOKIE_HTTPONLY = True
        self.SESSION_COOKIE_SAMESITE = "Strict"
        self.SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE")
        self.SESSION_COOKIE_NAME = "mj_session"
        self.PERMANENT_SESSION_LIFETIME = self.JWT_EXPIRES_MINUTES * 60
        self.MAX_CONTENT_LENGTH = 64 * 1024  # forms only, no uploads
        self.DEBUG = False
        self.TESTING = False

    def as_flask_dict(self) -> dict:
        return {k: v for k, v in vars(self).items() if k.isupper()}
