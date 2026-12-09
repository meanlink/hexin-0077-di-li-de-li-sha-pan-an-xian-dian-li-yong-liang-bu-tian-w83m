from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from core.errors import DomainError
from domain.inventory import bank, store


class SurveyForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    ref: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,29}$")
    bank_code: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,23}$")
    store_code: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,23}$")
    before_left_mm: Decimal = Field(ge=1, le=20, decimal_places=2)
    before_center_mm: Decimal = Field(ge=1, le=20, decimal_places=2)
    before_right_mm: Decimal = Field(ge=1, le=20, decimal_places=2)


def lookup(conn, ref, lock=False):
    query = "SELECT * FROM fill_rounds WHERE ref=%s"
    row = conn.execute(query + (" FOR UPDATE" if lock else ""), (ref,)).fetchone()
    if row is None:
        raise DomainError(404, "Bank infill round not found")
    return row


def capture(conn, form, actor):
    bank(conn, form.bank_code)
    store(conn, form.store_code)
    return conn.execute(
        """INSERT INTO fill_rounds
           (ref,bank_code,store_code,before_left_mm,before_center_mm,before_right_mm,inspected_by)
           VALUES (%(ref)s,%(bank_code)s,%(store_code)s,%(before_left_mm)s,%(before_center_mm)s,
                   %(before_right_mm)s,%(actor)s) RETURNING *""", {**form.model_dump(), "actor": actor},
    ).fetchone()


def raw_depths(row):
    return [row["before_left_mm"],row["before_center_mm"],row["before_right_mm"]]
