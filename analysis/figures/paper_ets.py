"""Shared settings of the figures: method order, styles, data loading.
"""
import csv
import pathlib
from statistics import mean

import style as cm

HERE = pathlib.Path(__file__).resolve().parent
CSV = HERE.parents[1] / "results/per-trial.csv"
OUT = HERE.parents[1] / "results"
METHODS = ["LLM4DV", "PSS", "HAVEN", "Direct SVA", "Spec2Stim"]     # fixed order in every chart
OURS = "Spec2Stim"  # "SIR" in the data
_BLUE = cm.hue("blue")
_GREY_EDGE = "#6b7480"
_GREYS = {  # method: (fill, hatch, line colour, marker)
    "LLM4DV": ("#f1f2f4", "", "#9aa1aa", "s"),
    "PSS": ("#dde1e6", "////", "#7d8590", "^"),
    "HAVEN": ("#c4cad1", "", "#5f6873", "D"),
    "Direct SVA": ("#a9b0b9", "\\\\\\", "#444c56", "v"),
}
STYLES = {m: dict(facecolor=f, edgecolor=_GREY_EDGE, linewidth=0.6, hatch=h) for m, (f, h, _, _) in _GREYS.items()}
STYLES[OURS] = dict(facecolor=_BLUE["stroke"], edgecolor=_BLUE["text"], linewidth=0.6)
LINES = {m: dict(color=c, marker=mk, linewidth=0.9, markerfacecolor="white", markeredgewidth=0.8)
         for m, (_, _, c, mk) in _GREYS.items()}
LINES[OURS] = dict(color=_BLUE["stroke"], marker="o", linewidth=1.6, zorder=5)


def complete_runs():
    """(method, run) -> 8 per-design rows, only runs in which every design has a terminal trial."""
    rows = [r for r in csv.DictReader(open(CSV)) if r["run"] in ("1", "2", "3")]
    runs = {}
    for r in rows:
        runs.setdefault(("Spec2Stim" if r["method"] == "SIR" else r["method"], r["run"]), []).append(r)
    return {k: v for k, v in runs.items() if len(v) == 8}


def per_method(runs, metric):
    """method -> list of metric values, one per complete run."""
    return {m: [metric(rs) for (mm, _), rs in sorted(runs.items()) if mm == m] for m in METHODS}


def bars_with_range(ax, groups, data, width=0.8, hatch_if=None):
    """Grouped bars (groups on x, one bar per method) at the mean, with min-max error bars.
    data: list over groups of {method: [values per run]}; hatch_if: (group, method) -> bool."""
    n = len(METHODS)
    bw = width / n
    placed = []
    for g, d in enumerate(data):
        for j, m in enumerate(METHODS):
            vals = d.get(m) or []
            if not vals:
                continue
            x = g - width / 2 + bw * (j + 0.5)
            mu = mean(vals)
            ax.bar(x, mu, bw, label=m if g == 0 else None, **STYLES[m])
            placed.append((g, m, x, mu, max(vals)))
            if len(vals) > 1:
                ax.errorbar(x, mu, yerr=[[mu - min(vals)], [max(vals) - mu]], fmt="none", ecolor=cm.INK,
                            elinewidth=0.6, capsize=1.6, capthick=0.6, zorder=5)
            if hatch_if and hatch_if(g, m) and max(vals) <= ax.get_ylim()[1]:
                # lower bound: some design never reached full coverage (counted at its last round)
                ax.annotate(r"$\geq$", (x, max(vals)), xytext=(0, 1.5), textcoords="offset points", ha="center",
                            va="bottom", fontsize=cm.SIZE["small"], color=cm.INK)
    ax.set_xticks(range(len(groups)), groups)
    ax.tick_params(axis="x", length=0)
    return placed, bw


def clip_tall(ax, placed, bw, top, fmt):
    """Linear axis cut at `top`: bars above it get the white double slash and their value printed."""
    ax.set_ylim(0, top)
    tall = [(x, mu) for _, _, x, mu, _ in placed if mu > top]
    cm.clip_marks(ax, [x for x, _ in tall], width=bw)
    for x, mu in tall:
        ax.annotate(fmt(mu), (x, top), xytext=(0, -9), textcoords="offset points", ha="center", va="top",
                    fontsize=cm.SIZE["tiny"], color=cm.INK)
