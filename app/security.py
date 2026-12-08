"""Access-control decorators."""
from functools import wraps
from typing import Any, Callable

from flask import abort, g, redirect, session, url_for

from app.services.auth_service import get_user

ViewFunc = Callable[..., Any]


def login_required(view: ViewFunc) -> ViewFunc:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user_id = session.get("user_id")
        user = get_user(user_id) if isinstance(user_id, int) else None
        if user is None:
            session.clear()
            return redirect(url_for("auth.login"))
        g.user = user
        return view(*args, **kwargs)

    return wrapped


def role_required(role: str) -> Callable[[ViewFunc], ViewFunc]:
    """Use after @login_required; role is read from the database user."""

    def decorator(view: ViewFunc) -> ViewFunc:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            user = g.get("user")
            if user is None or user.role != role:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator
