# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MAD (Multi-Agent Debate) is a research framework implementing multi-agent adversarial debate with LLMs. Three agents — Affirmative side, Negative side, and Moderator — debate a question or translation task over multiple rounds. The Moderator can terminate early if consensus is reached; otherwise a Judge agent makes the final call. Designed for translation (CommonMT) and counter-intuitive QA (CIAR) tasks.

## Running

```bash
# Install dependencies
pip install -r requirements.txt

# Translation debate (set MAD_PATH and API key in the script first)
sh debate4tran.sh

# Or directly:
python code/debate4tran.py -i data/CommonMT/input.example.txt -o output/ -lp zh-en -k $OPENAI_API_KEY

# Interactive mode (general Q&A debate)
python interactive.py
```

No test suite or linter exists. This is a research prototype.

## Architecture

```
code/utils/agent.py         → Agent base class: memory management, OpenAI API calls with backoff retry
code/utils/openai_utils.py  → Token counting (tiktoken), context window sizes, custom exceptions
code/utils/config4tran.json → Prompt templates for translation debate (##src_lng##, ##source##, etc.)
code/utils/config4all.json  → Prompt templates for general Q&A debate (##debate_topic##)
code/debate4tran.py         → DebatePlayer (extends Agent) + Debate class for translation tasks
interactive.py              → Standalone interactive CLI for general debate topics
```

### Debate Flow

1. **Base generation**: Single agent produces a baseline translation/answer
2. **Round 1**: Affirmative states position → Negative counters → Moderator evaluates (returns JSON with `debate_translation`)
3. **Subsequent rounds** (up to `max_round`): Affirmative/Negative exchange rebuttals, Moderator re-evaluates
4. **Early termination**: If Moderator's `debate_translation` is non-empty, debate ends
5. **Judge fallback**: If all rounds exhausted without consensus, a Judge agent extracts candidates and picks one

### Key Design Details

- Each `Agent` maintains `memory_lst` as OpenAI chat message list (system/user/assistant roles)
- Prompt templates use `##variable##` placeholders, substituted at runtime
- Moderator returns `eval()`-parsed JSON — expects `{"debate_translation": "...", "Reason": "...", "Supported Side": "..."}`
- Debate history saved per-item as JSON in the output directory
- Input format: tab-separated `source_text\treference_translation`

## Dependencies

Uses the **legacy** `openai` Python SDK (pre-1.0, `openai.ChatCompletion.create`). Supported models: `gpt-3.5-turbo`, `gpt-3.5-turbo-0301`, `gpt-4`, `gpt-4-0314`. Token counting via `tiktoken==0.4.0`.
