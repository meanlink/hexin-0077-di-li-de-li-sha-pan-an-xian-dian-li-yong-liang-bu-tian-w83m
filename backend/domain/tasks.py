from fastapi.encoders import jsonable_encoder
from core.errors import DomainError
from domain.projections import estimate


def run(conn, kind, payload):
    if kind != "estimate_bank_infill":
        raise DomainError(400, "Worker action is unavailable")
    return jsonable_encoder(estimate(conn, payload["ref"]))
