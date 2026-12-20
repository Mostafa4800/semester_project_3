"""/pharmacist — Drug store: every prescription, read-only. There is no write path here."""
from flask import Blueprint, flash, g, render_template, request

from db import get_person_db, get_user_db
from security import role_required
from services import journal_service

bp = Blueprint("pharmacy", __name__)


@bp.route("/pharmacist", methods=["GET", "POST"])        # POST is only the CPR filter (keeps CPR out of URLs)
@role_required("pharmacist")
def pharmacist():
    cpr = request.form.get("cpr", "").strip() if request.method == "POST" else ""
    try:
        rows = journal_service.all_prescriptions(get_user_db(), get_person_db(), g.user, cpr)
    except journal_service.JournalError as exc:
        flash(str(exc), "error")
        rows = []
    return render_template("pharmacist.html", rows=rows, cpr=cpr)
