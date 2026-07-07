"""
Auditor replay ablation: re-run ONLY the Auditor step of a historical Audit-SBD
run, reusing the stored Initial Judge / Challenger / Defender outputs so the
first three steps are never re-called.

Audit-SBD is a fixed 4-step pipeline (Initial Judge -> Challenger -> Defender ->
Auditor). The auditor depends solely on the conclusions of the first three
steps, all of which are persisted verbatim in the per-sample JSON. This script
replays them and calls the model once for the auditor only.

Usage (run from repo root, same as debate4detect.py):
    conda run -n d2d python3 code/replay_auditor.py \
        --replay-src output/0627/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_round1/20260627_091914 \
        --auditor-model openai/gpt-4.1-mini \
        -n 1
"""

import os
import json
import argparse
from datetime import datetime

from dotenv import load_dotenv
from tqdm import tqdm

from debate4detect import DetectionDebate
from utils.utils import compute_metrics, generate_report
from utils.extract_json import extract_json


def parse_args():
    parser = argparse.ArgumentParser(description="Auditor-only replay ablation for Audit-SBD.")
    parser.add_argument("--replay-src", type=str, required=True,
                        help="Historical audit_sbd run dir (must contain samples/ and run_config.json)")
    parser.add_argument("--auditor-model", type=str, required=True,
                        help="Auditor model to ablate (e.g. openai/gpt-4.1-mini)")
    parser.add_argument("-m", "--model-name", type=str, default="openai/gpt-5.1-instant",
                        help="Constructor model only (initial judge/challenger/defender are NOT called); default openai/gpt-5.1-instant")
    parser.add_argument("--audit-no-defender", action="store_true", default=False,
                        help="Set if the historical run was the no_defender variant (selects auditor_prompt_no_defender)")
    parser.add_argument("-o", "--output-root", type=str, default=None,
                        help="Output root (default: output/<MMDD>, matching scripts/*.sh)")
    parser.add_argument("-n", "--max-samples", type=int, default=-1,
                        help="Per-class sample limit; -1 for all. Smoke-test budget: N <= 1 only.")
    parser.add_argument("-k", "--api-key", type=str, default=None)
    parser.add_argument("-b", "--base-url", type=str, default=None)
    parser.add_argument("--reasoning-effort", type=str, default=None,
                        help="none / minimal / low / medium / high")
    parser.add_argument("--sample-ids", type=str, default=None,
                        help="Comma/space-separated subset to replay, e.g. 'ai1,ai26,human3'.")
    parser.add_argument("--temperature", type=float, default=0)
    return parser.parse_args()


def _short(model_name):
    # openai/gpt-4.1-mini -> gpt-4.1-mini, for directory naming
    return model_name.split("/", 1)[-1]


def main():
    current_script_path = os.path.abspath(__file__)
    MAD_path = current_script_path.rsplit("/", 2)[0]
    load_dotenv(os.path.join(MAD_path, ".env"))

    args = parse_args()
    openai_api_key = args.api_key or os.environ.get("OPENAI_API_KEY")
    base_url = args.base_url or os.environ.get("OPENAI_BASE_URL")

    replay_src = args.replay_src.rstrip("/")
    samples_dir = os.path.join(replay_src, "samples")
    run_config_path = os.path.join(replay_src, "run_config.json")
    if not (os.path.isdir(samples_dir) and os.path.isfile(run_config_path)):
        raise FileNotFoundError(
            f"--replay-src must contain samples/ and run_config.json: {replay_src}")

    historical_config = json.load(open(run_config_path, "r"))

    # Historical run_config.json has no data_source field; parse it from the
    # run dir name (e.g. gpt-5.1-instant_test_m4_audit_sbd_round1 -> test_m4).
    import re
    ds_match = re.search(r"(test_[a-z0-9_]+?)(?=_audit_sbd)", os.path.basename(os.path.dirname(replay_src)))
    historical_data_source = historical_config.get("data_source") or (ds_match.group(1) if ds_match else "?")
    print(f"[INFO] historical data_source: {historical_data_source}")

    judge_model = historical_config.get("judge_model_name")
    expected_model = args.model_name
    if judge_model and judge_model != expected_model:
        print(f"[WARN] historical judge_model={judge_model} != constructor "
              f"model_name={expected_model}; first three steps were produced by "
              f"{judge_model}, not {expected_model}. Aborting semantically clean replay.")
    print(f"[INFO] replaying auditor from: {replay_src}")
    print(f"[INFO] new auditor model: {args.auditor_model}")

    sample_files = sorted(f for f in os.listdir(samples_dir) if f.endswith(".json"))
    if args.sample_ids:
        import re as _re
        wanted = set()
        for tok in _re.split(r"[,\s]+", args.sample_ids.strip()):
            m = _re.match(r"^(human|ai)(\d+)$", tok)
            if m:
                wanted.add(f"{m.group(1)}{m.group(2)}.json")
        sample_files = [f for f in sample_files if f in wanted]
        print(f"[INFO] --sample-ids matched {len(sample_files)}/{len(wanted)} files")
    if args.max_samples > 0:
        picked = {}
        for fn in sample_files:
            lbl = "human" if fn.startswith("human") else "ai"
            if picked.get(lbl, 0) < args.max_samples:
                picked[lbl] = picked.get(lbl, 0) + 1
            else:
                continue
            picked.setdefault("__files__", []).append(fn)
        sample_files = picked.get("__files__", [])
    print(f"[INFO] samples to replay: {len(sample_files)}")

    # output dir: <output_root>/audit_sbd/<orig_run_dir>_replay_a=<auditor_short>/<timestamp>/
    output_root = args.output_root or os.path.join(MAD_path, "output", datetime.now().strftime("%m%d"))
    orig_run_dir = os.path.basename(os.path.dirname(replay_src))  # <model>_<dataset>_..._round1
    new_run_dir = f"{orig_run_dir}_replay_a={_short(args.auditor_model)}"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    save_file_dir = os.path.join(output_root, "audit_sbd", new_run_dir, timestamp)
    new_samples_dir = os.path.join(save_file_dir, "samples")
    os.makedirs(new_samples_dir, exist_ok=True)
    print(f"Output dir: {save_file_dir}")

    # run_config.json: mark replay provenance, keep historical prompts/settings
    new_run_config = dict(historical_config)
    new_run_config["replay"] = True
    new_run_config["replay_src"] = replay_src
    new_run_config["auditor_model_name"] = args.auditor_model
    new_run_config["temperature"] = args.temperature
    new_run_config["reasoning_effort"] = args.reasoning_effort
    with open(os.path.join(save_file_dir, "run_config.json"), "w") as f:
        json.dump(new_run_config, f, ensure_ascii=False, indent=4)

    names = ["Initial Judge", "Challenger", "Auditor"] if args.audit_no_defender \
        else ["Initial Judge", "Challenger", "Defender", "Auditor"]

    verdict_counts = {"HUMAN_WRITTEN": 0, "AI_GENERATED": 0, "": 0}
    all_preds, all_labels = [], []
    correct = total = 0

    for fn in tqdm(sample_files, desc="replay auditor"):
        sample = json.load(open(os.path.join(samples_dir, fn)))

        if "auditor_prompt" not in sample:
            print(f"[WARN] {fn} is not a complete audit_sbd sample (no auditor_prompt), skipping")
            verdict_counts[""] += 1
            all_preds.append("")
            all_labels.append(sample.get("true_label", ""))
            total += 1
            continue

        try:
            # Build a DetectionDebate from the historical save_file: prompts=sample
            # pours in the already-source_text-substituted templates (init_prompt's
            # replace becomes a no-op), and init_agents_audit_sbd creates agents +
            # set_meta_prompt WITHOUT calling any API.
            debate = DetectionDebate(
                model_name=args.model_name,
                num_players=len(names),
                openai_api_key=openai_api_key,
                prompts=sample,
                temperature=args.temperature,
                base_url=base_url,
                reasoning_effort=args.reasoning_effort,
                audit_sbd_mode=True,
                audit_no_defender=args.audit_no_defender,
                judge_model_name=judge_model or args.model_name,
                auditor_model_name=args.auditor_model,
            )

            # Restore historical memory for the first three steps so _save_players
            # persists them verbatim. DO NOT restore the Auditor (leave it as the
            # freshly-built agent) — it must see only its meta_prompt, no stale turn.
            for player in debate.players:
                if player.name != "Auditor":
                    player.memory_lst = sample["players"][player.name]

            # Reconstruct the three-step result dicts _audit_final consumes.
            initial_result = {
                "verdict": sample.get("initial_verdict", ""),
                "confidence": sample.get("initial_confidence", 0.0),
                "analysis": sample.get("initial_reasoning", ""),
            }
            cj = extract_json(sample["players"]["Challenger"][-1]["content"]) or {}
            challenge_result = {
                "challenge": sample.get("challenge", ""),
                "target_verdict": sample.get("challenge_target_verdict", ""),
                "confidence": cj.get("confidence", 0.0),
            }
            if args.audit_no_defender:
                defense_result = None
            else:
                df = extract_json(sample["players"]["Defender"][-1]["content"]) or {}
                defense_result = {
                    "defense": sample.get("defense", ""),
                    "qualified": sample.get("defender_qualified", df.get("qualified", False)),
                    "revised_verdict": df.get("revised_verdict", ""),
                    "confidence": sample.get("defense_confidence", df.get("confidence", 0.0)),
                }

            # The only API call in this pipeline.
            debate._audit_final(initial_result, challenge_result, defense_result)
            # Flush agent memory back into save_file['players']: the first three
            # steps were restored verbatim from history; the Auditor holds the
            # fresh run. Without this, save_file['players'] would still be the
            # historical dict from prompts=sample (stale auditor).
            debate._save_players()
            debate.save_file_to_json(os.path.join(new_samples_dir, fn))

            verdict = debate.save_file.get("verdict", "")
            verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1
            pred = "ai" if verdict == "AI_GENERATED" else ("human" if verdict == "HUMAN_WRITTEN" else "")
            label = sample.get("true_label", "")
            all_preds.append(pred)
            all_labels.append(label)
            if pred == label:
                correct += 1
            total += 1
            print(f"[{fn}] true={label}, pred={pred}, accept_initial={debate.save_file.get('accept_initial')}, running acc={correct}/{total}")
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            print(f"[ERROR] {fn} failed, skipping:\n{tb}")
            with open(os.path.join(new_samples_dir, fn), "w") as ef:
                json.dump({"source_text": sample.get("source_text", ""), "true_label": sample.get("true_label", ""),
                           "verdict": "", "success": False, "error": str(e), "traceback": tb},
                          ef, ensure_ascii=False, indent=4)
            verdict_counts[""] = verdict_counts.get("", 0) + 1
            all_preds.append("")
            all_labels.append(sample.get("true_label", ""))
            total += 1
            continue

    metrics = compute_metrics(all_preds, all_labels, positive="ai")

    # generate_report reads args.{data_source,model_name,temperature,max_round,max_samples}
    report_args = argparse.Namespace(
        data_source=historical_data_source,
        model_name=args.model_name,
        temperature=args.temperature,
        max_round=1,
        max_samples=args.max_samples,
    )
    report_path = generate_report(metrics, verdict_counts, report_args, timestamp, save_file_dir)
    print(f"\n===== Replay Results (auditor={args.auditor_model}) =====")
    print(f"Accuracy: {metrics['correct']}/{metrics['total']} = {metrics['accuracy']:.2%}")
    print(f"Report saved to: {report_path}")


if __name__ == "__main__":
    main()
