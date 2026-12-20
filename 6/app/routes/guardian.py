"""/guardian - add/remove who you are guardian for, approve/revoke your own guardians."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from ..security import login_required
from ..services import audit_service, guardian_service

bp = Blueprint("guardian", __name__)


@bp.route("/guardian", methods=["GET", "POST"])
@login_required
def guardian():
    if request.method == "POST":
        action = request.form.get("action", "")
        try:
            link_id = int(request.form.get("link_id", "0"))
        except ValueError:
            abort(400)
        if action == "add":
            category, message = guardian_service.request_link(request.form.get("cpr", ""))
            audit_service.log("guardian_request")
            flash(message, category)
        elif action == "remove":
            ok = guardian_service.remove_as_guardian(link_id)
            audit_service.log("guardian_remove", detail=f"link={link_id}")
            flash("Guardian link removed." if ok else "Link not found.", "success" if ok else "error")
        elif action == "approve":
            ok = guardian_service.approve_as_ward(link_id)
            audit_service.log("guardian_approve", detail=f"link={link_id}")
            flash("Guardian approved: they can now read your journal." if ok else "Request not found.",
                  "success" if ok else "error")
        elif action == "revoke":
            ok = guardian_service.remove_as_ward(link_id)
            audit_service.log("guardian_revoke", detail=f"link={link_id}")
            flash("Guardian access removed." if ok else "Link not found.", "success" if ok else "error")
        else:
            abort(400)
        return redirect(url_for("guardian.guardian"))
    return render_template("guardian.html", wards=guardian_service.my_wards(),
                           guardians=guardian_service.my_guardians())
