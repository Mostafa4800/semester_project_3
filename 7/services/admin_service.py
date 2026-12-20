"""Admin: view all records, manage accounts (add doctors/pharmacists, change roles, unlock).

persons (cpr_synthetic.db) is shown read-only: the brief forbids modifying it, so 'edit' applies
to the accounts stored in users.db.
"""
from models import Person, User
from security import hash_password
from services import audit_service
from services.auth_service import password_problem, valid_cpr

ROLES = ("user", "doctor", "pharmacist", "admin")
STAFF_ROLES = ("doctor", "pharmacist")
PAGE_SIZE = 50


class AdminError(Exception):
    pass


def records_page(user_db, person_db, page: int, cpr: str = "") -> dict:
    accounts = {u.person_id: u for u in User.all(user_db) if u.person_id}
    if cpr:
        person = Person.get_by_cpr(person_db, cpr.strip()) if valid_cpr(cpr.strip()) else None
        people, total = ([person] if person else []), (1 if person else 0)
    else:
        total = Person.count(person_db)
        people = Person.page(person_db, PAGE_SIZE, (page - 1) * PAGE_SIZE)
    pages = max(1, -(-total // PAGE_SIZE))
    return {"rows": [{"person": p, "account": accounts.get(p.id)} for p in people],
            "total": total, "page": page, "pages": pages}


def staff_accounts(user_db) -> list[User]:
    return [u for u in User.all(user_db) if u.role != "user"]


def create_staff(user_db, person_db, admin: User, cpr: str, role: str, password: str) -> None:
    cpr = (cpr or "").strip()
    if role not in STAFF_ROLES:
        raise AdminError("Role must be doctor or pharmacist.")
    if not valid_cpr(cpr):
        raise AdminError("CPR must have the format DDMMYY-XXXX.")
    problem = password_problem(password)
    if problem:
        raise AdminError(problem)
    if User.get_by_cpr(user_db, cpr):
        raise AdminError("An account with this CPR already exists — change its role instead.")
    person = Person.get_by_cpr(person_db, cpr)
    person_id = person.id if person and not User.get_by_person_id(user_db, person.id) else None
    User.create(user_db, cpr, hash_password(password), role=role, person_id=person_id)
    audit_service.log(user_db, admin, f"created {role} account", person_id)


def change_role(user_db, admin: User, user_id: int, role: str) -> None:
    if role not in ROLES:
        raise AdminError("Unknown role.")
    target = User.get_by_id(user_db, user_id)
    if target is None:
        raise AdminError("Account not found.")
    if target.id == admin.id:
        raise AdminError("You cannot change your own role.")
    if role == "user" and target.person_id is None:
        raise AdminError("Accounts without a person record cannot become normal users.")
    User.set_role(user_db, target.id, role)
    audit_service.log(user_db, admin, f"role of account {target.id} -> {role}", target.person_id)


def unlock(user_db, admin: User, user_id: int) -> None:
    target = User.get_by_id(user_db, user_id)
    if target is None:
        raise AdminError("Account not found.")
    User.unlock(user_db, target.id)
    audit_service.log(user_db, admin, f"unlocked account {target.id}", target.person_id)


def reset_password(user_db, admin: User, user_id: int, password: str) -> None:
    target = User.get_by_id(user_db, user_id)
    if target is None:
        raise AdminError("Account not found.")
    problem = password_problem(password)
    if problem:
        raise AdminError(problem)
    User.set_password(user_db, target.id, hash_password(password))
    audit_service.log(user_db, admin, f"reset password of account {target.id}", target.person_id)
