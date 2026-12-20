"""Admin: view all person records with their accounts, change account roles.
Only users.db is changed; cpr_synthetic.db stays read-only."""
from ..db import get_users_db
from ..models import ROLES, User
from . import person_service


def page_of_records(page, size):
    """(rows, page, pages): rows are (Person, User or None)."""
    total = person_service.count()
    pages = max(1, (total + size - 1) // size)
    page = min(max(1, page), pages)
    people = person_service.list_page(page, size)
    ids = [p.id for p in people]
    accounts = {}
    if ids:
        marks = ",".join("?" * len(ids))
        for r in get_users_db().execute(
                f"SELECT * FROM users WHERE person_id IN ({marks})", ids):
            accounts[r["person_id"]] = User.from_row(r)
    return [(p, accounts.get(p.id)) for p in people], page, pages


def set_role(admin, user_id, role):
    """Returns an error message or None. An admin cannot change their own role."""
    if role not in ROLES:
        return "Unknown role."
    if user_id == admin.id:
        return "You cannot change your own role."
    db = get_users_db()
    cur = db.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
    db.commit()
    return None if cur.rowcount == 1 else "Account not found."
