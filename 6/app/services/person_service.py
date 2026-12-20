"""Read-only access to cpr_synthetic.db `persons`. Only SELECT statements here."""
import re

from ..db import get_cpr_db
from ..models import Person

CPR_RE = re.compile(r"^[0-9]{6}-[0-9]{4}$")
_COLS = "id, cpr, birth_date, gender, first_name, last_name, street, postal_code, city"


def normalize_cpr(raw: str) -> str | None:
    """Accept 'DDMMYY-XXXX' or 'DDMMYYXXXX'; return canonical form or None."""
    s = (raw or "").strip().replace(" ", "")
    if re.fullmatch(r"[0-9]{10}", s):
        s = f"{s[:6]}-{s[6:]}"
    return s if CPR_RE.fullmatch(s) else None


def get_by_id(person_id: int | None) -> Person | None:
    if person_id is None:
        return None
    row = get_cpr_db().execute(f"SELECT {_COLS} FROM persons WHERE id = ?", (person_id,)).fetchone()
    return Person.from_row(row)


def get_by_cpr(cpr: str) -> Person | None:
    row = get_cpr_db().execute(f"SELECT {_COLS} FROM persons WHERE cpr = ?", (cpr,)).fetchone()
    return Person.from_row(row)


def get_many(ids) -> dict[int, Person]:
    ids = list({i for i in ids if i is not None})
    out: dict[int, Person] = {}
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        q = f"SELECT {_COLS} FROM persons WHERE id IN ({','.join('?' * len(chunk))})"
        for row in get_cpr_db().execute(q, chunk):
            out[row["id"]] = Person.from_row(row)
    return out


def count() -> int:
    return get_cpr_db().execute("SELECT COUNT(*) FROM persons").fetchone()[0]


def page(page_no: int, per_page: int = 25) -> tuple[list[Person], int, int]:
    """Returns (persons, current_page, total_pages)."""
    total = count()
    pages = max(1, -(-total // per_page))
    page_no = min(max(1, page_no), pages)
    rows = get_cpr_db().execute(
        f"SELECT {_COLS} FROM persons ORDER BY last_name, first_name, id LIMIT ? OFFSET ?",
        (per_page, (page_no - 1) * per_page),
    ).fetchall()
    return [Person.from_row(r) for r in rows], page_no, pages
