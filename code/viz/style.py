"""Shared matplotlib style for all paper figures.

Every figure imports from here so colors / fonts / axes / legend stay
consistent across the paper. Palette is the CVD-validated dataviz set
on the light surface (#ffffff); categorical hues are assigned in the
fixed slot order below, never cycled.
"""
import matplotlib as mpl

PALETTE = {
    "blue":   "#2a78d6",  # slot 1
    "aqua":   "#1baf7a",  # slot 2
    "yellow": "#eda100",  # slot 3
    "green":  "#008300",  # slot 4
    "violet": "#4a3aa7",  # slot 5
    "red":    "#e34948",  # slot 6
    "orange": "#f28e2b",  # slot 7
}
SURFACE = "#ffffff"
INK  = "#0b0b0b"
INK2 = "#52514e"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"


def apply():
    """Global rcParams: sans-serif + surface + AAAI legibility (11pt bold, 300dpi)."""
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
        "font.size": 11,
        "font.weight": "bold",
        "axes.labelweight": "bold",
        "axes.unicode_minus": False,
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "savefig.dpi": 300,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def style_axes(ax, ygrid=True):
    """Light surface, recessive grid, drop top/right spines."""
    ax.set_facecolor(SURFACE)
    ax.set_axisbelow(True)
    if ygrid:
        ax.yaxis.grid(True, color=GRID, lw=0.6)
    ax.xaxis.grid(False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(AXIS)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=INK2)


def style_legend(ax, **kw):
    """Frameless transparent legend (square patch markers by default)."""
    kw.setdefault("frameon", False)
    return ax.legend(**kw)
