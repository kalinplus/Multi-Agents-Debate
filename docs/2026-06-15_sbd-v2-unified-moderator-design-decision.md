# SBD V2 Unified Moderator Design Decision (2026-06-15)

## Decision

Use the **Moderator** as both the early-stop controller and the final verdict source. Drop the separate Judge stage.

## Evidence

The decision is based on the SBD V2 asym run `output/0613/sbd_v2_asym/openai/gpt-5.1-instant_test_m4_sbd_v2_asym_round3/20260613_205410` (test_m4, 50 samples: 25 human + 25 ai) and two follow-up calculations on the same data.

### Q1: What if early-stop samples use the Moderator verdict?

In the run, `--mod-unified` was OFF, so even early-stopped debates went through the Judge. The Judge is more conservative than the Moderator. Replacing the Judge verdict with the Moderator verdict on the 17 early-stop samples (and keeping the 33 full-debate samples unchanged) gives:

| Verdict source | Acc | Precision | Recall | F1 | tp/fp/tn/fn |
|---|---|---|---|---|---|
| Judge (current) | 0.80 | 1.00 | 0.60 | 0.75 | 15/0/25/10 |
| Moderator for early-stop | **0.84** | 0.95 | **0.72** | **0.82** | 18/1/24/7 |

Net change: +3 TP, +1 FP, −1 TN, −3 FN.

Key flips on early-stop samples:

- `human23`: Judge = HUMAN_WRITTEN (correct) → Moderator = AI_GENERATED (new FP).
- `ai9`: Judge = empty / parse-fail → Moderator = AI_GENERATED (recovered TP).
- `ai11`: Judge = HUMAN_WRITTEN (FN) → Moderator = AI_GENERATED (recovered TP).
- `ai22`: Judge = HUMAN_WRITTEN (FN) → Moderator = AI_GENERATED (recovered TP).

The recall gain outweighs the single precision loss.

### Q2: Same-50 baseline comparison

| Method | Acc | Precision | Recall | F1 |
|---|---|---|---|---|
| llm-judge (gpt-5.1-instant) | 0.74 | 0.93 | 0.52 | 0.67 |
| CoT (gpt-5.1-thinking) | 0.76 | 0.93 | 0.56 | 0.70 |
| SBD V2 asym (Judge) | 0.80 | 1.00 | 0.60 | 0.75 |
| SBD V2 asym (Moderator for early-stop) | **0.84** | 0.95 | **0.72** | **0.82** |

SBD already leads the baselines on the same 50 samples. Using the Moderator verdict widens the margin.

## Rationale

1. **Judge is over-conservative.** §5.2 of the 2026-06-14 analysis showed the Judge systematically overrules the Moderator's AI calls, especially on non-English and realistic-genre AI text. This suppresses recall.
2. **Moderator already emits a verdict.** At early-stop, the Moderator returns `sufficient: true` together with `verdict`, `confidence`, and `reason`. Running a separate Judge afterwards is redundant.
3. **No information advantage.** In the full-debate path (stages=3), the Judge only reviews the same transcript the Moderator has already evaluated after each stage.
4. **Implementation already exists.** The `--mod-unified` flag implements exactly this: Moderator returns the verdict directly on `sufficient`, bypassing Judge.

## Implementation

- Default `--mod-unified` to ON in `scripts/debate4detect.sh`.
- Remove or deprecate the Judge branch from the detection pipeline.
- Keep Moderator's output schema: `{"sufficient": bool, "verdict": "AI_GENERATED"|"HUMAN_WRITTEN", "confidence": float, "reason": str}`.
- When `sufficient == true`, use `verdict` as the final result immediately.
- When all stages complete without `sufficient == true`, use the last Moderator `verdict` as the final result.

## Expected impact

- Higher recall (~0.60 → ~0.72 on the 50-sample validation).
- Slightly lower precision (~1.00 → ~0.95) from removing the conservative Judge filter.
- Higher F1 and accuracy overall.
- Simpler pipeline with one fewer model call per early-stop sample.

## Limitations

Q1 is a partial counterfactual: it only swaps the verdict source for the 17 early-stop samples. A full `--mod-unified` run may shift the 33 full-debate samples as well. The numbers above should be treated as a strong estimate, not the final validation.

## Validation TODO

Run SBD V2 sym and asym with `--mod-unified` on the standard 50-sample validation set. Compare against the numbers above. If consistent, promote `--mod-unified` to the default for the main experiments.
