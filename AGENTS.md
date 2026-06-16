# Repository Guidelines

## Project Structure & Module Organization

This repository is a Python research prototype for MAD (Multi-Agent Debate) workflows. Core source lives in `code/`: `debate4detect.py` is the main AI-text detection pipeline, `debate4tran.py` is the legacy translation debate pipeline, and `dataloader.py` contains dataset loading strategies. Shared helpers and prompt configs are in `code/utils/`, while baseline detectors are under `code/baselines/` (`fast`, `llm_detector`, `self_refine`). Shell entry points live in `scripts/`. Reference datasets and examples are in `data/`, figures are in `imgs/`, generated runs go to `output/`, and design notes are in `docs/`.

## Build, Test, and Development Commands

Install runtime dependencies with:

```bash
pip install -r requirements.txt
```

Run a small detection debate directly:

```bash
python code/debate4detect.py -d test_m4 -o output/ -n 2 -m gpt-5.1
```

Use scripted runs for common experiments:

```bash
sh scripts/debate4detect.sh
sh scripts/debate4detect_sbd_v2.sh
sh scripts/run_baseline.sh
sh scripts/run_fast.sh
```

Run the interactive demo with `python interactive.py`. Most scripts expect `OPENAI_API_KEY` and optionally `OPENAI_BASE_URL` in `.env`; start from `.env_template` and do not commit secrets.

## Coding Style & Naming Conventions

Use Python 3 with 4-space indentation, `snake_case` for functions and variables, `PascalCase` for classes, and uppercase constants such as `NAME_LIST`. Keep prompt templates in JSON config files under `code/utils/` and preserve their `##placeholder##` style. Prefer small, local changes that match the existing research-code structure instead of introducing broad abstractions.

## Testing Guidelines

There is no formal test suite or linter configured. Before submitting changes, run the narrowest relevant command, usually a small dataset such as `-d test_m4 -n 2`, and inspect the generated `output/<run>/summary_report.txt` plus sample JSON files. For data-loader changes, validate the target dataset key with `python code/dataloader.py` or a direct detection run.

## Commit & Pull Request Guidelines

Recent history uses short Conventional Commit-style prefixes, especially `feat:` and `docs:`. Follow that pattern, for example `feat: add sample label filter` or `docs: update detection pipeline notes`. Pull requests should explain the experiment or behavior changed, list commands run, mention affected datasets/configs, and include output paths or metrics when behavior changes. Do not include `.env`, API keys, cache files, or large generated outputs unless explicitly required.

## Security & Configuration Tips

Keep machine-specific paths and credentials out of source where possible. `code/dataloader.py` contains local dataset roots, so document any required path assumptions in the PR. Generated debate outputs may include prompt contents and model responses; review them before sharing externally.
