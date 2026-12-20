"""/, /dashboard, /my-journal, /robots.txt"""
from flask import Blueprint, Response, flash, g, redirect, render_template, request, url_for

from app.services import guardian_service, journal_service, person_service
from app.services.security import login_required

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    return redirect(url_for("auth.login"))


@bp.route("/dashboard")
@login_required
def dashboard():
    person = person_service.find_by_id(g.user.person_id)  # own record only
    return render_template("dashboard.html", person=person,
                           derived=guardian_service.derived_roles(g.user))


@bp.route("/my-journal", methods=["GET", "POST"])
@login_required
def my_journal():
    if request.method == "POST":
        try:
            journal_service.send_notice(g.user, request.form.get("message"))
            flash("Your notice was sent to the doctor.", "ok")
        except journal_service.JournalError as e:
            flash(str(e), "error")
        return redirect(url_for("main.my_journal"))
    return render_template("my_journal.html",
                           entries=journal_service.entries_for(g.user.person_id),
                           notices=journal_service.notices_for(g.user.person_id),
                           max_message=journal_service.MAX_MESSAGE)


@bp.route("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")
