"""/register, /login, /logout."""
from flask import (Blueprint, current_app, flash, g, redirect, render_template,
                   request, url_for)

from ..security import end_session, start_session
from ..services import auth_service

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        error = auth_service.register_user(request.form.get("cpr"),
                                           request.form.get("password"),
                                           request.form.get("confirm"))
        if error is None:
            flash("Account created. Please log in.")
            return redirect(url_for("auth.login"))
        flash(error)
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        cfg = current_app.config
        user, error = auth_service.authenticate(
            request.form.get("cpr"), request.form.get("password"),
            request.remote_addr, cfg["LOGIN_MAX_ATTEMPTS"], cfg["LOGIN_WINDOW_SECONDS"])
        if user is not None:
            start_session(user)
            # Step 4 redirects to /dashboard; until then the login page shows status.
            return redirect(url_for("auth.login"))
        flash(error)
    return render_template("login.html", user=g.user)


@bp.route("/logout", methods=["POST"])
def logout():
    end_session()
    flash("You have been logged out.")
    return redirect(url_for("auth.login"))
