"""Application configuration read from environment variables."""
import os
from typing import Optional

BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _path(value: str) -> str:
    return value if os.path.isabs(value) else os.path.join(BASE_DIR, value)


class Config:
    SECRET_KEY: str = os.environ.get("SECRET_KEY", "")
    CPR_DB_PATH: str = _path(os.environ.get("CPR_DB_PATH", "cpr_synthetic.db"))
    USERS_DB_PATH: str = _path(os.environ.get("USERS_DB_PATH", "users.db"))
    ADMIN_USERNAME: str = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD: Optional[str] = os.environ.get("ADMIN_PASSWORD") or None
    HOST: str = "127.0.0.1"
    PORT: int = 8002
    RECORDS_PER_PAGE: int = 50
