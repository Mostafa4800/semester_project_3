"""/pharmacist - Drug store: all records and prescriptions, read only."""
from flask import Blueprint, render_template, request

from app.services import admin_service, journal_service
from app.services.security import role_required

bp = Blueprint("pharmacy", __name__)


@bp.route("/pharmacist")
@role_required("pharmacist")
def pharmacist():
    prescriptions, rx_pager = journal_service.prescriptions_page(request.args.get("rx_page"))
    persons, pager = admin_service.persons_page(request.args.get("page"))
    return render_template("pharmacist.html", prescriptions=prescriptions, rx_pager=rx_pager,
                           persons=persons, pager=pager)
