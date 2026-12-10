"""/admin: all person records (read-only) and account roles (editable)."""
from flask import (Blueprint, current_app, flash, g, redirect, render_template, request,
                   url_for)

from ..models import ROLES
from ..security import role_required
from ..services import admin_service

bp = Blueprint("admin", __name__)


@bp.route("/admin", methods=["GET", "POST"])
@role_required("admin")
def admin():
    page = request.args.get("page", 1, type=int)
    if request.method == "POST":
        error = admin_service.set_role(g.user, request.form.get("user_id", type=int),
                                       request.form.get("role"))
        flash(error or "Role updated.")
        return redirect(url_for("admin.admin", page=page))
    rows, page, pages = admin_service.page_of_records(page,
                                                      current_app.config["ADMIN_PAGE_SIZE"])
    return render_template("admin.html", rows=rows, page=page, pages=pages, roles=ROLES)
