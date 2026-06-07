"""
Argument parser for fast baseline method
"""
import argparse


def create_baselines_parser():
    """Create argument parser for baselines"""
    parser = argparse.ArgumentParser(description="Fast-DetectGPT Baseline")

    # Data parameters
    parser.add_argument("--data-source", type=str, default="test",
                      help="Data source to use")
    parser.add_argument("--max-samples", type=int, default=-1,
                      help="Maximum number of samples to process")

    # Model parameters
    parser.add_argument("--scoring-model-name", type=str, default="falcon-7b-instruct",
                      help="Scoring model name")
    parser.add_argument("--sampling-model-name", type=str, default="falcon-7b",
                      help="Sampling model name")
    parser.add_argument("--device", type=str, default="cuda",
                      help="Device to use")
    parser.add_argument("--cache-dir", type=str, default="/data1/wujunxi/kailin/cache",
                      help="Model cache directory")

    # Method parameters
    parser.add_argument("--method", type=str, default="fast",
                      help="Method to run")
    parser.add_argument("--discrepancy-analytic", action="store_true",
                      help="Use analytic discrepancy (no sampling)")

    # Other parameters
    parser.add_argument("--seed", type=int, default=42,
                      help="Random seed")
    parser.add_argument("--output-dir", "-o", type=str, default="Results",
                      help="Output directory")
    parser.add_argument("--attack-type", type=str, default=None,
                      help="Attack type for raid_attacks dataset (e.g. homoglyph, paraphrase)")

    return parser
