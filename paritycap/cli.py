"""Command line: `paritycap site` for one place, `paritycap study` for the nine."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from . import inverter as inv
from . import lifetime as life
from . import plots, study, weather


def run_study(arguments):
    out = Path(arguments.out)
    out.mkdir(parents=True, exist_ok=True)
    table = pd.concat([study.analyse(model, samples=arguments.samples, directory=arguments.data)
                       for model in life.MODELS], ignore_index=True)
    table.to_csv(out / "results.csv", index=False, float_format="%.4g")
    plots.study_chart(table, out / "study.png", study.REFERENCE)
    columns = ["site", "model", "wear_ratio", "b10_system_years", "parity_cap", "energy_lost"]
    print(table[columns].to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    print(f"\nwrote {out / 'results.csv'} and {out / 'study.png'}")


def run_site(arguments, parser):
    name, latitude, longitude = arguments.name, arguments.lat, arguments.lon
    if (latitude is None) != (longitude is None):
        parser.error("--lat and --lon go together")
    if latitude is None:
        if name not in study.SITES:
            parser.error(f"give --lat and --lon, or use one of: {', '.join(study.SITES)}")
        latitude, longitude, _ = study.SITES[name]
        cache_name = name
    else:
        cache_name = f"{name} {latitude} {longitude}"
    reference = study.REFERENCE
    sites = {reference: study.SITES[reference], cache_name: (latitude, longitude, "")}
    inverter, device = inv.Inverter(), inv.Device()
    table = study.analyse(arguments.model, inverter, device, sites, samples=arguments.samples,
                          directory=arguments.data)
    row = table[table.site == cache_name].iloc[0]
    cap = "not reachable" if pd.isna(row.parity_cap) else f"{row.parity_cap:.0%} of rating, costing {row.energy_lost:.1%} of yearly energy"
    print(f"{name} against {reference}, lifetime model {arguments.model}")
    print(f"  die ageing rate  {row.wear_ratio:.2f} x (90 % of parameter draws {row.wear_ratio_p5:.2f} to {row.wear_ratio_p95:.2f})")
    print(f"  B10, 4 IGBTs and 4 diodes in series  {row.b10_system_years:.0f} years from thermal cycling alone (indicative only)")
    print(f"  parity cap  {cap}")

    dc, t_air = study.site_inputs(cache_name, latitude, longitude, inverter, arguments.data)
    base_dc, base_air = study.site_inputs(reference, *study.SITES[reference][:2], inverter, arguments.data)
    years = len(dc) / study.HOURS_PER_YEAR
    base = study.yearly_damage(arguments.model, study.thermal_cycles(base_dc, base_air, inverter, device), len(base_dc) / study.HOURS_PER_YEAR)
    lowest = 0.6 if pd.isna(row.parity_cap) else min(0.6, row.parity_cap - 0.05)  # keep the crossing on the chart
    caps = np.linspace(lowest, 1.0, 17)
    ratios = [study.wear_ratio(study.yearly_damage(arguments.model, study.thermal_cycles(dc, t_air, inverter, device, c), years), base) for c in caps]
    full = study.energy_kwh(dc, inverter, 1.0, years)
    lost = np.array([1 - study.energy_kwh(dc, inverter, c, years) / full for c in caps])
    out = Path(arguments.out)
    out.mkdir(parents=True, exist_ok=True)
    chart = out / f"{weather.file_stem(name)}.png"
    plots.site_chart(caps, np.array(ratios), lost, chart, name, arguments.model, reference)
    print(f"  wrote {chart}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="paritycap", description="How fast do a PV inverter's transistors age at a site, and what power cap evens it out?")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("site", help="one site against Bengaluru")
    one.add_argument("name", help="a study site, or any label together with --lat and --lon")
    one.add_argument("--lat", type=float)
    one.add_argument("--lon", type=float)
    one.add_argument("--model", choices=sorted(life.MODELS), default="danfoss2024")
    one.add_argument("--out", default="out")
    every = commands.add_parser("study", help="all nine sites with both lifetime models")
    every.add_argument("--out", default="examples")
    for command in (one, every):
        command.add_argument("--samples", type=int, default=10_000, help="Monte Carlo draws")
        command.add_argument("--data", default="data", help="weather cache folder")
    arguments = parser.parse_args(argv)
    if arguments.command == "site":
        run_site(arguments, parser)
    else:
        run_study(arguments)


if __name__ == "__main__":
    main()
