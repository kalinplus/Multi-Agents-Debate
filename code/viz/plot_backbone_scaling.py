#!/usr/bin/env python
"""Backbone scaling of AHA (Audit-SBD, full-swap) on M4.

Line chart of ACC and F1 across five Qwen backbones in ascending size
(dense 8B/14B/32B + MoE 35B-A3B / 122B-A10B), all 300 samples, 0713 batch.
Source: docs/_main-experiment-results.md §3 "Backbone Scaling (0713 统一批次)".

Run:
    conda run -n d2d python code/viz/plot_backbone_scaling.py
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import style  # same-dir module (script dir is on sys.path[0])

# (x-tick label, ACC, F1) — ascending backbone size, M4 / 300 samples, 0713 batch
BACKBONES = [
    ("Qwen3-8B",          57.33, 45.76),   # qwen3-8b          (dense)
    ("Qwen3-14B",         66.33, 74.04),   # qwen3-14b         (dense)
    ("Qwen3-32B",         69.33, 75.79),   # qwen3-32b         (dense)
    ("Qwen3.5-35B-A3B",   81.33, 79.71),   # qwen3.5-35b-a3b   (MoE)
    ("Qwen3.5-122B-A10B", 85.00, 85.34),   # qwen3.5-122b-a10b (MoE)
]


def main():
    style.apply()
    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    style.style_axes(ax)

    labels = [b[0] for b in BACKBONES]
    acc = np.array([b[1] for b in BACKBONES])
    f1 = np.array([b[2] for b in BACKBONES])
    x = np.arange(len(labels))

    c_acc, c_f1 = style.PALETTE["blue"], style.PALETTE["orange"]
    ax.plot(x, acc, color=c_acc, lw=2.0,
            marker="o", ms=7.5, markeredgecolor=style.SURFACE, markeredgewidth=1.0,
            label="ACC", zorder=3)
    ax.plot(x, f1, color=c_f1, lw=2.0,
            marker="s", ms=7.0, markeredgecolor=style.SURFACE, markeredgewidth=1.0,
            label="F1", zorder=3)

    # label ACC above its points, F1 below — keeps them legible where the lines cross
    for xi, yi in zip(x, acc):
        ax.text(xi, yi + 1.6, f"{yi:.1f}", ha="center", va="bottom",
                fontsize=8.5, color=c_acc, zorder=4)
    for xi, yi in zip(x, f1):
        ax.text(xi, yi - 1.6, f"{yi:.1f}", ha="center", va="top",
                fontsize=8.5, color=c_f1, zorder=4)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, color=style.INK2, fontsize=9, rotation=20, ha="right")
    ax.set_ylim(40, 92)
    ax.set_yticks([40, 50, 60, 70, 80, 90])
    ax.set_ylabel("Score (%)", color=style.INK2, fontsize=10)

    style.style_legend(
        ax, loc="lower center", bbox_to_anchor=(0.5, 1.0),
        ncol=2, fontsize=9.5, handlelength=1.6, handletextpad=0.6,
        columnspacing=1.8,
    )
    fig.suptitle("Backbone scaling on M4 (AHA, 0713 batch)",
                 color=style.INK, fontsize=12.5, y=0.90)

    fig.tight_layout(rect=[0, 0, 1, 0.90])
    out = "figures/backbone_scaling.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, dpi=200, bbox_inches="tight", facecolor=style.SURFACE)
    plt.close(fig)
    print(f"[saved] {out}")


if __name__ == "__main__":
    main()
