# Sample-Label Filter Design

## Background

The SBD-v2 asymmetric pipeline currently loads both human and AI samples, runs them in order (human first, then AI), and writes all results into one output directory. Because thinking-model runs are expensive, the user has already produced a human-only run and wants to add AI samples in a separate run without re-running humans or manually merging into the same directory.

## Goal

Add a CLI parameter that lets the user run only human samples, only AI samples, or both (default), with `max_samples` applying to the samples that actually enter the loop. Each filtered run must output to its own directory so it does not overwrite or mix with existing partial runs.

## Design

### CLI Parameter

Add to `code/debate4detect.py::parse_args()`:

```python
parser.add_argument("--sample-label", type=str, default="both",
                    choices=["human", "ai", "both"],
                    help="Run only human samples, only ai samples, or both")
```

### Sample Filtering

After loading `data = {"original": [...], "sampled": [...]}`, build `all_texts` / `all_labels` conditionally:

```python
all_texts, all_labels = [], []
if args.sample_label in ("both", "human"):
    for text in data["original"]:
        all_texts.append(text)
        all_labels.append("human")
if args.sample_label in ("both", "ai"):
    for text in data["sampled"]:
        all_texts.append(text)
        all_labels.append("ai")
```

`max_samples` is applied by `DataLoader.load()` before this step, and its semantics remain unchanged: it caps the number of texts returned per class from the loader. The final loop therefore sees up to `max_samples` human texts and/or up to `max_samples` AI texts depending on `--sample-label`.

### Output Directory Naming

Append a label suffix to `param_dir` when filtering:

```python
label_suffix = "" if args.sample_label == "both" else f"_{args.sample_label}-only"
param_dir = f"{args.model_name}_{args.data_source}{attack_suffix}{mode_suffix}_round{args.max_round}{label_suffix}"
```

Example output paths:
- Both: `.../gpt-5.1_test_raid_sbd_v2_asym_round3/...`
- AI only: `.../gpt-5.1_test_raid_sbd_v2_asym_round3_ai-only/...`
- Human only: `.../gpt-5.1_test_raid_sbd_v2_asym_round3_human-only/...`

### Metrics Handling

`compute_metrics(all_preds, all_labels, positive='ai')` assumes both classes may appear. When only one label is present, precision/recall/f1 for the absent class are undefined. We will inspect `utils.utils.compute_metrics` and guard against division by zero or sklearn warnings, ensuring the report still prints accuracy and per-class counts.

### Script Usage

Add a top-level configuration variable to `scripts/debate4detect_sbd_v2_asym.sh`:

```bash
# SAMPLE_LABEL: both / human / ai
SAMPLE_LABEL=ai
```

And pass it through:

```bash
conda run --no-capture-output -n d2d python3 $MAD_PATH/code/debate4detect.py \
    -d "$dataset" \
    -o $MAD_PATH/output/$(date +%m%d) \
    -n "$MAX_SAMPLES" \
    -m "$MODEL" \
    -k "$OPENAI_API_KEY" \
    -b "$OPENAI_BASE_URL" \
    --sbd-v2-asym \
    --sample-label "$SAMPLE_LABEL" \
    $ASYM_ORDER \
    $MOD_UNIFIED \
    ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
    || echo "[ERROR] $dataset failed, continuing..."
```

### Files to Modify

- `code/debate4detect.py` — add argument, filter logic, output suffix.
- `code/utils/utils.py` — guard metrics computation for single-class runs.
- `scripts/debate4detect_sbd_v2_asym.sh` — expose `SAMPLE_LABEL` config.

## Non-Goals

- Merging human-only and AI-only directories automatically.
- Changing `DataLoader` interface semantics.
- Adding a resume/continue mechanism for interrupted runs.

## Decision Log

- **Single parameter vs. two flags**: Chose `--sample-label {human,ai,both}` for clarity and future extensibility.
- **Per-class vs. total `max_samples`**: Kept existing loader semantics (`max_samples` caps each class returned by `DataLoader`). This matches current behavior and is simplest to explain.
- **Output directory suffix**: `_human-only` / `_ai-only` keeps partial runs isolated and self-describing.
