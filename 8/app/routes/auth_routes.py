"""/login, /register, /logout."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.services import auth_service
from app.services.security import end_session, login_required, start_session

bp = Blueprint("auth", __name__)


def _after_login_url():
    return url_for("main.dashboard")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("user"):
        return redirect(_after_login_url())
    if request.method == "POST":
        try:
            user = auth_service.login(request.form.get("cpr", ""), request.form.get("password", ""))
        except auth_service.AuthError as e:
            flash(str(e), "error")
            return render_template("login.html", cpr=request.form.get("cpr", "")), 401
        start_session(user)
        flash("You are logged in.", "ok")
        return redirect(_after_login_url())
    return render_template("login.html", cpr="")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.get("user"):
        return redirect(_after_login_url())
    if request.method == "POST":
        try:
            auth_service.register(request.form.get("cpr", ""),
                                  request.form.get("password", ""),
                                  request.form.get("confirm", ""))
        except auth_service.AuthError as e:
            flash(str(e), "error")
            return render_template("register.html", cpr=request.form.get("cpr", "")), 400
        flash("Account created. Please log in.", "ok")
        return redirect(url_for("auth.login"))
    return render_template("register.html", cpr="")


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    end_session()
    flash("You are logged out.", "ok")
    return redirect(url_for("auth.login"))
