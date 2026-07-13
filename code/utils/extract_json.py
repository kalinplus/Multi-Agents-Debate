"""
Extract JSON from LLM response.
"""
import json
import re
from typing import Dict, Optional


def _repair_truncated_json(s: str) -> str:
    """Append missing closers for a JSON truncated mid-output (e.g. hit max_tokens).

    Closes an unterminated string first, drops a single trailing comma, then
    appends the brackets/braces still open. String literals and escapes are
    respected so braces/quotes inside strings do not confuse the depth tracking.
    """
    in_str = False
    escape = False
    stack = []
    for ch in s:
        if escape:
            escape = False
            continue
        if ch == "\\":
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch in "{[":
            stack.append(ch)
        elif ch == "}":
            if stack and stack[-1] == "{":
                stack.pop()
        elif ch == "]":
            if stack and stack[-1] == "[":
                stack.pop()
    repaired = s
    if in_str:
        repaired += '"'
    repaired = repaired.rstrip()
    if repaired.endswith(","):
        repaired = repaired[:-1]
    repaired += "".join("}" if o == "{" else "]" for o in reversed(stack))
    return repaired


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
        # Truncated output (e.g. model hit max_tokens): close open string and append missing closers
        repaired = _repair_truncated_json(json_str)
        try:
            result = json.loads(repaired)
            print(f"[WARN] JSON recovered from truncated output (auto-closed {len(repaired) - len(json_str.rstrip()):+d} chars)")
            return result
        except json.JSONDecodeError:
            pass
        print(f"[ERROR] JSON parsing failed for response (first 200 chars): {response[:200]}")
        return None
