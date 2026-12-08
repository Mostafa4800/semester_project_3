"""Page routes: /, /dashboard, /admin, and the 403 page."""
from typing import Tuple

from flask import Blueprint, current_app, g, redirect, render_template, request, url_for
from pydantic import ValidationError
from werkzeug.exceptions import Forbidden
from werkzeug.wrappers import Response

from app.schemas import PageQuery
from app.security import login_required, role_required
from app.services.auth_service import ROLE_ADMIN, ROLE_USER
from app.services.record_service import get_record_for_user, list_records

bp = Blueprint("pages", __name__)


@bp.route("/")
def index() -> Response:
    return redirect(url_for("auth.login"))


@bp.route("/dashboard")
@login_required
@role_required(ROLE_USER)
def dashboard() -> str:
    record = get_record_for_user(g.user)
    return render_template("dashboard.html", user=g.user, record=record)


@bp.route("/admin")
@login_required
@role_required(ROLE_ADMIN)
def admin() -> str:
    try:
        page = PageQuery(page=request.args.get("page", 1)).page
    except ValidationError:
        page = 1
    result = list_records(page, current_app.config["RECORDS_PER_PAGE"])
    return render_template("admin.html", user=g.user, result=result)


@bp.app_errorhandler(403)
def forbidden(_: Forbidden) -> Tuple[str, int]:
    return render_template("403.html"), 403
