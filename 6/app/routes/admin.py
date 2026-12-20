"""/admin - all registry records (read), account editing, add doctors."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from ..security import role_required
from ..services import audit_service, person_service, user_service

bp = Blueprint("admin", __name__)


@bp.route("/admin", methods=["GET", "POST"])
@role_required("admin")
def admin():
    if request.method == "POST":
        action = request.form.get("action", "")
        page_no = request.form.get("page", "1")
        if action == "add_doctor":
            category, msg = user_service.add_doctor(request.form.get("cpr", ""),
                                                    request.form.get("password", ""))
            audit_service.log("admin_add_doctor", detail=category)
        else:
            try:
                user_id = int(request.form.get("user_id", ""))
            except ValueError:
                abort(400)
            if action == "set_role":
                category, msg = user_service.set_role(user_id, request.form.get("role", ""))
            elif action in ("enable", "disable"):
                category, msg = user_service.set_active(user_id, action == "enable")
            else:
                abort(400)
            audit_service.log(f"admin_{action}", detail=f"user={user_id} {request.form.get('role', '')}")
        flash(msg, category)
        return redirect(url_for("admin.admin", page=page_no if page_no.isdigit() else 1))

    page_no = request.args.get("page", "1")
    persons, page_no, pages = person_service.page(int(page_no) if page_no.isdigit() else 1)
    accounts = user_service.accounts_by_person(p.id for p in persons)
    return render_template("admin.html", persons=persons, accounts=accounts, page=page_no,
                           pages=pages, stats=user_service.stats(), roles=user_service.ASSIGNABLE_ROLES,
                           audit=audit_service.recent(30))
