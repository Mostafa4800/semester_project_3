"""Routes: /register, /login, /logout."""
from flask import (Blueprint, flash, redirect, render_template, request,
                   url_for)

from services.auth_service import (AuthError, authenticate, end_session,
                                   register_user, start_session)

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        try:
            register_user(request.form.get("cpr"),
                          request.form.get("password"),
                          request.form.get("confirm"))
        except AuthError as err:
            flash(str(err), "error")
            return render_template("register.html",
                                   cpr=request.form.get("cpr", "")), 400
        flash("Account created. Please log in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("register.html", cpr="")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        try:
            user = authenticate(request.form.get("cpr"),
                                request.form.get("password"))
        except AuthError as err:
            flash(str(err), "error")
            return render_template("login.html"), 429
        if user is None:
            flash("Wrong CPR or password.", "error")
            return render_template("login.html"), 401
        start_session(user)
        # /dashboard is added in Step 4; until then stay on /login.
        flash("Logged in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("login.html")


@bp.route("/logout", methods=["GET", "POST"])
def logout():
    end_session()
    return redirect(url_for("auth.login"))
