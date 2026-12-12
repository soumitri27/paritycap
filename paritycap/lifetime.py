"""Power-cycling lifetime: two published models, rainflow counting and Miner's rule.

Model A ("danfoss2024"): Semikron Danfoss AN 21-001 rev. 02, copper-baseplate constants, with the low-swing
extension fitted to inverter tests. Its cycle numbers are for 15 % failures.
Model B ("skim63"): the form tabulated by Sangwongwanich et al., IEEE TPEL 2018, Table III.
Temperatures are junction means in degC, swings in K, heating times in s.
"""
import numpy as np
import rainflow

DANFOSS = dict(a0=2.9e9, a1=60.0, t0=40.0, lam=17.0, alpha=-4.3, ea=4.50e-20, c=1.0, gamma=-0.75, k=1.0)
# ar is the bond-wire aspect ratio: 0.31 is a choice inside the model's stated 0.19 to 0.42, not a printed value
SKIM63 = dict(a=3.4368e14, alpha=-4.923, b1=-9.012e-3, b0=1.942, c=1.434, gamma=-1.208, fd=0.6204,
              ea=0.06606, ar=0.31)
DIODE_FACTOR = {"danfoss2024": 0.65, "skim63": 1.0}  # AN 21-001 thickness factor for its CAL diodes


def _log_danfoss(swing, mean, heating, p):
    kelvin = mean + 273.15
    heating = np.maximum(heating, 0.04)  # the note expects no further gain below 40 ms
    beta = np.exp(-(swing - p["t0"]) / p["lam"])
    return (np.log(p["a0"]) + beta * np.log(p["a1"]) + (p["alpha"] - beta) * np.log(swing)
            + p["ea"] / (1.38e-23 * kelvin)
            + np.log((p["c"] + heating ** p["gamma"]) / (p["c"] + 2.0 ** p["gamma"])) + np.log(p["k"]))


def _log_skim63(swing, mean, heating, p):
    kelvin = mean + 273.15
    return (np.log(p["a"]) + p["alpha"] * np.log(swing) + (p["b1"] * swing + p["b0"]) * np.log(p["ar"])
            + np.log((p["c"] + heating ** p["gamma"]) / (p["c"] + 1)) + p["ea"] / (8.6173324e-5 * kelvin)
            + np.log(p["fd"]))


MODELS = {"danfoss2024": (_log_danfoss, DANFOSS), "skim63": (_log_skim63, SKIM63)}


def log_cycles_to_failure(model, swing, mean, heating, params=None):
    """Natural log of cycles to failure; infinite where there is no swing."""
    function, default = MODELS[model]
    swing = np.asarray(swing, dtype=float)
    safe = np.where(swing > 0, swing, 1.0)
    with np.errstate(over="ignore"):
        value = function(safe, np.asarray(mean, dtype=float), np.asarray(heating, dtype=float), params or default)
    return np.where(swing > 0, value, np.inf)


def danfoss2024(swing, mean, heating, params=None):
    with np.errstate(over="ignore"):
        return np.exp(log_cycles_to_failure("danfoss2024", swing, mean, heating, params))[()]


def skim63(swing, mean, heating, params=None):
    with np.errstate(over="ignore"):
        return np.exp(log_cycles_to_failure("skim63", swing, mean, heating, params))[()]


def cycles(temperature, step_s):
    """Rainflow cycles of a temperature series: swing, mean, count and time between the two extremes."""
    found = np.array([(r, m, c, (j - i) * step_s) for r, m, c, i, j in rainflow.extract_cycles(temperature)])
    if found.size == 0:
        return (np.empty(0),) * 4
    return found[:, 0], found[:, 1], found[:, 2], found[:, 3]


def damage(model, swing, mean, count, heating, params=None):
    """Miner's sum of count / cycles to failure."""
    return float(np.sum(count * np.exp(-log_cycles_to_failure(model, swing, mean, heating, params))))
