"""Nine Indian sites against a temperate reference: wear, B10 and the parity cap.

The wear ratio is how much faster the worse of the two dies (IGBT or diode) ages than at the reference.
The parity cap is the largest AC power limit at which that ratio is not above one.
"""
import numpy as np
import pandas as pd

from . import inverter as inv
from . import lifetime as life
from . import spread, weather

SITES = {  # name: latitude, longitude, climate type in ECBC 2017 Table 11-1
    "Jaisalmer": (26.92, 70.91, "Hot and dry"),
    "Ahmedabad": (23.02, 72.57, "Hot and dry"),
    "Chennai": (13.08, 80.27, "Warm and humid"),
    "Mumbai": (19.08, 72.88, "Warm and humid"),
    "New Delhi": (28.61, 77.21, "Composite"),
    "Hyderabad": (17.39, 78.49, "Composite"),
    "Bengaluru": (12.97, 77.59, "Temperate"),
    "Leh": (34.15, 77.58, "Cold"),
    "Shillong": (25.57, 91.88, "Cold"),
}
REFERENCE = "Bengaluru"
DEVICES = ("igbt", "diode")
HOURS_PER_YEAR = 8766.0


def site_inputs(name, latitude, longitude, inverter, directory="data"):
    """Hourly DC power (W) and air temperature (degC) for one site."""
    hours = weather.cached(name, latitude, longitude, directory)
    return inv.array_power(hours, latitude, longitude, inverter), hours["temp_air"].to_numpy()


def thermal_cycles(dc, t_air, inverter, device, cap=1.0, step_s=3600.0):
    """For each die, (slow cycles, grid-frequency cycles), each as (swing, mean, count, heating time)."""
    p_ac = inv.ac_power(dc, inverter, cap)
    on = p_ac > 0
    found = {}
    for name, junction, swing in zip(DEVICES, inv.junction_temperatures(p_ac, t_air, inverter, device),
                                     inv.ripple(p_ac, inverter, device)):
        fast = (swing[on], junction[on], np.full(on.sum(), step_s * inverter.f_grid),
                np.full(on.sum(), 0.5 / inverter.f_grid))
        found[name] = (life.cycles(junction, step_s), fast)
    return found


def _thickness(model, name):
    return life.DIODE_FACTOR[model] if name == "diode" else 1.0


def yearly_damage(model, found, years):
    """Miner damage per year of each die."""
    return {name: sum(life.damage(model, *part) for part in parts) / _thickness(model, name) / years
            for name, parts in found.items()}


def wear_ratio(damage, reference):
    return max(damage[name] / reference[name] for name in DEVICES)


def parity_cap(model, dc, t_air, reference, inverter, device, years, floor=0.05, tolerance=0.002, step_s=3600.0):
    """Largest cap (fraction of rating) with wear ratio <= 1, or None if even the floor is above it."""
    def fits(cap):
        found = thermal_cycles(dc, t_air, inverter, device, cap, step_s)
        return wear_ratio(yearly_damage(model, found, years), reference) <= 1

    if fits(1.0):
        return 1.0
    if not fits(floor):
        return None
    low, high = floor, 1.0
    while high - low > tolerance:
        middle = (low + high) / 2
        low, high = (middle, high) if fits(middle) else (low, middle)
    return low


def energy_kwh(dc, inverter, cap, years):
    """AC energy per year from hourly DC power."""
    return float(inv.ac_power(dc, inverter, cap).sum()) / 1000 / years


def damage_samples(model, found, years, samples=10_000):
    """Monte Carlo draws of yearly damage for each die."""
    drawn = {}
    for name, parts in found.items():
        merged = spread.compress(*(np.concatenate(column) for column in zip(*parts)))
        drawn[name] = spread.sample_damage(model, *merged, samples=samples) / _thickness(model, name) / years
    return drawn


def b10_years(drawn, switches):
    """B10 of one IGBT, and of the string of `switches` IGBTs and as many diodes."""
    fitted = {name: spread.weibull(1 / damage) for name, damage in drawn.items()}
    return spread.bx(*fitted["igbt"]), spread.series_bx([(*fitted[name], switches) for name in DEVICES])


def analyse(model, inverter=None, device=None, sites=None, reference=REFERENCE, samples=10_000,
            directory="data"):
    """One row per site for one lifetime model."""
    inverter, device, sites = inverter or inv.Inverter(), device or inv.Device(), sites or SITES
    inputs = {name: site_inputs(name, sites[name][0], sites[name][1], inverter, directory) for name in sites}

    def evaluate(name):
        dc, t_air = inputs[name]
        years = len(dc) / HOURS_PER_YEAR
        found = thermal_cycles(dc, t_air, inverter, device)
        return dc, t_air, years, found, yearly_damage(model, found, years), damage_samples(model, found, years, samples)

    *_, base_damage, base_drawn = evaluate(reference)
    rows = []
    for name in sites:
        dc, t_air, years, found, damage, drawn = evaluate(name)
        junction = inv.junction_temperatures(inv.ac_power(dc, inverter), t_air, inverter, device)[0]
        days = junction[18:18 + 24 * ((len(junction) - 18) // 24)].reshape(-1, 24)  # 18 UTC is 23:30 in India
        cap = parity_cap(model, dc, t_air, base_damage, inverter, device, years)
        energy = energy_kwh(dc, inverter, 1.0, years)
        paired = np.max([drawn[n] / base_drawn[n] for n in DEVICES], axis=0)
        single, system = b10_years(drawn, inverter.switches)
        rows.append({
            "site": name, "climate": sites[name][2], "model": model,
            "air_mean_c": t_air.mean(), "junction_max_c": junction.max(),
            "daily_swing_k": (days.max(axis=1) - days.min(axis=1)).mean(), "energy_kwh": energy,
            "wear_ratio": wear_ratio(damage, base_damage),
            "wear_ratio_p5": np.percentile(paired, 5), "wear_ratio_p95": np.percentile(paired, 95),
            "grid_cycle_share": life.damage(model, *found["igbt"][1]) / years / damage["igbt"],
            "b10_igbt_years": single, "b10_system_years": system,
            "parity_cap": cap,
            "energy_lost": None if cap is None else 1 - energy_kwh(dc, inverter, cap, years) / energy,
        })
    return pd.DataFrame(rows)
