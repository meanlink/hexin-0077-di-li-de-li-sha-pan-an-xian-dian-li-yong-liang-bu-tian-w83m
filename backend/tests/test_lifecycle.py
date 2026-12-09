import pytest

from core.errors import DomainError
from tests.conftest import restock
from tests.flow import AFTER, assert_single_net_consumption, create_round, project, settle

from domain.finishes import FinishForm, finish
from domain.movements import issue


def test_first_round_uses_raw_glm_without_history(conn):
    create_round(conn, "RD-0001")
    projection = project(conn, "RD-0001")
    assert projection["calibration"] == "glm_only"
    assert projection["history_sample_count"] == 0
    assert projection["history_median_g"] is None
    assert projection["baseline_g"] == projection["target_g"]
    assert set(projection["alternative_grades"]) == {"fine", "medium", "coarse"}


def test_returned_material_books_one_net_consumption(conn):
    create_round(conn, "RD-0002")
    projection = project(conn, "RD-0002")
    restock(conn, "STORE-FINE", 5000)
    used = settle(conn, "RD-0002", projection["target_g"], 45)
    assert used == projection["target_g"] - 45
    assert_single_net_consumption(conn, "RD-0002", used)


def _build_witnessed_history(conn, count, issued, returned):
    for i in range(1, count + 1):
        ref = f"RD-H{i:04d}"
        create_round(conn, ref)
        project(conn, ref)
        restock(conn, "STORE-FINE", 6000)
        settle(conn, ref, issued, returned)


def test_forecast_after_history_tracks_median_within_eight_percent(conn):
    # Net consumption ~10% below the GLM estimate: e.g. 360 issued, 60 returned.
    create_round(conn, "RD-PROBE")
    raw = project(conn, "RD-PROBE")["target_g"]
    issued = round(raw * 0.95)
    returned = max(10, issued - round(raw * 0.86))

    _build_witnessed_history(conn, 3, issued, returned)

    create_round(conn, "RD-0004")
    calibrated = project(conn, "RD-0004")
    # Use the median the application itself computed from the same history.
    median_net = calibrated["history_median_g"]
    assert calibrated["calibration"] in {"history_median", "history_band"}
    assert calibrated["history_sample_count"] == 3
    assert abs(calibrated["target_g"] - median_net) / median_net <= 0.08 + 1e-9
    for value in calibrated["alternative_grades"].values():
        assert abs(value - median_net) / median_net <= 0.08 + 1e-9


def test_forecast_with_two_witnessed_rounds_still_glm_only(conn):
    create_round(conn, "RD-P01")
    raw = project(conn, "RD-P01")["target_g"]
    for i in range(2):
        ref = f"RD-H{i:03d}"
        create_round(conn, ref)
        project(conn, ref)
        restock(conn, "STORE-FINE", 6000)
        settle(conn, ref, raw, 50)

    create_round(conn, "RD-AFTER2")
    projection = project(conn, "RD-AFTER2")
    assert projection["calibration"] == "glm_only"
    assert projection["history_sample_count"] == 2


def test_finish_twice_without_key_still_books_one_net_consumption(conn):
    create_round(conn, "RD-0005")
    projection = project(conn, "RD-0005")
    restock(conn, "STORE-FINE", 5000)
    issue(conn, "RD-0005", projection["target_g"], "admin")
    form = FinishForm(after_left_mm=AFTER[0], after_center_mm=AFTER[1],
                      after_right_mm=AFTER[2], returned_g=40)
    expected = finish(conn, "RD-0005", form, "operator")["finish"]["used_g"]
    with pytest.raises(DomainError) as exc:
        finish(conn, "RD-0005", form, "operator")
    assert exc.value.status == 409
    assert_single_net_consumption(conn, "RD-0005", expected)


def test_history_is_scoped_to_section_and_store(conn):
    conn.execute(
        "INSERT INTO model_banks (code,map_sheet,section_width_mm,finish_limit_mm) "
        "VALUES ('BANK-M08','other sheet',230,1.8)"
    )
    create_round(conn, "RD-P02")
    raw = project(conn, "RD-P02")["target_g"]
    # History on a different section must not calibrate BANK-M07.
    for i in range(3):
        ref = f"RD-X{i:03d}"
        create_round(conn, ref, bank="BANK-M08")
        project(conn, ref)
        restock(conn, "STORE-FINE", 6000)
        settle(conn, ref, raw, 60)

    create_round(conn, "RD-OWN")
    projection = project(conn, "RD-OWN")
    assert projection["history_sample_count"] == 0
    assert projection["calibration"] == "glm_only"
