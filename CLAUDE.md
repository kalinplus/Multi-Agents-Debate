# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MAD (Multi-Agent Debate) is a research framework that uses multi-agent LLM interaction to detect AI-generated text. The current active branch (`feat/0616/audit`) has evolved through several architectures:

1. **Classic MAD** — 3-agent round-robin debate (Affirmative → Negative → Moderator) with early termination.
2. **SBD / SBD-v2 / SBD-v2-asym** — Symmetric/asymmetric debate variants designed to reduce second-mover bias and control cost.
3. **Audit-SBD** — Current best method. Reframes the task as an adversarial audit of an initial LLM judgment rather than a debate between opposing sides. It outperforms prior methods on M4 and RAID (see `docs/_main-experiment-results.md`).

The codebase is a research prototype: no test suite, no linter, and outputs are experimental logs rather than a production API.

## Environment

```bash
pip install -r requirements.txt
```

Copy `.env_template` to `.env` and set:

- `OPENAI_API_KEY`
- `OPENAI_BASE_URL` (default `https://api.openai.com/v1`)
- `MAD_DEBUG=true` (optional)

The project uses the **legacy** `openai` Python SDK (`openai.ChatCompletion.create`), `tiktoken==0.4.0`, `backoff`, `tqdm`, `langcodes`, and `python-dotenv`.

## Common Commands

### Current main methods

```bash
# Audit-SBD (current best, recommended for new experiments)
sh scripts/debate4detect_audit_sbd.sh

# LLM-judge / Self-Refine baselines
sh scripts/run_baseline.sh

# Fast-DetectGPT (local HF models, no API calls)
sh scripts/run_fast.sh

# All external baselines (LAPD / ImBD / ReMoDetect) -> unified raw_scores.json -> collect_metrics
sh scripts/run_traditions.sh
```

### Direct Python (for one-off experiments)

```bash
# Audit-SBD smoke test on M4 subset
conda run -n d2d python code/debate4detect.py \
    -d test_m4 -o output/ -n 10 \
    -m openai/gpt-5.1-instant \
    --audit-sbd --sample-label both

# SBD-v2-asym (legacy but still useful for comparison)
conda run -n d2d python code/debate4detect.py \
    -d test_raid -o output/ -n 50 \
    -m openai/gpt-5.1-instant \
    --sbd-v2-asym --mod-unified --sample-label both

# Audit-SBD with per-role models (e.g. weak judge, strong auditor)
conda run -n d2d python code/debate4detect.py \
    -d test_m4 -o output/ -n 10 \
    -m openai/gpt-5.1-instant \
    --audit-sbd --sample-label both \
    --judge-model openai/gpt-4o-mini \
    --auditor-model openai/gpt-5.1-thinking
```

### Key CLI flags

| Flag | Meaning |
|------|---------|
| `-d` / `--data-source` | Dataset key, e.g. `test_m4`, `test_raid`, `test_cred` |
| `-o` / `--output-root` | Output root directory |
| `-n` / `--max-samples` | Per-class sample limit; `-1` for all |
| `-m` / `--model-name` | Model, e.g. `openai/gpt-5.1-instant`, `openai/gpt-5.1-thinking`, `openai/gpt-5-mini`, `openai/gpt-5.4`, `openai/gpt-4.1`, `openai/gpt-4.1-mini`, `anthropic/claude-sonnet-4.5`, DashScope (Bailian): `deepseek-v4-pro` / `deepseek-v4-flash` / `kimi-k2.6` / `kimi-k2.5` / `glm-5.1` / `glm-5.2` / `qwen3.5-35b-a3b` / `qwen3.5-122b-a10b` / `qwen3.5-397b-a17b` / `qwen3-8b` / `qwen3-14b` / `qwen3-32b` / `qwen3-235b-a22b` |
| `-k` / `--api-key`, `-b` / `--base-url` | OpenAI credentials (fallback to env) |
| `--sbd`, `--sbd-v2`, `--sbd-v2-asym`, `--audit-sbd` | Mutually exclusive mode switches |
| `--max-round` | Max rounds for classic MAD only |
| `--reasoning-effort` | `none` / `minimal` / `low` / `medium` / `high` |
| `--asym-swap` | In asymmetric mode, let Negative speak first |
| `--mod-unified` | Moderator verdict is final when it deems evidence sufficient |
| `--sample-label` | `both` (default), `human`, or `ai` |
| `--attack-type` | For `test_raid_attacks` / `text_attack` datasets |
| `--judge-model` | Audit-SBD only: model for Initial Judge (default: same as `-m`) |
| `--auditor-model` | Audit-SBD only: model for Auditor (default: same as `-m`) |
| `--init-judge-plain` | Audit-SBD only: Initial Judge uses the LLM-judge baseline prompt (theory=`none` — single user prompt, no system meta_prompt) |

### Where the scripts are

- `scripts/debate4detect_audit_sbd.sh` — Audit-SBD entry point.
- `scripts/run_baseline.sh` — LLM-judge and Self-Refine baselines.
- `scripts/run_traditions.sh` — External baselines (LAPD / ImBD / ReMoDetect): unified `raw_scores.json` dump + metric collection.
- `scripts/run_fast.sh` — Fast-DetectGPT local baseline.
- `scripts/archive/*.sh` — Older methods (classic MAD, SBD, SBD-v2, SBD-v2-asym). The root-level `debate4detect.sh` / `debate4tran.sh` are legacy; prefer `scripts/`.

## Architecture

### Main pipeline

`code/debate4detect.py` contains `DetectionDebate` and `DebatePlayer`.

- `DebatePlayer` is a thin wrapper around `Agent` (`code/utils/agent.py`) that adds the API key.
- `DetectionDebate` orchestrates one of several debate modes selected by CLI flags.
- Prompts are loaded from JSON configs in `code/utils/` and use `##variable##` placeholders substituted at runtime.
- `Agent` maintains an OpenAI chat message list (`memory_lst`) and calls `openai.ChatCompletion.create` with exponential backoff.

### Modes

| Mode | Config | Core flow |
|------|--------|-----------|
| Classic | `config4detect.json` | Round 1 Aff → Neg → Mod; additional rebuttal rounds; Judge fallback if no verdict. |
| SBD | `config4detect_sbd.json` | Symmetric opening + rebuttal + Judge final. |
| SBD-v2 | `config4detect_sbd_v2.json` | Opening → Moderator sufficiency check → (optional) Rebuttal → Free → Judge. `--mod-unified` makes the Moderator verdict final when sufficient. |
| SBD-v2-asym | `config4detect_sbd_v2_asym.json` | Same as SBD-v2, but the second speaker in Rebuttal/Free sees the first speaker's current response. `--asym-swap` reverses the order. |
| Audit-SBD | `config4detect_audit_sbd.json` | Fixed 4-step pipeline with no early stop: Initial Judge → Challenger → Defender → Auditor. |

### Audit-SBD flow

1. **Initial Judge** gives a verdict, confidence, and analysis.
2. **Challenger** argues against the initial verdict.
3. **Defender** responds, may qualify or revise the verdict.
4. **Auditor** decides whether to accept the initial judgment and returns the final verdict.

This design was adopted because SBD-v2-asym structurally amplified artifacts (e.g. RAID homoglyphs/encoding noise) into false AI evidence, and early termination locked in errors. Audit-SBD removes forced stance-taking and early stop. See `docs/2026-06-17_from-sbd-v2-asym-to-audit-sbd.md`.

### Config files

`code/utils/config4*.json` hold prompt templates. Each mode has its own config:

- `config4detect.json` — classic MAD.
- `config4detect_sbd.json` — SBD.
- `config4detect_sbd_v2.json` — SBD-v2.
- `config4detect_sbd_v2_asym.json` — SBD-v2-asym (adds `stage_prompt_asym` with `##opponent_current_response##`).
- `config4detect_audit_sbd.json` — Audit-SBD (initial/challenger/defender/auditor prompts).
- `config4detect_swapped.json` — swapped-stance classic MAD.
- `config4tran.json` — legacy translation debate.

### Data loading

`code/dataloader.py` uses a strategy pattern: each dataset key maps to a `DataSourceStrategy` subclass. Data root is `DATA_ROOT = "/data1/wujunxi/kailin/data"`.

Common keys:

- `test_m4`, `test_raid`, `test_detectrl`, `test_detectrl_multillm`, `test_realdet`, `test_evobench`, `test_cred`, `test_raid_attacks`
- Full-size keys: `m4`, `raid`, `detectrl_multidomain`, `detectrl_multillm`, `realdet`, `text_attack`, `main`, `base`

`test_raid_attacks` and `text_attack` require `--attack-type` (e.g. `homoglyph`, `paraphrase`, `perplexity_misspelling`, `synonym`, `upper_lower`, `zero_width_space`).

### Baselines

`code/baselines/`:

- `llm_detector/detector.py` — single LLM call (LLM-judge).
- `self_refine/detector.py` — iterative proposer-critic refinement.
- `fast/detector.py` — Fast-DetectGPT sampling discrepancy with local HuggingFace models (default threshold `1.312`).
- `base.py` — `BaseDetector` abstract class.

#### External baselines + unified evaluation

External baselines (LAPD: Fast-DetectGPT / Binoculars / LASTDE / DNA-DetectLLM / Roberta; ImBD; ReMoDetect) live in sibling repos (`/data1/wujunxi/kailin/{LAPD,ImBD,ReMoDetect}`), each carrying a `feat/baseline-*-mad-adapter` patch. They are **not ported into this repo** — each adapter only dumps a unified `raw_scores.json`; final metrics are computed centrally here.

- `scripts/run_traditions.sh` — one entry point: runs LAPD / ImBD / ReMoDetect over the MAD test subsets, dumps `raw_scores.json`, then calls the collector. Toggle each block via `RUN_LAPD` / `RUN_IMBD` / `RUN_REMOD` / `RUN_COLLECT`; pick free GPUs via `CUDA_VISIBLE_DEVICES`.
- `code/baselines/eval/collect_metrics.py` — scans `output_baselines/*/*/raw_scores.json`, computes AUROC / PR-AUC, Acc/P/R/F1 @ per-dataset optimal threshold (oracle upper bound), F1 @ fixed threshold (from `thresholds.json`; `pending` if null), and abstentions; writes `output_baselines/comparison_table.{md,csv}`. Runs standalone: `python code/baselines/eval/collect_metrics.py`.
- Unified score convention: positive class = AI, **higher score = more AI**. Adapters normalize/flip native scores to this (e.g. DNA-DetectLLM negated, Roberta → P(AI)); abstention = `score: null, verdict: "ABSTAIN"`.
- The `collect-baseline-results` skill wraps the collector and optionally appends the table to `docs/_main-experiment-results.md`.

```
output_baselines/
├── thresholds.json                     # per-method fixed threshold; null = pending
├── comparison_table.md / .csv          # produced by collect_metrics.py
└── <method>/<dataset>/raw_scores.json  # unified schema (higher = AI)
```

### Outputs

```
output/<method>/<model>_<dataset>_<mode>_round<N>[_<sample-label>]/<timestamp>/
├── run_config.json      # Prompts and settings for the run
├── samples/
│   ├── human0.json      # Per-sample history
│   └── ai0.json
└── summary_report.txt   # Aggregate metrics
```

Per-sample JSON fields include `source_text`, `true_label`, `verdict`, `confidence`, `Reason`, `Supported Side`, `success`, and `players`.

### Figures & visualization

All paper-figure scripts live in `code/viz/` and write PNGs to `figures/`. `code/viz/style.py` is the shared entry point — every figure imports `style.apply()` / `style.style_axes()` / `style.style_legend()` so colors, fonts, spines, and legend stay consistent across the paper (categorical hues assigned by fixed palette slot, never cycled).

- `style.py` — shared rcParams + palette (`PALETTE`, `INK`, `GRID`, …) and axis/legend helpers.
- `plot_m4_defender_ablation.py` — Defender-stage ablation grouped bar chart.
- `calibration_analysis.py` — calibration / ECE plots.

Run from the repo root (the script dir is on `sys.path`, so `import style` resolves):

```bash
conda run -n d2d python code/viz/plot_m4_defender_ablation.py   # -> figures/*.png
```

### Reasoning-quality evaluation

`code/viz/reasoning_eval/` is a **method-agnostic** pipeline that grades the *reasoning quality* of any LLM-based detector run (AHA / LLM-judge / Self-Refine) with two local models, complementing the usual Acc/P/R/F1:

- **Prometheus 2** (`/data1/wujunxi/kailin/cache/prometheus-7b-v2.0`, Mistral-7B) — absolute grading 1-5 on 4 rubric dimensions: logical coherence, evidential sufficiency, counter-argument awareness, decisiveness & calibration.
- **FaithLens** (`/data1/wujunxi/kailin/cache/FaithLens`, Llama-3.1-8B) — objective fact-check: of the checkable claims extracted from the reasoning, the fraction actually supported by the source text. Re-implemented on plain transformers (no vLLM dependency).

Per-sample JSON of each method is normalized into method-specific `components` (AHA: initial_judge/challenger/defender/auditor · Self-Refine: proposal/critic/revise · LLM-judge: judge); each component is scored on all dimensions. Runs in the **`test`** env (torch + transformers), not the API `d2d` env.

```bash
bash scripts/run_reasoning_eval.sh        # edit RUN_DIRS at the top first
# -> output_reasoning/<ts>/{scores.jsonl, summary.json}
```

`summary.json` gives per method × component × dimension means split by overall/correct/wrong, ready to plot. See `docs/2026-07-12_reasoning-quality-eval.md` for the full design (rubrics, normalization, implementation notes).

## Key Documents

- `docs/_main-experiment-results.md` — **主实验结果汇总文档**：所有方法（LLM-judge / CoT / Self-Refine / SBD-v2-asym / AHA 及消融）在各数据集（M4 / RAID / DetectRL / CReD / RAID attacks）上的 Acc / P / R / F1 指标，以及各 run 的 `summary_report.txt` 路径索引（Section 6）。新增实验结果应同步更新此文件并补充 Source Runs 条目。
- `docs/2026-07-12_reasoning-quality-eval.md` — Reasoning-quality eval pipeline (Prometheus 2 + FaithLens): rubrics, per-method normalization, self-hosted FaithLens inference, usage.
- `docs/2026-06-20_baseline-integration-spec.md` — External baseline integration: unified `raw_scores.json` schema, score-flip table, per-repo run entries.
- `docs/2026-06-16_audit-sbd-implementation-plan.md` — Audit-SBD design spec.
- `docs/2026-06-17_from-sbd-v2-asym-to-audit-sbd.md` — Why SBD-v2-asym failed on RAID and why Audit-SBD was introduced.
- `docs/2026-06-13_sbd-v2-implementation.md` — SBD-v2 simplification (removed Closing stage and mid-debate moderator checks).
- `docs/AGENT-X.md` — Reference manual for the AGENT-X paper; not implemented in this repo.
- `README.md` — Legacy project overview focused on translation/QA debate; detection is the current focus.

## Notes

- No test suite or linter exists. Smoke-test changes with a **single sample** (`-n 1`) and inspect `summary_report.txt` / per-sample JSON.
- **Smoke-test budget: N ≤ 1 only.** When validating a change yourself, never run with `-n` greater than 1. If a larger N seems necessary, do not run it — report to the user and propose it as a suggestion instead, and let the user decide. (This bounds API cost; the user runs the real experiments themselves.)
- All shell scripts source `.env` for credentials and prefer `conda run -n d2d`.
- Scripts follow the repo convention: config variables (METHOD, MODEL, DATASETS, etc.) are hard-coded at the top, datasets are iterated with a bash array, and command-line arguments are not accepted.
- Prompt JSON parsing uses `eval()` on the LLM response; malformed JSON is treated as an abnormal verdict.
