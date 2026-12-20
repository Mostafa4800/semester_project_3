"""/pharmacist (drug store): all prescriptions, read-only."""
from flask import Blueprint, render_template

from ..security import role_required
from ..services import journal_service

bp = Blueprint("pharmacist", __name__)


@bp.route("/pharmacist")
@role_required("pharmacist")
def pharmacist():
    return render_template("pharmacist.html",
                           prescriptions=journal_service.all_prescriptions())
