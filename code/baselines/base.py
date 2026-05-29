"""
Base interface for all detection methods
"""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict


class BaseDetector(ABC):
    """Base interface for all AI text detection methods"""

    @abstractmethod
    def detect(self, text: str, output_path: Path = None) -> Dict:
        """
        Detect whether text is AI-generated or human-written

        Args:
            text: The text to analyze
            output_path: Optional path to save detailed results

        Returns:
            Dict with detection results containing:
                - verdict: "AI_GENERATED", "HUMAN_WRITTEN", or "UNCERTAIN"
                - detection_score: Float 0-1 (higher = more likely AI)
                - summary: Explanation of the reasoning
        """
        pass
