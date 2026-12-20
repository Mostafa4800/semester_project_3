"""Journals and prescriptions. Who may read/write is decided here, per record."""
from models import JournalEntry, Person, Prescription, User
from services import audit_service, guardian_service
from services.auth_service import valid_cpr

LIMITS = {"title": 200, "body": 10000, "drug": 200, "dosage": 200, "instructions": 2000}


class JournalError(Exception):
    pass


def _clean(field: str, value: str, required: bool = True) -> str:
    value = (value or "").strip()
    if required and not value:
        raise JournalError(f"{field.title()} is required.")
    if len(value) > LIMITS[field]:
        raise JournalError(f"{field.title()} is too long (max {LIMITS[field]} characters).")
    return value


def record_for(user_db, person_id: int) -> dict:
    return {"entries": JournalEntry.for_person(user_db, person_id),
            "prescriptions": Prescription.for_person(user_db, person_id)}


# ------------------------------------------------------------------ patients / guardians (read)
def own_journal(user_db, user: User) -> dict | None:
    return record_for(user_db, user.person_id) if user.person_id else None


def child_journal(user_db, person_db, user: User, person_id: int) -> tuple[Person, dict]:
    if not guardian_service.can_view(user_db, person_db, user, person_id):
        raise JournalError("You do not have access to this journal.")
    audit_service.log(user_db, user, "guardian viewed journal", person_id)
    return Person.get_by_id(person_db, person_id), record_for(user_db, person_id)


# ------------------------------------------------------------------ doctors
def find_patient(user_db, person_db, doctor: User, cpr: str) -> Person:
    """Exact CPR match only — no partial or name search."""
    cpr = (cpr or "").strip()
    if not valid_cpr(cpr):
        raise JournalError("CPR must have the format DDMMYY-XXXX.")
    patient = Person.get_by_cpr(person_db, cpr)
    audit_service.log(user_db, doctor, "doctor CPR search" + ("" if patient else " (no match)"),
                      patient.id if patient else None)
    if patient is None:
        raise JournalError("No patient matches that CPR number.")
    return patient


def _check_not_self(doctor: User, patient: Person) -> None:
    if doctor.person_id == patient.id:
        raise JournalError("Doctors cannot edit their own journal.")


def add_entry(user_db, doctor: User, patient: Person, title: str, body: str) -> None:
    _check_not_self(doctor, patient)
    JournalEntry.create(user_db, patient.id, doctor.id, _clean("title", title), _clean("body", body))
    audit_service.log(user_db, doctor, "journal entry added", patient.id)


def edit_entry(user_db, doctor: User, patient: Person, entry_id: int, title: str, body: str) -> None:
    _check_not_self(doctor, patient)
    if not JournalEntry.update(user_db, entry_id, patient.id, _clean("title", title), _clean("body", body)):
        raise JournalError("Entry not found for this patient.")
    audit_service.log(user_db, doctor, f"journal entry {entry_id} edited", patient.id)


def add_prescription(user_db, doctor: User, patient: Person, drug: str, dosage: str, instructions: str) -> None:
    _check_not_self(doctor, patient)
    Prescription.create(user_db, patient.id, doctor.id, _clean("drug", drug), _clean("dosage", dosage),
                        _clean("instructions", instructions, required=False))
    audit_service.log(user_db, doctor, "prescription added", patient.id)


def edit_prescription(user_db, doctor: User, patient: Person, rx_id: int, drug: str, dosage: str,
                      instructions: str, active: bool) -> None:
    _check_not_self(doctor, patient)
    if not Prescription.update(user_db, rx_id, patient.id, _clean("drug", drug), _clean("dosage", dosage),
                               _clean("instructions", instructions, required=False), 1 if active else 0):
        raise JournalError("Prescription not found for this patient.")
    audit_service.log(user_db, doctor, f"prescription {rx_id} edited", patient.id)


# ------------------------------------------------------------------ pharmacists (read-only)
def all_prescriptions(user_db, person_db, pharmacist: User, cpr: str = "") -> list[dict]:
    person_id = None
    if cpr:
        if not valid_cpr(cpr):
            raise JournalError("CPR must have the format DDMMYY-XXXX.")
        person = Person.get_by_cpr(person_db, cpr)
        if person is None:
            return []
        person_id = person.id
    rxs = Prescription.all(user_db, person_id)
    people = Person.get_many(person_db, list({r.person_id for r in rxs}))
    audit_service.log(user_db, pharmacist, "pharmacist viewed prescriptions" + (" by CPR" if cpr else ""), person_id)
    return [{"rx": r, "person": people.get(r.person_id)} for r in rxs]
