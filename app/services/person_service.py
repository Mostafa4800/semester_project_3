"""Read-only access to cpr_synthetic.db -> persons."""
from ..db import get_cpr_db, get_users_db
from ..models import Person


def get_by_cpr(cpr):
    row = get_cpr_db().execute("SELECT * FROM persons WHERE cpr = ?", (cpr,)).fetchone()
    return Person.from_row(row)


def get_by_id(person_id):
    row = get_cpr_db().execute("SELECT * FROM persons WHERE id = ?",
                               (person_id,)).fetchone()
    return Person.from_row(row)


def is_linked(person_id):
    row = get_users_db().execute("SELECT 1 FROM users WHERE person_id = ?",
                                 (person_id,)).fetchone()
    return row is not None


def unlinked_person_ids():
    """Person ids without an account (two databases, so joined in Python)."""
    linked = {r[0] for r in get_users_db().execute("SELECT person_id FROM users")}
    return [r[0] for r in get_cpr_db().execute("SELECT id FROM persons ORDER BY id")
            if r[0] not in linked]
