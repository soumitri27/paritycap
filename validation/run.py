"""Checks against published numbers and brute force, and how much the results depend on the assumptions.

Run from the repository root:  python validation/run.py
Writes validation/results.md.
"""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from paritycap import inverter as inv  # noqa: E402
from paritycap import lifetime as life  # noqa: E402
from paritycap import spread, study  # noqa: E402
from tests.test_inverter import switch_level_losses  # noqa: E402

PER_YEAR = 365 * 24 * 3600 * 50
# Annual mean air temperature from India Meteorological Department station normals, as tabulated in the
# Wikipedia climate box of each place (read 12 December 2026). Where the box has no annual or monthly means
# (New Delhi, Leh, Shillong) it is the mean of the annual high and low. Leh's normals are 1951 to 2020, the
# others 1991 to 2020.
NORMALS = {"Jaisalmer": 27.5, "Ahmedabad": 27.8, "Chennai": 29.1, "Mumbai": 27.7, "New Delhi": 25.3,
           "Hyderabad": 27.0, "Bengaluru": 24.6, "Leh": 8.4, "Shillong": 17.1}
LINES = []


def say(text=""):
    print(text)
    LINES.append(text)


def table(header, rows):
    say("| " + " | ".join(header) + " |")
    say("|" + "---|" * len(header))
    for row in rows:
        say("| " + " | ".join(row) + " |")
    say()


def yearly_skim63(ar, swing, mean):
    return PER_YEAR / life.skim63(swing, mean, 0.01, dict(life.SKIM63, ar=ar))


def evaluate(model, inputs, inverter=None, device=None, step_s=3600.0):
    """(wear ratio, parity cap, share of yearly energy the cap costs) of every site for the given series."""
    inverter, device = inverter or inv.Inverter(), device or inv.Device()
    years = {n: len(dc) * step_s / 3600 / study.HOURS_PER_YEAR for n, (dc, _) in inputs.items()}
    damage = {n: study.yearly_damage(model, study.thermal_cycles(*inputs[n], inverter, device, step_s=step_s),
                                     years[n]) for n in inputs}
    reference = damage[study.REFERENCE]
    result = {}
    for n, (dc, air) in inputs.items():
        cap = study.parity_cap(model, dc, air, reference, inverter, device, years[n], step_s=step_s)
        lost = None if cap is None else 1 - (study.energy_kwh(dc, inverter, cap, years[n])
                                             / study.energy_kwh(dc, inverter, 1.0, years[n]))
        result[n] = (study.wear_ratio(damage[n], reference), cap, lost)
    return result


def split_hours(dc, air, delta=0.5):
    """Each hour becomes a sunnier and a cloudier half hour with the same mean DC power."""
    return np.column_stack([dc * (1 + delta), dc * (1 - delta)]).ravel(), np.repeat(air, 2)


def percent(cap):
    return "none" if cap is None else "no cap" if cap >= 1 else f"{cap:.0%}"


say("# Validation results")
say()
say("Produced by `python validation/run.py`. The pass rules of V1, V2, V3 and V5 were written into the design "
    "before the code.")
say()

say("## V1. Danfoss model against the application note's two examples")
rows = []
for low, high, published in ((40, 100, 880e3), (90, 150, 260e3)):
    got = float(life.danfoss2024(high - low, (high + low) / 2, 2.0))
    rows.append([f"{low} to {high} degC", f"{published:,.0f}", f"{got:,.0f}", f"{got / published - 1:+.1%}",
                 "pass" if abs(got / published - 1) <= 0.02 else "FAIL"])
table(["junction cycle", "note", "this code", "difference", "within 2 %"], rows)

say("## V2. SKiM63 model against Sangwongwanich et al. 2018, Table IV")
ar = brentq(lambda a: yearly_skim63(a, 5.69, 13.45) - 0.0073, 0.005, 1.0)
arizona = yearly_skim63(ar, 7.67, 31.55)
say(f"The paper does not print the bond-wire aspect ratio. Solving it from their Denmark row (yearly damage "
    f"0.0073) gives {ar:.3f}; with that, the Arizona row is {arizona:.4f} against a published 0.0356 "
    f"({arizona / 0.0356 - 1:+.1%}, {'pass' if abs(arizona / 0.0356 - 1) <= 0.05 else 'FAIL'}).")
say()
say(f"Caveat: {ar:.3f} is outside the model's stated range (0.19 to 0.42). With the 0.31 this tool uses, the "
    f"same Denmark row gives {yearly_skim63(0.31, 5.69, 13.45):.5f}, "
    f"{0.0073 / yearly_skim63(0.31, 5.69, 13.45):.0f} times less damage than published. The tool does not "
    "reproduce that paper's absolute lifetimes; V8 shows what the choice does to the ratios.")
say()

say("## V3. Series-system rule against the paper's four-device B10 (Table V)")
rows = []
for label, b10, b1, system in (("Denmark, degradation", 91, 52, 66), ("Denmark, none", 74, 42, 53),
                               ("Arizona, degradation", 18, 10, 13), ("Arizona, none", 8, 5, 6)):
    shape = np.log(np.log(0.9) / np.log(0.99)) / np.log(b10 / b1)
    got = spread.series_bx([(shape, b10 / (-np.log(0.9)) ** (1 / shape), 4)])
    rows.append([label, str(system), f"{got:.1f}", "pass" if abs(got - system) <= 1 else "FAIL"])
table(["case", "published", "this code", "within 1 year"], rows)

say("## V4. What the paper's \"5 % variation\" means")
paper = dict(life.SKIM63, ar=ar)
saved = life.MODELS["skim63"]
life.MODELS["skim63"] = (saved[0], paper)
rows = []
for label, sigma in (("three standard deviations", 0.05 / 3), ("95 % interval", 0.05 / 1.96),
                     ("one standard deviation", 0.05)):
    damage = spread.sample_damage("skim63", np.array([5.69]), np.array([13.45]), np.array([float(PER_YEAR)]),
                                  np.array([0.01]), sigma=sigma)
    shape, scale = spread.weibull(1 / damage)
    rows.append([label, f"{spread.bx(shape, scale):.1f}", f"{spread.bx(shape, scale, 0.01):.1f}"])
life.MODELS["skim63"] = saved
table(["5 % read as", "B10 (published 91)", "B1 (published 52)"], rows)
say("The tool uses the first reading, the only one close to the published pair.")
say()

say("## V5. Averaged loss formulas against a switch-by-switch simulation of one grid period")
say("The simulation integrates conduction and charges each switching edge where it happens. It checks the "
    "averaging, not the datasheet switching energies, which both sides take as given.")
rows = []
for watts in (600.0, 1500.0, 3000.0):
    fast = inv.device_losses(watts, inv.Inverter(), inv.Device())
    brute = switch_level_losses(watts)
    rows.append([f"{watts:.0f} W", f"{fast[0]:.3f} / {brute[0]:.3f}", f"{fast[1]:.3f} / {brute[1]:.3f}",
                 f"{(gap := max(abs(f / b - 1) for f, b in zip(fast, brute))):.2%}", "pass" if gap <= 0.005 else "FAIL"])
table(["AC power", "IGBT loss W, formula / simulation", "diode loss W, formula / simulation", "worst gap",
       "within 0.5 %"], rows)

inputs = {name: study.site_inputs(name, la, lo, inv.Inverter(), ROOT / "data")
          for name, (la, lo, _) in study.SITES.items()}
names = list(study.SITES)
others = [n for n in names if n != study.REFERENCE]
base = {model: evaluate(model, inputs) for model in life.MODELS}
runs = {model: {"base": base[model]} for model in life.MODELS}

say("## V6. Stress test: what hourly data may hide")
say("Every daylight hour is split into half an hour at 150 % and half at 50 % of its DC power, as if each hour "
    "were partly cloudy. This exaggerates on purpose.")
say()
for model in life.MODELS:
    runs[model]["split hours"] = evaluate(model, {n: split_hours(*v) for n, v in inputs.items()}, step_s=1800.0)
table(["site"] + [f"{m}: ratio hourly / split" for m in life.MODELS] + [f"{m}: cap hourly / split" for m in life.MODELS],
      [[n] + [f"{base[m][n][0]:.2f} / {runs[m]['split hours'][n][0]:.2f}" for m in life.MODELS]
       + [f"{percent(base[m][n][1])} / {percent(runs[m]['split hours'][n][1])}" for m in life.MODELS]
       for n in others])
for model in life.MODELS:
    dc, air = inputs[study.REFERENCE]
    years = len(dc) / study.HOURS_PER_YEAR
    plain = study.yearly_damage(model, study.thermal_cycles(dc, air, inv.Inverter(), inv.Device()), years)
    hard = study.yearly_damage(model, study.thermal_cycles(*split_hours(dc, air), inv.Inverter(), inv.Device(),
                                                           step_s=1800.0), years)
    say(f"At {study.REFERENCE} itself, {model} damage rises by a factor of "
        f"{max(hard[d] / plain[d] for d in study.DEVICES):.1f}.")
say()

say("## V7. Air temperature against station normals")
say("The weather data is ERA5 reanalysis on a 0.25 degree grid, with air temperature moved to each site's height "
    "by Open-Meteo's 90 m terrain model. A second run shifts every site so its annual mean equals the station "
    "normal.")
say()
matched = {n: (dc, air + NORMALS[n] - air.mean()) for n, (dc, air) in inputs.items()}
for model in life.MODELS:
    runs[model]["station temperature"] = evaluate(model, matched)
table(["site", "mean used, degC", "station normal", "gap, K"]
      + [f"{m}: ratio as used / matched" for m in life.MODELS],
      [[n, f"{inputs[n][1].mean():.1f}", f"{NORMALS[n]:.1f}", f"{inputs[n][1].mean() - NORMALS[n]:+.1f}"]
       + [f"{base[m][n][0]:.2f} / {runs[m]['station temperature'][n][0]:.2f}" for m in life.MODELS]
       for n in names])

say("## V8. Other design choices")
say("Two variations, for skim63 only, test the 50 Hz cycles, which lie outside what it was fitted on: one stops the "
    "heating-time term at 0.07 s, its shortest fitted pulse, and one drops those cycles altogether (their swing is at "
    "most 13 K, far below the 64 K it was fitted from). The base case follows the published study in using 0.01 s.")
changes = {
    "heat sink for 100 degC": dict(inverter=replace(inv.Inverter(), tj_design=100.0)),
    "heat sink for 135 degC": dict(inverter=replace(inv.Inverter(), tj_design=135.0)),
    "array/inverter 1.0": dict(inverter=replace(inv.Inverter(), dc_ac=1.0)),
    "array/inverter 1.4": dict(inverter=replace(inv.Inverter(), dc_ac=1.4)),
    "16 kHz switching": dict(inverter=replace(inv.Inverter(), f_sw=16000.0)),
    "case-to-sink 1.0 K/W": dict(device=replace(inv.Device(), r_case_sink=1.0)),
}
for model in life.MODELS:
    for label, change in changes.items():
        # the array size changes the DC series itself
        series = inputs
        if "array/inverter" in label:
            series = {n: (dc * change["inverter"].dc_ac / inv.Inverter().dc_ac, air) for n, (dc, air) in inputs.items()}
        runs[model][label] = evaluate(model, series, **change)
for value in (0.19, 0.42, ar):
    function, default = life.MODELS["skim63"]
    life.MODELS["skim63"] = (function, dict(default, ar=value))
    runs["skim63"][f"aspect ratio {value:.3f}"] = evaluate("skim63", inputs)
    life.MODELS["skim63"] = (function, default)
function, default = life.MODELS["skim63"]
life.MODELS["skim63"] = (lambda s, m, h, p: function(s, m, np.maximum(h, 0.07), p), default)
runs["skim63"]["heating floor 0.07 s"] = evaluate("skim63", inputs)
life.MODELS["skim63"] = (lambda s, m, h, p: np.where(h < 0.05, np.inf, function(s, m, h, p)), default)
runs["skim63"]["no 50 Hz cycles"] = evaluate("skim63", inputs)
life.MODELS["skim63"] = (function, default)
design = list(changes) + [k for k in runs["skim63"] if k.startswith(("aspect", "heating", "no 50"))]
say("Changes tried: " + ", ".join(design) + " (those after the case-to-sink change apply to skim63 only). Range of "
    "wear ratio over the base case and these changes:")
say()
def span(model, name, labels, index):
    return [runs[model][k][name][index] for k in ["base", *labels] if k in runs[model]]
table(["site"] + [f"{m} range" for m in life.MODELS],
      [[n] + [f"{min(v):.2f} to {max(v):.2f}" for v in (span(m, n, design, 0) for m in life.MODELS)] for n in others])

say("## V9. Design choices and stress tests together")
say("Lowest and highest value over both lifetime models and every run in V6, V7 and V8.")
say()
rows = []
for name in others:
    ratios = [r[name][0] for m in life.MODELS for r in runs[m].values()]
    caps = [r[name][1] for m in life.MODELS for r in runs[m].values()]
    lowest = None if any(c is None for c in caps) else min(caps)
    verdict = ("faster in every run" if min(ratios) > 1 else
               "slower in every run" if max(ratios) < 1 else "depends on the assumptions")
    highest = max((c for c in caps if c is not None), default=None)
    cap_range = percent(highest) if lowest == highest else f"{percent(lowest)} to {percent(highest)}"
    lost = [r[name][2] for m in life.MODELS for r in runs[m].values() if r[name][2] is not None]
    energy = "none" if max(lost, default=0) == 0 else f"{min(lost):.1%} to {max(lost):.1%}"
    rows.append([name, f"{min(ratios):.2f} to {max(ratios):.2f}", verdict, cap_range, energy])
table(["site", "wear ratio", f"against {study.REFERENCE}", "parity cap", "yearly energy given up"], rows)
say(f"Runs per site: {sum(len(v) for v in runs.values())}.")
say()

say("## V10. What the unprinted aspect ratio changes")
dc, air = inputs[study.REFERENCE]
found = study.thermal_cycles(dc, air, inv.Inverter(), inv.Device())
rows = []
for value in (life.SKIM63["ar"], ar):
    function, default = life.MODELS["skim63"]
    life.MODELS["skim63"] = (function, dict(default, ar=value))
    b10 = study.b10_years(study.damage_samples("skim63", found, len(dc) / study.HOURS_PER_YEAR),
                          inv.Inverter().switches)[1]
    life.MODELS["skim63"] = (function, default)
    rows.append([f"{value:.3f}", f"{b10:.1f}"])
table(["aspect ratio", f"skim63 B10 at {study.REFERENCE}, years"], rows)
shift = max(abs(runs["skim63"][f"aspect ratio {ar:.3f}"][n][0] / base["skim63"][n][0] - 1) for n in others)
say(f"Between the two, no site ratio moves by more than {shift:.1%}.")

say()
say("## V11. What a sunlight error would change")
say("The wear ratio compares two sites, so an error in one site's sunlight data carries straight into it. Each "
    "site's array power is taken 10 % lower and 10 % higher while Bengaluru is left as it is. Ten percent is a round "
    "stress value: against 27 India Meteorological Department stations ERA5 sunlight has a mean bias of -0.8 % and a "
    "root-mean-square error of 20.8 W/m2 (Jadhav et al., Atmosphere 2025, 10.3390/atmos16080957).")
say()
for factor in (0.9, 1.1):
    series = {n: (dc if n == study.REFERENCE else dc * factor, air) for n, (dc, air) in inputs.items()}
    for model in life.MODELS:
        runs[model][f"sunlight x{factor}"] = evaluate(model, series)


def extent(values):
    return f"{min(values):.2f} to {max(values):.2f}"


rows = []
for name in others:
    every = [r[name][0] for m in life.MODELS for r in runs[m].values()]
    verdict = ("faster in every run" if min(every) > 1 else
               "slower in every run" if max(every) < 1 else "not settled")
    rows.append([name, extent([runs[m]["sunlight x0.9"][name][0] for m in life.MODELS]),
                 extent([runs[m]["sunlight x1.1"][name][0] for m in life.MODELS]), extent(every), verdict])
table(["site", "ratio with 10 % less sunlight", "with 10 % more", "every run, V6 to V11", f"against {study.REFERENCE}"],
      rows)

Path(__file__).with_name("results.md").write_text("\n".join(LINES) + "\n", encoding="utf-8")
