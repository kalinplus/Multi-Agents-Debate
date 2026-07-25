#!/usr/bin/env python
"""ECE calibration comparison for the main experiment: LLM-judge vs AHA.

Computes Expected Calibration Error (20 bins on [0,1]) for both methods on
the four main benchmarks (M4 / RAID / DetectRL / CReD), all gpt-5.1-instant
300-sample runs, then prints a markdown table and writes two figures:
  figures/ece_reliability_grid.png  — 2x4 reliability diagrams (method x dataset)
  figures/ece_compare_bar.png       — grouped ECE bars

Confidence semantics are aligned: LLM-judge `detection_score` is the model's
self-reported confidence in its verdict direction (== JSON `confidence` in
`llm_detector._parse_response`); AHA `confidence` is the Auditor's final
confidence. Both are in [0,1] and directly comparable, no 1-p flip.

Usage:
    conda run -n d2d python code/viz/plot_ece_main.py
    conda run -n d2d python code/viz/plot_ece_main.py --no-plot   # table only
"""
import argparse
import glob
import json
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import style
from style import PALETTE, SURFACE, INK, INK2, GRID

DATASETS = ["M4", "RAID", "DetectRL", "CReD"]

JUDGE_RUNS = {
    "M4":       "output/0609/llm_detector/test_m4/openai/gpt-5.1-instant/T0.0/none/run_20260609_121003",
    "RAID":     "output/0609/llm_detector/test_raid/openai/gpt-5.1-instant/T0.0/none/run_20260609_122656",
    "DetectRL": "output/0609/llm_detector/test_detectrl_multillm/openai/gpt-5.1-instant/T0.0/none/run_20260609_124318",
    "CReD":     "output/0618/llm_detector/test_cred/openai/gpt-5.1-instant/T0.0/none/run_20260618_160754",
}
AHA_RUNS = {
    "M4":       "output/0717/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_round1/20260717_101904",
    "RAID":     "output/0717/audit_sbd/openai_gpt-5.1-instant_test_raid_audit_sbd_round1/20260717_121507",
    "CReD":     "output/0717/audit_sbd/openai_gpt-5.1-instant_test_cred_audit_sbd_round1/20260717_162349",
    "DetectRL": "output/0717/audit_sbd/openai_gpt-5.1-instant_test_detectrl_multillm_audit_sbd_round1/20260717_152324",
}

METHODS = [("LLM-judge", JUDGE_RUNS, "judge"), ("AHA", AHA_RUNS, "aha")]
METHOD_COLORS = {"LLM-judge": PALETTE["blue"], "AHA": PALETTE["orange"]}
FIG_DIR = "figures"
N_BINS = 20  # ECE bin count on [0,1]

VERDICT_MAP = {"AI_GENERATED": "ai", "HUMAN_WRITTEN": "human"}


def load_aha(run_dir):
    conf, correct = [], []
    for f in sorted(glob.glob(os.path.join(run_dir, "samples", "*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        v, tl, c = d.get("verdict"), d.get("true_label"), d.get("confidence")
        if v not in VERDICT_MAP or tl is None or not isinstance(c, (int, float)):
            continue
        conf.append(float(c))
        correct.append(VERDICT_MAP[v] == tl)
    return np.asarray(conf, float), np.asarray(correct, bool)


def load_judge(run_dir):
    conf, correct = [], []
    for f in sorted(glob.glob(os.path.join(run_dir, "individual_results", "*.json"))):
        fn = os.path.basename(f)
        if fn.startswith("ai_"):
            tl = "ai"
        elif fn.startswith("human_"):
            tl = "human"
        else:
            continue
        try:
            d = json.load(open(f))
        except Exception:
            continue
        v, c = d.get("verdict"), d.get("detection_score")
        if v not in VERDICT_MAP or not isinstance(c, (int, float)):
            continue
        conf.append(float(c))
        correct.append(VERDICT_MAP[v] == tl)
    return np.asarray(conf, float), np.asarray(correct, bool)


LOADERS = {"judge": load_judge, "aha": load_aha}


def reliability(conf, correct, n_bins=10):
    conf = np.asarray(conf, float)
    correct = np.asarray(correct, bool)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    centers, accs, counts = [], [], []
    for i in range(n_bins):
        hi = edges[i + 1] + 1e-9 if i == n_bins - 1 else edges[i + 1]
        m = (conf >= edges[i]) & (conf < hi)
        centers.append((edges[i] + edges[i + 1]) / 2)
        if m.sum() > 0:
            accs.append(correct[m].mean())
            counts.append(int(m.sum()))
        else:
            accs.append(np.nan)
            counts.append(0)
    bins = np.clip(np.digitize(conf, edges) - 1, 0, n_bins - 1)
    ece = 0.0
    for i in range(n_bins):
        m = bins == i
        if m.sum() > 0:
            ece += (m.sum() / len(conf)) * abs(correct[m].mean() - conf[m].mean())
    return np.array(centers), np.array(accs), np.array(counts), ece


def compute_all():
    results = {}
    for method, runs, key in METHODS:
        results[method] = {}
        for ds in DATASETS:
            if not os.path.isdir(runs[ds]):
                print(f"[skip] {method} {ds}: missing dir {runs[ds]}")
                continue
            conf, cor = LOADERS[key](runs[ds])
            if conf.size == 0:
                print(f"[skip] {method} {ds}: no valid samples")
                continue
            _, _, _, ece = reliability(conf, cor, n_bins=N_BINS)
            results[method][ds] = {
                "n": int(conf.size), "acc": float(cor.mean()), "ece": float(ece),
                "conf": conf, "correct": cor,
            }
            print(f"[ok] {method:9s} {ds:9s} n={conf.size:3d} acc={cor.mean():.4f} ECE={ece:.4f}")
    return results


def print_markdown(results):
    print(f"\n=== ECE ({N_BINS} bins on [0,1]; UNCERTAIN / non-binary verdicts excluded) ===")
    print("| 方法 | 数据集 | N | Acc | ECE |")
    print("|---|---|---:|---:|---:|")
    for method, _, _ in METHODS:
        for ds in DATASETS:
            r = results.get(method, {}).get(ds)
            if not r:
                continue
            print(f"| {method} | {ds} | {r['n']} | {r['acc']:.4f} | {r['ece']:.3f} |")


def plot_reliability_grid(results):
    fig, axes = plt.subplots(2, 4, figsize=(16, 7), facecolor=SURFACE)
    bar_w = 1.0 / N_BINS * 0.9
    for ri, method in enumerate(["LLM-judge", "AHA"]):
        for ci, ds in enumerate(DATASETS):
            ax = axes[ri, ci]
            style.style_axes(ax)
            r = results.get(method, {}).get(ds)
            if not r:
                ax.set_title(f"{method} · {ds}  (missing)", color=INK2)
                ax.set_xticks([]); ax.set_yticks([])
                continue
            centers, accs, counts, ece = reliability(r["conf"], r["correct"], n_bins=N_BINS)
            valid = ~np.isnan(accs)
            ax.bar(centers[valid], accs[valid], width=bar_w,
                   color=METHOD_COLORS[method], alpha=0.75, edgecolor="none")
            ax.plot([0, 1], [0, 1], color=GRID, ls="--", lw=1)
            ax.set_xlim(0, 1); ax.set_ylim(0, 1.03)
            ax.set_xlabel("confidence (bin)", color=INK2)
            if ci == 0:
                ax.set_ylabel(method, color=INK)
            ax.set_title(f"{ds}   ECE={ece:.3f}", color=INK)
    fig.tight_layout()
    os.makedirs(FIG_DIR, exist_ok=True)
    out = os.path.join(FIG_DIR, "ece_reliability_grid.png")
    fig.savefig(out, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    print(f"\n[grid] {out}")


def plot_compare_bar(results):
    fig, ax = plt.subplots(figsize=(9, 5), facecolor=SURFACE)
    style.style_axes(ax)
    x = np.arange(len(DATASETS))
    w = 0.38
    judge_e = [results["LLM-judge"][ds]["ece"] for ds in DATASETS]
    aha_e = [results["AHA"][ds]["ece"] for ds in DATASETS]
    b1 = ax.bar(x - w / 2, judge_e, w, color=PALETTE["blue"],
                label="LLM-judge", edgecolor="none")
    b2 = ax.bar(x + w / 2, aha_e, w, color=PALETTE["orange"],
                label="AHA", edgecolor="none")
    ymax = max(max(judge_e), max(aha_e))
    ax.set_ylim(0, ymax * 1.22)
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(),
                    f"{b.get_height():.3f}", ha="center", va="bottom",
                    color=INK2)
    ax.set_xticks(x)
    ax.set_xticklabels(DATASETS, color=INK2)
    ax.set_xlabel("")
    ax.set_ylabel("ECE", color=INK2)
    style.style_legend(ax)
    fig.tight_layout()
    os.makedirs(FIG_DIR, exist_ok=True)
    out = os.path.join(FIG_DIR, "ece_compare_bar.png")
    fig.savefig(out, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    print(f"[bar]  {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-plot", action="store_true", help="print table only")
    args = ap.parse_args()

    style.apply()
    results = compute_all()
    print_markdown(results)
    if not args.no_plot:
        plot_reliability_grid(results)
        plot_compare_bar(results)


if __name__ == "__main__":
    main()
