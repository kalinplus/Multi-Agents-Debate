"""
Self-Refine baseline detector for AI text detection.
Iterative: Proposer judges -> Critic reviews -> Proposer refines, for N rounds.
Reference: Self-Refine (Madaan et al., 2023), arXiv:2303.17651
"""
import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Dict, List, Optional

# Add code/ to path
CODE_DIR = Path(__file__).resolve().parents[2]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from utils.agent import Agent, resolve_credentials
from utils.extract_json import extract_json
from baselines.base import BaseDetector
from baselines.self_refine.prompts import THEORY_PROMPTS
from debate4detect import ATTACK_PERTURBATION_NOTICE
from dataloader import load_data

MAX_COMPLETION_TOKENS = 4096


class SelfRefineDetector(BaseDetector):
    VERDICT_AI_GENERATED = "AI_GENERATED"
    VERDICT_HUMAN_WRITTEN = "HUMAN_WRITTEN"
    VERDICT_UNCERTAIN = "UNCERTAIN"

    def __init__(
        self,
        model_name: str = "gpt-5.1",
        temperature: float = 0.0,
        sleep_time: float = 1.0,
        rounds: int = 1,
        reasoning_effort: str = None,
        api_key: str = None,
        base_url: str = None,
        theory: str = "none",
        attack_notice: bool = False,
    ):
        if theory not in THEORY_PROMPTS:
            raise ValueError(f"Theory '{theory}' not in {list(THEORY_PROMPTS.keys())}")
        self.theory = theory
        self.prompts = THEORY_PROMPTS[theory]
        self.model_name = model_name
        self.temperature = temperature
        self.sleep_time = sleep_time
        self.rounds = rounds
        self.reasoning_effort = reasoning_effort
        self.api_key, self.base_url = resolve_credentials(model_name, api_key, base_url)
        self.attack_notice = attack_notice

        self.proposer = Agent(model_name=model_name, name="SelfRefineProposer",
                              temperature=temperature, sleep_time=sleep_time, reasoning_effort=reasoning_effort)
        # Same system prompt as the LLM-judge baseline.
        meta_prompt = "You are an AI text detection expert. Analyze text carefully and provide accurate assessments."
        if self.attack_notice:
            meta_prompt = ATTACK_PERTURBATION_NOTICE + meta_prompt
        self.proposer.set_meta_prompt(meta_prompt)
        self.critic = Agent(model_name=model_name, name="SelfRefineCritic",
                            temperature=temperature, sleep_time=sleep_time, reasoning_effort=reasoning_effort)
        if self.attack_notice:
            self.critic.set_meta_prompt(ATTACK_PERTURBATION_NOTICE)

    def detect(self, text: str, label: str, output_path: Path = None) -> Dict:
        if not text or not text.strip():
            raise ValueError("Input text cannot be empty")

        # proposer/critic are reused across the whole dataset; reset their running
        # usage totals so result['usage'] reflects THIS sample, not a cumulative sum.
        for _ag in (self.proposer, self.critic):
            _ag.total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

        transcript = []

        # Step 1: initial judgment
        raw_initial = self.proposer.query(
            messages=[{"role": "user", "content": self.prompts["proposer_initial"].format(text=text)}],
            max_tokens=MAX_COMPLETION_TOKENS,
            api_key=self.api_key,
            temperature=self.temperature,
            base_url=self.base_url,
        )
        parsed_initial = self._parse_proposer_response(raw_initial)
        transcript.append({"role": "proposer", "round": 0, "verdict": parsed_initial["verdict"], "confidence": parsed_initial["confidence"], "reasoning": parsed_initial["reasoning"], "raw": raw_initial})

        # Step 2: iterative refine
        current_judgment = parsed_initial
        raw_refined = raw_initial
        for r in range(1, self.rounds + 1):
            # critic
            raw_critique = self.critic.query(
                messages=[{"role": "user", "content": self.prompts["critic"].format(text=text, current_judgment=json.dumps(current_judgment, ensure_ascii=False))}],
                max_tokens=MAX_COMPLETION_TOKENS,
                api_key=self.api_key,
                temperature=self.temperature,
                base_url=self.base_url,
            )
            parsed_critique = self._parse_critic_response(raw_critique)
            transcript.append({"role": "critic", "round": r, "critique": parsed_critique["critique"], "raw": raw_critique})

            # proposer refine
            history = self._build_history(transcript)
            raw_refined = self.proposer.query(
                messages=[{"role": "user", "content": self.prompts["proposer_refine"].format(text=text, history=history)}],
                max_tokens=MAX_COMPLETION_TOKENS,
                api_key=self.api_key,
                temperature=self.temperature,
                base_url=self.base_url,
            )
            parsed_refined = self._parse_proposer_response(raw_refined)
            transcript.append({"role": "proposer", "round": r, "verdict": parsed_refined["verdict"], "confidence": parsed_refined["confidence"], "reasoning": parsed_refined["reasoning"], "raw": raw_refined})

            current_judgment = parsed_refined

        result = {
            "baseline_type": "self_refine",
            "rounds": self.rounds,
            "model": self.model_name,
            "temperature": self.temperature,
            "true_label": label,
            "verdict": current_judgment["verdict"],
            "confidence": current_judgment["confidence"],
            "detection_score": current_judgment["confidence"],
            "judge_reasoning": current_judgment["reasoning"],
            "transcript": transcript,
            "input_text": text,
            "judge_raw_response": raw_refined,
            "usage": {k: self.proposer.total_usage.get(k, 0) + self.critic.total_usage.get(k, 0)
                      for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
        }

        if output_path:
            self._save_result(result, output_path)

        return result

    def detect_dataset(self, data: Dict, data_source: str, output_dir: Optional[Path] = None,
                       resume_dir: Optional[Path] = None) -> Dict:
        if not data or "original" not in data or "sampled" not in data:
            raise ValueError("Data must contain 'original' and 'sampled' keys")

        results = []
        skip_set = set()

        if resume_dir:
            resume_dir = Path(resume_dir)
            existing_dir = resume_dir / "individual_results"
            if existing_dir.exists():
                for f in existing_dir.iterdir():
                    skip_set.add(f.stem)

        if output_dir:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            individual_dir = output_dir / "individual_results"
            individual_dir.mkdir(parents=True, exist_ok=True)
        else:
            individual_dir = None

        for idx, text in enumerate(data["original"]):
            key = f"human_{idx:04d}"
            if key in skip_set:
                results.append(json.loads((resume_dir / "individual_results" / f"{key}.json").read_text(encoding="utf-8")))
                print(f"[SKIP] {key} (already exists)")
                continue
            output_path = individual_dir / f"{key}.json" if individual_dir else None
            try:
                result = self.detect(text=text, label="human", output_path=output_path)
            except Exception as e:
                print(f"[ERROR] Failed to process {key}: {e}")
                traceback.print_exc()
                result = self._fallback_result(text=text, label="human", error=e)
                if output_path:
                    self._save_result(result, output_path)
            results.append(result)
            print(f"[INFO] {key} | Verdict: {result['verdict']}")

        for idx, text in enumerate(data["sampled"]):
            key = f"ai_{idx:04d}"
            if key in skip_set:
                results.append(json.loads((resume_dir / "individual_results" / f"{key}.json").read_text(encoding="utf-8")))
                print(f"[SKIP] {key} (already exists)")
                continue
            output_path = individual_dir / f"{key}.json" if individual_dir else None
            try:
                result = self.detect(text=text, label="ai", output_path=output_path)
            except Exception as e:
                print(f"[ERROR] Failed to process {key}: {e}")
                traceback.print_exc()
                result = self._fallback_result(text=text, label="ai", error=e)
                if output_path:
                    self._save_result(result, output_path)
            results.append(result)
            print(f"[INFO] {key} | Verdict: {result['verdict']}")

        metrics = _calculate_metrics(results)
        summary = {
            "total_samples": len(results),
            "metrics": metrics,
        }

        if output_dir:
            config = {
                "baseline_type": "self_refine",
                "data_source": data_source,
                "model": self.model_name,
                "temperature": self.temperature,
                "rounds": self.rounds,
                "theory": self.theory,
                "attack_notice": self.attack_notice,
                "max_samples_per_class": len(data["original"]),
                "actual_samples": len(results),
            }
            _save_dataset_summary(output_dir=output_dir, config=config, metrics=metrics, results=results)

        return {
            "results": results,
            "summary": summary,
            "metrics": metrics,
        }

    def _build_history(self, transcript: List[Dict]) -> str:
        lines = []
        for entry in transcript:
            r = entry["round"]
            if entry["role"] == "proposer":
                lines.append(f"[Round {r} - Proposer] Verdict: {entry['verdict']}, Confidence: {entry['confidence']:.2f}, Reasoning: {entry['reasoning']}")
            elif entry["role"] == "critic":
                lines.append(f"[Round {r} - Critic] Critique: {entry['critique']}")
        return "\n".join(lines)

    def _parse_proposer_response(self, response: str) -> Dict:
        parsed = extract_json(response)
        if parsed is None:
            # Salvage common truncation: a response missing only the closing brace.
            stripped = response.strip()
            if stripped.startswith("{") and not stripped.endswith("}"):
                try:
                    parsed = json.loads(stripped + "}")
                except json.JSONDecodeError:
                    parsed = None
        if parsed is None:
            print("[WARNING] Could not extract JSON from proposer response")
            return {"verdict": self.VERDICT_UNCERTAIN, "confidence": 0.5, "reasoning": "Failed to parse response"}

        verdict = parsed.get("verdict", self.VERDICT_UNCERTAIN)
        if verdict not in {self.VERDICT_AI_GENERATED, self.VERDICT_HUMAN_WRITTEN}:
            print(f"[WARNING] Invalid proposer verdict '{verdict}', defaulting to UNCERTAIN")
            verdict = self.VERDICT_UNCERTAIN

        try:
            confidence = float(parsed.get("confidence", 0.5))
            confidence = max(0.0, min(1.0, confidence))
        except (ValueError, TypeError):
            confidence = 0.5

        return {"verdict": verdict, "confidence": confidence, "reasoning": parsed.get("reasoning", "")}

    def _parse_critic_response(self, response: str) -> Dict:
        parsed = extract_json(response)
        if parsed is None or "critique" not in parsed:
            print("[WARNING] Could not extract critique from critic response")
            return {"critique": ""}
        return {"critique": parsed["critique"]}

    def _save_result(self, result: Dict, output_path: Path):
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as handle:
            json.dump(result, handle, ensure_ascii=False, indent=2)

    def _fallback_result(self, text: str, label: str, error: Exception) -> Dict:
        # Record a counted (UNCERTAIN) result instead of dropping the sample,
        # so abnormal verdicts do not shrink the metric denominator. Mirrors
        # how llm_detector counts parse failures.
        return {
            "baseline_type": "self_refine",
            "rounds": self.rounds,
            "model": self.model_name,
            "temperature": self.temperature,
            "true_label": label,
            "verdict": self.VERDICT_UNCERTAIN,
            "confidence": 0.5,
            "detection_score": 0.5,
            "judge_reasoning": f"Processing failed: {error}",
            "transcript": [],
            "input_text": text,
            "judge_raw_response": None,
        }


def _calculate_metrics(results: List[Dict]) -> Dict:
    """Calculate accuracy, precision, recall, F1"""
    correct = 0
    tp = fp = fn = tn = 0
    for r in results:
        true_label = r.get('true_label', '')
        verdict = r.get('verdict', '')
        is_ai_true = (true_label == 'ai')
        is_ai_pred = (verdict == 'AI_GENERATED')
        if is_ai_true == is_ai_pred:
            correct += 1
        if is_ai_true and is_ai_pred:
            tp += 1
        elif not is_ai_true and is_ai_pred:
            fp += 1
        elif is_ai_true and not is_ai_pred:
            fn += 1
        else:
            tn += 1

    total = len(results)
    accuracy = correct / total if total else 0
    precision = tp / (tp + fp) if (tp + fp) else 0
    recall = tp / (tp + fn) if (tp + fn) else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0

    return {
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def _save_dataset_summary(output_dir: Path, config: Dict, metrics: Dict, results: List[Dict]):
    with open(output_dir / "config.json", "w", encoding="utf-8") as handle:
        json.dump(config, handle, ensure_ascii=False, indent=2)

    with open(output_dir / "metrics.json", "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, ensure_ascii=False, indent=2)

    verdict_counts = {}
    correct = 0
    for result in results:
        verdict = result["verdict"]
        verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1
        if result["true_label"] == "ai" and verdict == "AI_GENERATED":
            correct += 1
        if result["true_label"] == "human" and verdict == "HUMAN_WRITTEN":
            correct += 1

    accuracy = correct / len(results) if results else 0.0
    with open(output_dir / "summary_report.txt", "w", encoding="utf-8") as handle:
        handle.write("=" * 60 + "\n")
        handle.write("Self-Refine Dataset Detection Report\n")
        handle.write("=" * 60 + "\n\n")
        handle.write("Configuration:\n")
        for key, value in config.items():
            handle.write(f"  {key}: {value}\n")
        handle.write("\n" + "=" * 60 + "\n")
        handle.write("Results Summary:\n")
        handle.write("=" * 60 + "\n")
        handle.write(f"Total samples processed: {len(results)}\n")
        handle.write("\nVerdict Distribution:\n")
        for verdict, count in verdict_counts.items():
            handle.write(f"  {verdict}: {count}\n")
        handle.write(f"\nCorrect predictions: {correct}/{len(results)} ({accuracy:.2%})\n")
        handle.write("\n" + "=" * 60 + "\n")
        handle.write("Evaluation Metrics:\n")
        handle.write("=" * 60 + "\n")
        for key, value in metrics.items():
            if isinstance(value, float):
                handle.write(f"  {key}: {value:.4f}\n")
            else:
                handle.write(f"  {key}: {value}\n")


def parse_args():
    parser = argparse.ArgumentParser(description="Self-Refine baseline for AI text detection")
    parser.add_argument("--data-source", type=str, default="test_raid",
                        help="Data source to use, e.g. test_raid/test_m4/test_detectrl_multillm/test_realdet/test_evobench/test_cred/test_hart/test_apt/test_imbd")
    parser.add_argument("--max-samples", type=int, default=-1, help="Max samples per class (-1 for all)")
    parser.add_argument("--model", "-m", type=str, default="gpt-5.1")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--sleep", type=float, default=1.0)
    parser.add_argument("--rounds", type=int, default=1, help="Refinement rounds")
    parser.add_argument("--theory", type=str, default="none",
                        choices=["none", "polished"],
                        help="Detection prompt variant")
    parser.add_argument("--reasoning-effort", type=str, default=None,
                        choices=["none", "low", "medium", "high"],
                        help="Reasoning effort (none to disable thinking for DeepSeek)")
    parser.add_argument("--api-key", "-k", type=str, default=None, help="OpenAI API key")
    parser.add_argument("--base-url", "-b", type=str, default=None, help="OpenAI API base URL")
    parser.add_argument("--output-dir", "-o", type=str, default="Results")
    parser.add_argument("--attack-type", type=str, default=None,
                        help="Attack type for raid_attacks dataset (e.g. homoglyph, paraphrase)")
    parser.add_argument("--attack-notice", action="store_true", default=False,
                        help="Prepend the adversarial-perturbation notice to the detection prompt (for RAID attack datasets)")
    parser.add_argument("--resume-dir", type=str, default=None,
                        help="Existing run directory to resume from")
    return parser.parse_args()


def build_output_dir(args) -> Path:
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    dataset_suffix = f"_{args.attack_type}" if args.attack_type else ""
    return (
        Path(args.output_dir)
        / "self_refine"
        / f"{args.data_source}{dataset_suffix}"
        / args.model.replace("/", "_")
        / f"T{args.temperature}_r{args.rounds}"
        / args.theory
        / f"run_{timestamp}"
    )


def main():
    args = parse_args()

    if args.resume_dir:
        output_dir = Path(args.resume_dir)
        print(f"[RESUME] Continuing from {output_dir}")
    else:
        output_dir = build_output_dir(args)
        output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("Self-Refine Baseline Detection")
    print("=" * 60)
    print(f"Data source: {args.data_source}")
    print(f"Model: {args.model}")
    print(f"Temperature: {args.temperature}")
    print(f"Rounds: {args.rounds}")
    print(f"Max samples: {args.max_samples if args.max_samples > 0 else 'All'}")
    print(f"Output dir: {output_dir}")
    print("=" * 60)

    data, _ = load_data(args)
    detector = SelfRefineDetector(
        model_name=args.model,
        temperature=args.temperature,
        sleep_time=args.sleep,
        rounds=args.rounds,
        theory=args.theory,
        reasoning_effort=args.reasoning_effort,
        api_key=args.api_key,
        base_url=args.base_url,
        attack_notice=args.attack_notice,
    )
    result = detector.detect_dataset(
        data=data, data_source=args.data_source,
        output_dir=output_dir, resume_dir=Path(args.resume_dir) if args.resume_dir else None,
    )

    print("=" * 60)
    print("Self-Refine run completed")
    print(f"Results saved to: {output_dir}")
    print(f"Accuracy: {result['metrics']['accuracy']:.4f}")
    print("=" * 60)


if __name__ == "__main__":
    main()
