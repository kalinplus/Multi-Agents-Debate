#!/usr/bin/env python
"""Confidence calibration analysis for Audit-SBD runs.

Splits each run's samples into correct / wrong (verdict vs true_label), then for
each role with a numeric confidence -- Initial Judge (initial_confidence) and
Auditor (final confidence) -- plots:
  left  : distribution (hist + Gaussian KDE) split by correct/wrong
  right : reliability diagram (binned mean-confidence vs accuracy) + ECE

Usage:
    conda run -n d2d python code/calibration_analysis.py --main   # docs §6 main runs
    conda run -n d2d python code/calibration_analysis.py <run_dir> [<run_dir> ...]
    conda run -n d2d python code/calibration_analysis.py           # scan all audit_sbd runs
"""
import argparse
import glob
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "viz"))
import style

VERDICT_MAP = {"AI_GENERATED": "ai", "HUMAN_WRITTEN": "human"}

# diverging blue<->red on the light surface (dataviz palette slots 1 & 6);
# ink/surface tokens pulled from the shared style module
C_CORRECT = style.PALETTE["blue"]
C_WRONG = style.PALETTE["red"]
SURFACE = style.SURFACE
INK = style.INK
INK2 = style.INK2
GRID = style.GRID

ROLES = [("judge", "Initial Judge"), ("auditor", "Auditor")]
CONF_KEYS = {"judge": "initial_confidence", "auditor": "confidence"}

# Main-experiment Audit-SBD runs, from docs/_main-experiment-results.md §6 (Source Runs).
MAIN_RUNS = [
    ("AHA M4 instant full", "output/0627/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_round1/20260627_091914"),
    ("AHA M4 instant (2 rounds)", "output/0705/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_round2/20260705_171916"),
    ("AHA RAID instant full", "output/0617/audit_sbd/openai/gpt-5.1-instant_test_raid_audit_sbd_round1/20260617_103803"),
    ("AHA CReD instant full", "output/0618/audit_sbd/openai/gpt-5.1-instant_test_cred_audit_sbd_round1/20260618_163857"),
    ("AHA DetectRL instant", "output/0618/audit_sbd/openai/gpt-5.1-instant_test_detectrl_multillm_audit_sbd_round1/20260618_160517"),
    ("AHA M4 auditor=claude-sonnet-4.5 (replay)", "output/0629/audit_sbd/gpt-5.1-instant_test_m4_audit_sbd_round1_replay_a=claude-sonnet-4.5/20260629_112648"),
    ("AHA M4 auditor=gpt-4.1-mini (replay)", "output/0629/audit_sbd/gpt-5.1-instant_test_m4_audit_sbd_round1_replay_a=gpt-4.1-mini/20260629_111220"),
    ("AHA M4 auditor=gpt-5.4 (replay)", "output/0629/audit_sbd/gpt-5.1-instant_test_m4_audit_sbd_round1_replay_a=gpt-5.4/20260629_121717"),
    ("AHA M4 no-Defender ablation", "output/0618/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_no_defender_round1/20260618_164729"),
    ("AHA RAID no-Defender ablation", "output/0619/audit_sbd/openai/gpt-5.1-instant_test_raid_audit_sbd_no_defender_round1/20260619_101915"),
    ("AHA test_apt polished", "output/0621/audit_sbd/openai/gpt-5.1-instant_test_apt_audit_sbd_polished_round1/20260621_212256"),
    ("AHA test_imbd polished", "output/0621/audit_sbd/openai/gpt-5.1-instant_test_imbd_audit_sbd_polished_round1/20260621_221259"),
    ("AHA RAID-attack homoglyph", "output/0625/audit_sbd/openai/gpt-5.1-instant_test_raid_attacks_homoglyph_audit_sbd_round1/20260625_212308"),
    ("AHA RAID-attack paraphrase", "output/0626/audit_sbd/openai/gpt-5.1-instant_test_raid_attacks_paraphrase_audit_sbd_round1/20260626_091005"),
    ("AHA RAID-attack synonym", "output/0626/audit_sbd/openai/gpt-5.1-instant_test_raid_attacks_synonym_audit_sbd_round1/20260626_113018"),
    ("AHA RAID-attack zero_width_space", "output/0626/audit_sbd/openai/gpt-5.1-instant_test_raid_attacks_zero_width_space_audit_sbd_round1/20260626_104638"),
]


def load_run(run_dir):
    samples = []
    for f in sorted(glob.glob(os.path.join(run_dir, "samples", "*.json"))):
        try:
            with open(f) as fh:
                d = json.load(fh)
        except Exception:
            continue
        tl = d.get("true_label")
        v = d.get("verdict")
        if tl is None or v not in VERDICT_MAP:
            continue
        rec = {"correct": VERDICT_MAP[v] == tl}
        for role, key in CONF_KEYS.items():
            c = d.get(key)
            if isinstance(c, (int, float)):
                rec[role] = float(c)
        samples.append(rec)
    return samples


def kde_curve(x, data):
    data = np.asarray(data, float)
    if data.size < 2 or data.std() == 0:
        return None
    return stats.gaussian_kde(data)(x)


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


def _style(ax):
    style.style_axes(ax)


def plot_run(samples, out_path, run_name):
    n = len(samples)
    n_corr = sum(s["correct"] for s in samples)
    n_wrong = n - n_corr
    eces = {}

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 9), facecolor=SURFACE)
    xs = np.linspace(0, 1, 256)
    bins = np.linspace(0, 1, 21)
    bar_w = 1.0 / 10 * 0.9

    for ri, (role, name) in enumerate(ROLES):
        conf = np.array([s[role] for s in samples if role in s])
        cor = np.array([s["correct"] for s in samples if role in s])

        # distribution
        ax = axes[ri, 0]
        _style(ax)
        cc, wc = conf[cor], conf[~cor]
        if cc.size:
            ax.hist(cc, bins=bins, density=True, alpha=0.35, color=C_CORRECT,
                    label=f"correct (n={cc.size})")
            kc = kde_curve(xs, cc)
            if kc is not None:
                ax.plot(xs, kc, color=C_CORRECT, lw=2)
        if wc.size:
            ax.hist(wc, bins=bins, density=True, alpha=0.35, color=C_WRONG,
                    label=f"wrong (n={wc.size})")
            kw = kde_curve(xs, wc)
            if kw is not None:
                ax.plot(xs, kw, color=C_WRONG, lw=2)
        ax.set_xlim(0, 1)
        ax.set_ylim(bottom=0)
        ax.set_xlabel("confidence", color=INK2)
        ax.set_ylabel("density", color=INK2)
        ax.set_title(f"{name} — confidence distribution", color=INK, fontsize=12)
        style.style_legend(ax, fontsize=9)

        # reliability
        ax2 = axes[ri, 1]
        _style(ax2)
        centers, accs, counts, ece = reliability(conf, cor)
        eces[role] = ece
        valid = ~np.isnan(accs)
        ax2.bar(centers[valid], accs[valid], width=bar_w, color=C_CORRECT,
                alpha=0.7, edgecolor="none")
        for c, a, cnt in zip(centers[valid], accs[valid], counts[valid]):
            if cnt > 0:
                va = "bottom" if a < 0.92 else "top"
                ax2.text(c, a, str(cnt), ha="center", va=va, fontsize=7, color=INK2)
        ax2.plot([0, 1], [0, 1], color=GRID, ls="--", lw=1)
        ax2.set_xlim(0, 1)
        ax2.set_ylim(0, 1.03)
        ax2.set_xlabel("mean confidence (bin)", color=INK2)
        ax2.set_ylabel("empirical accuracy", color=INK2)
        ax2.set_title(f"{name} — reliability (ECE={ece:.3f})", color=INK, fontsize=12)

    fig.suptitle(
        f"{run_name}\nn={n}  correct={n_corr}  wrong={n_wrong}  acc={n_corr / n:.3f}",
        color=INK, fontsize=13,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_path, dpi=130, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    return {
        "n": n, "correct": n_corr, "wrong": n_wrong,
        "judge_ece": eces.get("judge", float("nan")),
        "auditor_ece": eces.get("auditor", float("nan")),
    }


def plot_delta_ece(rows, out_path):
    # ΔECE = Judge ECE − Auditor ECE; positive = audit improved calibration.
    data = [(lbl, st["judge_ece"] - st["auditor_ece"]) for lbl, _, st in rows]
    data.sort(key=lambda x: x[1])
    labels = [d[0] for d in data]
    deltas = [d[1] for d in data]
    colors = [C_CORRECT if d >= 0 else C_WRONG for d in deltas]

    fig, ax = plt.subplots(figsize=(10, 7), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    ypos = np.arange(len(labels))
    ax.barh(ypos, deltas, color=colors, alpha=0.85, edgecolor="none")
    ax.axvline(0, color=INK2, lw=1)
    ax.set_yticks(ypos)
    ax.set_yticklabels(labels, color=INK2, fontsize=9)
    ax.set_xlabel("ΔECE = Judge ECE − Auditor ECE  (positive = audit improves calibration)",
                  color=INK2, fontsize=10)
    ax.set_title("Audit-SBD: calibration change Initial Judge → Auditor",
                 color=INK, fontsize=12)
    for y, d in zip(ypos, deltas):
        ax.text(d + (0.003 if d >= 0 else -0.003), y, f"{d:+.3f}",
                va="center", ha="left" if d >= 0 else "right", fontsize=8, color=INK2)
    style.style_axes(ax, ygrid=False)
    ax.xaxis.grid(True, color=style.GRID, lw=0.6)
    fig.tight_layout()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=130, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)


def _scan_label(rd):
    # config name + timestamp, so same-config reruns stay distinguishable
    return f"{Path(rd).parent.name} @ {Path(rd).name}"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("runs", nargs="*", help="run dirs; ignored with --main")
    ap.add_argument("--main", action="store_true",
                    help="use the main-experiment runs from docs §6")
    ap.add_argument("--min-n", type=int, default=50,
                    help="skip runs with fewer samples (default 50)")
    args = ap.parse_args()

    style.apply()

    if args.main:
        targets = list(MAIN_RUNS)
    elif args.runs:
        targets = [(_scan_label(rd), rd) for rd in args.runs]
    else:
        seen, targets = set(), []
        for s in Path("output").rglob("samples"):
            if not s.is_dir() or "audit_sbd" not in str(s):
                continue
            rd = str(s.parent)
            if rd not in seen:
                seen.add(rd)
                targets.append((_scan_label(rd), rd))
        targets.sort()

    rows = []
    for label, rd in targets:
        if not os.path.isdir(rd):
            print(f"[skip] {label}: missing dir ({rd})")
            continue
        samples = load_run(rd)
        if len(samples) < args.min_n:
            print(f"[skip] {label}: n={len(samples)} < {args.min_n}")
            continue
        out = os.path.join(rd, "calibration.png")
        st = plot_run(samples, out, label)
        rows.append((label, Path(rd).name, st))
        acc = st["correct"] / st["n"]
        print(f"[ok] {label}  n={st['n']} acc={acc:.3f} "
              f"judge_ECE={st['judge_ece']:.3f} auditor_ECE={st['auditor_ece']:.3f}")

    if rows:
        print("\n=== summary ===")
        print(f"{'label':<44} {'ts':<16} {'n':>4} {'acc':>6} {'judge':>6} {'auditor':>7}")
        for label, ts, st in rows:
            acc = st["correct"] / st["n"]
            print(f"{label:<44} {ts:<16} {st['n']:>4} {acc:>6.3f} "
                  f"{st['judge_ece']:>6.3f} {st['auditor_ece']:>7.3f}")
        if len(rows) >= 2:
            delta_path = "figures/calibration_delta_ece.png"
            plot_delta_ece(rows, delta_path)
            print(f"\n[delta-ece] {delta_path}")


if __name__ == "__main__":
    main()
