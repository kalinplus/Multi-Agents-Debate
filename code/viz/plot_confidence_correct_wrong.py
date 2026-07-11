#!/usr/bin/env python
"""Side-by-side confidence histograms: correct vs wrong, per dataset & role.

For the 4 main Audit-SBD runs (M4 / RAID / DetectRL / CReD), plots Initial
Judge and Auditor confidence as grouped histograms split by each role's OWN
verdict correctness (role verdict == true_label), so we can see whether
confidence is higher on correct calls than on wrong ones — and whether the
Auditor separates them more cleanly than the Initial Judge.

Correctness is per-role here (Judge -> initial_verdict, Auditor -> final
verdict), unlike calibration_analysis which scores both against the final
verdict.

Run from repo root:
    conda run -n d2d python code/viz/plot_confidence_correct_wrong.py

7.11: 
暂时不考虑，因为 confidence 的值高度集中，且各个数据集 verdict correct / wrong 的 confidence 分布没法一眼看出分离，auditor 不见得比 initial judge 分离得更好
后续考虑用可靠性图或者 ECE/δECE 图来分析
"""
import glob
import json
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

sys.path.insert(0, os.path.dirname(__file__))
import style

C_CORRECT = style.PALETTE["blue"]
C_WRONG = style.PALETTE["red"]
SURFACE = style.SURFACE
INK = style.INK
INK2 = style.INK2

VERDICT_MAP = {"AI_GENERATED": "ai", "HUMAN_WRITTEN": "human"}

# (column label, run dir) — 4 main Audit-SBD runs (gpt-5.1-instant, full test sets)
DATASETS = [
    ("M4",       "output/0627/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_round1/20260627_091914"),
    ("RAID",     "output/0617/audit_sbd/openai/gpt-5.1-instant_test_raid_audit_sbd_round1/20260617_103803"),
    ("DetectRL", "output/0618/audit_sbd/openai/gpt-5.1-instant_test_detectrl_multillm_audit_sbd_round1/20260618_160517"),
    ("CReD",     "output/0618/audit_sbd/openai/gpt-5.1-instant_test_cred_audit_sbd_round1/20260618_163857"),
]

# (row label, verdict key, confidence key)
ROLES = [
    ("Initial Judge", "initial_verdict", "initial_confidence"),
    ("Auditor",       "verdict",         "confidence"),
]

# 0.05-wide bins: confidence is discrete (~35 unique vals clustered on
# 0.63/0.73/0.78/0.82/0.83/0.87/0.93/0.97), so finer bins just add empties.
BINS = np.linspace(0.0, 1.0, 21)


def load_run(run_dir):
    samples = []
    for f in sorted(glob.glob(os.path.join(run_dir, "samples", "*.json"))):
        try:
            with open(f) as fh:
                d = json.load(fh)
        except Exception:
            continue
        tl = d.get("true_label")
        if tl is None:
            continue
        rec = {"true_label": tl}
        for vk in ("initial_verdict", "verdict"):
            v = d.get(vk)
            if v in VERDICT_MAP:
                rec[vk] = VERDICT_MAP[v]
        for ck in ("initial_confidence", "confidence"):
            c = d.get(ck)
            if isinstance(c, (int, float)):
                rec[ck] = float(c)
        samples.append(rec)
    return samples


def grouped_hist(ax, conf_c, conf_w):
    centers = (BINS[:-1] + BINS[1:]) / 2
    bw = BINS[1] - BINS[0]
    off = bw * 0.22
    w = bw * 0.42
    hc, _ = np.histogram(conf_c, bins=BINS, density=True) if conf_c.size else (np.zeros(len(centers)), None)
    hw, _ = np.histogram(conf_w, bins=BINS, density=True) if conf_w.size else (np.zeros(len(centers)), None)
    ax.bar(centers - off, hc, width=w, color=C_CORRECT, alpha=0.85, edgecolor="none")
    ax.bar(centers + off, hw, width=w, color=C_WRONG, alpha=0.85, edgecolor="none")


def main():
    style.apply()
    fig, axes = plt.subplots(2, 4, figsize=(14, 7), sharex=True, sharey="row",
                             facecolor=SURFACE)

    for ci, (dname, rd) in enumerate(DATASETS):
        if not os.path.isdir(rd):
            print(f"[skip] missing {rd}")
            continue
        samples = load_run(rd)
        for ri, (rname, vk, ck) in enumerate(ROLES):
            ax = axes[ri, ci]
            style.style_axes(ax)
            usable = [s for s in samples if vk in s and ck in s]
            conf_c = np.array([s[ck] for s in usable if s[vk] == s["true_label"]], float)
            conf_w = np.array([s[ck] for s in usable if s[vk] != s["true_label"]], float)
            n_c, n_w = conf_c.size, conf_w.size
            grouped_hist(ax, conf_c, conf_w)
            ax.set_xlim(0, 1)
            ax.set_ylim(bottom=0)
            acc = n_c / (n_c + n_w) if (n_c + n_w) else float("nan")
            ax.text(0.97, 0.95, f"acc {acc:.2f}\n{n_c} ok · {n_w} err",
                    transform=ax.transAxes, ha="right", va="top", fontsize=8,
                    color=INK2, bbox=dict(facecolor=SURFACE, edgecolor="none", alpha=0.8, pad=2))
            if ri == 0:
                ax.set_title(dname, color=INK, fontsize=12, fontweight="bold", pad=8)
            if ci == 0:
                ax.set_ylabel(rname, color=INK, fontsize=11, fontweight="bold")
            if ri == len(ROLES) - 1:
                ax.set_xlabel("confidence", color=INK2)

    handles = [Patch(facecolor=C_CORRECT, label="correct", edgecolor="none"),
               Patch(facecolor=C_WRONG, label="wrong", edgecolor="none")]
    fig.legend(handles=handles, loc="upper center", ncol=2, frameon=False,
               fontsize=10, bbox_to_anchor=(0.5, 0.93))
    fig.suptitle("AHA: confidence distribution by correctness — Initial Judge vs Auditor",
                 color=INK, fontsize=13, y=0.985)
    fig.subplots_adjust(top=0.86, hspace=0.28, wspace=0.12)

    out = "figures/confidence_correct_wrong.png"
    os.makedirs("figures", exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    print(f"[ok] {out}")


if __name__ == "__main__":
    main()
