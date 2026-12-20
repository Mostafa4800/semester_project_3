"""Journal entries, prescriptions and doctor notices (users.db)."""
from app.db import get_ro, get_rw
from app.models import DoctorNotice, JournalEntry, Person
from app.services import pagination

KINDS = ("note", "prescription")
MAX_TITLE = 200
MAX_BODY = 5000
MAX_MESSAGE = 2000


class JournalError(Exception):
    pass


def entries_for(person_id):
    return JournalEntry.for_person(get_rw(), person_id)


def notices_for(person_id):
    return DoctorNotice.for_person(get_rw(), person_id)


def send_notice(user, message):
    message = (message or "").strip()
    if not message:
        raise JournalError("The message cannot be empty.")
    if len(message) > MAX_MESSAGE:
        raise JournalError(f"The message can be at most {MAX_MESSAGE} characters.")
    DoctorNotice.create(get_rw(), user.person_id, user.id, message)


def _clean_entry(kind, title, body):
    kind = (kind or "").strip()
    title = (title or "").strip()
    body = (body or "").strip()
    if kind not in KINDS:
        raise JournalError("Choose note or prescription.")
    if not title or not body:
        raise JournalError("Title and text are required.")
    if len(title) > MAX_TITLE or len(body) > MAX_BODY:
        raise JournalError(f"Title max {MAX_TITLE} and text max {MAX_BODY} characters.")
    return kind, title, body


def add_entry(doctor, person_id, kind, title, body):
    kind, title, body = _clean_entry(kind, title, body)
    JournalEntry.create(get_rw(), person_id, kind, title, body, doctor.id)


def edit_entry(doctor, person_id, entry_id, kind, title, body):
    kind, title, body = _clean_entry(kind, title, body)
    conn = get_rw()
    entry = JournalEntry.by_id(conn, entry_id)
    # Entry must belong to the patient the doctor has open (no editing by guessing ids).
    if entry is None or entry.person_id != person_id:
        raise JournalError("Entry not found for this patient.")
    JournalEntry.update(conn, entry_id, kind, title, body, doctor.id)


def open_notices_with_people():
    notices = DoctorNotice.open_notices(get_rw())
    people = Person.by_ids(get_ro(), [n.person_id for n in notices])
    return [(n, people.get(n.person_id)) for n in notices]


def handle_notice(doctor, notice_id):
    conn = get_rw()
    if DoctorNotice.by_id(conn, notice_id) is None:
        raise JournalError("Notice not found.")
    DoctorNotice.mark_handled(conn, notice_id, doctor.id)


def prescriptions_page(raw_page):
    conn = get_rw()
    p = pagination.page_args(raw_page, JournalEntry.prescriptions_count(conn))
    rows = JournalEntry.prescriptions_page(conn, p["limit"], p["offset"])
    people = Person.by_ids(get_ro(), [r.person_id for r in rows])
    return [(r, people.get(r.person_id)) for r in rows], p
