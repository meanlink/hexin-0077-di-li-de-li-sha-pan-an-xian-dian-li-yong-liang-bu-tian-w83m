-- Post-fill calibration evidence: every projection records the witnessed
-- history it was anchored to, so the <=8% tolerance can be audited later.
ALTER TABLE fill_projections ADD COLUMN history_sample_count int NOT NULL DEFAULT 0;
ALTER TABLE fill_projections ADD COLUMN history_median_g int;
ALTER TABLE fill_projections ADD COLUMN calibration text NOT NULL DEFAULT 'glm_only'
    CHECK (calibration IN ('glm_only','history_median','history_band'));
ALTER TABLE fill_projections ADD COLUMN baseline_g int;

-- When the round was settled, so "the latest twenty fills" is well defined.
ALTER TABLE fill_finishes ADD COLUMN settled_at timestamptz NOT NULL DEFAULT now();

-- Same section (bank) and granule grade (store) lookup for calibration.
CREATE INDEX fill_rounds_calibration_idx
    ON fill_rounds (bank_code, store_code);
CREATE INDEX fill_finishes_witnessed_idx
    ON fill_finishes (settled_at DESC) INCLUDE (used_g)
    WHERE witnessed_by IS NOT NULL;

-- Idempotent write requests: a retried submit carrying the same client key
-- replays the stored response instead of booking a second issue/finish/net
-- consumption. The row is claimed and fulfilled inside one business
-- transaction, so a crash or a failed attempt leaves nothing behind.
CREATE TABLE idempotent_requests (
    idempotency_key text NOT NULL,
    actor text NOT NULL REFERENCES users(username),
    request_path text NOT NULL,
    response_status smallint,
    response_body jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (actor, idempotency_key)
);
