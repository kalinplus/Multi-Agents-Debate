"""
Estimate per-sample inference token cost of LLM-based detectors from EXISTING
run outputs — no API calls, no re-running.

Two modes:
  --from-usage   read real response['usage'] saved in each sample JSON. This is
                 the authoritative count: it INCLUDES the hidden reasoning tokens
                 that reasoning models (gpt-5.1-instant / -thinking) emit internally
                 and that never appear in the saved text. Requires runs produced
                 after agent.py started logging usage (each sample has a `usage` field).
  (default)      tiktoken-estimate the VISIBLE prompt + completion text. Works on
                 any old run, but UNDERCOUNTS reasoning models (no hidden tokens).

Each method is read from its native run layout:
  - AHA (audit_sbd)  : <run>/samples/*.json + run_config.json      (usage = {role: {...}})
  - LLM-judge / CoT  : <run>/individual_results/*.json + config.json (usage = {...})
  - Self-Refine      : <run>/individual_results/*.json + config.json (usage = {...})

Usage:
  # Authoritative table from a fixed small set (e.g. N=10), after re-running the
  # four methods so every sample carries a `usage` field:
  conda run -n d2d python code/estimate_token_cost.py --from-usage \
      --baseline <llm_judge_run> \
      --runs   <cot_thinking_low_run> <self_refine_run> <aha_run>

  # Visible-only estimate on any legacy run (no usage field needed):
  conda run -n d2d python code/estimate_token_cost.py \
      --baseline <llm_judge_run> --runs <cot_run> <self_refine_run> <aha_run>
"""
import argparse
import json
import sys
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from utils.openai_utils import num_tokens_from_string
from baselines.llm_detector.prompts import THEORY_PROMPTS as LLM_PROMPTS
from baselines.self_refine.prompts import THEORY_PROMPTS as SR_PROMPTS

# Fixed detector meta-prompt (code/baselines/{llm_detector,self_refine}/detector.py).
# For non-attack main-table runs attack_notice is False, so this is the full system msg.
LLM_META = ("You are an AI text detection expert. Analyze text carefully and "
            "provide accurate assessments.")
# attack_notice path is not exercised on the main table; left empty here.
ATTACK_NOTICE = ""


def tok(s, model):
    return num_tokens_from_string(s or "", model)


# --------------------------------------------------------------------------
# tiktoken-estimate counters (visible text only): (prompt, completion, calls, thinking)
# --------------------------------------------------------------------------
def count_aha(sample, model):
    """AHA: players[role] is the role agent's memory = [system, user, assistant].
    Prompt = all non-assistant contents; completion = all assistant contents.
    Covers cd_rounds>1 automatically (extra assistant turns)."""
    prompt = compl = thinking = 0
    calls = 0
    for role, msgs in sample.get("players", {}).items():
        for m in msgs:
            t = tok(m.get("content", ""), model)
            if m.get("role") == "assistant":
                compl += t
                calls += 1
            else:
                prompt += t
    return prompt, compl, calls, thinking


def count_llm_detector(sample, model, theory, attack_notice):
    """Single call. Prompt = meta + template(text); completion = raw_response.
    thinking = reasoning summary (CoT-A / reasoning-effort variants), flagged."""
    text = sample.get("input_text", "")
    tmpl = LLM_PROMPTS.get(theory, LLM_PROMPTS["none"])

    if theory == "aha_init":
        meta = ("You are an expert AI text detector. Your task is to judge whether a text "
                "is AI-generated or human-written using careful, text-grounded analysis. "
                "Consider both stylistic evidence and alternative explanations for visible "
                f'artifacts. The text under evaluation is:\n"""{text}"""')
        prompt = tok(meta, model) + tok(tmpl.format(text=text), model)
    else:
        meta = (ATTACK_NOTICE + LLM_META) if attack_notice else LLM_META
        prompt = tok(meta, model) + tok(tmpl.format(text=text), model)

    compl = tok(sample.get("raw_response", ""), model)
    thinking = tok(sample.get("thinking", ""), model)
    return prompt, compl, 1, thinking


def _sr_history(transcript):
    """Reproduce SelfRefineDetector._build_history exactly (detector.py:222)."""
    lines = []
    for e in transcript:
        r = e["round"]
        if e["role"] == "proposer":
            c = e.get("confidence")
            c = f"{c:.2f}" if isinstance(c, (int, float)) else "0.50"
            lines.append(f"[Round {r} - Proposer] Verdict: {e.get('verdict')}, "
                         f"Confidence: {c}, Reasoning: {e.get('reasoning')}")
        elif e["role"] == "critic":
            lines.append(f"[Round {r} - Critic] Critique: {e.get('critique')}")
    return "\n".join(lines)


def count_self_refine(sample, model, theory, attack_notice):
    """1 + 2r calls. Rebuild each prompt from transcript to recover prompt tokens;
    completion = sum of transcript[*].raw."""
    text = sample.get("input_text", "")
    pr = SR_PROMPTS.get(theory, SR_PROMPTS["none"])
    transcript = sample.get("transcript", [])

    meta = (ATTACK_NOTICE + LLM_META) if attack_notice else LLM_META
    critic_meta = ATTACK_NOTICE  # critic gets a system msg only when attack_notice
    prompt = compl = thinking = 0
    calls = 0

    built = []
    last_judgment = {"verdict": "UNCERTAIN", "confidence": 0.5, "reasoning": ""}
    for e in transcript:
        compl += tok(e.get("raw", ""), model)
        calls += 1
        if e["role"] == "proposer" and e.get("round", 0) == 0:
            prompt += tok(meta, model) + tok(pr["proposer_initial"].format(text=text), model)
            last_judgment = {"verdict": e.get("verdict"), "confidence": e.get("confidence", 0.5),
                             "reasoning": e.get("reasoning", "")}
            built.append(e)
        elif e["role"] == "critic":
            cj = json.dumps(last_judgment, ensure_ascii=False)
            prompt += tok(critic_meta, model) + tok(pr["critic"].format(text=text, current_judgment=cj), model)
            built.append(e)
        elif e["role"] == "proposer":
            history = _sr_history(built)
            prompt += tok(meta, model) + tok(pr["proposer_refine"].format(text=text, history=history), model)
            last_judgment = {"verdict": e.get("verdict"), "confidence": e.get("confidence", 0.5),
                             "reasoning": e.get("reasoning", "")}
            built.append(e)
    return prompt, compl, calls, thinking


# --------------------------------------------------------------------------
# real-usage reader: (prompt, completion, total, calls) or None if no usage saved
# --------------------------------------------------------------------------
def usage_from_sample(method, sample):
    if method == "aha":
        u = sample.get("usage") or {}
        if not u:
            return None
        prompt = sum(v.get("prompt_tokens", 0) for v in u.values())
        compl = sum(v.get("completion_tokens", 0) for v in u.values())
        total = sum(v.get("total_tokens", 0) for v in u.values())
        return prompt, compl, total, len(u)
    u = sample.get("usage")
    if not u:
        return None
    calls = 1 if method == "llm_detector" else len(sample.get("transcript", []))
    return (u.get("prompt_tokens", 0), u.get("completion_tokens", 0),
            u.get("total_tokens", 0), calls)


# --------------------------------------------------------------------------
# run loading / dispatch
# --------------------------------------------------------------------------
def detect_method(run_dir):
    run_dir = Path(run_dir)
    if (run_dir / "run_config.json").exists() and (run_dir / "samples").is_dir():
        return "aha"
    cfg = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    return cfg.get("baseline_type", "llm_detector")


def load_model(run_dir, method):
    run_dir = Path(run_dir)
    if method == "aha":
        cfg = json.loads((run_dir / "run_config.json").read_text(encoding="utf-8"))
        return cfg.get("model_name") or cfg.get("model")
    cfg = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    return cfg.get("model") or cfg.get("model_name")


def iter_samples(run_dir, method):
    run_dir = Path(run_dir)
    sub = "samples" if method == "aha" else "individual_results"
    for p in sorted((run_dir / sub).glob("*.json")):
        yield p


def summarize(run_dir, from_usage=False):
    run_dir = Path(run_dir)
    method = detect_method(run_dir)
    model = load_model(run_dir, method)

    if method == "aha":
        theory = attack_notice = None
        label = "AHA"
    else:
        cfg = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
        theory = cfg.get("theory", "none")
        attack_notice = cfg.get("attack_notice", False)
        effort = cfg.get("reasoning_effort")
        if method == "self_refine":
            label = "Self-Refine"
        elif effort and effort != "none":
            label = f"CoT({effort})"
        elif theory == "cot":
            label = "CoT(prompt)"
        else:
            label = "LLM-judge"

    n = 0
    missing = 0
    tot_p = tot_c = tot_t = tot_total = 0.0
    tot_calls = 0.0
    for p in iter_samples(run_dir, method):
        d = json.loads(p.read_text(encoding="utf-8"))
        if from_usage:
            ur = usage_from_sample(method, d)
            if ur is None:
                missing += 1
                continue
            p_tok, c_tok, total_tok, calls = ur
            th = 0.0
        else:
            if method == "aha":
                p_tok, c_tok, calls, th = count_aha(d, model)
            elif method == "self_refine":
                p_tok, c_tok, calls, th = count_self_refine(d, model, theory, attack_notice)
            else:
                p_tok, c_tok, calls, th = count_llm_detector(d, model, theory, attack_notice)
            total_tok = p_tok + c_tok + th
        n += 1
        tot_p += p_tok
        tot_c += c_tok
        tot_t += th
        tot_total += total_tok
        tot_calls += calls

    if n == 0:
        raise SystemExit(f"[ERROR] no usable samples under {run_dir} "
                         f"(from_usage={from_usage}; missing={missing})")

    return {
        "label": label,
        "method": method,
        "model": model,
        "theory": theory,
        "n": n,
        "missing": missing,
        "prompt": tot_p / n,
        "compl": tot_c / n,
        "thinking": tot_t / n,
        "calls": tot_calls / n,
        "total": tot_total / n,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--baseline", required=True, help="run dir used as the 1.0x reference (usually LLM-judge)")
    ap.add_argument("--runs", nargs="+", required=True, help="one or more run dirs to compare")
    ap.add_argument("--from-usage", action="store_true",
                    help="read real response['usage'] (incl. hidden reasoning) instead of tiktoken-estimating visible text")
    ap.add_argument("--csv", default=None, help="optional path to also write a CSV")
    args = ap.parse_args()

    base = summarize(args.baseline, from_usage=args.from_usage)
    rows = [base] + [summarize(r, from_usage=args.from_usage) for r in args.runs]

    if args.from_usage:
        print("\n✓ REAL API usage — INCLUDES hidden reasoning tokens\n")
        hdr = f"| {'Method':<14} | {'model':<22} | {'N':>4} | {'calls':>5} | {'prompt':>8} | {'compl':>8} | {'total':>8} | {'×total':>7} |"
        print(hdr)
        print("|" + "---|" * (hdr.count("|") - 1))
        for r in rows:
            ratio = r["total"] / base["total"]
            tag = "  <= baseline" if r is base else ""
            miss = f" ({r['missing']} no-usage)" if r["missing"] else ""
            print(f"| {r['label']:<14} | {str(r['model'])[:22]:<22} | {r['n']:>4} | "
                  f"{r['calls']:>5.1f} | {r['prompt']:>8.0f} | {r['compl']:>8.0f} | "
                  f"{r['total']:>8.0f} | {ratio:>6.2f}× |{tag}{miss}")
    else:
        print("\n⚠️  visible tokens only — hidden reasoning tokens NOT counted (see --from-usage)\n")
        hdr = f"| {'Method':<14} | {'model':<22} | {'N':>4} | {'calls':>5} | {'prompt':>8} | {'compl':>8} | {'thinking':>8} | {'total':>8} | {'×total':>7} |"
        print(hdr)
        print("|" + "---|" * (hdr.count("|") - 1))
        for r in rows:
            ratio = r["total"] / base["total"]
            tag = "  <= baseline" if r is base else ""
            print(f"| {r['label']:<14} | {str(r['model'])[:22]:<22} | {r['n']:>4} | "
                  f"{r['calls']:>5.1f} | {r['prompt']:>8.0f} | {r['compl']:>8.0f} | "
                  f"{r['thinking']:>8.0f} | {r['total']:>8.0f} | {ratio:>6.2f}× |{tag}")
    print(f"\nbaseline = {base['label']} ({base['model']}, {base['n']} samples), "
          f"total = {base['total']:.0f} tok/sample")

    if args.csv:
        import csv
        with open(args.csv, "w", newline="") as f:
            w = csv.writer(f)
            cols = ["method", "model", "n", "calls_per_sample", "prompt_tok",
                    "completion_tok", "thinking_tok", "total_tok", "ratio_vs_baseline"]
            w.writerow(cols)
            for r in rows:
                w.writerow([r["label"], r["model"], r["n"], f"{r['calls']:.1f}",
                            f"{r['prompt']:.0f}", f"{r['compl']:.0f}", f"{r['thinking']:.0f}",
                            f"{r['total']:.0f}", f"{r['total'] / base['total']:.2f}"])
        print(f"CSV -> {args.csv}")


if __name__ == "__main__":
    main()
