"""CSRF protection without extra libraries.

A random token is kept in the Flask session and must be sent back as the
hidden form field `csrf_token` on every POST.
"""
import hmac
import secrets

from flask import abort, request, session

SESSION_KEY = "csrf_token"


def get_csrf_token():
    token = session.get(SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[SESSION_KEY] = token
    return token


def check_csrf():
    """before_request hook: reject POSTs without a matching token."""
    if request.method != "POST":
        return
    expected = session.get(SESSION_KEY, "")
    sent = request.form.get(SESSION_KEY, "")
    if not expected or not hmac.compare_digest(expected, sent):
        abort(400)


def init_csrf(app):
    app.before_request(check_csrf)
    app.jinja_env.globals["csrf_token"] = get_csrf_token
