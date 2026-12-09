"""Helpers that drive one sand-table round through the full service layer."""
from decimal import Decimal

from domain.finishes import FinishForm, finish, witness
from domain.movements import issue, records
from domain.projections import estimate
from domain.surveys import SurveyForm, capture

DEPTHS = (Decimal("6.00"), Decimal("8.00"), Decimal("7.00"))
AFTER = (Decimal("1.10"), Decimal("1.40"), Decimal("1.20"))


def create_round(conn, ref, bank="BANK-M07", store="STORE-FINE"):
    return capture(conn, SurveyForm(
        ref=ref, bank_code=bank, store_code=store,
        before_left_mm=DEPTHS[0], before_center_mm=DEPTHS[1], before_right_mm=DEPTHS[2],
    ), "operator")


def project(conn, ref):
    return estimate(conn, ref)


def settle(conn, ref, issued, returned):
    issue(conn, ref, issued, "admin")
    outcome = finish(conn, ref, FinishForm(
        after_left_mm=AFTER[0], after_center_mm=AFTER[1], after_right_mm=AFTER[2],
        returned_g=returned,
    ), "operator")
    witness(conn, ref, "admin")
    return outcome["finish"]["used_g"]


def assert_single_net_consumption(conn, ref, expected_used):
    movements = records(conn, ref)
    kinds = sorted(m["kind"] for m in movements)
    assert kinds == ["issue", "return"]
    issued = next(m["quantity_g"] for m in movements if m["kind"] == "issue")
    returned = next(m["quantity_g"] for m in movements if m["kind"] == "return")
    assert issued - returned == expected_used
