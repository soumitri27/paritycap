"""The two figures: all sites side by side, and one site's cap curve."""
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

SURFACE, INK, INK2, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = {"danfoss2024": ("#257de0", "Danfoss AN 21-001"), "skim63": ("#f47230", "SKiM63 (Aalborg)")}
STYLE = {"figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "text.color": INK,
         "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": AXIS,
         "axes.spines.top": False, "axes.spines.right": False, "grid.color": GRID, "font.size": 10,
         "axes.titlesize": 11, "axes.titlelocation": "left", "axes.axisbelow": True}
DPI = 160


def study_chart(table, path, reference):
    """Wear ratio and the energy the parity cap costs, per site and model."""
    wide = table.pivot(index="site", columns="model", values=["wear_ratio", "parity_cap", "energy_lost"])
    models = [m for m in SERIES if m in set(table["model"])]
    order = wide["wear_ratio"].astype(float).mean(axis=1).sort_values().index
    y, height = np.arange(len(order)), 0.8 / len(models)
    with plt.rc_context(STYLE):
        fig, (left, right) = plt.subplots(1, 2, figsize=(11, 0.5 * len(order) + 1.8), sharey=True,
                                          gridspec_kw={"width_ratios": [1.3, 1]})
        for i, model in enumerate(models):
            colour, label = SERIES[model]
            offset = y + ((len(models) - 1) / 2 - i) * height
            ratio = wide["wear_ratio"][model][order].astype(float)
            cap = wide["parity_cap"][model][order].astype(float)
            lost = 100 * wide["energy_lost"][model][order].astype(float)
            left.barh(offset, ratio, height - 0.04, color=colour, label=label)
            right.barh(offset, lost.fillna(0), height - 0.04, color=colour)
            for position, r, c, e in zip(offset, ratio, cap, lost):
                left.annotate(f"{r:.2f}", (r, position), (3, 0), textcoords="offset points", va="center",
                              fontsize=8, color=INK2, zorder=3,
                              bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 0.6})  # over the line at 1
                if not c >= 1:  # also true when no cap reaches parity (NaN)
                    cost = "under 0.1%" if e < 0.1 else f"{e:.1f}%"
                    text = "not reachable" if np.isnan(c) else f"cap {c:.0%}: {cost}"
                    right.annotate(text, (0 if np.isnan(e) else e, position), (3, 0), textcoords="offset points",
                                   va="center", fontsize=8, color=INK2)
        left.axvline(1, color=INK, lw=1)
        left.set_yticks(y, order)
        left.set_title(f"Die ageing rate ({reference} = 1)")
        right.set_title("Yearly energy given up at the parity cap (%)")
        right.set_xlim(0, max(1.0, 1.6 * np.nanmax(100 * wide["energy_lost"].astype(float).to_numpy())))
        for axis in (left, right):
            axis.grid(axis="x")
            axis.tick_params(length=0)
        left.margins(x=0.12)
        fig.legend(loc="lower center", ncol=len(models), frameon=False)
        fig.tight_layout(rect=(0, 0.06, 1, 1))
        fig.savefig(path, dpi=DPI)
        plt.close(fig)


def site_chart(caps, ratios, lost, path, title, model, reference):
    """Wear ratio and energy given up against the power cap for one site."""
    colour, label = SERIES[model]
    with plt.rc_context(STYLE):
        fig, (top, bottom) = plt.subplots(2, 1, figsize=(7, 5.6), sharex=True)
        top.plot(100 * caps, ratios, color=colour, lw=2, marker="o", ms=5)
        top.axhline(1, color=INK, lw=1)
        top.annotate(f"{reference} at full power", (100 * caps[0], 1), (0, 4), textcoords="offset points",
                     fontsize=8, color=INK2)
        top.set_title(f"{title}: die ageing rate ({label})")
        bottom.plot(100 * caps, 100 * lost, color=colour, lw=2, marker="o", ms=5)
        bottom.set_title("Yearly energy given up (%)")
        bottom.set_xlabel("AC power cap (% of rating)")
        for axis in (top, bottom):
            axis.grid(axis="y")
            axis.tick_params(length=0)
        fig.tight_layout()
        fig.savefig(path, dpi=DPI)
        plt.close(fig)
