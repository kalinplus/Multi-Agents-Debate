"""
Unified baseline metrics collection (spec §3).

Scans output_baselines/*/*/raw_scores.json, computes per (method, dataset):
  - AUROC / PR-AUC (score-based, threshold-independent; abstentions dropped)
  - Acc(opt) / F1(opt): per-dataset oracle, each metric at its OWN optimal
    threshold (test-set leakage — upper-limit reference only).
  - Acc(unified) / F1(unified): metrics at a per-method threshold tuned to
    maximize average accuracy within the dataset's group. Main datasets
    (M4 / RAID / DetectRL-multillm / CReD) share one threshold tuned on
    themselves; raid_attacks variants share a separate threshold tuned on
    themselves. Both groups are test-set-tuned (upper-limit reference).
  - abstention count

Positive class = AI; score convention = higher is more AI (guaranteed by spec §2).
Outputs output_baselines/comparison_table.{md,csv}.

Runs standalone: python code/baselines/eval/collect_metrics.py
"""
import argparse
import csv
import json
import os
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score, precision_recall_curve, auc

DEFAULT_ROOT = Path(os.environ.get(
    "MAD_OUTPUT_BASELINES",
    "/data1/wujunxi/kailin/Multi-Agents-Debate/output_baselines",
))

POSITIVE = 1  # AI

# Datasets each group's threshold is tuned on (average-accuracy objective).
# Main datasets tune one threshold for themselves; raid_attacks variants tune
# a separate threshold for themselves (test-set-tuned, like the main rows).
MAIN_DATASETS = ("test_m4", "test_raid", "test_detectrl_multillm", "test_cred")
ATTACK_PREFIX = "test_raid_attacks_"

# Column order for both csv and md tables.
COLUMNS = [
    "method", "method_family", "dataset", "n_samples", "n_abstain",
    "AUROC", "PR-AUC",
    "Acc(opt)", "F1(opt)",
    "Acc(unified)", "F1(unified)", "threshold_unified",
]


def _confusion(labels, pred):
    """Accuracy / precision / recall / F1 from binary arrays (positive = AI)."""
    labels = np.asarray(labels)
    pred = np.asarray(pred)
    tp = int(np.sum((pred == POSITIVE) & (labels == POSITIVE)))
    fp = int(np.sum((pred == POSITIVE) & (labels != POSITIVE)))
    tn = int(np.sum((pred != POSITIVE) & (labels != POSITIVE)))
    fn = int(np.sum((pred != POSITIVE) & (labels == POSITIVE)))
    total = tp + fp + tn + fn
    acc = (tp + tn) / total if total else 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {"accuracy": acc, "precision": prec, "recall": rec, "f1": f1}


def _score_based(samples):
    """AUROC / PR-AUC dropping abstentions. Returns (auroc, prauc)."""
    scored = [s for s in samples if s.get("score") is not None]
    if not scored:
        return None, None
    labels = np.array([s["label"] for s in scored])
    scores = np.array([float(s["score"]) for s in scored])
    if np.unique(labels).size < 2:
        # Single-class subset: AUROC undefined; PR-AUC degenerate.
        return None, None
    auroc = float(roc_auc_score(labels, scores))
    precision, recall, _ = precision_recall_curve(labels, scores)
    prauc = float(auc(recall, precision))
    return auroc, prauc


def _threshold_metrics(samples, threshold):
    """Acc/P/R/F1 at one threshold; abstentions => score -inf (predict human)."""
    if threshold is None:
        return None
    labels = [s["label"] for s in samples]
    scores = [(-np.inf if s.get("score") is None else float(s["score"]))
              for s in samples]
    pred = [POSITIVE if sc >= threshold else 0 for sc in scores]
    return _confusion(labels, pred)


def _oracle_metrics(samples):
    """Per-dataset oracle: best Acc and best F1, each at its OWN optimal
    threshold. Returns (best_acc, best_f1, acc_thr, f1_thr).
    """
    labels = [s["label"] for s in samples]
    scores = [(-np.inf if s.get("score") is None else float(s["score"]))
              for s in samples]
    finite = sorted({sc for sc in scores if np.isfinite(sc)})
    if not finite:
        # No scored samples: predict all human at the only viable threshold.
        empty = _confusion(labels, [0] * len(labels))
        return empty, empty, None, None
    best_acc, best_acc_thr = None, None
    best_f1, best_f1_thr = None, None
    for t in finite:
        pred = [POSITIVE if sc >= t else 0 for sc in scores]
        m = _confusion(labels, pred)
        if best_acc is None or m["accuracy"] > best_acc["accuracy"]:
            best_acc, best_acc_thr = m, t
        if best_f1 is None or m["f1"] > best_f1["f1"]:
            best_f1, best_f1_thr = m, t
    return best_acc, best_f1, best_acc_thr, best_f1_thr


def _unified_threshold(payloads, tune_on):
    """Per-method threshold tuned to maximize average accuracy across the
    datasets in `tune_on`. Candidate thresholds are the pooled finite scores
    of those datasets only. Returns None if none has scored samples.
    """
    groups = []
    pooled = set()
    for raw in payloads:
        if raw.get("dataset") not in tune_on:
            continue
        samples = raw.get("samples", [])
        if not samples:
            continue
        labels = [s["label"] for s in samples]
        scores = [(-np.inf if s.get("score") is None else float(s["score"]))
                  for s in samples]
        groups.append((labels, scores))
        pooled.update(sc for sc in scores if np.isfinite(sc))
    if not groups or not pooled:
        return None
    best_t, best_obj = None, None
    for t in sorted(pooled):
        accs = []
        for labels, scores in groups:
            pred = [POSITIVE if sc >= t else 0 for sc in scores]
            accs.append(_confusion(labels, pred)["accuracy"])
        obj = float(np.mean(accs))
        if best_obj is None or obj > best_obj:
            best_obj, best_t = obj, t
    return best_t


def evaluate_file(raw, unified_threshold):
    """Compute the full metric row for one raw_scores.json payload."""
    samples = raw.get("samples", [])
    n = len(samples)
    n_abstain = sum(1 for s in samples if s.get("score") is None)

    auroc, prauc = _score_based(samples)
    acc_oracle, f1_oracle, _, _ = _oracle_metrics(samples)
    unified = _threshold_metrics(samples, unified_threshold)

    row = {
        "method": raw.get("method", "?"),
        "method_family": raw.get("method_family", "?"),
        "dataset": raw.get("dataset", "?"),
        "n_samples": n,
        "n_abstain": n_abstain,
        "AUROC": _fmt(auroc),
        "PR-AUC": _fmt(prauc),
        "Acc(opt)": _fmt(acc_oracle["accuracy"]),
        "F1(opt)": _fmt(f1_oracle["f1"]),
        "Acc(unified)": _fmt(unified["accuracy"]) if unified else "pending",
        "F1(unified)": _fmt(unified["f1"]) if unified else "pending",
        "threshold_unified": ("pending" if unified_threshold is None
                               else f"{unified_threshold:.4f}"),
    }
    return row


def _fmt(x):
    return "n/a" if x is None else f"{x:.4f}"


def discover(root):
    """Yield (raw_scores_path, payload) for every run found under root."""
    for path in sorted(root.glob("*/*/raw_scores.json")):
        try:
            with open(path) as f:
                yield path, json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(f"[warn] skip {path}: {e}")


def write_csv(rows, path):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def write_md(rows, path):
    lines = [
        "# Baseline Comparison Table",
        "",
        "- Positive class = AI; scores normalized to higher-is-more-AI (spec §2).",
        "- `(opt)`: per-dataset oracle, each metric at its OWN optimal threshold "
        "(test-set leakage — upper-limit reference only).",
        "- `(unified)`: metrics at a per-method threshold tuned to maximize "
        "**average accuracy within the dataset's group**. Main datasets "
        "(M4 / RAID / DetectRL-multillm / CReD) share one threshold tuned on "
        "themselves; raid_attacks variants share a separate threshold tuned on "
        "themselves. Both groups are test-set-tuned (upper-limit reference). "
        "`threshold_unified` is the group threshold applied to that row.",
        "- AUROC/PR-AUC drop abstentions; Acc/F1 treat abstention as human.",
        "",
        "| " + " | ".join(COLUMNS) + " |",
        "| " + " | ".join("---" for _ in COLUMNS) + " |",
    ]
    for r in rows:
        lines.append("| " + " | ".join(str(r[c]) for c in COLUMNS) + " |")
    path.write_text("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Collect unified baseline metrics.")
    ap.add_argument("--root", default=str(DEFAULT_ROOT),
                    help="output_baselines root (default: $MAD_OUTPUT_BASELINES)")
    args = ap.parse_args()
    root = Path(args.root)

    # Pass 1: discover payloads, grouped by method.
    by_method = {}
    for path, raw in discover(root):
        method = raw.get("method") or path.parent.parent.name
        by_method.setdefault(method, []).append((path, raw))

    if not by_method:
        print(f"[warn] no raw_scores.json found under {root}")

    # Per-method thresholds, tuned per group. Main datasets tune one threshold
    # for themselves; raid_attacks variants tune a separate threshold for
    # themselves (fairness with the main rows, which are also test-set-tuned).
    main_thresholds = {
        method: _unified_threshold([raw for _, raw in entries], MAIN_DATASETS)
        for method, entries in by_method.items()
    }
    attack_thresholds = {
        method: _unified_threshold(
            [raw for _, raw in entries],
            {raw.get("dataset") for _, raw in entries
             if str(raw.get("dataset", "")).startswith(ATTACK_PREFIX)})
        for method, entries in by_method.items()
    }

    # Pass 2: evaluate each file with its group's threshold.
    rows = []
    for method, entries in by_method.items():
        for path, raw in entries:
            ds = str(raw.get("dataset", ""))
            uni_thr = (attack_thresholds[method]
                       if ds.startswith(ATTACK_PREFIX)
                       else main_thresholds[method])
            row = evaluate_file(raw, uni_thr)
            rows.append(row)
            run = f"{path.parent.parent.name}/{path.parent.name}"
            print(f"[ok] {run}: AUROC={row['AUROC']} "
                  f"Acc(opt)={row['Acc(opt)']} F1(opt)={row['F1(opt)']} "
                  f"Acc(unified)={row['Acc(unified)']} "
                  f"F1(unified)={row['F1(unified)']} "
                  f"thr_unified={row['threshold_unified']}")

    # Sort for stable output: family, method, dataset.
    rows.sort(key=lambda r: (r["method_family"], r["method"], r["dataset"]))

    csv_path = root / "comparison_table.csv"
    md_path = root / "comparison_table.md"
    write_csv(rows, csv_path)
    write_md(rows, md_path)
    print(f"\nWrote {csv_path} ({len(rows)} rows)")
    print(f"Wrote {md_path}")
    if rows:
        print("\n" + (md_path.read_text()))


if __name__ == "__main__":
    main()
