"""/guardian — add/remove the people you are guardian for; approve/remove your own guardians."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from db import get_person_db, get_user_db
from security import role_required
from services import guardian_service

bp = Blueprint("guardian", __name__)


@bp.route("/guardian", methods=["GET", "POST"])
@role_required("user", "doctor", "pharmacist", "admin")
def guardian():
    user_db, person_db = get_user_db(), get_person_db()
    if not g.user.person_id:
        abort(403)                                   # staff account without a person record
    if request.method == "POST":
        action = request.form.get("action", "")
        try:
            if action == "add":
                flash(guardian_service.add(user_db, person_db, g.user, request.form.get("cpr", "")), "info")
            elif action in ("remove", "approve"):
                link_id = request.form.get("link_id", "")
                if not link_id.isdigit():
                    abort(400)
                if action == "remove":
                    guardian_service.remove(user_db, g.user, int(link_id))
                    flash("Link removed.", "success")
                else:
                    guardian_service.approve(user_db, person_db, g.user, int(link_id))
                    flash("Guardian approved.", "success")
            else:
                abort(400)
        except guardian_service.GuardianError as exc:
            flash(str(exc), "error")
        return redirect(url_for("guardian.guardian"))
    return render_template("guardian.html",
                           children=guardian_service.children_of(user_db, person_db, g.user),
                           guardians=guardian_service.guardians_of(user_db, person_db, g.user),
                           max_guardians=guardian_service.MAX_GUARDIANS)
