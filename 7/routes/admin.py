"""/admin — all records (read), account management (edit)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from db import get_person_db, get_user_db
from security import role_required
from services import admin_service, audit_service

bp = Blueprint("admin", __name__)


@bp.route("/admin", methods=["GET", "POST"])
@role_required("admin")
def admin():
    user_db, person_db = get_user_db(), get_person_db()
    cpr = ""
    if request.method == "POST":
        action, f = request.form.get("action", ""), request.form
        if action == "filter":
            cpr = f.get("cpr", "").strip()               # POST so CPR is not placed in the URL
        else:
            uid = f.get("user_id", "")
            try:
                if action == "create_staff":
                    admin_service.create_staff(user_db, person_db, g.user, f.get("cpr"), f.get("role"), f.get("password", ""))
                    flash("Account created.", "success")
                elif action in ("role", "unlock", "reset") and uid.isdigit():
                    if action == "role":
                        admin_service.change_role(user_db, g.user, int(uid), f.get("role", ""))
                    elif action == "unlock":
                        admin_service.unlock(user_db, g.user, int(uid))
                    else:
                        admin_service.reset_password(user_db, g.user, int(uid), f.get("password", ""))
                    flash("Account updated.", "success")
                else:
                    abort(400)
            except admin_service.AdminError as exc:
                flash(str(exc), "error")
            return redirect(url_for("admin.admin"))
    page = request.args.get("page", "1")
    page = int(page) if page.isdigit() and int(page) > 0 else 1
    data = admin_service.records_page(user_db, person_db, page, cpr)
    if data["page"] > data["pages"]:
        return redirect(url_for("admin.admin", page=data["pages"]))
    return render_template("admin.html", data=data, cpr=cpr, roles=admin_service.ROLES,
                           staff=admin_service.staff_accounts(user_db),
                           audit=audit_service.recent(user_db, 50))
