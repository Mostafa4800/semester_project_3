"""/guardian: add or remove the children you are guardian for."""
from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template,
                   request, url_for)

from ..security import role_required
from ..services import guardian_service

bp = Blueprint("guardian", __name__)


@bp.route("/guardian", methods=["GET", "POST"])
@role_required("user")
def guardian():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            cfg = current_app.config
            error = guardian_service.add_child(g.user, request.form.get("cpr"),
                                               cfg["GUARDIAN_REQUIRE_SAME_ADDRESS"],
                                               cfg["GUARDIAN_MAX_PER_CHILD"])
            flash(error or "Child added.")
        elif action == "remove":
            ok = guardian_service.remove_child(g.user.id,
                                               request.form.get("link_id", type=int))
            flash("Link removed." if ok else "Link not found.")
        else:
            abort(400)
        return redirect(url_for("guardian.guardian"))
    return render_template(
        "guardian.html", children=guardian_service.children_of(g.user.id),
        my_guardians=guardian_service.guardians_of(g.user.person_id),
        same_address=current_app.config["GUARDIAN_REQUIRE_SAME_ADDRESS"])
