"""/my-journal (own journal + notice form) and /journal (doctor / guardian)."""
from flask import (Blueprint, abort, flash, g, redirect, render_template, request,
                   session, url_for)

from ..security import login_required, role_required
from ..services import guardian_service, journal_service, person_service

bp = Blueprint("journal", __name__)
SELECTED = "journal_person_id"  # patient opened on /journal (kept server-side signed)


@bp.route("/my-journal", methods=["GET", "POST"])
@login_required
def my_journal():
    if request.method == "POST":
        error = journal_service.add_notice(g.user, request.form.get("subject"),
                                           request.form.get("message"))
        flash(error or "Your notice has been sent to the doctors.")
        return redirect(url_for("journal.my_journal"))
    entries, doctors = journal_service.entries_for(g.user.person_id)
    return render_template("my_journal.html", entries=entries, doctors=doctors,
                           notices=journal_service.notices_for(g.user.person_id))


@bp.route("/journal", methods=["GET", "POST"])
@role_required("doctor", "user")
def journal():
    if g.user.role == "doctor":
        return _doctor_view()
    return _guardian_view()


# ---------------------------------------------------------------- doctor
def _doctor_view():
    if request.method == "POST":
        action = request.form.get("action")
        selected = session.get(SELECTED)
        if action == "open":
            patient = person_service.get_by_cpr((request.form.get("cpr") or "").strip())
            if patient is None:
                flash("No patient matches that CPR.")
            elif patient.id == g.user.person_id:
                flash("You cannot edit your own journal.")
            else:
                session[SELECTED] = patient.id
        elif action == "close":
            session.pop(SELECTED, None)
        elif action in ("add", "update") and selected is not None:
            if action == "add":
                error = journal_service.add_entry(g.user.id, selected, request.form)
            else:
                error = journal_service.update_entry(
                    g.user.id, selected, request.form.get("entry_id", type=int),
                    request.form)
            flash(error or "Journal saved.")
            if error and action == "update":
                return redirect(url_for("journal.journal",
                                        edit=request.form.get("entry_id", type=int)))
        else:
            abort(400)
        return redirect(url_for("journal.journal"))

    patient = entries = doctors = notices = editing = None
    selected = session.get(SELECTED)
    if selected is not None:
        patient = person_service.get_by_id(selected)
        if patient is None:
            session.pop(SELECTED, None)
        else:
            entries, doctors = journal_service.entries_for(patient.id)
            notices = journal_service.notices_for(patient.id)
            edit_id = request.args.get("edit", type=int)
            editing = next((e for e in entries if e.id == edit_id), None)
    return render_template("journal.html", mode="doctor", patient=patient,
                           entries=entries, doctors=doctors, notices=notices,
                           editing=editing, inbox=journal_service.recent_notices())


# ---------------------------------------------------------------- guardian
def _guardian_view():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "open":
            person_id = request.form.get("person_id", type=int)
            if person_id is None or not guardian_service.can_view_child(g.user.id,
                                                                        person_id):
                abort(403)
            session[SELECTED] = person_id
        elif action == "close":
            session.pop(SELECTED, None)
        else:
            abort(400)
        return redirect(url_for("journal.journal"))

    child = entries = doctors = None
    selected = session.get(SELECTED)
    if selected is not None:
        if guardian_service.can_view_child(g.user.id, selected):  # re-checked every time
            child = person_service.get_by_id(selected)
            entries, doctors = journal_service.entries_for(selected)
        else:
            session.pop(SELECTED, None)
    children = [(l, p) for l, p, active in guardian_service.children_of(g.user.id)
                if active]
    return render_template("journal.html", mode="guardian", children=children,
                           patient=child, entries=entries, doctors=doctors)
