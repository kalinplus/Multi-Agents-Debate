"""
Unified baseline metrics collection (spec §3).

Scans output_baselines/*/*/raw_scores.json, computes per (method, dataset):
  - AUROC / PR-AUC (score-based, threshold-independent; abstentions dropped)
  - Acc / Precision / Recall / F1 @ per-dataset optimal threshold (oracle upper
    bound, test-leakage; abstentions treated as predicted human)
  - F1 @ fixed threshold (from thresholds.json; "pending" if threshold is null)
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

# Column order for both csv and md tables.
COLUMNS = [
    "method", "method_family", "dataset", "n_samples", "n_abstain",
    "AUROC", "PR-AUC",
    "Acc(opt)", "P(opt)", "R(opt)", "F1(opt)",
    "F1(fixed)", "threshold_fixed",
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


def _optimal_threshold_metrics(samples, *, optimize="acc"):
    """Acc/P/R/F1 over all candidate thresholds, optimized metric.

    Args:
        optimize: "acc" to maximize accuracy, "f1" to maximize F1.
    """
    labels = [s["label"] for s in samples]
    scores = [(-np.inf if s.get("score") is None else float(s["score"]))
              for s in samples]
    finite = sorted({sc for sc in scores if np.isfinite(sc)})
    if not finite:
        # No scored samples: predict all human at the only viable threshold.
        return _confusion(labels, [0] * len(labels)), None
    best, best_thr = None, None
    for t in finite:
        pred = [POSITIVE if sc >= t else 0 for sc in scores]
        m = _confusion(labels, pred)
        key = m["accuracy"] if optimize == "acc" else m["f1"]
        best_key = best["accuracy"] if best and optimize == "acc" else (best["f1"] if best else None)
        if best is None or key > best_key:
            best, best_thr = m, t
    return best, best_thr


def evaluate_file(raw, threshold, *, optimize="acc"):
    """Compute the full metric row for one raw_scores.json payload."""
    samples = raw.get("samples", [])
    n = len(samples)
    n_abstain = sum(1 for s in samples if s.get("score") is None)

    auroc, prauc = _score_based(samples)
    opt, opt_thr = _optimal_threshold_metrics(samples, optimize=optimize)
    fixed = _threshold_metrics(samples, threshold)

    row = {
        "method": raw.get("method", "?"),
        "method_family": raw.get("method_family", "?"),
        "dataset": raw.get("dataset", "?"),
        "n_samples": n,
        "n_abstain": n_abstain,
        "AUROC": _fmt(auroc),
        "PR-AUC": _fmt(prauc),
        "Acc(opt)": _fmt(opt["accuracy"]),
        "P(opt)": _fmt(opt["precision"]),
        "R(opt)": _fmt(opt["recall"]),
        "F1(opt)": _fmt(opt["f1"]),
        "F1(fixed)": _fmt(fixed["f1"]) if fixed else "pending",
        "threshold_fixed": "pending" if threshold is None else f"{threshold:.4f}",
    }
    return row, opt_thr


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


def write_md(rows, path, *, optimize="acc"):
    lines = [
        "# Baseline Comparison Table",
        "",
        "- Positive class = AI; scores normalized to higher-is-more-AI (spec §2).",
        "- `(opt)` columns: per-dataset optimal threshold (oracle upper bound, "
        f"test-set leakage — upper-limit reference only; optimized for **{optimize}**).",
        "- `F1(fixed)` / `threshold_fixed`: fixed threshold from `thresholds.json`; "
        "`pending` means not yet tuned (deferred).",
        "- AUROC/PR-AUC drop abstentions; Acc/P/R/F1 treat abstention as human.",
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
    ap.add_argument("--optimize", default="acc", choices=["acc", "f1"],
                    help="metric to optimize for threshold selection (default: acc)")
    args = ap.parse_args()
    optimize = args.optimize
    root = Path(args.root)

    thr_path = root / "thresholds.json"
    thresholds = {}
    if thr_path.exists():
        with open(thr_path) as f:
            thresholds = json.load(f)
    else:
        print(f"[warn] {thr_path} missing — all F1(fixed) will be pending")

    rows = []
    found = 0
    for path, raw in discover(root):
        found += 1
        method = raw.get("method", "?")
        # Canonical method names in thresholds.json (fast_detect_gpt, roberta, ...);
        # fall back to the directory name if a method field is absent.
        thr = thresholds.get(method)
        if thr is None:
            thr = thresholds.get(path.parent.parent.name)
        row, opt_thr = evaluate_file(raw, thr, optimize=optimize)
        rows.append(row)
        run = f"{path.parent.parent.name}/{path.parent.name}"
        thr_tag = f" (opt_thr={opt_thr:.4f})" if opt_thr is not None else ""
        print(f"[ok] {run}: AUROC={row['AUROC']} F1(opt)={row['F1(opt)']}{thr_tag}")

    if not found:
        print(f"[warn] no raw_scores.json found under {root}")

    # Sort for stable output: family, method, dataset.
    rows.sort(key=lambda r: (r["method_family"], r["method"], r["dataset"]))

    csv_path = root / "comparison_table.csv"
    md_path = root / "comparison_table.md"
    write_csv(rows, csv_path)
    write_md(rows, md_path, optimize=optimize)
    print(f"\nWrote {csv_path} ({len(rows)} rows)")
    print(f"Wrote {md_path}")
    if rows:
        print("\n" + (md_path.read_text()))


if __name__ == "__main__":
    main()
