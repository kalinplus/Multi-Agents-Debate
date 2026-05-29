"""
Extract JSON from LLM response.
"""
import json
import re
from typing import Dict, Optional


def extract_json(response: str) -> Optional[Dict]:
    """
    Extract JSON from LLM response.

    Handles cases where LLM wraps JSON in markdown code blocks or adds
    additional text around it.

    Args:
        response: Raw LLM response

    Returns:
        Parsed JSON dict, or None if parsing fails
    """
    # First, try to find JSON in markdown code blocks
    code_block_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
    match = re.search(code_block_pattern, response, re.DOTALL)
    if match:
        json_str = match.group(1).strip()
    else:
        # Try to find JSON object directly (greedy to match the largest object)
        json_pattern = r'\{.*\}'
        match = re.search(json_pattern, response, re.DOTALL)
        if match:
            json_str = match.group(0)
        else:
            # Use entire response as JSON
            json_str = response.strip()

    # Parse JSON
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        # Greedy match may capture trailing text; try extracting balanced braces
        depth, start = 0, None
        for i, ch in enumerate(json_str):
            if ch == '{':
                if depth == 0:
                    start = i
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0 and start is not None:
                    try:
                        return json.loads(json_str[start:i+1])
                    except json.JSONDecodeError:
                        pass
        print(f"[ERROR] JSON parsing failed for response (first 200 chars): {response[:200]}")
        return None
