"""/pharmacist (Drug store) - read-only view of registry records and prescriptions."""
from flask import Blueprint, render_template, request

from ..security import role_required
from ..services import audit_service, journal_service, person_service

bp = Blueprint("pharmacist", __name__)


@bp.route("/pharmacist")
@role_required("pharmacist")
def pharmacist():
    page_no = request.args.get("page", "1")
    persons, page_no, pages = person_service.page(int(page_no) if page_no.isdigit() else 1)
    prescriptions = journal_service.all_prescriptions()
    patients = person_service.get_many(p.person_id for p in prescriptions)
    audit_service.log("pharmacist_view", detail=f"page={page_no}")
    return render_template("pharmacist.html", persons=persons, page=page_no, pages=pages,
                           prescriptions=prescriptions, patients=patients)
