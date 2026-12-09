CREATE TABLE model_banks (
    code text PRIMARY KEY,
    map_sheet text NOT NULL,
    section_width_mm smallint NOT NULL CHECK (section_width_mm BETWEEN 100 AND 450),
    finish_limit_mm numeric(5,2) NOT NULL CHECK (finish_limit_mm BETWEEN 0.5 AND 6)
);
CREATE TABLE grain_stores (
    code text PRIMARY KEY,
    grain_grade text NOT NULL CHECK (grain_grade IN ('fine','medium','coarse')),
    available_g int NOT NULL CHECK (available_g >= 0),
    control_reserve_g int NOT NULL CHECK (control_reserve_g > 0),
    CHECK (available_g >= control_reserve_g)
);
