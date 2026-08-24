"""
LLM-based baseline detector implementation
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

# Add code/ to path
CODE_DIR = Path(__file__).resolve().parents[2]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from utils.agent import Agent, resolve_credentials
from utils.extract_json import extract_json
from baselines.llm_detector.prompts import THEORY_PROMPTS
from debate4detect import ATTACK_PERTURBATION_NOTICE
from dataloader import load_data

MAX_COMPLETION_TOKENS = 4096


class LLMDetector:
    """Baseline detector using single LLM call for AI text detection"""

    VERDICT_AI_GENERATED = "AI_GENERATED"
    VERDICT_HUMAN_WRITTEN = "HUMAN_WRITTEN"
    VERDICT_UNCERTAIN = "UNCERTAIN"

    def __init__(
        self,
        model_name: str = "gpt-5.1",
        temperature: float = 0.0,
        sleep_time: float = 1.0,
        theory: str = "none",
        reasoning_effort: str = None,
        api_key: str = None,
        base_url: str = None,
        attack_notice: bool = False,
    ):
        if theory not in THEORY_PROMPTS:
            raise ValueError(f"Theory '{theory}' not in {list(THEORY_PROMPTS.keys())}")

        self.model_name = model_name
        self.temperature = temperature
        self.sleep_time = sleep_time
        self.theory = theory
        self.reasoning_effort = reasoning_effort
        self.api_key, self.base_url = resolve_credentials(model_name, api_key, base_url)
        self.attack_notice = attack_notice

        self.agent = Agent(
            model_name=model_name,
            name="LLMDetector",
            temperature=temperature,
            sleep_time=sleep_time,
            reasoning_effort=reasoning_effort
        )
        meta_prompt = "You are an AI text detection expert. Analyze text carefully and provide accurate assessments."
        if self.attack_notice:
            meta_prompt = ATTACK_PERTURBATION_NOTICE + meta_prompt
        self.agent.set_meta_prompt(meta_prompt)

    def detect(self, text: str, label: str, output_path: Path = None) -> Dict:
        """
        Detect whether text is AI-generated

        Args:
            text: Text to analyze
            label: Ground truth label ("human" or "ai")
            output_path: Optional path to save detailed results

        Returns:
            Dict with verdict, detection_score, summary, and raw_response
        """
        if not text or not text.strip():
            raise ValueError("Input text cannot be empty")

        # The agent instance is reused across the whole dataset; reset its running
        # usage total so result['usage'] reflects THIS sample, not a cumulative sum.
        self.agent.total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

        # aha_init: meta prompt mirrors AHA Initial Judge (config4detect_audit_sbd.json:
        # initial_meta_prompt), with the source text embedded in the system message.
        if self.theory == "aha_init":
            meta = ("You are an expert AI text detector. Your task is to judge whether a text "
                    "is AI-generated or human-written using careful, text-grounded analysis. "
                    "Consider both stylistic evidence and alternative explanations for visible "
                    f'artifacts. The text under evaluation is:\n"""{text}"""')
            if self.attack_notice:
                meta = ATTACK_PERTURBATION_NOTICE + meta
            self.agent.set_meta_prompt(meta)

        prompt = self._build_prompt(text)

        response = self.agent.query(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=MAX_COMPLETION_TOKENS,
            api_key=self.api_key,
            temperature=self.temperature,
            base_url=self.base_url
        )

        if self.theory == "4class":
            result = self._parse_response_4class(response)
        else:
            result = self._parse_response(response)
        result['raw_response'] = response
        if self.agent.last_thinking:
            result['thinking'] = self.agent.last_thinking
        result['model'] = self.model_name
        result['temperature'] = self.temperature
        result['reasoning_effort'] = self.reasoning_effort
        result['true_label'] = label
        result['usage'] = self.agent.total_usage

        if output_path:
            self._save_result(result, text, output_path)
            print(f"[INFO] Saved result to {output_path}")

        return result

    def _build_prompt(self, text: str) -> str:
        """Build detection prompt based on selected theory"""
        return THEORY_PROMPTS[self.theory].format(text=text)

    def _parse_response(self, response: str) -> Dict:
        """Parse LLM response to extract verdict, confidence, and reasoning"""
        json_data = extract_json(response)

        if json_data is None:
            print(f"[WARNING] Could not extract JSON from response")
            print(f"[DEBUG] Raw response:\n{response[:500]}")
            return {
                "verdict": self.VERDICT_UNCERTAIN,
                "detection_score": 0.5,
                "summary": "Failed to parse response"
            }

        verdict = json_data.get("verdict", self.VERDICT_UNCERTAIN)
        if verdict not in [self.VERDICT_AI_GENERATED, self.VERDICT_HUMAN_WRITTEN, self.VERDICT_UNCERTAIN]:
            print(f"[WARNING] Invalid verdict '{verdict}', defaulting to UNCERTAIN")
            verdict = self.VERDICT_UNCERTAIN

        try:
            confidence = float(json_data.get("confidence", 0.5))
            confidence = max(0.0, min(1.0, confidence))
        except (ValueError, TypeError):
            print(f"[WARNING] Invalid confidence value, defaulting to 0.5")
            confidence = 0.5

        reasoning = json_data.get("reasoning") or json_data.get("analysis") or ""

        return {
            "verdict": verdict,
            "detection_score": confidence,
            "summary": reasoning
        }

    def _parse_response_4class(self, response: str) -> Dict:
        """Parse LLM response for 4-class (level0-3) detection."""
        VALID_LEVELS = ["level0", "level1", "level2", "level3"]
        json_data = extract_json(response)

        if json_data is None:
            print(f"[WARNING] Could not extract JSON from response")
            print(f"[DEBUG] Raw response:\n{response[:500]}")
            return {
                "verdict": self.VERDICT_UNCERTAIN,
                "detection_score": 0.5,
                "summary": "Failed to parse response"
            }

        level = json_data.get("level", self.VERDICT_UNCERTAIN)
        if level not in VALID_LEVELS:
            print(f"[WARNING] Invalid level '{level}', defaulting to UNCERTAIN")
            level = self.VERDICT_UNCERTAIN

        try:
            confidence = float(json_data.get("confidence", 0.5))
            confidence = max(0.0, min(1.0, confidence))
        except (ValueError, TypeError):
            print(f"[WARNING] Invalid confidence value, defaulting to 0.5")
            confidence = 0.5

        reasoning = json_data.get("reasoning", "")

        return {
            "verdict": level,
            "detection_score": confidence,
            "summary": reasoning
        }

    def _save_result(self, result: Dict, text: str, output_path: Path):
        """Save detection result to file"""
        output_path.parent.mkdir(parents=True, exist_ok=True)

        save_data = {
            "input_text": text,
            "verdict": result["verdict"],
            "detection_score": result["detection_score"],
            "summary": result["summary"],
            "raw_response": result["raw_response"],
            "model": result["model"],
            "temperature": result["temperature"],
            "reasoning_effort": result.get("reasoning_effort"),
            "thinking": result.get("thinking"),
            "usage": result.get("usage"),
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(save_data, f, ensure_ascii=False, indent=2)

    def detect_dataset(
        self,
        data: Dict,
        output_dir: Optional[Path] = None
    ) -> Dict:
        """
        Dataset detection with result collection and analysis
        """
        if self.theory == "4class":
            return self._detect_dataset_multiclass(data, output_dir)

        if not data or 'original' not in data or 'sampled' not in data:
            raise ValueError("Data must contain 'original' and 'sampled' keys")

        if output_dir:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

        individual_dir = output_dir / "individual_results" if output_dir else None
        if individual_dir:
            individual_dir.mkdir(parents=True, exist_ok=True)

        results = []
        total_texts = len(data['original']) + len(data['sampled'])
        print(f"[INFO] Starting dataset detection on {total_texts} texts...")

        # Process human texts
        print(f"\n[INFO] Processing {len(data['original'])} human texts...")
        for idx, text in enumerate(data['original']):
            print(f"\n[INFO] Processing human_{idx:04d}...")
            text_output_path = individual_dir / f"human_{idx:04d}.json" if individual_dir else None
            result = self.detect(text, label="human", output_path=text_output_path)
            results.append(result)

        # Process AI texts
        print(f"\n[INFO] Processing {len(data['sampled'])} AI texts...")
        for idx, text in enumerate(data['sampled']):
            print(f"\n[INFO] Processing ai_{idx:04d}...")
            text_output_path = individual_dir / f"ai_{idx:04d}.json" if individual_dir else None
            result = self.detect(text, label="ai", output_path=text_output_path)
            results.append(result)

        # Calculate metrics
        metrics = _calculate_metrics(results)

        # Save summary
        if output_dir:
            config = {
                "baseline_type": "llm_detector",
                "model": self.model_name,
                "temperature": self.temperature,
                "theory": self.theory,
                "reasoning_effort": self.reasoning_effort,
                "attack_notice": self.attack_notice,
                "total_samples": len(results)
            }
            _save_summary(output_dir, config, metrics, results)
            print(f"\n[INFO] Dataset summary saved to {output_dir}")

        # Build summary for return
        verdict_counts = {}
        for result in results:
            verdict = result.get("verdict", self.VERDICT_UNCERTAIN)
            verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1

        summary = {
            "total_samples": len(results),
            "verdict_distribution": verdict_counts,
            "evaluation_metrics": metrics
        }

        return {
            "results": results,
            "summary": summary
        }

    def _detect_dataset_multiclass(
        self,
        data: Dict,
        output_dir: Optional[Path] = None
    ) -> Dict:
        """4-class (level0-3) dataset detection."""
        levels = ["level0", "level1", "level2", "level3"]
        if not data or not all(lv in data for lv in levels):
            raise ValueError("4-class data must contain level0-3 keys")

        if output_dir:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

        individual_dir = output_dir / "individual_results" if output_dir else None
        if individual_dir:
            individual_dir.mkdir(parents=True, exist_ok=True)

        results = []
        total_texts = sum(len(data[lv]) for lv in levels)
        print(f"[INFO] Starting 4-class detection on {total_texts} texts...")

        for lv in levels:
            print(f"\n[INFO] Processing {len(data[lv])} {lv} texts...")
            for idx, text in enumerate(data[lv]):
                print(f"\n[INFO] Processing {lv}_{idx:04d}...")
                text_output_path = individual_dir / f"{lv}_{idx:04d}.json" if individual_dir else None
                result = self.detect(text, label=lv, output_path=text_output_path)
                results.append(result)

        metrics = _calculate_metrics_multiclass(results, levels)

        if output_dir:
            config = {
                "baseline_type": "llm_detector",
                "task": "4class",
                "model": self.model_name,
                "temperature": self.temperature,
                "theory": self.theory,
                "reasoning_effort": self.reasoning_effort,
                "total_samples": len(results)
            }
            _save_summary_multiclass(output_dir, config, metrics, results)
            print(f"\n[INFO] Dataset summary saved to {output_dir}")

        verdict_counts = {}
        for result in results:
            verdict = result.get("verdict", self.VERDICT_UNCERTAIN)
            verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1

        summary = {
            "task": "4class",
            "total_samples": len(results),
            "verdict_distribution": verdict_counts,
            "evaluation_metrics": metrics
        }

        return {
            "results": results,
            "summary": summary
        }


def _calculate_metrics(results: List[Dict]) -> Dict:
    """Calculate accuracy, precision, recall, F1 from results"""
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


def _save_summary(output_dir: Path, config: Dict, metrics: Dict, results: List[Dict]):
    """Save summary report"""
    with open(output_dir / "config.json", 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    with open(output_dir / "metrics.json", 'w', encoding='utf-8') as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)

    verdict_counts = {}
    for result in results:
        verdict = result['verdict']
        verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1

    with open(output_dir / "summary_report.txt", 'w', encoding='utf-8') as f:
        f.write("=" * 60 + "\n")
        f.write("LLM Detector Detection Report\n")
        f.write("=" * 60 + "\n\n")
        f.write("Configuration:\n")
        for key, value in config.items():
            f.write(f"  {key}: {value}\n")
        f.write("\n" + "=" * 60 + "\n")
        f.write("Results Summary:\n")
        f.write("=" * 60 + "\n")
        f.write(f"Total samples processed: {len(results)}\n")
        f.write("\nVerdict Distribution:\n")
        for verdict, count in verdict_counts.items():
            f.write(f"  {verdict}: {count}\n")

        correct = sum(1 for r in results
                      if (r['true_label'] == 'ai' and r['verdict'] == 'AI_GENERATED')
                      or (r['true_label'] == 'human' and r['verdict'] == 'HUMAN_WRITTEN'))
        accuracy = correct / len(results) if results else 0
        f.write(f"\nCorrect predictions: {correct}/{len(results)} ({accuracy:.2%})\n")

        if metrics:
            f.write("\n" + "=" * 60 + "\n")
            f.write("Evaluation Metrics:\n")
            f.write("=" * 60 + "\n")
            for key, value in metrics.items():
                if isinstance(value, float):
                    f.write(f"  {key}: {value:.4f}\n")
                else:
                    f.write(f"  {key}: {value}\n")

    print(f"\n[INFO] Summary saved to {output_dir}")


def _calculate_metrics_multiclass(results: List[Dict], levels: List[str]) -> Dict:
    """Calculate accuracy, macro P/R/F1, per-level metrics and confusion matrix."""
    total = len(results)
    correct = sum(1 for r in results if r.get("true_label") == r.get("verdict"))

    confusion = {t: {p: 0 for p in levels} for t in levels}
    for r in results:
        t, p = r.get("true_label"), r.get("verdict")
        if t in confusion and p in confusion[t]:
            confusion[t][p] += 1

    per_level = {}
    precisions, recalls, f1s = [], [], []
    for lv in levels:
        tp = confusion[lv][lv]
        fp = sum(confusion[t][lv] for t in levels) - tp
        fn = sum(confusion[lv][p] for p in levels) - tp
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        per_level[lv] = {"precision": precision, "recall": recall, "f1": f1}
        precisions.append(precision)
        recalls.append(recall)
        f1s.append(f1)

    return {
        "accuracy": correct / total if total else 0,
        "macro_precision": sum(precisions) / len(levels),
        "macro_recall": sum(recalls) / len(levels),
        "macro_f1": sum(f1s) / len(levels),
        "per_level": per_level,
        "confusion_matrix": confusion,
    }


def _save_summary_multiclass(output_dir: Path, config: Dict, metrics: Dict, results: List[Dict]):
    """Save 4-class summary report."""
    with open(output_dir / "config.json", 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    with open(output_dir / "metrics.json", 'w', encoding='utf-8') as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)

    verdict_counts = {}
    for result in results:
        verdict = result['verdict']
        verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1

    with open(output_dir / "summary_report.txt", 'w', encoding='utf-8') as f:
        f.write("=" * 60 + "\n")
        f.write("LLM Detector 4-Class Detection Report\n")
        f.write("=" * 60 + "\n\n")
        f.write("Configuration:\n")
        for key, value in config.items():
            f.write(f"  {key}: {value}\n")
        f.write("\n" + "=" * 60 + "\n")
        f.write("Results Summary:\n")
        f.write("=" * 60 + "\n")
        f.write(f"Total samples processed: {len(results)}\n")
        f.write("\nVerdict Distribution:\n")
        for verdict, count in verdict_counts.items():
            f.write(f"  {verdict}: {count}\n")
        f.write(f"\nAccuracy: {metrics['accuracy']:.4f}\n")
        f.write(f"Macro Precision: {metrics['macro_precision']:.4f}\n")
        f.write(f"Macro Recall: {metrics['macro_recall']:.4f}\n")
        f.write(f"Macro F1: {metrics['macro_f1']:.4f}\n")
        f.write("\nPer-Level Metrics:\n")
        for lv, m in metrics["per_level"].items():
            f.write(f"  {lv}: P={m['precision']:.4f} R={m['recall']:.4f} F1={m['f1']:.4f}\n")
        f.write("\nConfusion Matrix (rows=true, cols=pred):\n")
        levels = list(metrics["confusion_matrix"].keys())
        f.write("          " + " ".join(f"{lv:>8s}" for lv in levels) + "\n")
        for t in levels:
            row = metrics["confusion_matrix"][t]
            f.write(f"  {t:>8s} " + " ".join(f"{row[p]:>8d}" for p in levels) + "\n")

    print(f"\n[INFO] Summary saved to {output_dir}")


def parse_args():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description="LLM baseline for AI text detection")

    parser.add_argument("--data-source", type=str, default="test_raid",
                       help="Data source to use, e.g. test_raid/test_m4/test_detectrl_multillm/test_realdet/test_evobench/test_cred/test_hart/test_apt/test_imbd")
    parser.add_argument("--max-samples", type=int, default=-1,
                       help="Maximum number of samples to process")
    parser.add_argument("--model", "-m", type=str, default="gpt-5.1",
                       help="Model to use")
    parser.add_argument("--temperature", "-t", type=float, default=0.0,
                       help="Temperature for generation")
    parser.add_argument("--sleep", "-s", type=float, default=1.0,
                       help="Sleep time between API calls")
    parser.add_argument("--theory", type=str, default="none",
                       choices=list(THEORY_PROMPTS.keys()),
                       help="Detection prompt variant")
    parser.add_argument("--reasoning-effort", type=str, default=None,
                       choices=["none", "low", "medium", "high"],
                       help="Reasoning effort level")
    parser.add_argument("--api-key", "-k", type=str, default=None,
                       help="OpenAI API key")
    parser.add_argument("--base-url", "-b", type=str, default=None,
                       help="OpenAI API base URL")
    parser.add_argument("--output-dir", "-o", type=str, default="Results",
                       help="Base output directory")
    parser.add_argument("--attack-type", type=str, default=None,
                       help="Attack type for raid_attacks dataset (e.g. homoglyph, paraphrase)")
    parser.add_argument("--attack-notice", action="store_true", default=False,
                       help="Prepend the adversarial-perturbation notice to the detection prompt (for RAID attack datasets)")

    return parser.parse_args()


def main():
    args = parse_args()

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    dataset_suffix = f"_{args.attack_type}" if args.attack_type else ""
    output_dir = (
        Path(args.output_dir)
        / "llm_detector"
        / f"{args.data_source}{dataset_suffix}"
        / args.model.replace("/", "_")
        / f"T{args.temperature}"
        / args.theory
        / f"run_{timestamp}"
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("LLM Detector Dataset Detection")
    print("=" * 60)
    print(f"Data source: {args.data_source}")
    print(f"Model: {args.model}")
    print(f"Temperature: {args.temperature}")
    print(f"Max samples: {args.max_samples if args.max_samples > 0 else 'All'}")
    print(f"Theory: {args.theory}")
    print(f"Reasoning effort: {args.reasoning_effort or 'default'}")
    print("=" * 60)

    data, _ = load_data(args)
    if args.theory == "4class":
        levels = ["level0", "level1", "level2", "level3"]
        counts = " ".join(f"{lv}={len(data[lv])}" for lv in levels)
        print(f"[INFO] Loaded {sum(len(data[lv]) for lv in levels)} texts ({counts})")
    else:
        print(f"[INFO] Loaded {len(data['original']) + len(data['sampled'])} texts ({len(data['original'])} human, {len(data['sampled'])} AI)")

    detector = LLMDetector(
        model_name=args.model,
        temperature=args.temperature,
        sleep_time=args.sleep,
        theory=args.theory,
        reasoning_effort=args.reasoning_effort,
        api_key=args.api_key,
        base_url=args.base_url,
        attack_notice=args.attack_notice,
    )

    result = detector.detect_dataset(data, output_dir=output_dir)

    summary = result['summary']
    print(f"\n{'=' * 60}")
    print("Dataset detection completed!")
    print(f"Results saved to: {output_dir}")
    print(f"Total: {summary['total_samples']}")
    print(f"Verdicts: {summary['verdict_distribution']}")
    if 'evaluation_metrics' in summary:
        print(f"Accuracy: {summary['evaluation_metrics']['accuracy']:.3f}")
    print("=" * 60)


if __name__ == "__main__":
    main()
