# Sample-Label Filter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `--sample-label {human,ai,both}` parameter to `debate4detect.py` so users can run only human samples, only AI samples, or both, with each filtered run writing to its own output directory.

**Architecture:** A single CLI argument controls which classes are appended to the internal `all_texts`/`all_labels` lists. The output directory name gains a `_human-only` or `_ai-only` suffix when filtering is active. Existing `DataLoader.load()` semantics and `compute_metrics()` division-by-zero guards are reused unchanged.

**Tech Stack:** Python 3.11, argparse, standard library only for this change.

---

### Task 1: Add `--sample-label` CLI argument

**Files:**
- Modify: `code/debate4detect.py:566-585` (`parse_args()`)

- [ ] **Step 1: Add the argument**

Insert the new argument after `--mod-unified` in `parse_args()`:

```python
    parser.add_argument("--sample-label", type=str, default="both",
                        choices=["human", "ai", "both"],
                        help="Run only human samples, only ai samples, or both")
```

- [ ] **Step 2: Verify help output**

Run:

```bash
conda run --no-capture-output -n d2d python3 code/debate4detect.py --help
```

Expected: `--sample-label` appears with choices `human`, `ai`, `both` and default `both`.

- [ ] **Step 3: Commit**

```bash
git add code/debate4detect.py
git commit -m "feat: add --sample-label CLI argument"
```

---

### Task 2: Filter samples by label

**Files:**
- Modify: `code/debate4detect.py:614-621`

- [ ] **Step 1: Replace unconditional list building with conditional logic**

Current code:

```python
    all_texts = []
    all_labels = []
    for text in data["original"]:
        all_texts.append(text)
        all_labels.append("human")
    for text in data["sampled"]:
        all_texts.append(text)
        all_labels.append("ai")
```

Replace with:

```python
    all_texts = []
    all_labels = []
    if args.sample_label in ("both", "human"):
        for text in data["original"]:
            all_texts.append(text)
            all_labels.append("human")
    if args.sample_label in ("both", "ai"):
        for text in data["sampled"]:
            all_texts.append(text)
            all_labels.append("ai")
```

- [ ] **Step 2: Dry-run with `--sample-label ai` and check counts**

Run:

```bash
conda run --no-capture-output -n d2d python3 code/debate4detect.py \
    -d test_raid -o output/test_sample_label -n 3 \
    -m openai/gpt-5.1-thinking --sbd-v2-asym --sample-label ai \
    --mod-unified -k "$OPENAI_API_KEY" -b "$OPENAI_BASE_URL"
```

Expected: Only `ai0.json`, `ai1.json`, `ai2.json` are created in the samples directory; no `human*.json` files.

- [ ] **Step 3: Commit**

```bash
git add code/debate4detect.py
git commit -m "feat: filter samples by --sample-label"
```

---

### Task 3: Add label suffix to output directory

**Files:**
- Modify: `code/debate4detect.py:636-637`

- [ ] **Step 1: Compute and append label suffix**

Current code:

```python
    attack_suffix = f"_{args.attack_type}" if args.attack_type else ""
    param_dir = f"{args.model_name}_{args.data_source}{attack_suffix}{mode_suffix}_round{args.max_round}"
```

Replace with:

```python
    attack_suffix = f"_{args.attack_type}" if args.attack_type else ""
    label_suffix = "" if args.sample_label == "both" else f"_{args.sample_label}-only"
    param_dir = f"{args.model_name}_{args.data_source}{attack_suffix}{mode_suffix}_round{args.max_round}{label_suffix}"
```

- [ ] **Step 2: Verify directory name**

Run the same dry-run as Task 2 and confirm the output directory ends with `_ai-only`, e.g.:

```
output/test_sample_label/sbd_v2_asym/openai/gpt-5.1-thinking_test_raid_sbd_v2_asym_round3_ai-only/...
```

- [ ] **Step 3: Verify default behavior unchanged**

Run without `--sample-label`:

```bash
conda run --no-capture-output -n d2d python3 code/debate4detect.py \
    -d test_raid -o output/test_sample_label -n 1 \
    -m openai/gpt-5.1-thinking --sbd-v2-asym --mod-unified \
    -k "$OPENAI_API_KEY" -b "$OPENAI_BASE_URL"
```

Expected: Directory name does **not** contain `_human-only` or `_ai-only`.

- [ ] **Step 4: Commit**

```bash
git add code/debate4detect.py
git commit -m "feat: add label suffix to output directory"
```

---

### Task 4: Verify single-class metrics do not crash

**Files:**
- Read-only: `code/utils/utils.py:4-19`

- [ ] **Step 1: Confirm existing guards**

`compute_metrics` already guards division by zero:

```python
precision = tp / (tp + fp) if (tp + fp) > 0 else 0
recall = tp / (tp + fn) if (tp + fn) > 0 else 0
f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
```

No code change is required.

- [ ] **Step 2: Inspect report from Task 2 dry-run**

Open `summary_report.txt` in the `_ai-only` directory and confirm:
- `actual_samples` equals the number of AI samples run.
- `precision`, `recall`, `f1` are `0.0000` (expected because no human labels are present).
- No exception or traceback appears in the terminal output.

- [ ] **Step 3: Commit** (if no change, skip commit; otherwise commit any fix)

---

### Task 5: Expose `SAMPLE_LABEL` in shell script

**Files:**
- Modify: `scripts/debate4detect_sbd_v2_asym.sh`

- [ ] **Step 1: Add configuration variable**

After `MOD_UNIFIED="--mod-unified"`, add:

```bash
# SAMPLE_LABEL: both / human / ai
SAMPLE_LABEL=ai
```

- [ ] **Step 2: Pass variable to Python command**

Append `--sample-label "$SAMPLE_LABEL"` to the conda run invocation:

```bash
conda run --no-capture-output -n d2d python3 $MAD_PATH/code/debate4detect.py \
    -d "$dataset" \
    -o $MAD_PATH/output/$(date +%m%d) \
    -n "$MAX_SAMPLES" \
    -m "$MODEL" \
    -k "$OPENAI_API_KEY" \
    -b "$OPENAI_BASE_URL" \
    --sbd-v2-asym \
    $ASYM_ORDER \
    $MOD_UNIFIED \
    --sample-label "$SAMPLE_LABEL" \
    ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
    || echo "[ERROR] $dataset failed, continuing..."
```

- [ ] **Step 3: Syntax-check the script**

Run:

```bash
bash -n scripts/debate4detect_sbd_v2_asym.sh
```

Expected: No output (success).

- [ ] **Step 4: Commit**

```bash
git add scripts/debate4detect_sbd_v2_asym.sh
git commit -m "feat: expose SAMPLE_LABEL in sbd_v2_asym script"
```

---

### Task 6: Final smoke test across all three modes

**Files:**
- None (manual verification)

- [ ] **Step 1: Test `--sample-label human`**

```bash
conda run --no-capture-output -n d2d python3 code/debate4detect.py \
    -d test_raid -o output/test_sample_label -n 2 \
    -m openai/gpt-5.1-thinking --sbd-v2-asym --sample-label human \
    --mod-unified -k "$OPENAI_API_KEY" -b "$OPENAI_BASE_URL"
```

Expected: Output directory ends with `_human-only` and contains only `human0.json`, `human1.json`.

- [ ] **Step 2: Test `--sample-label both`**

```bash
conda run --no-capture-output -n d2d python3 code/debate4detect.py \
    -d test_raid -o output/test_sample_label -n 1 \
    -m openai/gpt-5.1-thinking --sbd-v2-asym --sample-label both \
    --mod-unified -k "$OPENAI_API_KEY" -b "$OPENAI_BASE_URL"
```

Expected: Output directory does **not** end with a label suffix and contains one `human*.json` and one `ai*.json`.

- [ ] **Step 3: Clean up test outputs**

```bash
rm -rf output/test_sample_label
```

- [ ] **Step 4: Final commit if any last-minute fixes were needed**

---

## Spec Coverage Check

| Spec Section | Implementing Task |
|--------------|-------------------|
| CLI parameter `--sample-label {human,ai,both}` | Task 1 |
| Conditional sample filtering | Task 2 |
| Output directory suffix `_human-only` / `_ai-only` | Task 3 |
| Metrics handling for single-class runs | Task 4 (verified, no code change) |
| Script usage with `SAMPLE_LABEL` | Task 5 |

## Placeholder Scan

- No TBD/TODO/fill-in-details remain.
- All code blocks contain complete, runnable snippets.
- All file paths are exact.
- All commands include expected output.
