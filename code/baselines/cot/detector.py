"""
CoT (Zero-shot Chain-of-Thought) baseline for AI text detection.
Kojima et al., 2022: "Large Language Models are Zero-Shot Reasoners"
"""
import sys
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(CODE_DIR))

from baselines.llm_detector.detector import main

if __name__ == "__main__":
    sys.argv = [sys.argv[0], "--theory", "none_cot"] + sys.argv[1:]
    main()
