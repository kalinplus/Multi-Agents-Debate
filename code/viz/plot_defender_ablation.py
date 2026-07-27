#!/usr/bin/env python
"""Defender-stage ablation (mean over 4 datasets): LLM Judge vs AHA w/o Defender vs AHA.

Grouped bar chart of Accuracy / Precision / Recall / F1, each the mean over
M4 / RAID / CReD / DetectRL (gpt-5.1-instant, N=300 each). Per-dataset values
are kept inline; the plot draws the 4-dataset mean. AHA rows use the new prompt:
  - LLM Judge:        docs/_main-experiment-results.md §1
  - AHA w/o Defender: §3.2 Defender Stage Ablation (new prompt)
  - AHA (with):       §3.1 main AHA table (new prompt)

Run:
    conda run -n d2d python code/viz/plot_defender_ablation.py
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import style  # same-dir module (script dir is on sys.path[0])

# Per-dataset [Accuracy, Precision, Recall, F1] (gpt-5.1-instant, N=300 each).
# Column order: M4, RAID, CReD, DetectRL. The plot draws the 4-dataset mean.
DATASETS = ("M4", "RAID", "CReD", "DetectRL")
METHODS = [
    # (label, palette slot, [metric per dataset] in DATASETS order)
    ("Initial Judge",        "blue",   [[80.67, 88.33, 70.67, 78.52],   # M4
                                    [79.67, 84.50, 72.67, 78.14],   # RAID
                                    [82.67, 99.00, 66.00, 79.20],   # CReD
                                    [87.33, 93.08, 80.67, 86.43]]), # DetectRL
    ("AHA w/o Defender", "aqua",   [[84.67, 91.27, 76.67, 83.33],   # M4
                                    [77.00, 78.72, 74.00, 76.29],   # RAID
                                    [91.67, 95.62, 87.33, 91.29],   # CReD
                                    [85.33, 87.32, 82.67, 84.93]]), # DetectRL
    ("AHA",              "orange", [[84.00, 91.80, 74.67, 82.35],   # M4
                                    [82.33, 86.47, 76.67, 81.27],   # RAID
                                    [89.67, 90.48, 88.67, 89.56],   # CReD
                                    [88.67, 89.19, 88.00, 88.59]]), # DetectRL
]
METRICS = ["Accuracy", "Precision", "Recall", "F1"]


def main():
    style.apply()
    fig, ax = plt.subplots(figsize=(7.4, 4.8))
    style.style_axes(ax)

    x = np.arange(len(METRICS))
    step = 0.25          # center-to-center within a group
    width = 0.22         # bar width (≈2px surface gap between neighbours)

    for i, (name, slot, per_ds) in enumerate(METHODS):
        vals = np.mean(per_ds, axis=0)  # 4-dataset mean per metric
        offset = (i - 1) * step
        bars = ax.bar(x + offset, vals, width=width, color=style.PALETTE[slot],
                      edgecolor="none", label=name, zorder=3)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.9, f"{v:.1f}",
                    ha="center", va="bottom", color=style.INK2, zorder=4)

    ax.set_xticks(x)
    ax.set_xticklabels(METRICS, color=style.INK2)
    ax.set_ylim(60, 100)
    ax.set_yticks([60, 70, 80, 90, 100])
    ax.set_ylabel("Score (%)", color=style.INK2)

    trans = ax.get_yaxis_transform()
    y_break = 60.45

    # frameless legend, laid out above the axes (so it never overlaps bars)
    style.style_legend(
        ax, loc="lower center", bbox_to_anchor=(0.5, 1.0),
        ncol=3, handlelength=1.2, handletextpad=0.5,
        columnspacing=1.8,
    )
    fig.tight_layout()
    out = "figures/defender_ablation.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, bbox_inches="tight", facecolor=style.SURFACE)
    plt.close(fig)
    print(f"[saved] {out}")


if __name__ == "__main__":
    main()
