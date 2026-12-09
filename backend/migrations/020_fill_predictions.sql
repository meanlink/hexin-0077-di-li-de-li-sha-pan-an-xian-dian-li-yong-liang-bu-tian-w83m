CREATE TABLE model_fill_examples (
    ref text PRIMARY KEY,
    width_mm smallint NOT NULL CHECK (width_mm BETWEEN 100 AND 450),
    average_depth_mm numeric(5,2) NOT NULL CHECK (average_depth_mm BETWEEN 1 AND 20),
    grain_grade text NOT NULL CHECK (grain_grade IN ('fine','medium','coarse')),
    material_g int NOT NULL CHECK (material_g > 0)
);
CREATE TABLE fill_rounds (
    ref text PRIMARY KEY,
    bank_code text NOT NULL REFERENCES model_banks(code),
    store_code text NOT NULL REFERENCES grain_stores(code),
    before_left_mm numeric(5,2) NOT NULL CHECK (before_left_mm BETWEEN 1 AND 20),
    before_center_mm numeric(5,2) NOT NULL CHECK (before_center_mm BETWEEN 1 AND 20),
    before_right_mm numeric(5,2) NOT NULL CHECK (before_right_mm BETWEEN 1 AND 20),
    inspected_by text NOT NULL REFERENCES users(username)
);
CREATE TABLE fill_projections (
    round_ref text PRIMARY KEY REFERENCES fill_rounds(ref),
    target_g int NOT NULL CHECK (target_g > 0),
    training_count smallint NOT NULL CHECK (training_count >= 18),
    training_digest char(64) NOT NULL,
    alternative_grades jsonb NOT NULL
);
