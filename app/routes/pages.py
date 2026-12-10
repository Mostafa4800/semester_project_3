"""/, /dashboard, /robots.txt."""
from flask import Blueprint, Response, g, redirect, render_template, url_for

from ..security import login_required
from ..services import guardian_service, person_service

bp = Blueprint("pages", __name__)


@bp.route("/")
def index():
    return redirect(url_for("auth.login"))


@bp.route("/dashboard")
@login_required
def dashboard():
    # Only the logged-in user's own record: the id comes from the session, never the URL.
    person = person_service.get_by_id(g.user.person_id)
    return render_template("dashboard.html", person=person,
                           age=person_service.age_of(person) if person else None,
                           is_kid=bool(person and person_service.is_minor(person)),
                           is_parent=guardian_service.is_parent(g.user.id))


@bp.route("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")
