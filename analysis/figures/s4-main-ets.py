"""Fig. 4: (a) coverage (%, mean over the 8 designs) after rounds 1 and 5; (b) tokens at the stop rule,
summed over designs. Bars: mean over the three runs; error bars: min-max.
"""
import style as cm
from paper_ets import *

runs = complete_runs()
cov = lambda k: per_method(runs, lambda rs: mean(float(r[k]) for r in rs))
tok = lambda f: per_method(runs, lambda rs: sum(f(r) for r in rs) / 1e3)
never_full = {m: any(not r["full_round"] for (mm, _), rs in runs.items() if mm == m for r in rs) for m in METHODS}

fig, (a, b) = cm.figure("full", 4.6, ncols=2, gridspec_kw=dict(width_ratios=[2.4, 1]),
                        layout="constrained")

bars_with_range(a, ["Round 1", "Round 5"], [cov("r1"), cov("r5")])
a.set_ylim(0, 100)
a.set_yticks(range(0, 101, 25))
cm.ylabel(a, "Coverage (%)")

never = lambda g, m: never_full[m]
b.set_ylim(0, 2000)
placed, bw = bars_with_range(b, [""], [tok(lambda r: float(r["tok_all"]))])
clip_tall(b, placed, bw, 2000, lambda v: f"{v / 1000:.0f}M")
b.set_yticks([0, 500, 1000, 1500, 2000])
cm.ylabel(b, "Tokens (k)")

for ax, t in zip((a, b), ("(a) Coverage", "(b) Tokens at stop")):
    ax.set_xlabel(t, fontsize=cm.SIZE["small"], labelpad=3)
h, l = a.get_legend_handles_labels()
fig.legend(h, l, loc="outside upper center", ncol=len(METHODS))
import pathlib
cm.save(fig, str(OUT / pathlib.Path(__file__).name))
