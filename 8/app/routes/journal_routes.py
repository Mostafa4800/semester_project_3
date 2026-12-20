"""/journal - doctors: search patient by exact CPR, edit journal and prescriptions, handle notices.
The open patient is kept in the session (not the URL), so CPRs never end up in URLs or logs."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from app.services import journal_service, person_service
from app.services.security import role_required

bp = Blueprint("journal", __name__)


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@bp.route("/journal", methods=["GET", "POST"])
@role_required("doctor")
def journal():
    if request.method == "POST":
        action = request.form.get("action")
        patient_id = session.get("journal_patient")
        try:
            if action == "search":
                person = person_service.find_by_cpr(request.form.get("cpr", "").strip())
                if person is None:
                    session.pop("journal_patient", None)
                    flash("No patient with that CPR.", "error")
                else:
                    session["journal_patient"] = person.id
            elif action == "close":
                session.pop("journal_patient", None)
            elif action == "handle_notice":
                journal_service.handle_notice(g.user, _int(request.form.get("notice_id")))
                flash("Notice marked as handled.", "ok")
            elif action in ("add", "edit") and patient_id:
                args = (request.form.get("kind"), request.form.get("title"), request.form.get("body"))
                if action == "add":
                    journal_service.add_entry(g.user, patient_id, *args)
                    flash("Entry added.", "ok")
                else:
                    journal_service.edit_entry(g.user, patient_id,
                                               _int(request.form.get("entry_id")), *args)
                    flash("Entry updated.", "ok")
            else:
                flash("Unknown action or no patient open.", "error")
        except journal_service.JournalError as e:
            flash(str(e), "error")
        return redirect(url_for("journal.journal"))

    patient_id = session.get("journal_patient")
    patient = person_service.find_by_id(patient_id) if patient_id else None
    return render_template(
        "journal.html",
        patient=patient,
        entries=journal_service.entries_for(patient.id) if patient else [],
        notices=journal_service.notices_for(patient.id) if patient else [],
        open_notices=journal_service.open_notices_with_people(),
        kinds=journal_service.KINDS,
    )
