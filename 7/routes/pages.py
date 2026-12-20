"""/, /dashboard, /my-journal, /robots.txt"""
from flask import Blueprint, Response, flash, g, redirect, render_template, request, url_for

from db import get_person_db, get_user_db
from security import login_required
from services import guardian_service, journal_service, notice_service, person_service

bp = Blueprint("pages", __name__)


@bp.route("/")
def index():
    return redirect(url_for("auth.login"))


@bp.route("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")


@bp.route("/dashboard")
@login_required
def dashboard():
    person_db, user_db = get_person_db(), get_user_db()
    return render_template("dashboard.html",
                           person=person_service.own_person(person_db, g.user),   # own record ONLY
                           derived=guardian_service.derived_roles(user_db, person_db, g.user))


@bp.route("/my-journal", methods=["GET", "POST"])
@login_required
def my_journal():
    user_db = get_user_db()
    if request.method == "POST":
        try:
            notice_service.send(user_db, g.user, request.form.get("subject", ""), request.form.get("message", ""))
            flash("Your notice was sent to the doctors.", "success")
        except notice_service.NoticeError as exc:
            flash(str(exc), "error")
        return redirect(url_for("pages.my_journal"))
    names: dict = {}
    record = journal_service.own_journal(user_db, g.user)
    doctor = lambda uid: person_service.display_name(get_person_db(), user_db, uid, names)
    return render_template("my_journal.html", record=record, notices=notice_service.own(user_db, g.user),
                           doctor=doctor)
