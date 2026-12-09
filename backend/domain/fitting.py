"""Gamma GLM with a log link and categorical particle grade."""
from math import ceil

from sklearn.linear_model import GammaRegressor

from core.errors import DomainError
from domain.training import GRADES


def encode(width, depth, grade):
    return [(float(width) - 250) / 100, (float(depth) - 8) / 6,
            int(grade == "medium"), int(grade == "coarse")]


def fit(training, width, depth, grade):
    dimensions = [([row["width_mm"] for row in training], width),
                  ([row["average_depth_mm"] for row in training], depth)]
    if len(training) < 18 or {r["grain_grade"] for r in training} != set(GRADES):
        raise DomainError(409, "Gamma model needs at least 18 positive examples in all particle grades")
    if any(not min(samples) <= target <= max(samples) for samples, target in dimensions):
        raise DomainError(409, "Measured bank geometry lies outside the trial dimensions")
    features = [encode(r["width_mm"], r["average_depth_mm"], r["grain_grade"]) for r in training]
    model = GammaRegressor(alpha=0.01, max_iter=300).fit(features, [r["material_g"] for r in training])
    forecasts = model.predict([encode(width, depth, candidate) for candidate in GRADES])
    alternatives = {label: ceil(value) for label, value in zip(GRADES, forecasts)}
    return alternatives[grade], alternatives
