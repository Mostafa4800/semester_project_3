"""/login, /register, /logout — HTTP only; rules live in services/auth_service.py."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from db import get_person_db, get_user_db
from security import login_required, start_session
from services import auth_service

bp = Blueprint("auth", __name__)


def _after_login_url() -> str:
    return url_for("pages.dashboard")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(_after_login_url())
    if request.method == "POST":
        try:
            user = auth_service.authenticate(get_user_db(), request.form.get("cpr", ""),
                                             request.form.get("password", ""))
        except auth_service.AuthError as exc:
            flash(str(exc), "error")
            return render_template("login.html", cpr=request.form.get("cpr", "")), 401
        start_session(user)
        flash("You are logged in.", "success")
        return redirect(_after_login_url())
    return render_template("login.html", cpr="")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(_after_login_url())
    if request.method == "POST":
        try:
            auth_service.register(get_user_db(), get_person_db(), request.form.get("cpr", ""),
                                  request.form.get("password", ""), request.form.get("confirm", ""))
        except auth_service.AuthError as exc:
            flash(str(exc), "error")
            return render_template("register.html", cpr=request.form.get("cpr", "")), 400
        flash("Account created. Please log in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("register.html", cpr="")


@bp.route("/logout", methods=["POST"])          # POST + CSRF: a link on another site cannot log you out
@login_required
def logout():
    auth_service.logout(get_user_db(), g.user)
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
