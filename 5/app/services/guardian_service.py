"""Guardian links. 'parent' and 'kid' are derived, never stored as roles:
parent = user with at least one active link; kid = person under 18."""
import sqlite3

from ..db import get_users_db
from ..models import GuardianLink
from . import person_service

GENERIC_ADD_ERROR = "This child could not be added."


def _links_for_guardian(user_id):
    rows = get_users_db().execute(
        "SELECT * FROM guardian_links WHERE guardian_user_id = ? ORDER BY id", (user_id,))
    return [GuardianLink.from_row(r) for r in rows]


def children_of(user_id):
    """[(link, person, active)] - active only while the child is still a minor."""
    links = _links_for_guardian(user_id)
    people = person_service.get_many(l.child_person_id for l in links)
    out = []
    for link in links:
        person = people.get(link.child_person_id)
        if person is not None:
            out.append((link, person, person_service.is_minor(person)))
    return out


def guardians_of(person_id):
    """[Person] of the guardians linked to this person (shown to the child)."""
    db = get_users_db()
    rows = db.execute("SELECT u.person_id FROM guardian_links g "
                      "JOIN users u ON u.id = g.guardian_user_id "
                      "WHERE g.child_person_id = ?", (person_id,)).fetchall()
    people = person_service.get_many(r[0] for r in rows)
    return [people[r[0]] for r in rows if r[0] in people]


def is_parent(user_id):
    return any(active for _, _, active in children_of(user_id))


def can_view_child(user_id, person_id):
    """True only for an existing link to a child who is still under 18."""
    row = get_users_db().execute(
        "SELECT 1 FROM guardian_links WHERE guardian_user_id = ? AND child_person_id = ?",
        (user_id, person_id)).fetchone()
    if row is None:
        return False
    person = person_service.get_by_id(person_id)
    return person is not None and person_service.is_minor(person)


def add_child(guardian, child_cpr, require_same_address, max_per_child):
    """Returns an error message or None. Errors do not reveal data about the CPR."""
    child = person_service.get_by_cpr((child_cpr or "").strip())
    me = person_service.get_by_id(guardian.person_id)
    if child is None or me is None or child.id == me.id:
        return GENERIC_ADD_ERROR
    if not person_service.is_minor(child):
        return GENERIC_ADD_ERROR
    if require_same_address and (child.street, child.postal_code) != \
            (me.street, me.postal_code):
        return GENERIC_ADD_ERROR
    db = get_users_db()
    taken = db.execute("SELECT COUNT(*) FROM guardian_links WHERE child_person_id = ?",
                       (child.id,)).fetchone()[0]
    if taken >= max_per_child:
        return GENERIC_ADD_ERROR
    try:
        db.execute("INSERT INTO guardian_links (guardian_user_id, child_person_id) "
                   "VALUES (?, ?)", (guardian.id, child.id))
        db.commit()
    except sqlite3.IntegrityError:
        return "This child is already linked to you."
    return None


def remove_child(guardian_user_id, link_id):
    """Only the guardian's own link can be removed."""
    db = get_users_db()
    cur = db.execute("DELETE FROM guardian_links WHERE id = ? AND guardian_user_id = ?",
                     (link_id, guardian_user_id))
    db.commit()
    return cur.rowcount == 1
