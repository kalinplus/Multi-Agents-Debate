"""Normalize per-sample JSON of every LLM-based detector into one shape.

Output record::

    {
        "method":      "aha" | "llm_judge" | "self_refine",
        "run_dir":     str,
        "sample_id":   str,            # file stem, e.g. "ai5" / "human_0000"
        "source_text": str,            # the text that was classified
        "true_label":  "ai" | "human",
        "verdict":     str,            # AI_GENERATED / HUMAN_WRITTEN / ...
        "correct":     bool,
        "components":  {role: text},   # method-specific keys (see table)
    }

Component keys per method
    aha        : initial_judge / challenger / defender / auditor
    llm_judge  : judge
    self_refine: proposal / critic / revise
"""
import glob
import json
import os
from pathlib import Path

# Verdict strings used across detectors (see baselines/*detector.py).
_AI = "AI_GENERATED"
_HUMAN = "HUMAN_WRITTEN"


def _label_from_stem(stem):
    return "ai" if stem.startswith("ai") else "human"


def _is_correct(true_label, verdict):
    if true_label == "ai":
        return verdict == _AI
    if true_label == "human":
        return verdict == _HUMAN
    return False


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _glob_samples(run_dir):
    """Find per-sample JSON files under a run dir. Returns sorted list."""
    patterns = [
        os.path.join(run_dir, "samples", "*.json"),
        os.path.join(run_dir, "individual_results", "*.json"),
    ]
    files = []
    for p in patterns:
        files.extend(glob.glob(p))
    return sorted(files)


def infer_method(run_dir, sample_path=None):
    """Infer method from path keywords, falling back to file contents."""
    path_str = str(run_dir).lower()
    if "audit_sbd" in path_str or "audit-sbd" in path_str:
        return "aha"
    if "llm_detector" in path_str:
        return "llm_judge"
    if "self_refine" in path_str or "self-refine" in path_str:
        return "self_refine"
    # Fallback: inspect a sample's fields.
    probe = sample_path or (_glob_samples(run_dir)[:1] or [None])[0]
    if probe:
        d = _read(probe)
        if "initial_reasoning" in d or "challenge" in d:
            return "aha"
        if "transcript" in d:
            return "self_refine"
    return "llm_judge"


# --- per-method parsers ---------------------------------------------------

def _load_aha(d, stem):
    verdict = d.get("verdict", "")
    # Some AHA runs leave the top-level verdict blank; fall back to the
    # auditor's accepted verdict.
    if not verdict:
        verdict = _AI if d.get("accept_initial", True) else _HUMAN
    comps = {
        "initial_judge": d.get("initial_reasoning", "") or "",
        "challenger": d.get("challenge", "") or "",
        "defender": d.get("defense", "") or "",
        "auditor": d.get("audit_reason", "") or "",
    }
    return {
        "source_text": d.get("source_text", "") or "",
        "true_label": d.get("true_label") or _label_from_stem(stem),
        "verdict": verdict,
        "components": comps,
    }


def _load_llm_judge(d, stem):
    # llm_detector samples carry no true_label; recover it from the filename.
    comps = {"judge": d.get("summary", "") or d.get("reasoning", "") or ""}
    return {
        "source_text": d.get("input_text", "") or "",
        "true_label": d.get("true_label") or _label_from_stem(stem),
        "verdict": d.get("verdict", ""),
        "components": comps,
    }


def _load_self_refine(d, stem):
    transcript = d.get("transcript", []) or []
    proposal = ""
    critic_parts = []
    for entry in transcript:
        if entry.get("role") == "proposer" and entry.get("round", 1) == 0:
            proposal = entry.get("reasoning", "") or ""
        elif entry.get("role") == "critic":
            c = entry.get("critique", "") or ""
            if c:
                critic_parts.append(c)
    comps = {
        "proposal": proposal,
        "critic": "\n".join(critic_parts),
        "revise": d.get("judge_reasoning", "") or "",
    }
    return {
        "source_text": d.get("input_text", "") or "",
        "true_label": d.get("true_label") or _label_from_stem(stem),
        "verdict": d.get("verdict", ""),
        "components": comps,
    }


_PARSERS = {
    "aha": _load_aha,
    "llm_judge": _load_llm_judge,
    "self_refine": _load_self_refine,
}


def normalize_run(run_dir, method=None, max_samples=None):
    """Load and normalize all samples in a run dir.

    ``max_samples`` caps the total number of samples returned (for smoke
    tests). Empty component texts are dropped from each record's
    ``components`` so the evaluators never see a blank target.
    """
    run_dir = str(run_dir)
    files = _glob_samples(run_dir)
    if not files:
        raise FileNotFoundError(
            f"No per-sample JSON found under {run_dir} "
            f"(looked for samples/*.json and individual_results/*.json)"
        )
    method = method or infer_method(run_dir, files[0])
    parser = _PARSERS[method]

    records = []
    for fp in files:
        stem = Path(fp).stem
        d = _read(fp)
        rec = parser(d, stem)
        rec["method"] = method
        rec["run_dir"] = run_dir
        rec["sample_id"] = stem
        rec["correct"] = _is_correct(rec["true_label"], rec["verdict"])
        # Drop empty components -- nothing to evaluate.
        rec["components"] = {k: v for k, v in rec["components"].items() if v.strip()}
        records.append(rec)

    if max_samples is not None and max_samples >= 0:
        records = records[:max_samples]
    return records
