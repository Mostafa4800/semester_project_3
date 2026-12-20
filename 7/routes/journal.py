"""/journal — doctors: search by exact CPR, edit journals/prescriptions, read notices.
             guardians: read-only journals of the people they are effective guardians for.
The current patient is kept in the session, so CPR numbers never appear in URLs or server logs."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for

from db import get_person_db, get_user_db
from models import Person
from security import login_required
from services import guardian_service, journal_service, notice_service, person_service

bp = Blueprint("journal", __name__)


def _int(name: str) -> int:
    try:
        return int(request.form.get(name, ""))
    except ValueError:
        abort(400)


@bp.route("/journal", methods=["GET", "POST"])
@login_required
def journal():
    if g.user.role == "doctor":
        return _doctor_view()
    return _guardian_view()


def _doctor_view():
    user_db, person_db = get_user_db(), get_person_db()
    if request.method == "POST":
        action = request.form.get("action", "")
        try:
            if action == "search":
                patient = journal_service.find_patient(user_db, person_db, g.user, request.form.get("cpr", ""))
                session["patient_id"] = patient.id
            elif action == "clear":
                session.pop("patient_id", None)
            elif action == "notice_read":
                notice_service.mark_read(user_db, g.user, _int("notice_id"))
            else:
                patient = Person.get_by_id(person_db, session.get("patient_id") or 0)
                if patient is None:
                    raise journal_service.JournalError("Search for a patient first.")
                f = request.form
                if action == "add_entry":
                    journal_service.add_entry(user_db, g.user, patient, f.get("title"), f.get("body"))
                elif action == "edit_entry":
                    journal_service.edit_entry(user_db, g.user, patient, _int("entry_id"), f.get("title"), f.get("body"))
                elif action == "add_rx":
                    journal_service.add_prescription(user_db, g.user, patient, f.get("drug"), f.get("dosage"),
                                                     f.get("instructions"))
                elif action == "edit_rx":
                    journal_service.edit_prescription(user_db, g.user, patient, _int("rx_id"), f.get("drug"),
                                                      f.get("dosage"), f.get("instructions"), f.get("active") == "1")
                else:
                    abort(400)
                flash("Saved.", "success")
        except journal_service.JournalError as exc:
            flash(str(exc), "error")
        return redirect(url_for("journal.journal"))

    patient = Person.get_by_id(person_db, session["patient_id"]) if session.get("patient_id") else None
    names: dict = {}
    return render_template("journal.html", mode="doctor", patient=patient,
                           record=journal_service.record_for(user_db, patient.id) if patient else None,
                           notices=notice_service.inbox(user_db, person_db),
                           doctor=lambda uid: person_service.display_name(person_db, user_db, uid, names))


def _guardian_view():
    if request.method == "POST":
        abort(403)                                   # guardians can only read
    user_db, person_db = get_user_db(), get_person_db()
    kids = [c for c in guardian_service.children_of(user_db, person_db, g.user) if c["effective"]]
    if not kids:
        abort(403)
    selected, record = None, None
    child = request.args.get("child", "")
    if child:
        if not child.isdigit():
            abort(400)
        try:
            selected, record = journal_service.child_journal(user_db, person_db, g.user, int(child))
        except journal_service.JournalError:
            abort(403)
    names: dict = {}
    return render_template("journal.html", mode="guardian", kids=kids, patient=selected, record=record,
                           doctor=lambda uid: person_service.display_name(person_db, user_db, uid, names))
