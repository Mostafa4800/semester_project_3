"""Read-only access to persons (cpr_synthetic.db). No function here writes."""
from models import Person, User


def own_person(person_db, user: User) -> Person | None:
    """The logged-in user's own record — the ONLY record the dashboard ever shows."""
    return Person.get_by_id(person_db, user.person_id) if user.person_id else None


def display_name(person_db, user_db, user_id: int, cache: dict | None = None) -> str:
    cache = {} if cache is None else cache
    if user_id not in cache:
        user = User.get_by_id(user_db, user_id)
        person = Person.get_by_id(person_db, user.person_id) if user and user.person_id else None
        cache[user_id] = person.full_name if person else f"{user.role.title() if user else 'User'} #{user_id}"
    return cache[user_id]
