import pytest
from fastapi import Request

from core.errors import DomainError
from core.idempotency import begin, complete, key_from
from tests.conftest import restock
from tests.flow import AFTER, assert_single_net_consumption, create_round, project

from domain.finishes import FinishForm, finish
from domain.movements import issue, records


def _request(key=None, path="/rounds/RD-IDEM/issue"):
    scope = {"type": "http", "headers": [(b"idempotency-key", key.encode())] if key else []}
    return Request(scope)


def test_key_parsing_and_length_rule():
    assert key_from(_request()) is None
    assert key_from(_request("abcdefgh")) == "abcdefgh"
    with pytest.raises(DomainError) as exc:
        key_from(_request("short"))
    assert exc.value.status == 400


def test_replayed_issue_keeps_single_movement(conn):
    create_round(conn, "RD-IDEM")
    amount = project(conn, "RD-IDEM")["target_g"]
    restock(conn, "STORE-FINE", 5000)

    key, actor, path = "ISSUE-KEY-0001", "admin", "/rounds/RD-IDEM/issue"
    assert begin(conn, key, actor, path) is None
    row = issue(conn, "RD-IDEM", amount, actor)
    complete(conn, key, actor, path, 201, row)

    stored = begin(conn, key, actor, path)
    assert stored["response_status"] == 201
    assert stored["response_body"]["quantity_g"] == amount
    assert len(records(conn, "RD-IDEM")) == 1


def test_replayed_finish_keeps_single_net_consumption(conn):
    create_round(conn, "RD-FIN1")
    amount = project(conn, "RD-FIN1")["target_g"]
    restock(conn, "STORE-FINE", 5000)
    issue(conn, "RD-FIN1", amount, "admin")

    form = FinishForm(after_left_mm=AFTER[0], after_center_mm=AFTER[1],
                      after_right_mm=AFTER[2], returned_g=33)
    key, actor, path = "FINISH-KEY-0001", "operator", "/rounds/RD-FIN1/finish"
    assert begin(conn, key, actor, path) is None
    outcome = finish(conn, "RD-FIN1", form, actor)
    complete(conn, key, actor, path, 201, outcome)

    stored = begin(conn, key, actor, path)
    assert stored["response_status"] == 201
    assert_single_net_consumption(conn, "RD-FIN1", amount - 33)


def test_failed_attempt_rolls_the_claim_back(conn):
    create_round(conn, "RD-FIN2")
    project(conn, "RD-FIN2")
    key, actor, path = "FINISH-KEY-0002", "operator", "/rounds/RD-FIN2/finish"
    assert begin(conn, key, actor, path) is None
    # Finish without an issue: the business rule fails and the whole unit,
    # including the claim, is rolled back.
    with pytest.raises(DomainError):
        finish(conn, "RD-FIN2", FinishForm(
            after_left_mm=AFTER[0], after_center_mm=AFTER[1],
            after_right_mm=AFTER[2], returned_g=10), actor)
    conn.rollback()
    # Same key is usable again as a brand-new claim.
    assert begin(conn, key, actor, path) is None


def test_unfinished_claim_is_reported_as_in_progress(conn):
    key, actor, path = "FINISH-KEY-0003", "operator", "/rounds/RD-X/finish"
    assert begin(conn, key, actor, path) is None
    stored = begin(conn, key, actor, path)
    assert stored["response_status"] is None
    assert stored["response_body"] is None


def test_keys_are_scoped_per_actor(conn):
    key, path = "SHARED-KEY-0001", "/rounds/RD/issue"
    assert begin(conn, key, "admin", path) is None
    # The same literal key for another actor is a distinct claim.
    assert begin(conn, key, "operator", path) is None
    stored = conn.execute(
        "SELECT count(*) AS n FROM idempotent_requests WHERE idempotency_key=%s", (key,),
    ).fetchone()
    assert stored["n"] == 2


def test_same_key_on_another_path_is_rejected(conn):
    key, actor = "PATH-KEY-00001", "admin"
    begin(conn, key, actor, "/rounds/RD-A/issue")
    complete(conn, key, actor, "/rounds/RD-A/issue", 201, {"ok": True})
    stored = begin(conn, key, actor, "/rounds/RD-B/issue")
    assert stored["request_path"] == "/rounds/RD-A/issue"
