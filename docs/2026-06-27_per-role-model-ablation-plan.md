# Audit-SBD Per-Role Model Ablation Plan

Date: 2026-06-27

## Goal

Ablate the effect of Initial Judge and Auditor model choice on Audit-SBD detection performance. Test same-family (GPT) stronger/weaker models and cross-family (Claude) models.

## Models

| Role | Model ID | Note |
|------|----------|------|
| Default (all roles) | `openai/gpt-5.1-instant` | Baseline |
| Strong same-family | `openai/gpt-5.4` | GPT-5.4 |
| Weak same-family | `openai/gpt-4.1-mini` | Lightweight |
| Backup weak | `openai/gpt-4.1` | If 4.1-mini is too weak |
| Cross-family | `anthropic/claude-sonnet-4.5` | Claude 4.5 Sonnet |

## Experiment Matrix

Single-variable control: each experiment swaps one role's model, all other roles stay at default (`openai/gpt-5.1-instant`).

| # | Judge | Auditor | Challenger / Defender | Label |
|---|-------|---------|---------------------|-------|
| 0 | gpt-5.1-instant | gpt-5.1-instant | gpt-5.1-instant | **Baseline (existing)** |
| 1 | gpt-4.1-mini | gpt-5.1-instant | gpt-5.1-instant | Judge weak |
| 2 | gpt-5.4 | gpt-5.1-instant | gpt-5.1-instant | Judge strong |
| 3 | claude-sonnet-4.5 | gpt-5.1-instant | gpt-5.1-instant | Judge cross-family |
| 4 | gpt-5.1-instant | gpt-4.1-mini | gpt-5.1-instant | Auditor weak |
| 5 | gpt-5.1-instant | gpt-5.4 | gpt-5.1-instant | Auditor strong |
| 6 | gpt-5.1-instant | claude-sonnet-4.5 | gpt-5.1-instant | Auditor cross-family |

Optional follow-up (if gpt-4.1-mini results are too poor):
- #1b: Judge = `openai/gpt-4.1`
- #4b: Auditor = `openai/gpt-4.1`

## CLI Examples

```bash
# #1 — Judge weak
conda run -n d2d python code/debate4detect.py \
    -d test_m4 -o output/ -n -1 \
    -m openai/gpt-5.1-instant \
    --audit-sbd --sample-label both \
    --judge-model openai/gpt-4.1-mini

# #2 — Judge strong
conda run -n d2d python code/debate4detect.py \
    -d test_m4 -o output/ -n -1 \
    -m openai/gpt-5.1-instant \
    --audit-sbd --sample-label both \
    --judge-model openai/gpt-5.4

# #3 — Judge cross-family
conda run -n d2d python code/debate4detect.py \
    -d test_m4 -o output/ -n -1 \
    -m openai/gpt-5.1-instant \
    --audit-sbd --sample-label both \
    --judge-model anthropic/claude-sonnet-4.5

# #4 — Auditor weak
conda run -n d2d python code/debate4detect.py \
    -d test_m4 -o output/ -n -1 \
    -m openai/gpt-5.1-instant \
    --audit-sbd --sample-label both \
    --auditor-model openai/gpt-4.1-mini

# #5 — Auditor strong
conda run -n d2d python code/debate4detect.py \
    -d test_m4 -o output/ -n -1 \
    -m openai/gpt-5.1-instant \
    --audit-sbd --sample-label both \
    --auditor-model openai/gpt-5.4

# #6 — Auditor cross-family
conda run -n d2d python code/debate4detect.py \
    -d test_m4 -o output/ -n -1 \
    -m openai/gpt-5.1-instant \
    --audit-sbd --sample-label both \
    --auditor-model anthropic/claude-sonnet-4.5
```

## Datasets

Run on all main evaluation datasets: `test_m4`, `test_raid`, `test_cred`.

## Output

Output directory automatically encodes the role model config, e.g.:
```
output/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_j=openai/gpt-4.1-mini_round1/
output/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_a=openai/gpt-5.4_round1/
```

`run_config.json` in each run records `judge_model_name` and `auditor_model_name` for traceability.
