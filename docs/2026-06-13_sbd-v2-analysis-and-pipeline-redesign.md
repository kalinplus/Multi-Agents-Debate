# SBD V2 Analysis & Pipeline Redesign (2026-06-13)

## 1. SBD V2 Sym vs Asym Results (50 samples, test subset)

### 1.1 Raw Metrics

| Method | Dataset | Acc | Prec | Recall | F1 |
|--------|---------|-----|------|--------|-----|
| SBD V2 sym | M4 | 0.76 | 0.84 | 0.64 | 0.73 |
| SBD V2 asym | M4 | 0.80 | 0.89 | 0.68 | 0.77 |
| SBD V2 sym | RAID | 0.78 | 0.79 | 0.76 | 0.78 |
| SBD V2 asym | RAID | 0.80 | 0.86 | 0.72 | 0.78 |

Asym slightly better on M4 (F1 +0.04), comparable on RAID.

### 1.2 Stage Termination Distribution

| | Opening | Rebuttal | Free | Closing(Judge) |
|---|---|---|---|---|
| **sym / M4** | 9 (18%) acc=9/9 | 40 (80%) acc=29/40 | 1 (2%) acc=0/1 | 0 |
| **asym / M4** | 12 (24%) acc=11/12 | 36 (72%) acc=27/36 | 2 (4%) acc=1/2 | 0 |
| **sym / RAID** | 13 (26%) acc=11/13 | 36 (72%) acc=27/36 | 1 (2%) acc=1/1 | 0 |
| **asym / RAID** | 14 (28%) acc=11/14 | 33 (66%) acc=27/33 | 1 (2%) acc=1/1 | 2 (4%) acc=1/2 |

Key observations:
- Opening accuracy is very high (M4 ~100%, RAID ~80-85%) but RAID shows some false positives
- Rebuttal is the dominant termination stage (66-80%), accuracy ~75-78%
- Free/Closing barely reached (0-4%)

### 1.3 Old Prompt (pre stage-aware fix) Distribution (0611 runs)

Before the stage-aware moderator prompt, termination was heavily skewed toward closing:

| Config | Opening | Rebuttal | Free | Closing |
|---|---|---|---|---|
| sbd_v2 (82 samples) | 34 (41.5%) acc=28/34 | 24 (29.3%) acc=17/24 | 2 (2.4%) acc=2/2 | 22 (26.8%) acc=15/22 |
| sbd_v2_asym (14 samples) | 2 (14.3%) acc=1/2 | 7 (50%) acc=5/7 | 0 | 5 (35.7%) acc=2/5 |

The old `moderator_sufficiency_prompt` was too conservative — it told the Moderator "a reliable judgment usually requires observing how each side's arguments hold up under direct cross-examination, unless the evidence is overwhelmingly one-sided." This caused 27-36% of samples to run all the way to closing/Judge, even when cross-examination was clearly happening.

## 2. Fair Comparison with LLM-Judge Baselines (same 50 samples)

When comparing on the **same 50 test samples** (not full 150-sample datasets), SBD V2 performs competitively:

### M4 (50 samples)

| Method | Acc | Prec | Recall | F1 | tp/fp/tn/fn |
|--------|-----|------|--------|-----|-------------|
| llm-judge (5.1-instant) | 0.74 | 0.93 | 0.52 | 0.67 | 13/1/24/12 |
| CoT (5.1-thinking) | 0.76 | 0.93 | 0.56 | 0.70 | 14/1/24/11 |
| SBD V2 sym | 0.75 | 0.83 | 0.63 | 0.72 | 19/4/26/11 |
| **SBD V2 asym** | **0.80** | **0.89** | **0.68** | **0.77** | 17/2/23/8 |

### RAID (50 samples)

| Method | Acc | Prec | Recall | F1 | tp/fp/tn/fn |
|--------|-----|------|--------|-----|-------------|
| llm-judge (5.1-instant) | 0.76 | 0.88 | 0.60 | 0.71 | 15/2/23/10 |
| CoT (5.1-thinking) | 0.82 | 1.00 | 0.64 | 0.78 | 16/0/25/9 |
| SBD V2 sym | 0.78 | 0.79 | 0.76 | 0.78 | 19/5/20/6 |
| SBD V2 asym | 0.80 | 0.86 | 0.72 | 0.78 | 18/3/22/7 |

SBD V2's core advantage: **much higher recall**. LLM-judge is very conservative (precision 0.88-1.00, recall 0.52-0.64), missing many AI samples. The debate mechanism surfaces more evidence and helps identify AI text that a single call misses.

## 3. Free vs Closing: Content Analysis

### Qualitative Analysis (sampled 15 debates reaching free/closing)

**Free stage** (~67% introduce genuinely new arguments):
- New evidence: "statistical texture of the prose", "absence of epistemic stance"
- New angles: "content judgment that AI models tend to avoid", "not yet addressed" counter-arguments
- Free adds real value by introducing perspectives missed in opening/rebuttal

**Closing stage** (~93% pure repetition):
- Prompt explicitly says "Do not introduce entirely new arguments"
- Almost all closing responses are summaries/re-statements of previous points
- Judge doesn't seem to weight "emphasis through repetition"
- **Conclusion: Closing can be removed**

### Quantitative Evidence (novelty phrase detection in 15 samples)

| Stage | NEW (introduces new content) | REP (repetition/summary) |
|-------|-----|------|
| Opening | 1/15 | 14/15 |
| Rebuttal | 8/15 | 7/15 |
| Free | 10/15 | 5/15 |
| Closing | 2/15 | 13/15 |

## 4. Pipeline Redesign

### 4.1 Problems with Current Pipeline

```
Opening → Moderator → [Judge] or → Rebuttal → Moderator → [Judge] or → Free → Moderator → [Judge] or → Closing → Judge
```

1. **Moderator does too much**: sufficiency check + verdict + analysis in one call (cognitive overload)
2. **Closing adds no value**: ~93% repetition, Judge doesn't benefit from it
3. **Rebuttal moderator check saves minimal cost**: one debate round = 2 calls, moderator+judge = 2 calls, net saving = 0
4. **Free is rarely reached as a termination point** (2-4%), but the content analysis shows it does add new arguments when reached

### 4.2 Proposed Pipeline

```
Opening → Moderator(conservative, sufficient?)
  ├─ Yes → Judge (final verdict)
  └─ No  → Rebuttal → Free → Judge (final verdict)
```

**Key design decisions:**

1. **Moderator only at Opening**: Conservative check, only terminate for clearly one-sided cases
   - Rationale: many samples are easy enough that a single round of opening arguments is sufficient; forcing them through Rebuttal + Free wastes 3-4 API calls without improving accuracy.
   - High ROI: saves 4 calls per early termination (4 vs 8)
   - Low risk: wrong terminations get corrected by Judge at rebuttal+free stage

2. **No moderator after Rebuttal/Free**: Cost savings negligible (1 call), not worth the complexity

3. **Remove Closing**: No new information, pure repetition
   - In human debates, Closing helps because debates span a long time and human judges have limited working memory.
   - For LLM debates, the entire history fits in context and the Judge can re-read all arguments; repetition does not increase persuasiveness.

4. **Keep Free**: Introduces genuinely new evidence in ~67% of cases, valuable for Judge

### 4.3 Cost Comparison

| Path | Calls |
|------|-------|
| Opening terminates: Opening(2) + Moderator(1) + Judge(1) | **4** |
| Full path: Opening(2) + Moderator(1) + Rebuttal(2) + Free(2) + Judge(1) | **8** |

### 4.4 Open Question: Should Moderator Sufficiency and Verdict Be Split?

Current: Moderator returns `{sufficient, verdict, confidence, reason}` — dual task.

Proposed split:
- Moderator: only `{sufficient, reason}` — binary decision
- Judge: `{verdict, confidence, reason}` — final judgment

**Arguments for splitting:**
- Reduces cognitive load on Moderator (one task instead of two)
- Judge is specifically designed for verdicts
- Removes need for separate `moderator_analysis` step

**Arguments against:**
- Adds 1 extra API call when sufficient (Moderator + Judge vs just Moderator)
- May not improve accuracy — needs empirical validation

**Decision: Defer to ablation experiment.** Run both versions on same test set and compare.

## 5. Config/Code Changes Made Today

### 5.1 Stage-Aware Moderator Prompt (already implemented)

- `code/debate4detect.py`: Added `STAGE_GUIDANCE` dict with per-stage guidance; `_moderator_check(current_stage="")` accepts stage parameter
- `code/utils/config4detect_sbd_v2.json`: `moderator_sufficiency_prompt` now uses `##current_stage##` + `##stage_guidance##` placeholders
- `code/utils/config4detect_sbd_v2_asym.json`: Same changes

Stage guidance:
- **Opening**: "Judge as sufficient if one side presents clearly stronger and more convincing arguments."
- **Rebuttal**: "Both sides have completed a round of cross-examination. At this point you should be able to make a reliable judgment. Judge as sufficient unless both sides remain very evenly matched."
- **Free**: "Three rounds of debate have been completed. Make a judgment now."

### 5.2 Pipeline Simplification (Implemented)

Implemented in `code/debate4detect.py`:
- Remove Closing stage
- Moderator check only after Opening
- Rebuttal + Free are always run together if Opening doesn't terminate
- Judge always makes final verdict (unless `--mod-unified` is enabled)

Call counts:
- Early path: Opening(2) + Moderator(1) + Judge(1) = **4 calls**
- Full path: Opening(2) + Moderator(1) + Rebuttal(2) + Free(2) + Judge(1) = **8 calls**

### 5.3 Judge Prompt Redesign (Implemented)

Previously the Judge reused the Moderator's meta prompt and its user prompt instructed it to decide "based on the quality, depth, and specificity of arguments from both sides." This framed the Judge as a debate评委 rather than a fact-checker.

Updated in `code/utils/config4detect_sbd_v2.json` and `code/utils/config4detect_sbd_v2_asym.json`:
- Added a dedicated `judge_meta_prompt` containing the role definition and the original text under evaluation (system prompt).
- Rewrote `judge_final_prompt` to present the debate content and ask the Judge to review the text under evaluation alongside the debate, comparing both sides' arguments.

Rationale:
- The debate is an information-mining process with fixed-position debaters; the Judge should use the debate as extracted evidence but ground the final verdict in the original text.
- Splitting system (role + source text) and user (debate + task) matches the structure used by the other agents and makes the Judge's inputs explicit.

### 5.4 Moderator Split Ablation (TODO)

Two variants to test on same data:
1. **Unified**: Moderator returns `{sufficient, verdict, confidence, reason}` (current)
2. **Split**: Moderator returns `{sufficient, reason}`, Judge handles verdict

### 5.5 Free Stage Ablation (TODO)

Content analysis shows Free introduces new arguments in ~67% of cases, but empirical impact on accuracy is untested.
- **With Free**: `Opening → Moderator → [Judge | Rebuttal → Free → Judge]` (4 calls early, 8 calls full)
- **Without Free**: `Opening → Moderator → [Judge | Rebuttal → Judge]` (4 calls early, 6 calls full)
- Run both on same 50-sample test subsets (M4, RAID)
- Measure accuracy/F1 difference to justify the +2 call cost of Free

### 5.6 Opening Early-Stop Ablation (TODO)

Opening check saves 3 calls per early termination but RAID Opening accuracy is only ~80%.
- **With Opening check**: `Opening → Moderator(conservative) → [Judge | Rebuttal → Free → Judge]` (4 calls early, 8 calls full)
- **Without Opening check**: `Opening → Rebuttal → Free → Judge` (always 7 calls)
- Key question: do wrong early terminations (especially on RAID) hurt overall accuracy?
- Run both on same 50-sample test subsets (M4, RAID)
- Cross-table: Opening accuracy by true label to see if false positives cluster on specific sample types

### 5.7 Closing Stage Necessity Ablation (TODO)

Closing is a human debate convention that may not transfer to LLM agents.

**Why closing exists in human debates:**
- Debates span tens of minutes with many arguments
- Human cognitive limits make it hard to track and weigh all points
- Closing reduces the judge's cognitive burden by distilling key arguments

**Why closing may be unnecessary for LLM debates:**
- Entire debate history is ~3000 tokens, well within context window
- Judge (also an LLM) can perfectly re-read and re-weigh all prior arguments — no "forgetting"
- LLMs don't treat repetition as weighting — seeing the same argument 3 times doesn't make it more convincing
- Closing prompt explicitly forbids new arguments, so it can only repeat
- Content analysis confirms: ~93% of closing responses are pure repetition

**Key insight:** Not all human debate conventions transfer to LLM agents. Closing was designed for human cognitive limitations, not for LLM information processing. LLM agents have fundamentally different cognitive architectures.

**Ablation design:**
- **With Closing**: `Opening → Rebuttal → Free → Closing → Judge` (4 stages, 9 calls)
- **Without Closing**: `Opening → Rebuttal → Free → Judge` (3 stages, 7 calls)
- Run on same 50-sample test subsets (M4, RAID)
- Also check: does closing HURT accuracy? Repetition might add noise and reduce signal-to-noise for Judge

## 6. Asym Design Note

The `stage_prompt_asym` with `##opponent_current_response##` is correctly implemented — the second speaker in each round sees the first speaker's current response. This info is injected into the prompt but not stored separately in `stage_history`. From the Moderator/Judge's perspective, the debate history format is identical to sym, but the second speaker's response is inherently more targeted due to seeing the opponent's current-round argument. This asymmetry shows modest improvements (M4 F1 +0.04) but needs larger-scale evaluation.

## 7. Result Paths (0613 runs)

| Config | Dataset | Path |
|--------|---------|------|
| SBD V2 sym | M4 | `output/0613/sbd_v2/openai/gpt-5.1-instant_test_m4_sbd_v2_round3/20260613_151119/` |
| SBD V2 sym | RAID | `output/0613/sbd_v2/openai/gpt-5.1-instant_test_raid_sbd_v2_round3/20260613_152946/` |
| SBD V2 asym | M4 | `output/0613/sbd_v2_asym/openai/gpt-5.1-instant_test_m4_sbd_v2_asym_round3/20260613_151110/` |
| SBD V2 asym | RAID | `output/0613/sbd_v2_asym/openai/gpt-5.1-instant_test_raid_sbd_v2_asym_round3/20260613_152930/` |

LLM-judge baselines (full dataset):
- `output/0609/llm_detector/test_m4/openai/gpt-5.1-instant/T0.0/none/run_20260609_121003/`
- `output/0609/llm_detector/test_m4/openai/gpt-5.1-thinking/T0.0/none/run_20260609_195126/`
- `output/0609/llm_detector/test_raid/openai/gpt-5.1-instant/T0.0/none/run_20260609_122656/`
- `output/0609/llm_detector/test_raid/openai/gpt-5.1-thinking/T0.0/none/run_20260609_201429/`
