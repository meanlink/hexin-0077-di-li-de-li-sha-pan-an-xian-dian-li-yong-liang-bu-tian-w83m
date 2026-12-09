"""Idempotent write endpoints.

Clients send an ``Idempotency-Key`` header on POST /rounds/{ref}/issue and
POST /rounds/{ref}/finish. The key is claimed inside the same database
transaction that performs the stock movement, using a savepoint. A retried
request after a network interruption replays the stored response and never
books a second issue, return or net-consumption row; a failed business attempt
(or a crashed process) rolls the claim back together with the movement.
"""
from fastapi import Request
from fastapi.encoders import jsonable_encoder
from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from core.errors import DomainError


class ReplayedRequest(Exception):
    def __init__(self, status_code, body):
        super().__init__("Idempotent request replayed")
        self.status_code = status_code
        self.body = body


def key_from(request: Request) -> str | None:
    value = request.headers.get("idempotency-key")
    if value is None:
        return None
    value = value.strip()
    if not 8 <= len(value) <= 80:
        raise DomainError(400, "Idempotency-Key must be between 8 and 80 characters")
    return value


def begin(conn, key, actor, path):
    """Claim the key inside the caller's transaction.

    Returns ``None`` for a fresh claim, or the previously stored response row
    when the same key was already fulfilled by an earlier attempt.
    """
    try:
        with conn.transaction():  # savepoint: a conflict must not abort the unit of work
            conn.execute(
                """INSERT INTO idempotent_requests
                   (idempotency_key, actor, request_path)
                   VALUES (%s,%s,%s)""",
                (key, actor, path),
            )
    except UniqueViolation:
        stored = conn.execute(
            "SELECT request_path, response_status, response_body FROM idempotent_requests "
            "WHERE idempotency_key=%s AND actor=%s",
            (key, actor),
        ).fetchone()
        if stored is None:
            raise DomainError(409, "Idempotency key conflict") from None
        return stored
    return None


def complete(conn, key, actor, path, status_code, result):
    conn.execute(
        """UPDATE idempotent_requests
           SET response_status=%s, response_body=%s
           WHERE idempotency_key=%s AND actor=%s AND request_path=%s""",
        (status_code, Jsonb(jsonable_encoder(result)), key, actor, path),
    )
