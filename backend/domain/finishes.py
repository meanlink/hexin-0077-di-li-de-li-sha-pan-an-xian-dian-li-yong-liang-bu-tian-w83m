from decimal import Decimal

from pydantic import BaseModel, Field

from core.errors import DomainError
from domain.inventory import bank, store
from domain.movements import post, records
from domain.surveys import lookup, raw_depths


class FinishForm(BaseModel):
    after_left_mm: Decimal = Field(ge=0, le=20, decimal_places=2)
    after_center_mm: Decimal = Field(ge=0, le=20, decimal_places=2)
    after_right_mm: Decimal = Field(ge=0, le=20, decimal_places=2)
    returned_g: int = Field(ge=0, le=5000)


def finish(conn, ref, form, actor):
    row = lookup(conn, ref, lock=True)
    movements = records(conn, ref)
    if len(movements) != 1 or movements[0]["kind"] != "issue":
        raise DomainError(409, "Settle a single issued dose only once")
    used = movements[0]["quantity_g"] - form.returned_g
    if used <= 0:
        raise DomainError(409, "Returned material must be smaller than the issued dose")
    measured = [form.after_left_mm, form.after_center_mm, form.after_right_mm]
    before = raw_depths(row)
    bank_row = bank(conn, row["bank_code"])
    meets = max(measured) <= bank_row["finish_limit_mm"] and all(a <= b for a, b in zip(measured, before))
    record = conn.execute(
        """INSERT INTO fill_finishes
           (round_ref,after_left_mm,after_center_mm,after_right_mm,used_g,condition,checked_by)
           VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (ref, *measured, used, "level" if meets else "residual_trough", actor),
    ).fetchone()
    stock = store(conn, row["store_code"], lock=True)
    return {"finish": record, "return": post(conn, ref, stock["code"], "return", form.returned_g, actor)}


def ledger(conn, ref):
    return {**lookup(conn, ref), "movements": records(conn, ref), "finish": conn.execute(
        "SELECT * FROM fill_finishes WHERE round_ref=%s", (ref,),
    ).fetchone()}


def witness(conn, ref, actor):
    lookup(conn, ref, lock=True)
    result = conn.execute("SELECT * FROM fill_finishes WHERE round_ref=%s", (ref,)).fetchone()
    if not result or result["condition"] != "level":
        raise DomainError(409, "A measured level shoreline is required before witnessing")
    if result["witnessed_by"]:
        return result
    return conn.execute(
        "UPDATE fill_finishes SET witnessed_by=%s WHERE round_ref=%s RETURNING *", (actor, ref),
    ).fetchone()
