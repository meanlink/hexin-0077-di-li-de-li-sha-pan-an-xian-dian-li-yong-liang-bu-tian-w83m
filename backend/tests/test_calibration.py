from domain.calibration import TOLERANCE, band, calibrate, clamp_to_band

ALTERNATIVES = {"fine": 400, "medium": 440, "coarse": 480}


def observation(used):
    return [{"used_g": used, "settled_at": None, "round_ref": f"R{i}"} for i in range(3)]


def test_below_minimum_history_keeps_raw_glm():
    result, audit = calibrate(ALTERNATIVES, "fine", observation(350)[:2])
    assert result == ALTERNATIVES
    assert audit == {
        "calibration": "glm_only",
        "sample_count": 2,
        "median_g": None,
        "band_low_g": None,
        "band_high_g": None,
        "baseline_g": 400,
    }


def test_forecast_inside_band_is_kept():
    result, audit = calibrate(ALTERNATIVES, "fine", observation(400))
    assert audit["calibration"] == "history_median"
    assert audit["median_g"] == 400
    assert audit["band_low_g"] <= result["fine"] <= audit["band_high_g"]


def test_forecast_over_ten_percent_high_is_pulled_into_band():
    # Net consumption is 350 g but the GLM forecast stays at 400 g (~14% high).
    result, audit = calibrate(ALTERNATIVES, "fine", observation(350))
    low, high = band(350)
    assert audit["calibration"] == "history_band"
    assert audit["baseline_g"] == 400
    assert result["fine"] == high == 378
    assert (result["fine"] - 350) / 350 <= TOLERANCE + 1e-9


def test_every_grade_lands_inside_the_median_band():
    result, audit = calibrate(ALTERNATIVES, "fine", observation(360))
    low, high = audit["band_low_g"], audit["band_high_g"]
    assert all(low <= value <= high for value in result.values())
    # Grade ordering from the raw model survives the shift.
    assert result["fine"] <= result["medium"] <= result["coarse"]


def test_low_forecast_is_lifted_to_lower_band_edge():
    result, audit = calibrate({"fine": 200, "medium": 240, "coarse": 280}, "fine",
                              observation(400))
    assert result["fine"] == audit["band_low_g"]
    assert (400 - result["fine"]) / 400 <= TOLERANCE + 1e-9


def test_band_covers_tolerance_with_integer_grams():
    assert band(350) == (322, 378)
    assert clamp_to_band(999, 322, 378) == 378
    assert clamp_to_band(10, 322, 378) == 322


def test_median_of_twenty_observations():
    # Twenty net values with a known median: 340..359 -> median 349.5.
    observations = [{"used_g": 340 + i, "settled_at": None, "round_ref": f"R{i}"}
                    for i in range(20)]
    result, audit = calibrate(ALTERNATIVES, "fine", observations)
    assert audit["sample_count"] == 20
    assert audit["median_g"] in (349, 350)
    low, high = band(349.5)
    assert low <= result["fine"] <= high
