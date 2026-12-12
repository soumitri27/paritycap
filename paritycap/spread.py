"""Parameter-uncertainty Monte Carlo, Weibull fit and series-system B10."""
import numpy as np
from scipy.optimize import brentq
from scipy.stats import weibull_min

from . import lifetime as life

FIXED = ("k",)  # parameters that are class factors, not fitted numbers


def compress(swing, mean, count, heating, swing_bin=0.5, mean_bin=2.0, log_heating_bin=0.25):
    """Merge near-identical cycles; each bin keeps its count-weighted mean values."""
    keep = (swing > 0) & (count > 0)
    swing, mean, count, heating = (a[keep] for a in (swing, mean, count, heating))
    keys = np.stack([np.round(swing / swing_bin), np.round(mean / mean_bin),
                     np.round(np.log(np.maximum(heating, 1e-3)) / log_heating_bin)], axis=1)
    _, group = np.unique(keys, axis=0, return_inverse=True)
    group = group.ravel()
    total = np.bincount(group, weights=count)
    mean_of = lambda x: np.bincount(group, weights=count * x) / total
    return mean_of(swing), mean_of(mean), total, mean_of(heating)


def sample_damage(model, swing, mean, count, heating, samples=10_000, sigma=0.05 / 3, seed=1, chunk=500):
    """Damage for each draw: every model constant and every stress scaled by 1 + sigma x normal.

    The default reads the published "5 % variation" as three standard deviations: of the three readings
    tried, only this one comes near the B10 and B1 of Sangwongwanich et al. 2018 (checked with the aspect
    ratio that reproduces their point estimate).

    The same seed gives the same draws, so sites are compared sample by sample.
    """
    base = life.MODELS[model][1]
    names = [n for n in base if n not in FIXED]
    z = np.random.default_rng(seed).standard_normal((samples, len(names) + 3))
    result = np.zeros(samples)
    if len(count) == 0:
        return result
    for start in range(0, samples, chunk):
        factor = 1 + sigma * z[start:start + chunk]
        params = dict(base)
        for i, name in enumerate(names):
            params[name] = base[name] * factor[:, i:i + 1]
        log_n = life.log_cycles_to_failure(
            model, swing * factor[:, -3:-2], mean * factor[:, -2:-1], heating * factor[:, -1:], params)
        result[start:start + chunk] = np.sum(count * np.exp(-log_n), axis=1)
    return result


def weibull(lifetimes):
    """Two-parameter Weibull fit: (shape, scale)."""
    shape, _, scale = weibull_min.fit(lifetimes, floc=0)
    return float(shape), float(scale)


def bx(shape, scale, fraction=0.10):
    """Time by which this fraction has failed."""
    return scale * (-np.log1p(-fraction)) ** (1 / shape)


def series_bx(parts, fraction=0.10):
    """B_x of a series system; parts are (shape, scale, how many)."""
    hazard = lambda t: sum(n * (t / scale) ** shape for shape, scale, n in parts) + np.log1p(-fraction)
    high = min(bx(shape, scale, fraction) for shape, scale, _ in parts)
    return float(brentq(hazard, high * 1e-6, high))
