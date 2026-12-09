from hashlib import sha256
import json

from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.fitting import fit
from domain.inventory import bank, store
from domain.surveys import lookup, raw_depths
from domain.training import library


def prediction(conn, ref):
    row = conn.execute("SELECT * FROM fill_projections WHERE round_ref=%s", (ref,)).fetchone()
    if row is None:
        raise DomainError(404, "No infill material prediction for this survey")
    return row


def estimate(conn, ref):
    row = lookup(conn, ref, lock=True)
    existing = conn.execute("SELECT * FROM fill_projections WHERE round_ref=%s", (ref,)).fetchone()
    if existing:
        return existing
    shoreline = bank(conn, row["bank_code"])
    bin_state = store(conn, row["store_code"])
    data = library(conn)
    quantity, alternatives = fit(data, shoreline["section_width_mm"], sum(raw_depths(row)) / 3, bin_state["grain_grade"])
    digest = sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()
    return conn.execute(
        """INSERT INTO fill_projections (round_ref,target_g,training_count,training_digest,alternative_grades)
           VALUES (%s,%s,%s,%s,%s) RETURNING *""",
        (ref, quantity, len(data), digest, Jsonb(alternatives)),
    ).fetchone()
