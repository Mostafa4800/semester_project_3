"""Journal entries, prescriptions and notices to doctors (users.db)."""
from ..db import get_users_db
from ..models import DoctorNotice, JournalEntry
from . import person_service

TITLE_MAX, BODY_MAX, SHORT_MAX = 200, 5000, 200
SUBJECT_MAX, MESSAGE_MAX = 200, 2000


def _doctor_names(entries):
    """{doctor_user_id: 'First Last'} for showing who wrote an entry."""
    ids = {e.doctor_user_id for e in entries}
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    rows = get_users_db().execute(
        f"SELECT id, person_id FROM users WHERE id IN ({marks})", list(ids)).fetchall()
    people = person_service.get_many(r["person_id"] for r in rows)
    names = {}
    for r in rows:
        p = people.get(r["person_id"])
        names[r["id"]] = f"{p.first_name} {p.last_name}" if p else "Unknown"
    return names


def entries_for(person_id):
    """(entries newest first, doctor names)."""
    rows = get_users_db().execute(
        "SELECT * FROM journal_entries WHERE person_id = ? ORDER BY updated_at DESC, id DESC",
        (person_id,))
    entries = [JournalEntry.from_row(r) for r in rows]
    return entries, _doctor_names(entries)


def all_prescriptions():
    """[(entry, patient Person, doctor name)] for the pharmacist view."""
    rows = get_users_db().execute(
        "SELECT * FROM journal_entries WHERE kind = 'prescription' "
        "ORDER BY updated_at DESC, id DESC")
    entries = [JournalEntry.from_row(r) for r in rows]
    people = person_service.get_many(e.person_id for e in entries)
    names = _doctor_names(entries)
    return [(e, people.get(e.person_id), names.get(e.doctor_user_id, "Unknown"))
            for e in entries]


def _clean_entry(form):
    kind = form.get("kind", "")
    title = (form.get("title") or "").strip()
    body = (form.get("body") or "").strip()
    drug = (form.get("drug") or "").strip() or None
    dosage = (form.get("dosage") or "").strip() or None
    if kind not in ("note", "prescription"):
        return None, "Choose note or prescription."
    if not title or len(title) > TITLE_MAX:
        return None, f"Title is required (max {TITLE_MAX} characters)."
    if len(body) > BODY_MAX:
        return None, f"Text is too long (max {BODY_MAX} characters)."
    if kind == "prescription" and (not drug or not dosage):
        return None, "A prescription needs a drug and a dosage."
    if (drug and len(drug) > SHORT_MAX) or (dosage and len(dosage) > SHORT_MAX):
        return None, f"Drug and dosage are max {SHORT_MAX} characters."
    if kind == "note":
        drug = dosage = None
    return (kind, title, body, drug, dosage), None


def add_entry(doctor_user_id, person_id, form):
    data, error = _clean_entry(form)
    if error:
        return error
    db = get_users_db()
    db.execute("INSERT INTO journal_entries "
               "(person_id, doctor_user_id, kind, title, body, drug, dosage) "
               "VALUES (?, ?, ?, ?, ?, ?, ?)", (person_id, doctor_user_id) + data)
    db.commit()
    return None


def update_entry(doctor_user_id, person_id, entry_id, form):
    """Edits only an entry that belongs to the patient currently opened."""
    data, error = _clean_entry(form)
    if error:
        return error
    db = get_users_db()
    cur = db.execute("UPDATE journal_entries SET kind = ?, title = ?, body = ?, drug = ?, "
                     "dosage = ?, doctor_user_id = ?, updated_at = datetime('now') "
                     "WHERE id = ? AND person_id = ?",
                     data + (doctor_user_id, entry_id, person_id))
    db.commit()
    return None if cur.rowcount == 1 else "Entry not found for this patient."


# ---------------------------------------------------------------- notices
def add_notice(user, subject, message):
    """A user sends a notice about their own record only."""
    subject = (subject or "").strip()
    message = (message or "").strip()
    if not subject or len(subject) > SUBJECT_MAX:
        return f"Subject is required (max {SUBJECT_MAX} characters)."
    if not message or len(message) > MESSAGE_MAX:
        return f"Message is required (max {MESSAGE_MAX} characters)."
    db = get_users_db()
    db.execute("INSERT INTO doctor_notices (person_id, user_id, subject, message) "
               "VALUES (?, ?, ?, ?)", (user.person_id, user.id, subject, message))
    db.commit()
    return None


def notices_for(person_id):
    rows = get_users_db().execute(
        "SELECT * FROM doctor_notices WHERE person_id = ? ORDER BY id DESC", (person_id,))
    return [DoctorNotice.from_row(r) for r in rows]


def recent_notices(limit=20):
    """[(notice, patient Person)] newest first, for the doctor's inbox."""
    rows = get_users_db().execute(
        "SELECT * FROM doctor_notices ORDER BY id DESC LIMIT ?", (limit,))
    notices = [DoctorNotice.from_row(r) for r in rows]
    people = person_service.get_many(n.person_id for n in notices)
    return [(n, people.get(n.person_id)) for n in notices]
