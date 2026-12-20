"""Notices from patients to the doctors."""
from models import DoctorNotice, Person, User
from services import audit_service

MAX_SUBJECT, MAX_MESSAGE = 200, 4000


class NoticeError(Exception):
    pass


def send(user_db, user: User, subject: str, message: str) -> None:
    if not user.person_id:
        raise NoticeError("Your account is not linked to a person record.")
    subject, message = (subject or "").strip(), (message or "").strip()
    if not subject or not message:
        raise NoticeError("Subject and message are required.")
    if len(subject) > MAX_SUBJECT or len(message) > MAX_MESSAGE:
        raise NoticeError(f"Subject max {MAX_SUBJECT} and message max {MAX_MESSAGE} characters.")
    DoctorNotice.create(user_db, user.person_id, user.id, subject, message)


def own(user_db, user: User) -> list[DoctorNotice]:
    return DoctorNotice.for_person(user_db, user.person_id) if user.person_id else []


def inbox(user_db, person_db) -> list[dict]:
    notices = DoctorNotice.inbox(user_db)
    people = Person.get_many(person_db, list({n.person_id for n in notices}))
    return [{"notice": n, "person": people.get(n.person_id)} for n in notices]


def mark_read(user_db, doctor: User, notice_id: int) -> None:
    DoctorNotice.mark_read(user_db, notice_id)
    audit_service.log(user_db, doctor, f"notice {notice_id} marked read")
