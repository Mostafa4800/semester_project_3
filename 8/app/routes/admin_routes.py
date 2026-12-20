"""/admin - all records (read), accounts and roles (edit), add doctors."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.services import admin_service
from app.services.security import role_required

bp = Blueprint("admin", __name__)


@bp.route("/admin", methods=["GET", "POST"])
@role_required("admin")
def admin():
    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "add_doctor":
                admin_service.add_doctor(g.user, request.form.get("cpr"))
                flash("Doctor added.", "ok")
            elif action == "set_role":
                try:
                    user_id = int(request.form.get("user_id", ""))
                except ValueError:
                    raise admin_service.AdminError("Account not found.")
                admin_service.set_role(g.user, user_id, request.form.get("role"))
                flash("Role updated.", "ok")
            else:
                flash("Unknown action.", "error")
        except admin_service.AdminError as e:
            flash(str(e), "error")
        return redirect(url_for("admin.admin"))

    persons, pager = admin_service.persons_page(request.args.get("page"))
    return render_template("admin.html", persons=persons, pager=pager,
                           accounts=admin_service.accounts(), roles=admin_service.ROLES)
