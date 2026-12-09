"""Gamma GLM with a log link and categorical particle grade.

The fitted model is cached per training-library digest: the 75 synthetic
examples change only when the library changes, so eight hundred consecutive
predictions reuse one fitted estimator instead of refitting sklearn each time.
"""
import threading
from math import ceil

from sklearn.linear_model import GammaRegressor

from core.errors import DomainError
from domain.training import GRADES

_cache = {}
_cache_lock = threading.Lock()


def encode(width, depth, grade):
    return [(float(width) - 250) / 100, (float(depth) - 8) / 6,
            int(grade == "medium"), int(grade == "coarse")]


def validate(training, width, depth):
    dimensions = [([row["width_mm"] for row in training], width),
                  ([row["average_depth_mm"] for row in training], depth)]
    if len(training) < 18 or {r["grain_grade"] for r in training} != set(GRADES):
        raise DomainError(409, "Gamma model needs at least 18 positive examples in all particle grades")
    if any(not min(samples) <= target <= max(samples) for samples, target in dimensions):
        raise DomainError(409, "Measured bank geometry lies outside the trial dimensions")


def _fit_model(training):
    features = [encode(r["width_mm"], r["average_depth_mm"], r["grain_grade"]) for r in training]
    return GammaRegressor(alpha=0.01, max_iter=300).fit(features, [r["material_g"] for r in training])


def model_for(training, digest):
    """Return a cached fitted Gamma model for a training-library digest."""
    with _cache_lock:
        model = _cache.get(digest)
        if model is None:
            model = _fit_model(training)
            _cache.clear()
            _cache[digest] = model
        return model


def raw_alternatives(model, width, depth):
    """Whole-gram GLM forecasts for the three particle grades."""
    forecasts = model.predict([encode(width, depth, candidate) for candidate in GRADES])
    return {label: ceil(value) for label, value in zip(GRADES, forecasts)}
