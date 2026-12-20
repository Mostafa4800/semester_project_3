"""Journal entries, prescriptions and doctor notices (users.db, encrypted at rest)."""
from flask import g

from ..db import get_users_db
from ..models import DoctorNotice, JournalEntry
from ..security import cipher

LIMITS = {"title": 200, "body": 5000, "drug": 200, "dosage": 300,
          "subject": 200, "message": 3000}


def _clean(value: str | None, field: str, required: bool = True) -> tuple[str | None, str | None]:
    v = (value or "").strip()
    if required and not v:
        return None, f"{field.capitalize()} is required."
    if len(v) > LIMITS[field]:
        return None, f"{field.capitalize()} is too long (max {LIMITS[field]} characters)."
    return (v or None), None


def _entry(row) -> JournalEntry:
    c = cipher()
    return JournalEntry(
        id=row["id"], person_id=row["person_id"], entry_type=row["entry_type"],
        title=c.dec(row["title_enc"]), body=c.dec(row["body_enc"]),
        drug=c.dec(row["drug_enc"]), dosage=c.dec(row["dosage_enc"]),
        author_user_id=row["author_user_id"],
        created_at=row["created_at"], updated_at=row["updated_at"],
    )


def entries_for(person_id: int) -> list[JournalEntry]:
    rows = get_users_db().execute(
        "SELECT * FROM journal_entries WHERE person_id = ? ORDER BY created_at DESC, id DESC",
        (person_id,),
    ).fetchall()
    return [_entry(r) for r in rows]


def validate_entry(form) -> tuple[dict | None, str | None]:
    entry_type = form.get("entry_type", "note")
    if entry_type not in ("note", "prescription"):
        return None, "Unknown entry type."
    data = {"entry_type": entry_type}
    for field, required in (("title", True), ("body", True),
                            ("drug", entry_type == "prescription"),
                            ("dosage", entry_type == "prescription")):
        data[field], err = _clean(form.get(field), field, required)
        if err:
            return None, err
    if entry_type == "note":
        data["drug"] = data["dosage"] = None
    return data, None


def add_entry(person_id: int, data: dict) -> None:
    c, db = cipher(), get_users_db()
    db.execute(
        "INSERT INTO journal_entries (person_id, entry_type, title_enc, body_enc, drug_enc, "
        "dosage_enc, author_user_id, updated_by) VALUES (?,?,?,?,?,?,?,?)",
        (person_id, data["entry_type"], c.enc(data["title"]), c.enc(data["body"]),
         c.enc(data["drug"]), c.enc(data["dosage"]), g.user.id, g.user.id),
    )
    db.commit()


def update_entry(entry_id: int, person_id: int, data: dict) -> bool:
    """person_id is part of the WHERE clause so an id from another patient cannot be edited."""
    c, db = cipher(), get_users_db()
    cur = db.execute(
        "UPDATE journal_entries SET entry_type=?, title_enc=?, body_enc=?, drug_enc=?, dosage_enc=?, "
        "updated_by=?, updated_at=datetime('now') WHERE id=? AND person_id=?",
        (data["entry_type"], c.enc(data["title"]), c.enc(data["body"]), c.enc(data["drug"]),
         c.enc(data["dosage"]), g.user.id, entry_id, person_id),
    )
    db.commit()
    return cur.rowcount == 1


def all_prescriptions(limit: int = 200) -> list[JournalEntry]:
    rows = get_users_db().execute(
        "SELECT * FROM journal_entries WHERE entry_type='prescription' "
        "ORDER BY updated_at DESC, id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [_entry(r) for r in rows]


# ------------------------------------------------------------------ doctor notices
def _notice(row) -> DoctorNotice:
    c = cipher()
    return DoctorNotice(
        id=row["id"], person_id=row["person_id"], author_user_id=row["author_user_id"],
        subject=c.dec(row["subject_enc"]), message=c.dec(row["message_enc"]),
        status=row["status"], created_at=row["created_at"], handled_at=row["handled_at"],
    )


def add_notice(person_id: int, subject: str, message: str) -> str | None:
    subject, err = _clean(subject, "subject")
    if err:
        return err
    message, err = _clean(message, "message")
    if err:
        return err
    c, db = cipher(), get_users_db()
    open_count = db.execute(
        "SELECT COUNT(*) FROM doctor_notices WHERE author_user_id=? AND status='open'", (g.user.id,)
    ).fetchone()[0]
    if open_count >= 10:
        return "You have 10 open notices. Please wait until your doctor has handled some of them."
    db.execute(
        "INSERT INTO doctor_notices (person_id, author_user_id, subject_enc, message_enc) "
        "VALUES (?,?,?,?)", (person_id, g.user.id, c.enc(subject), c.enc(message)),
    )
    db.commit()
    return None


def notices_for(person_id: int) -> list[DoctorNotice]:
    rows = get_users_db().execute(
        "SELECT * FROM doctor_notices WHERE person_id=? ORDER BY created_at DESC, id DESC",
        (person_id,),
    ).fetchall()
    return [_notice(r) for r in rows]


def open_notices(limit: int = 50) -> list[DoctorNotice]:
    rows = get_users_db().execute(
        "SELECT * FROM doctor_notices WHERE status='open' ORDER BY created_at, id LIMIT ?", (limit,)
    ).fetchall()
    return [_notice(r) for r in rows]


def mark_handled(notice_id: int, person_id: int) -> bool:
    db = get_users_db()
    cur = db.execute(
        "UPDATE doctor_notices SET status='handled', handled_by=?, handled_at=datetime('now') "
        "WHERE id=? AND person_id=? AND status='open'", (g.user.id, notice_id, person_id),
    )
    db.commit()
    return cur.rowcount == 1
