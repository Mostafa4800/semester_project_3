"""Admin: all records (read), accounts and roles (edit in users.db only)."""
from app.db import get_ro, get_rw
from app.models import Person, User
from app.services import pagination, person_service

ROLES = ("user", "doctor", "pharmacist", "admin")


class AdminError(Exception):
    pass


def persons_page(raw_page):
    ro = get_ro()
    p = pagination.page_args(raw_page, Person.count(ro))
    return Person.page(ro, p["limit"], p["offset"]), p


def accounts():
    users = User.all(get_rw())
    people = Person.by_ids(get_ro(), [u.person_id for u in users])
    return [(u, people.get(u.person_id)) for u in users]


def set_role(admin: User, user_id: int, role: str):
    if role not in ROLES:
        raise AdminError("Unknown role.")
    conn = get_rw()
    target = User.by_id(conn, user_id)
    if target is None:
        raise AdminError("Account not found.")
    if target.id == admin.id and role != "admin":
        raise AdminError("You cannot remove your own admin role.")
    User.set_role(conn, target.id, role)


def add_doctor(admin: User, cpr: str):
    """Make the registered account with this CPR a doctor."""
    person = person_service.find_by_cpr((cpr or "").strip())
    target = User.by_person_id(get_rw(), person.id) if person else None
    if target is None:
        raise AdminError("No registered account has that CPR. The person must register first.")
    set_role(admin, target.id, "doctor")
