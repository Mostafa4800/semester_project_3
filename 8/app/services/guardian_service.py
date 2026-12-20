"""Guardian links and the derived parent/kid roles.

Rules:
- Adding needs the child's CPR AND birth date (two facts, not just one number).
- Child under 18: link is active at once (parent of a minor).
- Child 18 or older: link is 'pending' until that person accepts it on their own /guardian page.
- The guardian can remove the link; the child (if they have an account) can remove it too.
"""
from datetime import date

from app.db import get_ro, get_rw
from app.models import GuardianLink, JournalEntry, Person, User
from app.services import person_service

ADULT_AGE = 18


class GuardianError(Exception):
    pass


def _age(birth_date: str):
    try:
        born = date.fromisoformat(birth_date[:10])
    except (TypeError, ValueError):
        return None  # unknown format -> treated as adult (needs acceptance)
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def is_minor(person: Person) -> bool:
    age = _age(person.birth_date)
    return age is not None and age < ADULT_AGE


def derived_roles(user: User) -> list:
    conn = get_rw()
    roles = []
    if any(l.status == "active" for l in GuardianLink.for_guardian(conn, user.id)):
        roles.append("parent")
    if any(l.status == "active" for l in GuardianLink.for_child(conn, user.person_id)):
        roles.append("kid")
    return roles


def overview(user: User):
    """Kids I'm guardian for, and guardians of me (each with person info)."""
    conn, ro = get_rw(), get_ro()
    mine = GuardianLink.for_guardian(conn, user.id)
    of_me = GuardianLink.for_child(conn, user.person_id)
    guardian_users = {l.guardian_user_id: User.by_id(conn, l.guardian_user_id) for l in of_me}
    people = Person.by_ids(ro, [l.child_person_id for l in mine]
                           + [u.person_id for u in guardian_users.values() if u])
    kids = [(l, people.get(l.child_person_id)) for l in mine]
    guardians = [(l, people.get(guardian_users[l.guardian_user_id].person_id)
                  if guardian_users.get(l.guardian_user_id) else None) for l in of_me]
    return kids, guardians


def add(user: User, cpr: str, birth_date: str):
    cpr, birth_date = (cpr or "").strip(), (birth_date or "").strip()
    person = person_service.find_by_cpr(cpr)
    if person is None or person.birth_date[:10] != birth_date[:10]:
        raise GuardianError("No person matches that CPR and birth date.")
    if person.id == user.person_id:
        raise GuardianError("You cannot be your own guardian.")
    conn = get_rw()
    if GuardianLink.get(conn, user.id, person.id):
        raise GuardianError("You already have a link to this person.")
    status = "active" if is_minor(person) else "pending"
    GuardianLink.create(conn, user.id, person.id, status)
    return status


def remove(user: User, link_id: int):
    conn = get_rw()
    link = GuardianLink.by_id(conn, link_id)
    if link is None or (user.id != link.guardian_user_id and user.person_id != link.child_person_id):
        raise GuardianError("Link not found.")
    GuardianLink.delete(conn, link.id)


def accept(user: User, link_id: int):
    conn = get_rw()
    link = GuardianLink.by_id(conn, link_id)
    if link is None or link.child_person_id != user.person_id or link.status != "pending":
        raise GuardianError("Request not found.")
    GuardianLink.activate(conn, link.id)


def child_journal(user: User, child_person_id: int):
    """Read-only journal of a kid. Only with an ACTIVE link owned by this user."""
    conn = get_rw()
    link = GuardianLink.get(conn, user.id, child_person_id)
    if link is None or link.status != "active":
        raise GuardianError("You are not an active guardian for this person.")
    return person_service.find_by_id(child_person_id), JournalEntry.for_person(conn, child_person_id)
