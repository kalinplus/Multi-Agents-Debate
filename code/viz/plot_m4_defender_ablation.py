#!/usr/bin/env python
"""Defender-stage ablation on M4: LLM Judge vs AHA w/o Defender vs AHA.

Grouped bar chart of ACC / Precision / Recall / F1. All three rows are
gpt-5.1-instant on M4, 300 samples, same metrics-block口径:
  - LLM Judge:        docs/_main-experiment-results.md §1
  - AHA w/o Defender: §3 "Defender Stage Ablation"
  - AHA (with):       §3 main AHA table

Run:
    conda run -n d2d python code/viz/plot_m4_defender_ablation.py
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import style  # same-dir module (script dir is on sys.path[0])

# (label, palette slot, [ACC, Precision, Recall, F1])
METHODS = [
    ("LLM Judge",        "blue",   [80.67, 88.33, 70.67, 78.52]),
    ("AHA w/o Defender", "aqua",   [84.67, 97.27, 71.33, 82.31]),
    ("AHA",              "orange", [86.33, 92.25, 79.33, 85.30]),
]
METRICS = ["ACC", "Precision", "Recall", "F1"]


def main():
    style.apply()
    fig, ax = plt.subplots(figsize=(7.4, 4.8))
    style.style_axes(ax)

    x = np.arange(len(METRICS))
    step = 0.25          # center-to-center within a group
    width = 0.22         # bar width (≈2px surface gap between neighbours)

    for i, (name, slot, vals) in enumerate(METHODS):
        offset = (i - 1) * step
        bars = ax.bar(x + offset, vals, width=width, color=style.PALETTE[slot],
                      edgecolor="none", label=name, zorder=3)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.9, f"{v:.1f}",
                    ha="center", va="bottom", fontsize=8, color=style.INK2, zorder=4)

    ax.set_xticks(x)
    ax.set_xticklabels(METRICS, color=style.INK2, fontsize=10)
    ax.set_ylim(60, 100)
    ax.set_yticks([60, 70, 80, 90, 100])
    ax.set_ylabel("Score (%)", color=style.INK2, fontsize=10)

    trans = ax.get_yaxis_transform()
    y_break = 60.45

    # frameless legend, laid out above the axes (so it never overlaps bars)
    style.style_legend(
        ax, loc="lower center", bbox_to_anchor=(0.5, 1.0),
        ncol=3, fontsize=9.5, handlelength=1.2, handletextpad=0.5,
        columnspacing=1.8,
    )
    fig.suptitle("Defender-stage ablation",
                 color=style.INK, fontsize=12.5, y=0.90)

    fig.tight_layout(rect=[0, 0, 1, 0.90])
    out = "figures/m4_defender_ablation.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, dpi=200, bbox_inches="tight", facecolor=style.SURFACE)
    plt.close(fig)
    print(f"[saved] {out}")


if __name__ == "__main__":
    main()
