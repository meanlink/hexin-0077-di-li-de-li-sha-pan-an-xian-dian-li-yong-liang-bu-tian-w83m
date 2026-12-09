CREATE TABLE granule_movements (
    round_ref text NOT NULL REFERENCES fill_projections(round_ref),
    kind text NOT NULL CHECK (kind IN ('issue','return')),
    quantity_g int NOT NULL CHECK (quantity_g >= 0),
    balance_g int NOT NULL CHECK (balance_g >= 0),
    actor text NOT NULL REFERENCES users(username),
    PRIMARY KEY (round_ref,kind),
    CHECK (kind='return' OR quantity_g > 0)
);
CREATE TABLE fill_finishes (
    round_ref text PRIMARY KEY REFERENCES fill_projections(round_ref),
    after_left_mm numeric(5,2) NOT NULL CHECK (after_left_mm BETWEEN 0 AND 20),
    after_center_mm numeric(5,2) NOT NULL CHECK (after_center_mm BETWEEN 0 AND 20),
    after_right_mm numeric(5,2) NOT NULL CHECK (after_right_mm BETWEEN 0 AND 20),
    used_g int NOT NULL CHECK (used_g > 0),
    condition text NOT NULL CHECK (condition IN ('level','residual_trough')),
    checked_by text NOT NULL REFERENCES users(username),
    witnessed_by text REFERENCES users(username)
);
