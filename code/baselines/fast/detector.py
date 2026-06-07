"""
Fast-DetectGPT Detector implementation
"""
import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, Optional, List

# Add code/ to path so baselines can import sibling modules
CODE_DIR = Path(__file__).resolve().parents[2]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from baselines.base import BaseDetector
from baselines.fast.fast import handle_fast
from baselines.fast.utils import setup_seed
from baselines.fast.args import create_baselines_parser
from baselines.fast.metrics import get_roc_metrics, get_precision_recall_metrics
from dataloader import load_data


class FastDetector(BaseDetector):
    """Fast-DetectGPT detector using sampling discrepancy method"""

    VERDICT_AI_GENERATED = "AI_GENERATED"
    VERDICT_HUMAN_WRITTEN = "HUMAN_WRITTEN"
    VERDICT_UNCERTAIN = "UNCERTAIN"

    # Best Bayes threshold from original repo
    THRESHOLD = 1.312

    def __init__(
        self,
        scoring_model: str = "falcon-7b-instruct",
        sampling_model: str = "falcon-7b",
        device: str = "cuda",
        cache_dir: str = "/data1/wujunxi/kailin/cache",
        seed: int = 42,
        use_analytic: bool = False,
    ):
        self.scoring_model = scoring_model
        self.sampling_model = sampling_model
        self.device = device
        self.cache_dir = cache_dir
        self.seed = seed
        self.use_analytic = use_analytic

    def detect(self, text: str, output_path: Path = None):
        """
        Fast-DetectGPT is designed for dataset-level evaluation.
        Single text detection is not supported - use detect_dataset() instead.
        """
        ...

    def detect_dataset(
        self,
        data: Dict,
        output_dir: Optional[Path] = None
    ) -> Dict:
        """
        Run detection on a dataset

        Args:
            data: Dictionary with 'original' (human texts) and 'sampled' (AI texts) keys
            output_dir: Optional directory to save results

        Returns:
            Dict with results and summary statistics
        """
        if not data or 'original' not in data or 'sampled' not in data:
            raise ValueError("Data must contain 'original' and 'sampled' keys")

        if output_dir:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

        # Create args object for handle_fast
        args = argparse.Namespace(
            scoring_model_name=self.scoring_model,
            sampling_model_name=self.sampling_model,
            device=self.device,
            cache_dir=self.cache_dir,
            seed=self.seed,
            discrepancy_analytic=self.use_analytic,
            method="fast",
            data_source="test_raid",
            max_samples=-1,
            output_dir="Results",
        )
        setup_seed(self.seed)

        print(f"[INFO] Running Fast-DetectGPT on {len(data['original']) + len(data['sampled'])} texts...")
        results = handle_fast(args, data, len(data['sampled']))

        formatted_results = self._convert_results(results)
        metrics = self._calculate_metrics(formatted_results)

        if output_dir:
            self._save_results(output_dir, results, formatted_results, metrics)
            print(f"[INFO] Results saved to {output_dir}")

        return {
            "results": formatted_results,
            "summary": {
                "total_samples": len(data['original']) + len(data['sampled']),
                "metrics": metrics,
                "detection_scores": results.get('predictions', {})
            }
        }

    def _convert_results(self, results: Dict) -> List[Dict]:
        """Convert handle_fast results to standard format"""
        predictions = results.get('predictions', {})
        real_preds = predictions.get('real', [])
        sample_preds = predictions.get('samples', [])

        formatted = []

        for score in real_preds:
            verdict = self.VERDICT_AI_GENERATED if score > self.THRESHOLD else self.VERDICT_HUMAN_WRITTEN
            formatted.append({
                "true_label": "human",
                "verdict": verdict,
                "detection_score": float(score),
            })

        for score in sample_preds:
            verdict = self.VERDICT_AI_GENERATED if score > self.THRESHOLD else self.VERDICT_HUMAN_WRITTEN
            formatted.append({
                "true_label": "ai",
                "verdict": verdict,
                "detection_score": float(score),
            })

        return formatted

    def _calculate_metrics(self, results: List[Dict]) -> Dict:
        """Calculate evaluation metrics"""
        human_scores = [r['detection_score'] for r in results if r['true_label'] == 'human']
        ai_scores = [r['detection_score'] for r in results if r['true_label'] == 'ai']

        if not human_scores or not ai_scores:
            return {}

        labels = [0] * len(human_scores) + [1] * len(ai_scores)
        scores = human_scores + ai_scores

        try:
            from sklearn.metrics import roc_auc_score, precision_recall_curve, auc, accuracy_score, f1_score

            auroc = roc_auc_score(labels, scores)
            precision, recall, _ = precision_recall_curve(labels, scores)
            pr_auc = auc(recall, precision)

            pred_labels = [1 if s > self.THRESHOLD else 0 for s in scores]
            acc = accuracy_score(labels, pred_labels)
            f1 = f1_score(labels, pred_labels)

            return {
                "roc_auc": float(auroc),
                "pr_auc": float(pr_auc),
                "accuracy": float(acc),
                "f1": float(f1)
            }
        except Exception as e:
            print(f"[WARNING] Could not calculate metrics: {e}")
            return {}

    def _save_results(self, output_dir: Path, raw_results: Dict, formatted: List[Dict], metrics: Dict):
        """Save results to files"""
        with open(output_dir / "fast_raw_results.json", 'w') as f:
            json.dump(raw_results, f, indent=2)

        with open(output_dir / "fast_formatted_results.json", 'w') as f:
            json.dump(formatted, f, indent=2)

        summary = {
            "scoring_model": self.scoring_model,
            "sampling_model": self.sampling_model,
            "total_samples": len(formatted),
            "metrics": metrics
        }
        with open(output_dir / "fast_summary.json", 'w') as f:
            json.dump(summary, f, indent=2)


def parse_args():
    parser = create_baselines_parser()
    args = parser.parse_args()
    args.scoring_model = args.scoring_model_name
    args.sampling_model = args.sampling_model_name
    args.analytic = args.discrepancy_analytic
    args.output_dir = args.output_dir or "Results/fast"
    return args


def main():
    args = parse_args()

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    dataset_suffix = f"_{args.attack_type}" if args.attack_type else ""
    output_dir = Path(args.output_dir) / "fast" / f"{args.data_source}{dataset_suffix}_{args.sampling_model}" / timestamp
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("Fast-DetectGPT Detection")
    print("=" * 60)
    print(f"Data source: {args.data_source}")
    print(f"Scoring model: {args.scoring_model}")
    print(f"Sampling model: {args.sampling_model}")
    print(f"Device: {args.device}")
    print("=" * 60)

    data, _ = load_data(args)
    print(f"[INFO] Loaded {len(data['original']) + len(data['sampled'])} texts")

    detector = FastDetector(
        scoring_model=args.scoring_model,
        sampling_model=args.sampling_model,
        device=args.device,
        cache_dir=args.cache_dir,
        seed=args.seed,
        use_analytic=args.analytic,
    )

    result = detector.detect_dataset(data, output_dir=output_dir)

    summary = result['summary']
    print(f"\n{'=' * 60}")
    print("Detection completed!")
    print(f"Results saved to: {output_dir}")
    print(f"Total: {summary['total_samples']}")
    if 'metrics' in summary:
        print(f"ROC AUC: {summary['metrics'].get('roc_auc', 'N/A'):.4f}")
        print(f"PR AUC: {summary['metrics'].get('pr_auc', 'N/A'):.4f}")
        print(f"Accuracy: {summary['metrics'].get('accuracy', 'N/A'):.4f}")
        print(f"F1: {summary['metrics'].get('f1', 'N/A'):.4f}")
    print("=" * 60)


if __name__ == "__main__":
    main()
