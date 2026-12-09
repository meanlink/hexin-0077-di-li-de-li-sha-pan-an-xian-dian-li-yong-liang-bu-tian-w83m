from fastapi import APIRouter, Depends, Request

from core.access import allow
from core.db import transaction
from core.errors import DomainError
from core.idempotency import ReplayedRequest, begin, complete, key_from
from domain.finishes import FinishForm, finish, ledger, witness
from domain.movements import IssueForm, issue

router = APIRouter(prefix="/rounds", tags=["Issue, handback and level witness"])


def _run_idempotent(request: Request, user, work, status_code):
    key = key_from(request)
    actor, path = user["username"], request.url.path
    with transaction() as conn:
        if key is None:
            return work(conn)
        stored = begin(conn, key, actor, path)
        if stored is not None:
            if stored["request_path"] != path:
                raise DomainError(409, "Idempotency key was already used for a different operation")
            if stored["response_status"] is None:
                raise DomainError(409, "An identical request is still being processed")
            raise ReplayedRequest(stored["response_status"], stored["response_body"])
        result = work(conn)
        complete(conn, key, actor, path, status_code, result)
        return result


@router.get("/{ref}")
def round_detail(ref: str, _user=Depends(allow())):
    with transaction() as conn:
        return ledger(conn, ref)


@router.post("/{ref}/issue", status_code=201)
def authorize_stock(ref: str, form: IssueForm, request: Request, user=Depends(allow("admin"))):
    return _run_idempotent(
        request, user,
        lambda conn: issue(conn, ref, form.quantity_g, user["username"]), 201,
    )


@router.post("/{ref}/finish", status_code=201)
def report_infill(ref: str, form: FinishForm, request: Request, user=Depends(allow("operator"))):
    return _run_idempotent(
        request, user,
        lambda conn: finish(conn, ref, form, user["username"]), 201,
    )


@router.post("/{ref}/witness")
def confirm_result(ref: str, user=Depends(allow("admin"))):
    with transaction() as conn:
        return witness(conn, ref, user["username"])
