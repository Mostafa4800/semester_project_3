"""Read-only access to cpr_synthetic.db records."""
from typing import List, NamedTuple, Optional

from app.database import CprSession
from app.models import CprRecord, User
from app.schemas import RecordOut


class RecordPage(NamedTuple):
    records: List[RecordOut]
    page: int
    total_pages: int
    has_prev: bool
    has_next: bool


def get_record_for_user(user: User) -> Optional[RecordOut]:
    """Return only the record linked to this user (never from request input)."""
    if not user.linked_cpr:
        return None
    record = CprSession.query(CprRecord).get(user.linked_cpr)
    return RecordOut.model_validate(record) if record is not None else None


def list_records(page: int, per_page: int) -> RecordPage:
    total = CprSession.query(CprRecord).count()
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = min(max(1, page), total_pages)
    rows = (
        CprSession.query(CprRecord)
        .order_by(CprRecord.cpr)
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return RecordPage(
        records=[RecordOut.model_validate(r) for r in rows],
        page=page,
        total_pages=total_pages,
        has_prev=page > 1,
        has_next=page < total_pages,
    )
