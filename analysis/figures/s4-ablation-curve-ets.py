"""Fig. 5: ablation, mean coverage over the 8 designs vs. tokens spent (mean of three runs; band: min-max of
full Spec2Stim); the inset magnifies 94-100 %.
"""
import csv
import pathlib
from statistics import mean

import style as cm
from paper_ets import LINES, CSV, OUT

HERE = pathlib.Path(__file__).resolve().parent


def path(rows):
    """[(tokens k, mean coverage)] per round for one run (8 design rows)."""
    cv = [[float(v) for v in r["curve"].split()] for r in rows]
    tk = [[float(v) / 1e3 for v in r["tok_curve"].split()] for r in rows]
    K = max(len(c) for c in cv)
    return [(sum(t[min(k, len(t) - 1)] for t in tk), mean(c[min(k, len(c) - 1)] for c in cv)) for k in range(K)]


def draw(ax, runs, style, label, band=False):
    ps = [path(rs) for rs in runs]
    K = max(len(p) for p in ps)
    at = lambda p, k: p[min(k, len(p) - 1)]
    xs = [mean(at(p, k)[0] for p in ps) for k in range(K)]
    ys = [mean(at(p, k)[1] for p in ps) for k in range(K)]
    ax.plot(xs, ys, label=label, markersize=2.6, markevery=[k for k in range(K) if k < 5 or (k + 1) % 5 == 0], **style)
    if band and len(ps) > 1:
        lo = [min(at(p, k)[1] for p in ps) for k in range(K)]
        hi = [max(at(p, k)[1] for p in ps) for k in range(K)]
        ax.fill_between(xs, lo, hi, color=style["color"], alpha=0.12, linewidth=0, zorder=1)


def axis(ax):
    ax.set_ylim(30, 100)
    ax.set_yticks(range(30, 101, 10))
    ax.set_xlim(0, 1300)  # mean curves end by 1.25M
    cm.ylabel(ax, "Coverage (%)")


fig, ax = cm.figure("col", 5.4, layout="constrained")
rows = list(csv.DictReader(open(CSV)))
abl = {}
for r in rows:
    if r["run"].startswith("ablation:"):
        abl.setdefault(r["run"].split(":", 1)[1], []).append(r)
A1 = [abl["no goal families"], abl["no goal templates (run 2)"], abl["no goal templates (run 3)"]]
A2 = [abl[f"plain scala (run {k})"] for k in (1, 2, 3)]
C1 = [abl["no SIR feedback"], abl["no SIR feedback (run 2)"], abl["no SIR feedback (run 3)"]]
ARMS = {  # label: (runs, line style)
    "No property templates": (A1, dict(color="#5f6873", marker="s", linestyle=(0, (3, 1.6)), zorder=6)),
    "No property DSL": (A2, dict(color="#444c56", marker="v")),
    "No Spec2Stim feedback": (C1, dict(color="#9aa1aa", marker="^")),
    "Full Spec2Stim": ([v for k, v in abl.items() if k.startswith("full SIR")], LINES["Spec2Stim"]),
}
for label, (rr, st) in ARMS.items():
    if label != "Full Spec2Stim":
        st = dict(dict(linewidth=0.9, markerfacecolor="white", markeredgewidth=0.8), **st)
    draw(ax, rr, st, label, band=label == "Full Spec2Stim")


def zoom(ax, bounds, xlim, ylim):
    """Inset magnifying the top of the axis (copies the lines drawn so far)."""
    ins = ax.inset_axes(bounds)
    for l in ax.get_lines():
        ins.plot(*l.get_data(), color=l.get_color(), linestyle=l.get_linestyle(), linewidth=l.get_linewidth(),
                 marker=l.get_marker(), markersize=l.get_markersize(), markevery=l.get_markevery(),
                 markerfacecolor=l.get_markerfacecolor(), markeredgecolor=l.get_markeredgecolor(),
                 markeredgewidth=l.get_markeredgewidth(), zorder=l.get_zorder(), clip_on=True)
    ins.set_xlim(*xlim)
    ins.set_ylim(*ylim)
    ins.tick_params(labelsize=cm.SIZE["tiny"], length=2, pad=1)
    ins.set_yticks([95, 97, 99, 100])
    ins.set_xticks([500, 1000])
    ins.grid(axis="y", linewidth=0.4, color="#e3e6ea")
    for sp in ins.spines.values():
        sp.set_visible(True)
        sp.set_linewidth(0.5)
        sp.set_color(cm.MUTED)
    ax.indicate_inset_zoom(ins, edgecolor=cm.MUTED, linewidth=0.5, alpha=1)


zoom(ax, [0.44, 0.16, 0.54, 0.56], (200, 1300), (94, 100.4))
axis(ax)
ax.set_xlabel("Tokens (k)", fontsize=cm.SIZE["small"], labelpad=1)
fig.legend(loc="outside upper center", ncol=2, fontsize=cm.SIZE["tiny"], handlelength=1.8, handletextpad=0.3,
           columnspacing=0.8)
cm.save(fig, str(OUT / pathlib.Path(__file__).name))
