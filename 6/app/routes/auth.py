"""/login (landing), /register, /logout"""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from ..security import client_ip
from ..services import audit_service, auth_service

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("user"):
        return redirect(url_for("main.dashboard"))
    cpr = ""
    if request.method == "POST":
        cpr = request.form.get("cpr", "")[:20]
        user, error = auth_service.authenticate(cpr, request.form.get("password", ""), client_ip())
        if user:
            auth_service.start_session(user)
            g.user = user
            audit_service.log("login", user.person_id)
            return redirect(url_for("main.dashboard"))
        audit_service.log("login_failed", detail=f"cpr={cpr[:11]}")
        flash(error, "error")
    return render_template("login.html", cpr=cpr)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.get("user"):
        return redirect(url_for("main.dashboard"))
    cpr = ""
    if request.method == "POST":
        cpr = request.form.get("cpr", "")[:20]
        error = auth_service.register(cpr, request.form.get("password", ""),
                                      request.form.get("confirm", ""))
        if error is None:
            flash("Account created. You can now log in.", "success")
            return redirect(url_for("auth.login"))
        flash(error, "error")
    return render_template("register.html", cpr=cpr)


@bp.route("/logout", methods=["POST"])
def logout():
    if g.get("user"):
        audit_service.log("logout", g.user.person_id)
    auth_service.end_session(g.get("user"))
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
