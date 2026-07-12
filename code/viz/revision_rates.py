#!/usr/bin/env python
"""Revision-rate analysis: LLM-Judge baseline -> AHA (Audit-SBD) Auditor.

Pairs the standalone LLM-judge baseline run with the AHA final (Auditor)
verdict per sample, for each main benchmark, and reports four rates describing
how AHA revises the LLM-judge decision. C = correct, W = wrong vs true label.

  Correction Rate    = N(W->C) / (N(W->C) + N(W->W))
      Of the samples LLM-judge got WRONG, the fraction AHA fixed.
  Preservation Rate  = N(C->C) / (N(C->C) + N(C->W))
      Of the samples LLM-judge got RIGHT, the fraction AHA kept right.
  Revision Precision = N(W->C) / (N(W->C) + N(C->W))
      Of the samples AHA FLIPPED, the fraction of flips that were correct.
  Revision Coverage  = (N(W->C) + N(C->W)) / N
      The fraction of all samples AHA flipped (report with precision, else a
      method that flips one sample correctly scores 100% precision for free).

Raw counts are also printed (C->C / C->W / W->C / W->W) so every rate is
auditable; rates are the headline because C->C dominates raw counts.

口径 (matches docs/_main-experiment-results.md):
  - verdict -> pred: AI_GENERATED -> ai, HUMAN_WRITTEN -> human, anything else
    (UNCERTAIN / UNDETERMINABLE / empty) -> predict-human (non-ai). LLM-judge
    side has 9 such cases; AHA side 0-1.
  - AHA RAID ai114 (true=ai) refusal -> UNDETERMINABLE is hand-corrected to TP
    (AI_GENERATED) per main doc Section 3 备注; per-sample JSON untouched. See
    AHA_FIX. Under this 口径 LLM-judge / AHA accuracies reproduce the main
    table (M4 80.67/86.33, RAID 79.67/81.33, DetectRL 87.33/88.00, CReD 82.67/86.67).

Run (cwd = repo root):
    conda run -n d2d python code/viz/revision_rates.py
"""
import os
import re
import glob
import json

# LLM-judge baseline runs (per-sample in individual_results/{label}_{idx}.json).
LLM_RUNS = {
    "M4":   "output/0609/llm_detector/test_m4/openai/gpt-5.1-instant/T0.0/none/run_20260609_121003",
    "RAID": "output/0609/llm_detector/test_raid/openai/gpt-5.1-instant/T0.0/none/run_20260609_122656",
    "DetectRL": "output/0609/llm_detector/test_detectrl_multillm/openai/gpt-5.1-instant/T0.0/none/run_20260609_124318",
    "CReD": "output/0618/llm_detector/test_cred/openai/gpt-5.1-instant/T0.0/none/run_20260618_160754",
}

# AHA (Audit-SBD) runs (per-sample in samples/{label}{idx}.json).
# DetectRL = human run (interrupted ai half) + ai-only rerun; ai-only overwrites.
AHA_RUNS = {
    "M4":   ["output/0627/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_round1/20260627_091914"],
    "RAID": ["output/0617/audit_sbd/openai/gpt-5.1-instant_test_raid_audit_sbd_round1/20260617_103803"],
    "DetectRL": ["output/0618/audit_sbd/openai/gpt-5.1-instant_test_detectrl_multillm_audit_sbd_round1/20260618_160517",
                 "output/0618/audit_sbd/openai/gpt-5.1-instant_test_detectrl_multillm_audit_sbd_round1_ai-only/20260618_203338"],
    "CReD": ["output/0618/audit_sbd/openai/gpt-5.1-instant_test_cred_audit_sbd_round1/20260618_163857"],
}

# Per main doc Section 3: RAID ai114 (true=ai) Auditor refusal -> UNDETERMINABLE
# is hand-counted as a correct AI verdict (TP). Keyed by (bench, label, idx).
AHA_FIX = {("RAID", "ai", 114): "AI_GENERATED"}

BENCH_ORDER = ["M4", "RAID", "DetectRL", "CReD"]


def verdict_pred(v):
    """verdict -> ai/human; uncertain (anything non-standard) -> human."""
    return "ai" if v == "AI_GENERATED" else "human"


def load_llm(run):
    out = {}
    for f in glob.glob(os.path.join(run, "individual_results", "*.json")):
        m = re.match(r"(ai|human)_(\d+)", os.path.basename(f)[:-5])
        if not m:
            continue
        d = json.load(open(f))
        out[(m.group(1), int(m.group(2)))] = {
            "v": d.get("verdict", ""),
            "t": (d.get("input_text") or "")[:200],
        }
    return out


def load_aha(runs):
    out = {}
    for run in runs:
        for f in glob.glob(os.path.join(run, "samples", "*.json")):
            d = json.load(open(f))
            lab = d.get("true_label")
            if lab not in ("ai", "human"):
                continue
            m = re.search(r"(\d+)", os.path.basename(f))
            idx = int(m.group(1)) if m else -1
            key = (lab, idx)
            # ai-only rerun (DetectRL) overwrites the interrupted ai half.
            if key not in out or "ai-only" in run:
                out[key] = {"v": d.get("verdict", ""),
                            "t": (d.get("source_text") or "")[:200]}
    return out


def flip_counts(name):
    """Return (C->C, C->W, W->C, W->W, n) for one benchmark."""
    llm = load_llm(LLM_RUNS[name])
    aha = load_aha(AHA_RUNS[name])
    common = sorted(set(llm) & set(aha))
    mismatch = sum(1 for k in common if llm[k]["t"] != aha[k]["t"])
    if mismatch:
        print(f"[warn] {name}: {mismatch} paired samples disagree on text")
    cc = cw = wc = ww = 0
    for k in common:
        lab = k[0]
        lv = llm[k]["v"]
        av = aha[k]["v"]
        if (name, *k) in AHA_FIX:
            av = AHA_FIX[(name, *k)]
        lp, ap = verdict_pred(lv), verdict_pred(av)
        iok = (lp == "ai") if lab == "ai" else (lp != "ai")
        fok = (ap == "ai") if lab == "ai" else (ap != "ai")
        kk = (iok, fok)
        cc += kk == (True, True)
        cw += kk == (True, False)
        wc += kk == (False, True)
        ww += kk == (False, False)
    return cc, cw, wc, ww, len(common)


def rates(c):
    cc, cw, wc, ww, n = c

    def ratio(a, b):
        return a / b if b else float("nan")

    return {
        "correction": ratio(wc, wc + ww),        # of LLM-wrong, fraction AHA fixed
        "preservation": ratio(cc, cc + cw),      # of LLM-right, fraction AHA kept
        "rev_precision": ratio(wc, wc + cw),     # of AHA flips, fraction correct
        "rev_coverage": (wc + cw) / n if n else float("nan"),  # flips / all
    }


def main():
    counts = {b: flip_counts(b) for b in BENCH_ORDER}

    print("\n=== Raw flip counts (C=correct, W=wrong vs true label) ===")
    print(f"{'bench':<10}{'n':>5}{'C->C':>7}{'C->W':>6}{'W->C':>6}{'W->W':>6}"
          f"{'net':>5}{'LLM-acc':>9}{'AHA-acc':>9}")
    for b in BENCH_ORDER:
        cc, cw, wc, ww, n = counts[b]
        print(f"{b:<10}{n:>5}{cc:>7}{cw:>6}{wc:>6}{ww:>6}{wc - cw:>5}"
              f"{(cc + cw) / n * 100:>8.2f}%{(cc + wc) / n * 100:>8.2f}%")

    print("\n=== Revision rates ===")
    print(f"{'bench':<10}{'Correction':>12}{'Preservation':>14}"
          f"{'Rev Precision':>15}{'Rev Coverage':>14}")
    for b in BENCH_ORDER:
        r = rates(counts[b])
        print(f"{b:<10}{r['correction'] * 100:>11.1f}%{r['preservation'] * 100:>13.1f}%"
              f"{r['rev_precision'] * 100:>14.1f}%{r['rev_coverage'] * 100:>13.1f}%")

    print("\nCorrection    = N(W->C) / (N(W->C)+N(W->W))  -- of LLM-judge errors, AHA fixed")
    print("Preservation  = N(C->C) / (N(C->C)+N(C->W))  -- of LLM-judge corrects, AHA kept")
    print("Rev Precision = N(W->C) / (N(W->C)+N(C->W))  -- of AHA flips, fraction correct")
    print("Rev Coverage  = (N(W->C)+N(C->W)) / N        -- fraction of samples AHA flipped")


if __name__ == "__main__":
    main()
