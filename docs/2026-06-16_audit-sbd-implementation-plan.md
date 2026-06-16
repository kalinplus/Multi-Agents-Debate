# Audit-SBD Implementation Plan (2026-06-16)

## Goal

Implement a new `audit_sbd` mode as a separate framework from current SBD-v2. The new method treats a strong CoT-style single-model judgment as the initial hypothesis, then uses adversarial agents to audit whether that judgment should be accepted or rejected.

This is not a replacement patch for `sbd_v2_asym`; it should coexist with current methods for head-to-head experiments.

## Overall Flow

Per sample:

```text
source_text
  -> Initial Judge: verdict, confidence, reasoning
  -> Challenger: argue why the initial verdict may be wrong
  -> Defender: respond to the challenge and defend or qualify the initial verdict
  -> Auditor: accept/reject initial verdict and emit final verdict
```

The key decision is not "which debater won", but whether the Challenger provided enough reason to overturn the initial judgment.

## New Config

Add `code/utils/config4detect_audit_sbd.json` with these templates:

- `initial_meta_prompt`
- `initial_prompt`
- `challenger_meta_prompt`
- `challenger_prompt`
- `defender_meta_prompt`
- `defender_prompt`
- `auditor_meta_prompt`
- `auditor_prompt`

Keep prompts general. Avoid long hand-written rubrics or dataset-specific artifact rules. The schema should be strict JSON:

- Initial Judge: `{"verdict": "...", "confidence": 0.0-1.0, "reasoning": "..."}`
- Challenger: `{"challenge": "...", "target_verdict": "...", "confidence": 0.0-1.0}`
- Defender: `{"defense": "...", "qualified": true/false, "revised_verdict": "..."}`
- Auditor: `{"accept_initial": true/false, "verdict": "...", "confidence": 0.0-1.0, "reason": "..."}`

## Code Changes

Modify `code/debate4detect.py` only. Reuse existing `Agent`, `extract_json`, `DataLoader`, output directory construction, per-sample JSON saving, and `generate_report`.

Add to `DetectionDebate`:

- `audit_sbd_mode: bool = False`
- `init_agents_audit_sbd()`
- `_audit_initial_judge()`
- `_audit_challenge()`
- `_audit_defend()`
- `_audit_final()`
- `run_audit_sbd()`

Suggested agent names:

- `Initial Judge`
- `Challenger`
- `Defender`
- `Auditor`

Do not modify current `run()`, `run_sbd()`, `run_sbd_v2()`, or `run_sbd_v2_asym()` behavior.

## CLI and Script

Add CLI flag:

```bash
--audit-sbd
```

Optional later flags, not required for first implementation:

```bash
--audit-extra-round
--audit-conservative
```

Add `scripts/debate4detect_audit_sbd.sh` based on `scripts/debate4detect_sbd_v2_asym.sh`.

Output path should use:

```text
output/audit_sbd/<model>_<dataset>_audit_sbd_round1[_label-only]/<timestamp>/
```

`round1` means one challenge/defense/audit cycle, not classic debate rounds.

## Saved Sample Fields

Each sample JSON should keep existing fields:

- `source_text`
- `true_label`
- `verdict`
- `confidence`
- `Reason`
- `players`

Add audit-specific fields:

- `initial_verdict`
- `initial_confidence`
- `initial_reasoning`
- `challenge`
- `challenge_target_verdict`
- `defense`
- `defender_qualified`
- `accept_initial`
- `audit_reason`
- `stages_completed`: use `"audit_round1"`

This lets later analysis measure:

- wrong initial corrected
- correct initial overturned
- accept/reject rate
- reject precision

## Summary Report

Keep current accuracy/precision/recall/F1 report for comparability. Add an optional audit section if easy:

- initial accuracy
- final accuracy
- accepted initial count
- rejected initial count
- corrected initial errors
- overturned initial correct cases

If this is too invasive, first save these values in sample JSON and compute audit metrics with a separate analysis script later.

## What Not To Change

- Do not alter existing SBD-v2 prompt configs.
- Do not change `compute_metrics()` behavior in this branch.
- Do not change dataset loading or filtering.
- Do not add dataset-cleaning logic to the method.
- Do not add detailed artifact-specific rubrics to prompts.

Dataset cleaning/splitting should remain an analysis-layer issue: full benchmark remains primary, with optional clean/artifact subset reports.

## References

Reuse patterns from:

- `code/debate4detect.py`: CLI, output paths, sample loop, `DetectionDebate` structure.
- `code/utils/config4detect_sbd_v2_asym.json`: JSON config style and placeholder replacement.
- `code/baselines/llm_detector/prompts.py`: initial single-model detection prompt style.
- `docs/2026-06-16_main-experiment-results.md`: current results and motivation.
- `docs/2026-06-16_sbd-v2-raid-homoglyph-analysis.md`: evidence that old SBD can amplify false evidence.

## Test Plan

1. Smoke test:

```bash
python code/debate4detect.py --audit-sbd -d test_m4 -n 2 -o output/0616 --model-name openai/gpt-5.1-instant
```

Check:

- output directory is under `audit_sbd`
- `run_config.json` uses `config4detect_audit_sbd.json`
- sample JSON contains all audit fields
- summary report is generated