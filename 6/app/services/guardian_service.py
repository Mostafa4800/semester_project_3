"""Guardian (parent) <-> ward (kid) links.

Rules (see reasoning.txt):
* A guardian requests a link by entering the ward's CPR.
* The link is ACTIVE at once only if the ward is under 18 AND registered at the same
  street + postal code as the guardian (registry evidence of a household).
* Otherwise it stays PENDING until the ward approves it on their own Guardian page
  ("see others' journal which they allow").
* Guardian can remove a link; ward can reject/revoke a link. Either removes it.
* Derived roles: 'parent' = has >= 1 active ward, 'kid' = has >= 1 active guardian.
"""
from flask import g

from ..db import get_users_db
from ..models import GuardianLink
from . import person_service

ADULT_AGE = 18
MAX_WARDS = 15


def _link(row) -> GuardianLink:
    return GuardianLink.from_row(row)


def request_link(raw_cpr: str) -> tuple[str, str]:
    """Returns (category, message) for flash()."""
    me = g.user
    cpr = person_service.normalize_cpr(raw_cpr)
    if cpr is None:
        return "error", "CPR must look like DDMMYY-XXXX."
    my_person = person_service.get_by_id(me.person_id)
    ward = person_service.get_by_cpr(cpr)
    neutral = "If this CPR exists, a guardian request has been sent. It becomes active once approved."
    if my_person is None:
        return "error", "Your account has no registry record, so you cannot be a guardian."
    if ward is None:
        return "info", neutral          # do not reveal whether a CPR exists
    if ward.id == my_person.id:
        return "error", "You cannot be your own guardian."
    db = get_users_db()
    if db.execute("SELECT COUNT(*) FROM guardian_links WHERE guardian_user_id=?",
                  (me.id,)).fetchone()[0] >= MAX_WARDS:
        return "error", f"You can have at most {MAX_WARDS} guardian links."
    if db.execute("SELECT 1 FROM guardian_links WHERE guardian_user_id=? AND ward_person_id=?",
                  (me.id, ward.id)).fetchone():
        return "info", "You already have a link (or pending request) for this person."
    age = ward.age()
    same_household = (ward.street.strip().lower() == my_person.street.strip().lower()
                      and ward.postal_code.strip() == my_person.postal_code.strip())
    auto = age is not None and age < ADULT_AGE and same_household
    db.execute(
        "INSERT INTO guardian_links (guardian_user_id, ward_person_id, status, approved_at) "
        "VALUES (?, ?, ?, CASE WHEN ? THEN datetime('now') END)",
        (me.id, ward.id, "active" if auto else "pending", 1 if auto else 0),
    )
    db.commit()
    if auto:
        return "success", f"You are now registered as guardian for {ward.full_name}."
    return "info", neutral


def remove_as_guardian(link_id: int) -> bool:
    db = get_users_db()
    cur = db.execute("DELETE FROM guardian_links WHERE id=? AND guardian_user_id=?",
                     (link_id, g.user.id))
    db.commit()
    return cur.rowcount == 1


def approve_as_ward(link_id: int) -> bool:
    if g.user.person_id is None:
        return False
    db = get_users_db()
    cur = db.execute(
        "UPDATE guardian_links SET status='active', approved_at=datetime('now') "
        "WHERE id=? AND ward_person_id=? AND status='pending'", (link_id, g.user.person_id))
    db.commit()
    return cur.rowcount == 1


def remove_as_ward(link_id: int) -> bool:
    if g.user.person_id is None:
        return False
    db = get_users_db()
    cur = db.execute("DELETE FROM guardian_links WHERE id=? AND ward_person_id=?",
                     (link_id, g.user.person_id))
    db.commit()
    return cur.rowcount == 1


def my_wards() -> list[tuple[GuardianLink, object]]:
    rows = get_users_db().execute(
        "SELECT * FROM guardian_links WHERE guardian_user_id=? ORDER BY status, created_at",
        (g.user.id,)).fetchall()
    links = [_link(r) for r in rows]
    people = person_service.get_many(l.ward_person_id for l in links)
    return [(l, people.get(l.ward_person_id)) for l in links]


def my_guardians() -> list[tuple[GuardianLink, object]]:
    if g.user.person_id is None:
        return []
    db = get_users_db()
    rows = db.execute(
        "SELECT gl.*, u.person_id AS guardian_person_id FROM guardian_links gl "
        "JOIN users u ON u.id = gl.guardian_user_id WHERE gl.ward_person_id=? "
        "ORDER BY gl.status DESC, gl.created_at", (g.user.person_id,)).fetchall()
    people = person_service.get_many(r["guardian_person_id"] for r in rows)
    return [(_link(r), people.get(r["guardian_person_id"])) for r in rows]


def active_ward(link_id: int):
    """Return the ward Person for an ACTIVE link owned by the current user, else None."""
    row = get_users_db().execute(
        "SELECT ward_person_id FROM guardian_links WHERE id=? AND guardian_user_id=? "
        "AND status='active'", (link_id, g.user.id)).fetchone()
    return person_service.get_by_id(row["ward_person_id"]) if row else None


def derived_roles(user) -> list[str]:
    if user is None:
        return []
    db = get_users_db()
    roles = []
    if db.execute("SELECT 1 FROM guardian_links WHERE guardian_user_id=? AND status='active' LIMIT 1",
                  (user.id,)).fetchone():
        roles.append("parent")
    if user.person_id is not None and db.execute(
            "SELECT 1 FROM guardian_links WHERE ward_person_id=? AND status='active' LIMIT 1",
            (user.person_id,)).fetchone():
        roles.append("kid")
    return roles
