"""/ -> /login, /dashboard, /robots.txt"""
from flask import Blueprint, Response, g, redirect, render_template, url_for

from ..security import login_required
from ..services import person_service

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    return redirect(url_for("auth.login"))


@bp.route("/dashboard")
@login_required
def dashboard():
    # Only ever the logged-in user's own record.
    person = person_service.get_by_id(g.user.person_id)
    return render_template("dashboard.html", person=person)


@bp.route("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")
