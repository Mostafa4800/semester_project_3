"""/my-journal (own journal + notice to doctor) and /journal (doctor search/edit, guardian view)."""
from flask import (Blueprint, abort, flash, g, redirect, render_template, request,
                   session, url_for)

from ..security import login_required
from ..services import (audit_service, auth_service, guardian_service, journal_service,
                        person_service)

bp = Blueprint("journal", __name__)


def _int(name: str) -> int:
    try:
        return int(request.form.get(name, ""))
    except ValueError:
        abort(400)


# ------------------------------------------------------------------ /my-journal
@bp.route("/my-journal", methods=["GET", "POST"])
@login_required
def my_journal():
    person = person_service.get_by_id(g.user.person_id)
    if request.method == "POST":
        if person is None:
            abort(403)
        error = journal_service.add_notice(person.id, request.form.get("subject"),
                                           request.form.get("message"))
        if error:
            flash(error, "error")
            return render_template("my_journal.html", person=person,
                                   entries=journal_service.entries_for(person.id),
                                   notices=journal_service.notices_for(person.id),
                                   form=request.form)
        audit_service.log("notice_sent", person.id)
        flash("Your notice has been sent to your doctor.", "success")
        return redirect(url_for("journal.my_journal"))
    entries = journal_service.entries_for(person.id) if person else []
    notices = journal_service.notices_for(person.id) if person else []
    return render_template("my_journal.html", person=person, entries=entries,
                           notices=notices, form={})


# ------------------------------------------------------------------ /journal
def _doctor_patient():
    pid = session.get("doctor_patient")
    return person_service.get_by_id(pid) if pid else None


def _authors(entries) -> dict:
    """Map author user id -> display name (doctor names only)."""
    out = {}
    for e in entries:
        if e.author_user_id in out:
            continue
        u = auth_service.get_user(e.author_user_id)
        p = person_service.get_by_id(u.person_id) if u else None
        out[e.author_user_id] = f"Dr. {p.full_name}" if p else "Doctor"
    return out


@bp.route("/journal", methods=["GET", "POST"])
@login_required
def journal():
    is_doctor = g.user.role == "doctor"
    if request.method == "POST":
        action = request.form.get("action", "")
        if action == "open_ward":
            ward = guardian_service.active_ward(_int("link_id"))
            if ward is None:
                abort(403)
            session["ward_person"] = ward.id
            session["ward_link"] = _int("link_id")
            audit_service.log("guardian_view", ward.id)
            return redirect(url_for("journal.journal"))
        if action == "close_ward":
            session.pop("ward_person", None)
            session.pop("ward_link", None)
            return redirect(url_for("journal.journal"))
        if not is_doctor:
            abort(403)
        return _doctor_post(action)

    # ---- GET
    ward = None
    if session.get("ward_link"):
        ward = guardian_service.active_ward(session["ward_link"])  # re-checked every request
        if ward is None:
            session.pop("ward_link", None)
            session.pop("ward_person", None)
    patient = _doctor_patient() if is_doctor else None
    entries = journal_service.entries_for(patient.id) if patient else []
    ctx = {
        "is_doctor": is_doctor,
        "patient": patient,
        "patient_entries": entries,
        "patient_notices": journal_service.notices_for(patient.id) if patient else [],
        "authors": _authors(entries),
        "inbox": [],
        "wards": [(l, p) for l, p in guardian_service.my_wards() if l.status == "active"],
        "ward": ward,
        "ward_entries": journal_service.entries_for(ward.id) if ward else [],
    }
    if is_doctor:
        inbox = journal_service.open_notices()
        people = person_service.get_many(n.person_id for n in inbox)
        ctx["inbox"] = [(n, people.get(n.person_id)) for n in inbox]
    ctx["authors"].update(_authors(ctx["ward_entries"]))
    return render_template("journal.html", **ctx)


def _doctor_post(action: str):
    if action == "search":
        cpr = person_service.normalize_cpr(request.form.get("cpr", ""))
        person = person_service.get_by_cpr(cpr) if cpr else None
        if person is None:
            session.pop("doctor_patient", None)
            flash("No patient matches that CPR exactly.", "error")
        else:
            session["doctor_patient"] = person.id
            audit_service.log("doctor_search", person.id)
        return redirect(url_for("journal.journal"))
    if action == "open_notice":
        notice = next((n for n in journal_service.open_notices(500)
                       if n.id == _int("notice_id")), None)
        if notice is None:
            abort(404)
        session["doctor_patient"] = notice.person_id
        audit_service.log("doctor_open_notice", notice.person_id)
        return redirect(url_for("journal.journal"))
    if action == "clear":
        session.pop("doctor_patient", None)
        return redirect(url_for("journal.journal"))

    patient = _doctor_patient()
    if patient is None:
        flash("Search for a patient first.", "error")
        return redirect(url_for("journal.journal"))

    if action in ("add_entry", "update_entry"):
        data, error = journal_service.validate_entry(request.form)
        if error:
            flash(error, "error")
        elif action == "add_entry":
            journal_service.add_entry(patient.id, data)
            audit_service.log("journal_add", patient.id, data["entry_type"])
            flash("Entry added to the journal.", "success")
        elif journal_service.update_entry(_int("entry_id"), patient.id, data):
            audit_service.log("journal_edit", patient.id, f"entry={request.form.get('entry_id')}")
            flash("Entry updated.", "success")
        else:
            flash("That entry does not belong to this patient.", "error")
    elif action == "handle_notice":
        if journal_service.mark_handled(_int("notice_id"), patient.id):
            audit_service.log("notice_handled", patient.id)
            flash("Notice marked as handled.", "success")
    else:
        abort(400)
    return redirect(url_for("journal.journal"))
