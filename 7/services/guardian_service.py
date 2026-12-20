"""Guardian links and the derived parent/kid roles.

Rules (only existing persons data is used, nothing is invented):
- A minor (<18) living at the guardian's street + postal code -> link 'active' at once.
  It stops being effective when the child turns 18 unless the child approves it.
- Anyone else -> 'pending' until that person approves it on their own /guardian page.
- At most MAX_GUARDIANS effective guardians per person. Either side can remove the link at any time.
"""
from models import GuardianLink, Person, User
from services import audit_service
from services.auth_service import valid_cpr

MAX_GUARDIANS = 2
GENERIC_ADD_MSG = ("If this person can be linked, the link or request now appears below. Children under 18 "
                   "must live at your address; anyone else must approve your request.")


class GuardianError(Exception):
    pass


def is_effective(link: GuardianLink, child: Person | None) -> bool:
    if child is None:
        return False
    return link.status == "approved" or (link.status == "active" and child.is_minor)


def _same_address(a: Person, b: Person) -> bool:
    norm = lambda s: " ".join(s.lower().split())
    return norm(a.street) == norm(b.street) and a.postal_code.strip() == b.postal_code.strip()


def children_of(user_db, person_db, user: User) -> list[dict]:
    """All links this user made as guardian, with the child's record and whether it grants access."""
    links = GuardianLink.for_guardian(user_db, user.id)
    people = Person.get_many(person_db, [l.child_person_id for l in links])
    return [{"link": l, "person": people.get(l.child_person_id),
             "effective": is_effective(l, people.get(l.child_person_id))} for l in links]


def guardians_of(user_db, person_db, user: User) -> list[dict]:
    """Links where this user's own record is the child (their guardians and pending requests)."""
    if not user.person_id:
        return []
    me = Person.get_by_id(person_db, user.person_id)
    out = []
    for link in GuardianLink.for_child(user_db, user.person_id):
        guardian = User.get_by_id(user_db, link.guardian_user_id)
        gp = Person.get_by_id(person_db, guardian.person_id) if guardian and guardian.person_id else None
        out.append({"link": link, "guardian": gp, "effective": is_effective(link, me)})
    return out


def effective_child_ids(user_db, person_db, user: User) -> set[int]:
    return {c["link"].child_person_id for c in children_of(user_db, person_db, user) if c["effective"]}


def derived_roles(user_db, person_db, user: User) -> list[str]:
    roles = []
    if effective_child_ids(user_db, person_db, user):
        roles.append("parent/guardian")
    if any(g["effective"] for g in guardians_of(user_db, person_db, user)):
        roles.append("kid/ward")
    return roles


def can_view(user_db, person_db, user: User, person_id: int) -> bool:
    return person_id in effective_child_ids(user_db, person_db, user)


def add(user_db, person_db, user: User, child_cpr: str) -> str:
    child_cpr = (child_cpr or "").strip()
    if not user.person_id:
        raise GuardianError("Only accounts linked to a person record can be guardians.")
    if not valid_cpr(child_cpr):
        raise GuardianError("CPR must have the format DDMMYY-XXXX.")
    me = Person.get_by_id(person_db, user.person_id)
    child = Person.get_by_cpr(person_db, child_cpr)
    if child is None or child.id == me.id:
        return GENERIC_ADD_MSG
    if any(l.child_person_id == child.id for l in GuardianLink.for_guardian(user_db, user.id)):
        return GENERIC_ADD_MSG
    if child.is_minor:
        if not _same_address(me, child):
            return GENERIC_ADD_MSG
        current = [l for l in GuardianLink.for_child(user_db, child.id) if is_effective(l, child)]
        if len(current) >= MAX_GUARDIANS:
            return GENERIC_ADD_MSG
        status = "active"
    else:
        status = "pending"
    GuardianLink.create(user_db, user.id, child.id, status)
    audit_service.log(user_db, user, f"guardian link {status}", child.id)
    return GENERIC_ADD_MSG


def remove(user_db, user: User, link_id: int) -> None:
    """Guardian removes a child, or the person removes/declines a guardian. Nobody else can."""
    link = GuardianLink.get(user_db, link_id)
    if link is None or (link.guardian_user_id != user.id and link.child_person_id != user.person_id):
        raise GuardianError("Link not found.")
    GuardianLink.delete(user_db, link.id)
    audit_service.log(user_db, user, "guardian link removed", link.child_person_id)


def approve(user_db, person_db, user: User, link_id: int) -> None:
    """The person themself approves a guardian (also keeps a minor's link valid after 18)."""
    link = GuardianLink.get(user_db, link_id)
    if link is None or not user.person_id or link.child_person_id != user.person_id:
        raise GuardianError("Link not found.")
    me = Person.get_by_id(person_db, user.person_id)
    current = [l for l in GuardianLink.for_child(user_db, me.id) if l.id != link.id and is_effective(l, me)]
    if len(current) >= MAX_GUARDIANS:
        raise GuardianError(f"You already have {MAX_GUARDIANS} guardians. Remove one first.")
    GuardianLink.set_status(user_db, link.id, "approved")
    audit_service.log(user_db, user, "guardian link approved", me.id)
