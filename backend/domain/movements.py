from pydantic import BaseModel, Field

from core.errors import DomainError
from domain.inventory import adjust, store
from domain.projections import prediction
from domain.surveys import lookup


class IssueForm(BaseModel):
    quantity_g: int = Field(gt=0, le=5000)


def records(conn, ref):
    return conn.execute(
        "SELECT * FROM granule_movements WHERE round_ref=%s ORDER BY kind", (ref,),
    ).fetchall()


def post(conn, ref, store_code, kind, amount, actor):
    next_available = adjust(conn, store_code, -amount if kind == "issue" else amount)
    return conn.execute(
        """INSERT INTO granule_movements (round_ref,kind,quantity_g,balance_g,actor)
           VALUES (%s,%s,%s,%s,%s) RETURNING *""",
        (ref, kind, amount, next_available, actor),
    ).fetchone()


def issue(conn, ref, amount, actor):
    row = lookup(conn, ref, lock=True)
    projected = prediction(conn, ref)
    if records(conn, ref):
        raise DomainError(409, "This shoreline already has issued infill material")
    stock = store(conn, row["store_code"], lock=True)
    if amount > stock["available_g"] - stock["control_reserve_g"]:
        raise DomainError(409, "Issuance would consume the protected comparison granules")
    if amount > max(projected["target_g"] + 100, projected["target_g"] * 1.2):
        raise DomainError(409, "Issued amount exceeds this forecast's tolerance")
    return post(conn, ref, stock["code"], "issue", amount, actor)
