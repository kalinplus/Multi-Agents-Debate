# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MAD (Multi-Agent Debate) is a research framework that uses multi-agent adversarial debate with LLMs to detect AI-generated text. Three agents — Affirmative side (argues AI-generated), Negative side (argues human-written), and Moderator — debate over multiple rounds. The Moderator can terminate early if a clear winner emerges; otherwise a Judge agent makes the final call.

## Running

```bash
# Install dependencies
pip install -r requirements.txt

# AI text detection debate (set MAD_PATH and configure .env first)
sh debate4detect.sh

# Or directly:
conda run -n d2d python code/debate4detect.py -d test_m4 -o output/ -n -1 -m gpt-5.1 -k $OPENAI_API_KEY

# Baselines (edit METHOD= at top of script to switch)
sh scripts/run_baseline.sh

# Legacy translation debate
sh debate4tran.sh

# Interactive mode (general Q&A debate)
python interactive.py
```

Environment variables are loaded from `.env` via `python-dotenv`. Key variables: `OPENAI_API_KEY`, `OPENAI_BASE_URL`.

No test suite or linter exists. This is a research prototype.

## Architecture

```
code/debate4detect.py       → DetectionDebate + DebatePlayer (main detection pipeline)
code/dataloader.py          → DataLoader with strategy pattern: supports M4, RAID, DetectRL, RealDet, Text Attack, Base datasets
code/utils/agent.py         → Agent base class: memory management, OpenAI API calls with backoff retry
code/utils/openai_utils.py  → Token counting (tiktoken), context window sizes, custom exceptions
code/utils/extract_json.py  → Extract JSON from LLM response (handles markdown blocks, balanced braces)
code/utils/config4detect.json → Prompt templates for detection debate (##source_text##, ##aff_ans##, ##neg_ans##, etc.)
code/utils/config4tran.json → Prompt templates for translation debate (legacy)
code/baselines/             → Baseline detection methods (all inherit BaseDetector)
  baselines/llm_detector/   → Single LLM call detection (supports none/none_few-shot prompts)
  baselines/self_refine/    → Iterative proposer-critic refinement (Self-Refine, Madaan et al. 2023)
  baselines/fast/           → Fast-DetectGPT sampling discrepancy (local HF models, sklearn metrics)
code/debate4tran.py         → DebatePlayer + Debate class for translation tasks (legacy)
interactive.py              → Standalone interactive CLI for general debate topics
scripts/debate4detect.sh    → Shell entry point for detection debate
scripts/run_baseline.sh     → Shell entry point for baselines (set METHOD= at top)
```

### Detection Debate Flow

1. **Data loading**: `DataLoader` loads human/AI text pairs from configured dataset (JSON files with `human_text` / `machine_text` lists)
2. **Base analysis**: Single agent analyzes the text, returns `{"verdict": "AI_GENERATED"|"HUMAN_WRITTEN", "confidence": 0.0-1.0, "Reason": "..."}`
3. **Round 1**: Affirmative argues AI-generated → Negative argues human-written → Moderator evaluates (returns JSON with `verdict`)
4. **Subsequent rounds** (up to `max_round`): Affirmative/Negative exchange rebuttals via `debate_prompt`, Moderator re-evaluates
5. **Early termination**: If Moderator's `verdict` is non-empty, debate ends
6. **Judge fallback**: If all rounds exhausted without verdict, Judge summarizes arguments then gives final verdict
7. **Metrics**: After all samples, computes accuracy, precision, recall, F1 (positive class = ai)

For more detailed information, see `docs/detection-pipeline.md`

### Output Structure

```
output/<model>_<dataset>_round<N>/<timestamp>/
├── run_config.json          # Prompt templates used for this run
├── samples/
│   ├── human0.json          # Per-sample debate history
│   ├── ai0.json
│   └── ...
└── summary_report.txt       # Overall metrics and verdict distribution
```

### Per-Sample JSON Fields

- `source_text`: the text under evaluation
- `true_label`: `"human"` or `"ai"` (ground truth)
- `base_verdict`: baseline agent's verdict
- `verdict`: final verdict (`"AI_GENERATED"`, `"HUMAN_WRITTEN"`, or `""`)
- `confidence`, `Reason`, `Supported Side`
- `success`: whether debate reached a verdict
- `players`: dict mapping player name → memory (chat message list)

### Supported Datasets (`-d` flag)

| Key | Dataset | Description |
|-----|---------|-------------|
| `m4` | M4 | Multi-generator benchmark |
| `raid` | RAID | RAID benchmark |
| `detectrl_multidomain` / `detectrl_multillm` | DetectRL | DetectRL variants |
| `realdet` | RealDet | RealDet benchmark |
| `text_attack` | Text Attack | Adversarial attack texts (models: Claude/Gemini/GPT4; attacks: delete/dipper/insert/replace) |
| `main` | Collected data | xsum/wp/arxiv × gpt4o/claude3.7/gemini2.0 |
| `base` | Base (fast-detect-gpt) | xsum/writing/pubmed/squad × davinci/gpt-4/gpt-j-6B/gpt2-xl |
| `test_raid` / `test_m4` / `test_detectrl` | Test subsets | Small subsets (50 samples) for quick testing |

### Key Design Details

- Each `Agent` maintains `memory_lst` as OpenAI chat message list (system/user/assistant roles)
- Prompt templates use `##variable##` placeholders, substituted at runtime
- Moderator/Judge return `eval()`-parsed JSON — expects verdict + confidence + reason
- `DataLoader` uses strategy pattern: each dataset has its own `DataSourceStrategy` subclass
- Data path root configured in `dataloader.py` as `DATA_ROOT = "/data1/wujunxi/kailin/data"`
- `-b` / `--base-url` flag supports custom OpenAI-compatible API endpoints

## Dependencies

Uses the **legacy** `openai` Python SDK (pre-1.0, `openai.ChatCompletion.create`). Token counting via `tiktoken==0.4.0`. Key packages: `openai`, `tiktoken`, `tqdm`, `langcodes`, `backoff`, `python-dotenv`.
