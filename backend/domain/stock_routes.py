from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain.finishes import FinishForm, finish, ledger, witness
from domain.movements import IssueForm, issue

router = APIRouter(prefix="/rounds", tags=["Issue, handback and level witness"])


@router.get("/{ref}")
def round_detail(ref: str, _user=Depends(allow())):
    with transaction() as conn:
        return ledger(conn, ref)


@router.post("/{ref}/issue", status_code=201)
def authorize_stock(ref: str, form: IssueForm, user=Depends(allow("admin"))):
    with transaction() as conn:
        return issue(conn, ref, form.quantity_g, user["username"])


@router.post("/{ref}/finish", status_code=201)
def report_infill(ref: str, form: FinishForm, user=Depends(allow("operator"))):
    with transaction() as conn:
        return finish(conn, ref, form, user["username"])


@router.post("/{ref}/witness")
def confirm_result(ref: str, user=Depends(allow("admin"))):
    with transaction() as conn:
        return witness(conn, ref, user["username"])
