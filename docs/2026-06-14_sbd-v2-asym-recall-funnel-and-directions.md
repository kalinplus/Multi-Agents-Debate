# SBD V2 Asym Recall Funnel Analysis & Next Directions (2026-06-14)

## 1. Run Overview

| | |
|---|---|
| Config | SBD V2 asym, round3, `--mod-unified` OFF (Judge makes the final verdict) |
| Model | gpt-5.1-instant, T=0 |
| Dataset | test_m4 (50 samples: 25 human + 25 ai) |
| Path | `output/0613/sbd_v2_asym/openai/gpt-5.1-instant_test_m4_sbd_v2_asym_round3/20260613_205410/` |
| Context | First run **after** the Judge prompt redesign (§5.3 of `2026-06-13_sbd-v2-analysis-and-pipeline-redesign.md`) |

## 2. Metrics

```
accuracy 0.80  precision 1.00  recall 0.60  f1 0.75
tp/fp/tn/fn = 15 / 0 / 25 / 10
```

Comparison with the 0613 asym M4 run (old Judge prompt):

| Run | Acc | Prec | Recall | F1 | tp/fp/tn/fn |
|---|---|---|---|---|---|
| 0613 asym M4 (old judge) | 0.80 | 0.89 | 0.68 | 0.77 | 17 / 2 / 23 / 8 |
| 0614 asym M4 (new judge) | 0.80 | 1.00 | 0.60 | 0.75 | 15 / 0 / 25 / 10 |

The Judge prompt redesign made the Judge **more conservative**: FP 2→0 (all 25 human now correct), but FN 8→10 (2 more AI missed). Same accuracy, but the precision/recall trade-off shifted toward precision. This is the validation of the redesign flagged in the 0613 doc.

## 3. The P=1.0 / R=0.6 "Surprising Trend"

The decision boundary shifted toward negative (human):

- 25 human → **0 false positives** (precision 1.0)
- 25 ai → **10 missed**, judged human (recall 0.6)

This is not "one class is easier" — it is a systematic left-shift of the threshold for a positive (AI) verdict. Two compounding causes (Opening early-stop + conservative Judge) are identified in §5.

## 4. Early-Stop Analysis

`stages_completed` takes only two values: `1` (Opening early-stop) and `3` (full rebuttal+free). Per the code (`debate4detect.py:506-526`), early-stop happens **only after Opening**.

| Path | n | accuracy |
|---|---|---|
| Early-stop (stages=1) | 17 (**34%**) | 13/17 = **76%** |
| Full (stages=3) | 33 (66%) | 27/33 = **82%** |

Early-stop composition:

| true → verdict | n | |
|---|---|---|
| ai → AI_GENERATED | 4 | correct |
| ai → HUMAN_WRITTEN | 3 | **miss** |
| ai → empty | 1 | ai9, parse failure |
| human → HUMAN_WRITTEN | 9 | correct |

**12/17 early-stops are "judge human".** Early-stop is *more inaccurate* than full (76% vs 82%) and predominantly **cuts AI samples**: of the 8 AI samples that early-stopped, only 4 were caught.

## 5. Root Causes

### 5.1 Opening early-stop systematically cuts AI
At Opening, Affirmative arguments are generic (n-gram, fluency, overall structure), while Negative can cite **concrete domain conventions** ("matches real news / official-doc / wiki register"). Negative often dominates at Opening → Moderator marks `sufficient=True` → early-stop to human. Once suppressed at Opening, AI samples never reach rebuttal/free to recover.

### 5.2 Judge is more conservative than Moderator
`ai11` is the clearest case: Moderator returned `sufficient=True, verdict=AI_GENERATED (0.72)`, but the Judge **overruled** to HUMAN (0.78). The redesigned Judge grounds its verdict in the original text and leans human. Confidence also inflates downstream: `ai21` went Moderator 0.72 → Judge 0.93 (judged human, actually AI).

### 5.3 Systematic miss on non-English + simulated-real-genre
All 10 FN are non-English or simulate a real genre:

| sample | lang | genre | conf | path |
|---|---|---|---|---|
| ai21 | Indonesian | news | 0.93 | early-stop |
| ai3 | German | city / wiki | 0.82 | full |
| ai4 | Russian | official | 0.78 | full |
| ai10 | Russian | diary / memoir | 0.82 | full |
| ai11 | Russian | bureaucratic | 0.78 | early-stop |
| ai9 | Arabic | (parse fail → empty) | 0.0 | early-stop |
| ai15 | Latin-script | real genre | 0.32 | full |
| ai17 | Latin-script | real genre | 0.72 | full |
| ai22 | Latin-script | real genre | 0.62 | early-stop |
| ai23 | Latin-script | real genre | 0.78 | full |

Russian is the worst (3/4 missed). Negative's "this is an authentic XX-genre text" argument is nearly unanswerable when the AI text faithfully mimics a real register. Note TP also contains ZH/RU/Cyrillic (so it is not purely language — it is **language × genre realism**).

### 5.4 empty verdict as pure loss
`ai9` (Arabic): `success=False`, Judge produced no valid JSON → counts as a FN for free.

## 6. Next Directions

### 6.1 [Data-level] Test-set cleanup — English-only M4 + strip adversarial samples from RAID

Measured language distribution on the full Test sets (langdetect + manual verification, 150 human + 150 machine each):

| Dataset | English | Real non-English | Notes |
|---|---|---|---|
| **m4** | ~70% (en 67–72%) | **~30%** (de / id / ur / ru / bg / zh / ar) | **genuinely multilingual** |
| **raid** | ~100% content | 0% real | the ~23% "non-English" langdetect flags are **character-level adversarial attacks** on English text (homoglyph substitution, e.g. `Sресіеsbох`=Speciesbox; zero-width char insertion), not real non-English |
| **detectrl_multillm** | 100% | 0% | pure English (multi-**LLM**, not multi-language) |

Two data-level actions (TODO):

1. **M4 → English-only subset.** ~30% of M4 is real non-English, and all 10 FN (§5.3) are M4 non-English samples. Filtering M4 to English isolates the language confound and gives the clean apples-to-apples comparison for method changes (Judge prompt, sym/asym, unified Moderator).

2. **RAID → strip character-level adversarial samples.** The ~23% "non-English" langdetect flags are actually homoglyph / zero-width perturbations on English text — a separate recall killer that is **already covered by the dedicated `text_attack` dataset** (delete / dipper / insert / replace attacks). Keeping them in RAID conflates two failure modes and muddies RAID's role as a robustness benchmark over normal text. Action: remove the adversarial samples from RAID and leave adversarial evaluation to `text_attack`. Likely also recovers RAID precision (it was 0.86 in the 0613 runs).

- detectrl_multillm is a natural English-only control, no cleanup needed.

### 6.2 [Experiment] Sym run comparison (in progress)
Currently running SBD V2 **sym** with the new Judge prompt on the same 50 samples. Question: does sym's more balanced back-and-forth recover recall vs asym? (asym gives the second speaker a targeting advantage that may help Negative disproportionately — see §6 of the 0613 doc.) Compare sym vs asym recall under the new Judge prompt.

### 6.3 [Design] Judge vs Moderator separation — ablation we can already run
We already have the `--mod-unified` switch:
- **Unified** (`--mod-unified`): Moderator returns the verdict directly on `sufficient`, Judge is bypassed.
- **Split** (current run): Moderator decides sufficiency only, Judge gives the verdict.

§5.2 shows the Judge is the more conservative party and can overrule the Moderator's AI calls. Testable question: does **unified Moderator** (skip the conservative Judge) recover recall? Action: run `--mod-unified` on the same 50 samples and compare recall/f1. This is exactly the ablation deferred in §5.4 of the 0613 doc — we now have both a reason to expect an effect (Judge overruling) and the harness to measure it.

### 6.4 [Design] Affirmative argument weakness
Affirmative is structurally constrained: it must argue AI regardless of truth, so it leans on generic statistical clues. Negative can always point to "authentic genre conventions", which sound concrete and grounded. This is partly **inherent to fixed-position debate** — Affirmative cannot "give up" and concede a human signal. But mitigations exist:
- (a) Guide the Affirmative prompt to surface **language/genre-specific AI tells** (not generic fluency), matching Negative's concreteness.
- (b) **Don't early-stop when Negative dominates at Opening** — give Affirmative a rebuttal to respond to the "authentic genre" claim before concluding.
- (c) Add a check on whether Affirmative's arguments were actually engaged (not just out-argued by genre claims) before marking `sufficient`.

### 6.5 [Pipeline] Tighten Opening early-stop threshold
Early-stop accuracy (76%) < full (82%), and it mainly cuts AI. Options: require higher Moderator confidence to early-stop, or forbid early-stop when the leading side is Negative (human), forcing rebuttal+free where Affirmative can recover. Interacts with 6.3: if we move the verdict to a unified Moderator, this threshold question changes.

### 6.6 [Pipeline] Judge JSON fallback retry
`ai9` was a free FN (parse failure). Add a retry on empty/invalid Judge JSON so we don't lose a vote silently.

## 7. Link to Prior Work

- This run **validates** the Judge prompt redesign from §5.3 of `2026-06-13_sbd-v2-analysis-and-pipeline-redesign.md`: precision 0.89→1.00, recall 0.68→0.60.
- §6.3 (unified vs split Moderator) is the ablation deferred in §5.4 of that doc; we now have a concrete reason to expect an effect (Judge overruling the Moderator).
- §6.1 (English-only) isolates a confound not controlled in any prior 50-sample comparison.
