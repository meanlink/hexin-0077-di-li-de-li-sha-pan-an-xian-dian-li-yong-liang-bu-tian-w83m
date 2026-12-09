"""Performance acceptance: 800 consecutive predictions.

Runs against the DATABASE_URL configured in the environment (use a dedicated
benchmark database). It builds 20 witnessed rounds of history so that every
prediction exercises median calibration, then times 800 back-to-back
``estimate`` calls on fresh rounds and verifies:

* the 95th percentile latency is below 700 ms;
* every calibrated target stays within 8% of the median net consumption.

Usage:
    python -m scripts.benchmark_predictions
"""
import statistics
import time
from decimal import Decimal

from core.bootstrap import migrate
from core.db import transaction
from domain.finishes import FinishForm, finish, witness
from domain.movements import issue
from domain.projections import estimate
from domain.seed import seed
from domain.surveys import SurveyForm, capture

ROUNDS = 800
HISTORY_ROUNDS = 20
BUDGET_MS = 700.0
DEPTHS = {"before_left_mm": Decimal("6.00"), "before_center_mm": Decimal("8.00"),
          "before_right_mm": Decimal("7.00")}
AFTER = (Decimal("1.10"), Decimal("1.40"), Decimal("1.20"))


def reset(conn):
    for table in (
        "granule_movements", "fill_finishes", "idempotent_requests", "fill_projections",
        "fill_rounds", "model_fill_examples", "grain_stores", "model_banks", "jobs",
        "audit_events", "users",
    ):
        conn.execute(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE")
    conn.execute("INSERT INTO users(username,password,role) VALUES "
                 "('admin','x','admin'),('operator','x','operator')")
    seed(conn)
    # Keep enough stock for hundreds of full settle cycles.
    conn.execute("UPDATE grain_stores SET available_g=available_g+1000000")


def new_round(conn, ref):
    capture(conn, SurveyForm(
        ref=ref, bank_code="BANK-M07", store_code="STORE-FINE", **DEPTHS,
    ), "operator")


def settle_round(conn, ref, returned):
    projection = estimate(conn, ref)
    issue(conn, ref, projection["target_g"], "admin")
    finish(conn, ref, FinishForm(
        after_left_mm=AFTER[0], after_center_mm=AFTER[1],
        after_right_mm=AFTER[2], returned_g=returned), "operator")
    witness(conn, ref, "admin")
    return projection["target_g"] - returned


def percentile(values, pct):
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round(pct / 100 * len(ordered)) - 1))
    return ordered[index]


def main():
    migrate()
    with transaction() as conn:
        reset(conn)
        # Warm the model cache on one throwaway prediction.
        new_round(conn, "RD-WARM")
        estimate(conn, "RD-WARM")

        # Witnessed history with net consumption ~10% below the raw forecast.
        net_values = []
        for i in range(HISTORY_ROUNDS):
            ref = f"RD-HIST{i:04d}"
            new_round(conn, ref)
            net_values.append(settle_round(conn, ref, 45))
        median_net = statistics.median(net_values)

        latencies_ms, deviations = [], []
        for i in range(ROUNDS):
            ref = f"RD-BENCH{i:04d}"
            new_round(conn, ref)
            start = time.perf_counter()
            projection = estimate(conn, ref)
            latencies_ms.append((time.perf_counter() - start) * 1000.0)
            deviation = abs(projection["target_g"] - median_net) / median_net
            deviations.append(deviation)

    p50 = percentile(latencies_ms, 50)
    p95 = percentile(latencies_ms, 95)
    p99 = percentile(latencies_ms, 99)
    within_band = sum(d <= 0.08 + 1e-9 for d in deviations)
    print(f"rounds={ROUNDS} history={HISTORY_ROUNDS} median_net_g={median_net}")
    print(f"latency ms: p50={p50:.2f} p95={p95:.2f} p99={p99:.2f} max={max(latencies_ms):.2f}")
    print(f"targets within +/-8% of median: {within_band}/{ROUNDS}")
    assert p95 < BUDGET_MS, f"p95 {p95:.2f} ms exceeds {BUDGET_MS} ms budget"
    assert within_band == ROUNDS, "some forecasts escaped the median tolerance band"
    print("BENCHMARK OK")


if __name__ == "__main__":
    main()
