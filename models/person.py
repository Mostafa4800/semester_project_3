"""Read-only mapping of the existing `persons` table in cpr_synthetic.db.

Schema (existing, not created here):
  persons(id, cpr 'DDMMYY-XXXX', birth_date 'YYYY-MM-DD', gender 'M'|'F',
          first_name, last_name, street, postal_code, city)
Only SELECT statements are allowed against this table.
"""

PERSON_COLUMNS = (
    "id", "cpr", "birth_date", "gender", "first_name",
    "last_name", "street", "postal_code", "city",
)


class Person(object):
    __slots__ = PERSON_COLUMNS

    def __init__(self, row):
        for col in PERSON_COLUMNS:
            setattr(self, col, row[col])

    @classmethod
    def from_row(cls, row):
        return cls(row) if row is not None else None


SELECT_PERSON_BY_ID = "SELECT {} FROM persons WHERE id = ?".format(
    ", ".join(PERSON_COLUMNS))
SELECT_PERSON_BY_CPR = "SELECT {} FROM persons WHERE cpr = ?".format(
    ", ".join(PERSON_COLUMNS))
