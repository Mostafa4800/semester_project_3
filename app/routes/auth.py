"""Auth routes: /login, /register, /logout. Thin: validate, call service, respond."""
from typing import List, Union

from flask import Blueprint, redirect, render_template, request, session, url_for
from pydantic import ValidationError
from werkzeug.wrappers import Response

from app.schemas import LoginIn, RegisterIn
from app.services.auth_service import (
    ROLE_ADMIN,
    RegistrationError,
    authenticate,
    register_user,
)

bp = Blueprint("auth", __name__)

LOGIN_ERROR = "Invalid username or password."


def _messages(exc: ValidationError) -> List[str]:
    labels = {"username": "Username", "password": "Password", "confirm": "Confirm password"}
    out: List[str] = []
    for err in exc.errors():
        field = labels.get(str(err["loc"][0]), "") if err["loc"] else ""
        msg = str(err["msg"]).replace("Value error, ", "")
        out.append("{}: {}".format(field, msg) if field else msg)
    return out


@bp.route("/login", methods=["GET", "POST"])
def login() -> Union[str, Response]:
    if request.method == "GET":
        return render_template("login.html")

    try:
        data = LoginIn(
            username=request.form.get("username", ""),
            password=request.form.get("password", ""),
        )
    except ValidationError:
        return render_template("login.html", error=LOGIN_ERROR), 401

    user = authenticate(data)
    if user is None:
        return render_template("login.html", error=LOGIN_ERROR), 401

    session.clear()
    session["user_id"] = user.id
    session["role"] = user.role
    # /admin and /dashboard are added in Step 4.
    return redirect("/admin" if user.role == ROLE_ADMIN else "/dashboard")


@bp.route("/register", methods=["GET", "POST"])
def register() -> Union[str, Response]:
    if request.method == "GET":
        return render_template("register.html")

    username = request.form.get("username", "")
    try:
        data = RegisterIn(
            username=username,
            password=request.form.get("password", ""),
            confirm=request.form.get("confirm", ""),
        )
        register_user(data)
    except ValidationError as exc:
        return render_template("register.html", errors=_messages(exc), username=username), 400
    except RegistrationError as exc:
        return render_template("register.html", errors=[str(exc)], username=username), 400

    return redirect(url_for("auth.login"))


@bp.route("/logout", methods=["POST"])
def logout() -> Response:
    session.clear()
    return redirect(url_for("auth.login"))
