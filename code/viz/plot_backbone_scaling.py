#!/usr/bin/env python
"""Backbone scaling of AHA (Audit-SBD, full-swap) across four datasets.

Line chart of Accuracy and F1, each the mean over M4 / RAID / CReD / DetectRL
(N=300 each), across six Qwen backbones in ascending size (dense 8B/14B/32B +
MoE 35B-A3B / 122B-A10B / 397B-A17B). Per-dataset values are kept inline below;
the plot draws the 4-dataset mean of each metric.
8B/14B/32B/35B (M4) are the 0713 batch; the rest are 0717/0718 (same new-prompt config).
Source: docs/_main-experiment-results.md §3.4 Backbone Scaling.

Run:
    conda run -n d2d python code/viz/plot_backbone_scaling.py
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import style  # same-dir module (script dir is on sys.path[0])

# Per-dataset Accuracy / F1 (N=300 each, new prompt), column order: M4, RAID, CReD, DetectRL.
# The plot draws the 4-dataset mean of each metric.
BACKBONES = [
    # (label,                 Accuracy (M4, RAID, CReD, DetectRL),   F1  (M4, RAID, CReD, DetectRL))
    ("Qwen3-8B",              (57.33, 63.33, 50.00, 68.33),    (45.76, 53.39,  1.32, 57.01)),   # dense
    ("Qwen3-14B",             (66.33, 59.33, 70.00, 63.67),    (74.04, 68.06, 72.73, 71.83)),   # dense
    ("Qwen3-32B",             (69.33, 61.67, 68.33, 71.00),    (75.79, 69.50, 75.83, 77.04)),   # dense
    ("Qwen3.5-35B-A3B",       (81.33, 71.67, 89.67, 82.33),    (79.71, 67.18, 88.81, 79.38)),   # MoE
    ("Qwen3.5-122B-A10B",     (85.00, 73.67, 90.00, 80.33),    (85.34, 75.08, 90.74, 80.40)),   # MoE
    ("Qwen3.5-397B-A17B",     (83.33, 77.33, 89.33, 86.33),    (81.88, 74.63, 88.73, 85.09)),   # MoE (0717 rerun)
]


def main():
    style.apply()
    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    style.style_axes(ax)

    labels = [b[0] for b in BACKBONES]
    acc = np.array([np.mean(b[1]) for b in BACKBONES])
    f1 = np.array([np.mean(b[2]) for b in BACKBONES])
    x = np.arange(len(labels))

    c_acc, c_f1 = style.PALETTE["blue"], style.PALETTE["orange"]
    ax.plot(x, acc, color=c_acc, lw=2.0,
            marker="o", ms=7.5, markeredgecolor=style.SURFACE, markeredgewidth=1.0,
            label="Accuracy", zorder=3)
    ax.plot(x, f1, color=c_f1, lw=2.0,
            marker="s", ms=7.0, markeredgecolor=style.SURFACE, markeredgewidth=1.0,
            label="F1", zorder=3)

    # label both series above their points; where the two points are close,
    # lift the higher label so the numbers stay readable
    for xi, ya, yf in zip(x, acc, f1):
        close = abs(ya - yf) < 3.0
        acc_hi = ya >= yf
        for yi, c, is_hi in ((ya, c_acc, acc_hi), (yf, c_f1, not acc_hi)):
            lift = 3.4 if (close and is_hi) else 1.6
            ax.text(xi, yi + lift, f"{yi:.1f}", ha="center", va="bottom",
                    color=c, zorder=4)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, color=style.INK2, rotation=20, ha="right")
    ax.set_ylim(35, 92)
    ax.set_yticks([40, 50, 60, 70, 80, 90])
    ax.set_ylabel("Score (%)", color=style.INK2)

    style.style_legend(
        ax, loc="lower center", bbox_to_anchor=(0.5, 1.0),
        ncol=2, handlelength=1.6, handletextpad=0.6,
        columnspacing=1.8,
    )

    fig.tight_layout()
    out = "figures/scaling_curve.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, bbox_inches="tight", facecolor=style.SURFACE)
    plt.close(fig)
    print(f"[saved] {out}")


if __name__ == "__main__":
    main()
