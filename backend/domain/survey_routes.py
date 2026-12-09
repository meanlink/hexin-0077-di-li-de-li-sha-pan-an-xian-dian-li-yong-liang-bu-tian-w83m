from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from core.jobs import enqueue
from domain.inventory import bank, store
from domain.projections import prediction
from domain.surveys import SurveyForm, capture, lookup
from domain.training import library

router = APIRouter(tags=["Simulated shoreline and positive-use estimates"])


@router.get("/banks/{code}")
def shoreline(code: str, _user=Depends(allow())):
    with transaction() as conn:
        return bank(conn, code)


@router.get("/stores/{code}")
def inventory(code: str, _user=Depends(allow())):
    with transaction() as conn:
        return store(conn, code)


@router.get("/examples")
def examples(_user=Depends(allow())):
    with transaction() as conn:
        records = library(conn)
        return {"count": len(records), "examples": records[:12]}


@router.post("/rounds", status_code=201)
def measure(form: SurveyForm, user=Depends(allow("operator"))):
    with transaction() as conn:
        return capture(conn, form, user["username"])


@router.post("/rounds/{ref}/estimate", status_code=202)
def queue(ref: str, _user=Depends(allow("operator"))):
    with transaction() as conn:
        lookup(conn, ref)
        return enqueue(conn, "estimate_bank_infill", {"ref": ref})


@router.get("/rounds/{ref}/estimate")
def predicted_quantity(ref: str, _user=Depends(allow())):
    with transaction() as conn:
        return prediction(conn, ref)
