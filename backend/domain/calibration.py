"""Calibrate Gamma GLM forecasts with net consumption from settled rounds.

The raw model is trained once per training-library version and cached in the
process. When at least three rounds of the same section and granule grade have
been independently witnessed, their actual net consumption (issued dose minus
returned material) is used to recalibrate the forecast: every returned target,
including the alternative grades, stays within 8% of the median net
consumption expressed in whole grams.
"""
from math import ceil, floor
from statistics import median

# "近二十次" witnessed net-consumption observations per section/grade.
HISTORY_LIMIT = 20
# Fewer than three settled observations would make the median unstable.
MIN_HISTORY = 3
# Acceptance band around the median net consumption.
TOLERANCE = 0.08


def history(conn, bank_code, store_code, limit=HISTORY_LIMIT):
    """Latest witnessed net-consumption values for one section and grade."""
    return conn.execute(
        """
        SELECT f.used_g, f.settled_at, f.round_ref
        FROM fill_finishes AS f
        JOIN fill_rounds AS r ON r.ref = f.round_ref
        WHERE r.bank_code = %s AND r.store_code = %s AND f.witnessed_by IS NOT NULL
        ORDER BY f.settled_at DESC, f.round_ref DESC
        LIMIT %s
        """,
        (bank_code, store_code, limit),
    ).fetchall()


def band(center):
    """Whole-gram [low, high] window whose actual deviation never exceeds 8%.

    The upper edge is rounded down and the lower edge up, so every integer in
    the window satisfies |value - center| / center <= TOLERANCE exactly.
    """
    return ceil(center * (1 - TOLERANCE)), floor(center * (1 + TOLERANCE))


def clamp_to_band(value, low, high):
    return max(low, min(high, max(1, ceil(value))))


def calibrate(alternatives, grade, observations):
    """Return per-grade calibrated targets plus an audit descriptor.

    ``alternatives`` maps grade -> raw GLM grams for the current geometry.
    With enough witnessed history, the target grade is pulled toward the
    median net consumption and every grade is clamped into the same +/-8%
    band, preserving the raw model's relative grade ordering.
    """
    if len(observations) < MIN_HISTORY:
        return dict(alternatives), {
            "calibration": "glm_only",
            "sample_count": len(observations),
            "median_g": None,
            "band_low_g": None,
            "band_high_g": None,
            "baseline_g": alternatives[grade],
        }

    net_values = [row["used_g"] for row in observations]
    center = float(median(net_values))
    low, high = band(center)
    raw_target = float(alternatives[grade])
    target = clamp_to_band(raw_target, low, high)
    calibration = "history_median" if low <= raw_target <= high else "history_band"

    # Apply the same multiplicative shift to every grade, then keep the raw
    # model's grade ordering visible with a one-gram spacing that still fits
    # inside the tolerance band.
    shift = target / max(raw_target, 1.0)
    calibrated = {}
    ordered = sorted(alternatives.items(), key=lambda item: float(item[1]))
    previous = None
    for label, raw_value in ordered:
        if label == grade:
            value = target
        else:
            value = clamp_to_band(float(raw_value) * shift, low, high)
        if previous is not None and value <= previous:
            value = min(high, previous + 1)
        calibrated[label] = value
        previous = value

    return calibrated, {
        "calibration": calibration,
        "sample_count": len(observations),
        "median_g": round(center),
        "band_low_g": low,
        "band_high_g": high,
        "baseline_g": ceil(raw_target),
    }
