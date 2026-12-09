from hashlib import sha256
import json

from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain import fitting
from domain.calibration import calibrate, history
from domain.inventory import bank, store
from domain.surveys import lookup, raw_depths
from domain.training import library


def prediction(conn, ref):
    row = conn.execute("SELECT * FROM fill_projections WHERE round_ref=%s", (ref,)).fetchone()
    if row is None:
        raise DomainError(404, "No infill material prediction for this survey")
    return row


def _training_digest(data):
    return sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def estimate(conn, ref):
    row = lookup(conn, ref, lock=True)
    existing = conn.execute("SELECT * FROM fill_projections WHERE round_ref=%s", (ref,)).fetchone()
    if existing:
        return existing
    shoreline = bank(conn, row["bank_code"])
    bin_state = store(conn, row["store_code"])
    data = library(conn)
    width = shoreline["section_width_mm"]
    depth = sum(raw_depths(row)) / 3
    fitting.validate(data, width, depth)

    training_digest = _training_digest(data)
    model = fitting.model_for(data, training_digest)
    raw = fitting.raw_alternatives(model, width, depth)

    # Witnessed net consumption of the same section and granule grade.
    observations = history(conn, row["bank_code"], row["store_code"])
    alternatives, audit = calibrate(raw, bin_state["grain_grade"], observations)
    target_g = alternatives[bin_state["grain_grade"]]

    return conn.execute(
        """INSERT INTO fill_projections
           (round_ref,target_g,training_count,training_digest,alternative_grades,
            history_sample_count,history_median_g,calibration,baseline_g)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (ref, target_g, len(data), training_digest, Jsonb(alternatives),
         audit["sample_count"], audit["median_g"],
         audit["calibration"], audit["baseline_g"]),
    ).fetchone()
