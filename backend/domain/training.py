from itertools import product
from random import Random

GRADES = ("fine", "medium", "coarse")


def samples():
    rng = Random(770042)
    for i, (width, depth, grade) in enumerate(product((100, 160, 230, 310, 450), (2, 5, 8, 12, 17), GRADES), 1):
        typical = 220 + 1.35 * width + 23 * depth + GRADES.index(grade) * 48
        yield f"CAL-{i:03d}", width, depth, grade, round(typical + rng.uniform(-25, 25))


def library(conn):
    return conn.execute("SELECT * FROM model_fill_examples ORDER BY ref LIMIT 240").fetchall()
