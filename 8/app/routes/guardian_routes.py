"""/guardian - add/remove who you're guardian for, accept requests, read a kid's journal."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.services import guardian_service
from app.services.security import login_required

bp = Blueprint("guardian", __name__)


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@bp.route("/guardian", methods=["GET", "POST"])
@login_required
def guardian():
    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "add":
                status = guardian_service.add(g.user, request.form.get("cpr"),
                                              request.form.get("birth_date"))
                flash("Guardian link added." if status == "active"
                      else "Request sent. The person must accept it on their Guardian page.", "ok")
            elif action == "remove":
                guardian_service.remove(g.user, _int(request.form.get("link_id")))
                flash("Guardian link removed.", "ok")
            elif action == "accept":
                guardian_service.accept(g.user, _int(request.form.get("link_id")))
                flash("Guardian request accepted.", "ok")
            else:
                flash("Unknown action.", "error")
        except guardian_service.GuardianError as e:
            flash(str(e), "error")
        return redirect(url_for("guardian.guardian"))

    child, child_entries = None, []
    child_id = _int(request.args.get("child"))
    if child_id is not None:
        try:
            child, child_entries = guardian_service.child_journal(g.user, child_id)
        except guardian_service.GuardianError as e:
            flash(str(e), "error")
            return redirect(url_for("guardian.guardian"))
    kids, guardians = guardian_service.overview(g.user)
    return render_template("guardian.html", kids=kids, guardians=guardians,
                           child=child, child_entries=child_entries)
