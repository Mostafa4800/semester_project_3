"""ORM models.

UsersBase -> users.db (read-write, tables created here).
CprBase   -> cpr_synthetic.db (existing table, mapping only, never created).
"""
from sqlalchemy import CheckConstraint, Column, Integer, String
from sqlalchemy.ext.declarative import declarative_base

UsersBase = declarative_base()
CprBase = declarative_base()


class User(UsersBase):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'user')", name="ck_users_role"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(10), nullable=False, default="user")
    linked_cpr = Column(String(10), unique=True, nullable=True)


class CprRecord(CprBase):
    """Read-only mapping of the existing cpr_records table."""

    __tablename__ = "cpr_records"

    cpr = Column(String, primary_key=True)
    birth_date = Column(String)
    gender = Column(String)
    first_name = Column(String)
    last_name = Column(String)
    street = Column(String)
    postal_code = Column(String)
    city = Column(String)
