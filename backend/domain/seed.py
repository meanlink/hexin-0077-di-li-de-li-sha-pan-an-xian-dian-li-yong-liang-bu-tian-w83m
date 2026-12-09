from domain.training import samples


def seed(conn):
    conn.execute(
        """INSERT INTO model_banks (code,map_sheet,section_width_mm,finish_limit_mm)
           VALUES ('BANK-M07','Riverside lesson replica',230,1.8) ON CONFLICT (code) DO NOTHING""",
    )
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO grain_stores (code,grain_grade,available_g,control_reserve_g)
               VALUES (%s,%s,%s,%s) ON CONFLICT (code) DO NOTHING""",
            [("STORE-FINE", "fine", 1000, 220), ("STORE-COARSE", "coarse", 1400, 300)],
        )
        cursor.executemany(
            """INSERT INTO model_fill_examples (ref,width_mm,average_depth_mm,grain_grade,material_g)
               VALUES (%s,%s,%s,%s,%s) ON CONFLICT (ref) DO NOTHING""", list(samples()),
        )
