"""Read-only lookups in cpr_synthetic.db."""
import re

from app.db import get_ro
from app.models import Person

CPR_RE = re.compile(r"^\d{6}-\d{4}$")


def valid_cpr_format(cpr: str) -> bool:
    return bool(CPR_RE.fullmatch(cpr or ""))


def find_by_cpr(cpr: str):
    if not valid_cpr_format(cpr):
        return None
    return Person.by_cpr(get_ro(), cpr)


def find_by_id(person_id: int):
    return Person.by_id(get_ro(), person_id)
