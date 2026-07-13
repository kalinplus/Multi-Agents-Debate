"""Reasoning-quality evaluation pipeline.

Loads every LLM-based detector run given via ``--run-dir``, normalizes each
per-sample JSON into method-agnostic components, then grades them:

  1. Prometheus 2 scores 4 dimensions (1-5) on every component and extracts
     checkable claims;
  2. (optional) FaithLens verifies those claims against the source text.

The two models are loaded sequentially on one GPU (never resident at the
same time). Results go to ``<output-root>/<ts>/``:

  * ``scores.jsonl``  -- one line per (sample, component)
  * ``summary.json``  -- per method x component x dimension means, split by
                         overall / correct / wrong
"""
import argparse
import gc
import json
import os
import sys
import time

# Allow ``python code/viz/reasoning_eval/pipeline.py ...`` from repo root.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import torch  # noqa: E402

from loaders import normalize_run  # noqa: E402
from rubrics import prometheus_dim_keys  # noqa: E402


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir", action="append", required=True,
                   dest="run_dirs",
                   help="Run dir to evaluate; repeat --run-dir for multiple")
    p.add_argument("--prometheus-path", required=True,
                   help="Path to prometheus-7b-v2.0")
    p.add_argument("--faithlens-path", default=None,
                   help="Path to FaithLens; omit to skip fact-checking")
    p.add_argument("--output-root", default="output_reasoning")
    p.add_argument("--device", default="cuda:0")
    p.add_argument("--max-samples", type=int, default=-1,
                   help="Cap samples per run (-1 = all). Use 1 for smoke test")
    p.add_argument("--methods", default=None,
                   help="Optional comma list forcing the method for ALL runs "
                        "(e.g. aha,llm_judge). Default: auto-detect per run")
    return p.parse_args()


def collect_records(args):
    methods = args.methods.split(",") if args.methods else None
    records = []
    for rd in args.run_dirs:
        m = methods[0] if methods else None
        recs = normalize_run(rd, method=m, max_samples=args.max_samples)
        print(f"[LOAD] {rd}  -> {len(recs)} samples ({recs[0]['method'] if recs else '?'})")
        records.extend(recs)
    return records


def run_prometheus(records, path, device, do_claims):
    from prometheus_judge import PrometheusJudge
    judge = PrometheusJudge(path, device=device)
    dims = prometheus_dim_keys()
    total = sum(len(r["components"]) for r in records)
    done = 0
    for rec in records:
        rec["_eval"] = {}
        for role, text in rec["components"].items():
            scores = {dk: judge.score(rec["source_text"], role, text, dk)
                      for dk in dims}
            claims = judge.extract_claims(rec["source_text"], role, text) \
                if do_claims else []
            rec["_eval"][role] = {"prometheus": scores, "claims": claims}
            done += 1
            print(f"  [prom {done}/{total}] {rec['method']}/{rec['sample_id']}/{role}"
                  f" -> {{"
                  + ", ".join(f"{k}:{v}" for k, v in scores.items())
                  + f"}} claims={len(claims)}")
    del judge
    gc.collect()
    torch.cuda.empty_cache()


def run_faithlens(records, path, device):
    from faithlens_check import FaithLensChecker
    checker = FaithLensChecker(path, device=device)
    total = sum(1 for r in records for role in r["components"]
                if r["_eval"][role]["claims"])
    done = 0
    for rec in records:
        for role in rec["components"]:
            claims = rec["_eval"][role]["claims"]
            if claims:
                res = checker.check(rec["source_text"], claims)
                done += 1
                print(f"  [faith {done}/{total}] {rec['method']}/{rec['sample_id']}/{role}"
                      f" -> faithful {res['faithful_ratio']} over {res['n_claims']}")
            else:
                res = {"faithful_ratio": None, "n_claims": 0, "per_claim": []}
            rec["_eval"][role]["faithfulness"] = res
    del checker
    gc.collect()
    torch.cuda.empty_cache()


def write_scores(records, out_dir):
    path = os.path.join(out_dir, "scores.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            for role in rec["components"]:
                ev = rec["_eval"][role]
                f.write(json.dumps({
                    "method": rec["method"],
                    "run_dir": rec["run_dir"],
                    "sample_id": rec["sample_id"],
                    "true_label": rec["true_label"],
                    "verdict": rec["verdict"],
                    "correct": rec["correct"],
                    "component": role,
                    "prometheus": ev["prometheus"],
                    "claims": ev["claims"],
                    "faithfulness": ev["faithfulness"],
                }, ensure_ascii=False) + "\n")
    return path


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def build_summary(records):
    dims = prometheus_dim_keys()
    # group: method -> component -> slice -> lists
    agg = {}
    for rec in records:
        method = rec["method"]
        correct = rec["correct"]
        for role in rec["components"]:
            ev = rec["_eval"][role]
            bucket = agg.setdefault(method, {}).setdefault(role, {})
            for slice_key, keep in (("overall", True),
                                    ("correct", correct),
                                    ("wrong", not correct)):
                if not keep:
                    continue
                g = bucket.setdefault(slice_key,
                                      {d: [] for d in dims} | {"faithfulness": [], "n": 0})
                for d in dims:
                    g[d].append(ev["prometheus"][d])
                fr = ev["faithfulness"]["faithful_ratio"]
                g["faithfulness"].append(fr)
                g["n"] += 1

    # collapse lists -> means
    summary = {}
    for method, comps in agg.items():
        summary[method] = {}
        for role, slices in comps.items():
            summary[method][role] = {
                sl: {d: _mean(g[d]) for d in dims}
                | {"faithfulness": _mean(g["faithfulness"]), "n": g["n"]}
                for sl, g in slices.items()
            }
    return summary


def main():
    args = parse_args()
    out_dir = os.path.join(args.output_root, time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out_dir, exist_ok=True)

    records = collect_records(args)
    if not records:
        print("[ERROR] no samples loaded"); sys.exit(1)

    print(f"\n[STAGE 1] Prometheus grading on {args.device} ...")
    run_prometheus(records, args.prometheus_path, args.device,
                   do_claims=bool(args.faithlens_path))

    if args.faithlens_path:
        print(f"\n[STAGE 2] FaithLens fact-check on {args.device} ...")
        run_faithlens(records, args.faithlens_path, args.device)
    else:
        for rec in records:
            for role in rec["components"]:
                rec["_eval"][role]["faithfulness"] = {
                    "faithful_ratio": None, "n_claims": 0, "per_claim": []}

    scores_path = write_scores(records, out_dir)
    summary = build_summary(records)
    summary_path = os.path.join(out_dir, "summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    # also persist the run config for reproducibility
    with open(os.path.join(out_dir, "run_config.json"), "w", encoding="utf-8") as f:
        json.dump({
            "run_dirs": args.run_dirs, "device": args.device,
            "max_samples": args.max_samples, "methods": args.methods,
            "prometheus_path": args.prometheus_path,
            "faithlens_path": args.faithlens_path,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        }, f, ensure_ascii=False, indent=2)

    print(f"\n[DONE] {len(records)} samples")
    print(f"  scores  -> {scores_path}")
    print(f"  summary -> {summary_path}")


if __name__ == "__main__":
    main()
