"""Plot style of the paper's figures (colours, sizes, export); plain matplotlib."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.transforms as mt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

INK, MUTED, GRID = "#1f2933", "#66707c", "#dde1e6"
_HUES = {"blue": {"fill": "#eaf1fb", "tint": "#c9dcf3", "stroke": "#3a6ea5", "text": "#1e3f66"}}
CM = 1 / 2.54
WIDTH = {"col": 8.5, "full": 17.8, "half": 4.1}                    # cm
SIZE = {"tiny": 5.5, "small": 6.5, "normal": 7.5, "large": 8.5}  # pt

plt.rcParams.update({
    "font.size": SIZE["normal"], "axes.labelsize": SIZE["normal"], "axes.labelcolor": INK, "axes.edgecolor": INK,
    "axes.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "axes.grid.axis": "y", "axes.axisbelow": True, "axes.xmargin": 0.02, "grid.color": GRID, "grid.linewidth": 0.5,
    "xtick.labelsize": SIZE["small"], "ytick.labelsize": SIZE["small"], "xtick.color": INK, "ytick.color": INK,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "lines.linewidth": 1.1, "lines.markersize": 3.2, "patch.linewidth": 0.6, "hatch.linewidth": 0.5,
    "legend.fontsize": SIZE["small"], "legend.frameon": False, "legend.handlelength": 1.4,
    "legend.handletextpad": 0.4, "legend.columnspacing": 1.0, "figure.constrained_layout.use": True,
    "figure.constrained_layout.h_pad": 0.02, "figure.constrained_layout.w_pad": 0.02, "savefig.dpi": 300,
    "pdf.fonttype": 42, "svg.fonttype": "none", "text.color": INK,
})


def hue(name):
    return _HUES[name]


def figure(width="col", height=4.5, nrows=1, ncols=1, **kw):
    """A figure at printed size; width "col" | "full" | "half" or cm, height in cm."""
    w = WIDTH.get(width, width) if isinstance(width, str) else width
    return plt.subplots(nrows, ncols, figsize=(w * CM, height * CM), **kw)


def save(fig, stem):
    """Write <stem>.{pdf,svg,png}."""
    stem = Path(stem).with_suffix("")
    for fmt in ("pdf", "svg", "png"):
        out = stem.with_suffix("." + fmt)
        fig.savefig(out, format=fmt, dpi=300 if fmt == "png" else None)
    plt.close(fig)


def ylabel(ax, text, x=0.0, pad_pt=4):
    """Y-axis title written horizontally above the axis."""
    ax.set_ylabel("")
    off = mt.offset_copy(ax.transAxes, fig=ax.figure, x=0, y=pad_pt, units="points")
    return ax.text(x, 1.0, text, transform=off, ha="left", va="bottom", fontsize=SIZE["small"], color=INK)


def clip_marks(ax, xs, top=None, width=0.8, color="white", overhang=0.6):
    """White double slash near the axis top on bars that run off scale."""
    y0, y1 = ax.get_ylim()
    top = y1 if top is None else top
    h = (y1 - y0) * 0.035
    for x in xs:
        for dy in (0.0, h * 0.9):
            yy = top - h * 2.2 + dy
            ax.add_line(Line2D([x - width * overhang, x + width * overhang], [yy - h * 0.3, yy + h * 0.3],
                               color=color, linewidth=1.1, zorder=6, clip_on=False))
