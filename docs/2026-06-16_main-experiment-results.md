# Main Experiment Results Summary (updated 2026-06-16)

本文档维护当前主实验结果。LLM-judge / CoT 基线的数据来源和被测样本说明见 `docs/2026-06-10_llm-judge-and-cot-results.md`；这里重点汇总 SBD-v2-asym 的最新结果，并给出与基线的关系。

## 1. Baseline Context

| 方法 | 模型 | 数据集 | N | Acc | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| LLM-judge | gpt-5.1-instant | M4 | 300 | 80.67 | 88.33 | 70.67 | 78.52 |
| CoT | gpt-5.1-thinking | M4 | 300 | 83.00 | 95.41 | 69.33 | 80.31 |
| LLM-judge | gpt-5.1-instant | RAID | 300 | 78.67 | 84.50 | 72.67 | 78.14 |
| CoT | gpt-5.1-thinking | RAID | 300 | 81.67 | 94.39 | 67.33 | 78.60 |
| LLM-judge | gpt-5.1-instant | DetectRL | 300 | 87.33 | 93.08 | 80.67 | 86.43 |
| CoT | gpt-5.1-thinking | DetectRL | 300 | 89.00 | 96.80 | 80.67 | 88.00 |

Acc 采用既有 baseline 文档中的口径；Precision / Recall / F1 来自各 `summary_report.txt`。

## 2. SBD-v2-asym Main Results

| 方法 | 模型 | 数据集 | N | Report Acc | Strict Acc | Precision | Recall | F1 | TP/FP/TN/FN | 异常 verdict | Early-stop |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| SBD-v2-asym | gpt-5.1-instant | M4 | 300 | 82.33 | 81.00 | 92.92 | 70.00 | 79.85 | 105/8/142/45 | 15 | 31 (10.3%) |
| SBD-v2-asym | gpt-5.1-instant | RAID | 300 | 75.67 | 72.33 | 77.70 | 72.00 | 74.74 | 108/31/119/42 | 18 | 64 (21.3%) |
| SBD-v2-asym | gpt-5.1-thinking | RAID | 100 | 83.00 | 83.00 | 94.59 | 70.00 | 80.46 | 35/2/48/15 | 0 | n/a |

Notes:

- `Report Acc` 是当前脚本 `summary_report.txt` 的指标口径：非 `AI_GENERATED` 的 verdict 都按负类处理。因此异常 verdict 落在 human 样本上会计入 TN，落在 ai 样本上会计入 FN。
- `Strict Acc` 只把明确的 `AI_GENERATED` / `HUMAN_WRITTEN` 且与标签一致的样本算作正确，异常 verdict 一律算错。
- RAID thinking 结果不是完整 300-sample run；它由 50 个 AI 样本 run 与另一路 50 个 human 样本合并得到，只能作为方向性验证。

## 3. Current Takeaways

### M4: SBD 已接近 CoT，但没有稳定反超

SBD-v2-asym on M4 达到 Report Acc 82.33 / F1 79.85，优于 LLM-judge 的 F1 78.52，接近 CoT 的 Acc 83.00 / F1 80.31。其 Precision 92.92 介于 LLM-judge 和 CoT 之间，Recall 70.00 与两个基线基本同档。当前结论是：SBD 在 M4 上有效，但优势主要是结构化辩论带来的 precision/recall 平衡，尚不能声称显著超过 CoT。

### RAID: instant SBD 明显弱于基线

SBD-v2-asym instant 在 RAID 上只有 Report Acc 75.67 / F1 74.74，低于 LLM-judge 和 CoT。严格口径 Acc 进一步降到 72.33。结合 `docs/2026-06-16_sbd-v2-raid-homoglyph-analysis.md`，主要问题是 RAID human 样本中的 homoglyph / 编码伪影被 Affirmative 放大为 AI 证据，Opening 后早停锁死误判，导致 FP=31。

### Thinking 模型可能降低 RAID FP，但需要完整验证

RAID thinking 的 100-sample 合并结果为 Acc 83.00 / Precision 94.59 / Recall 70.00 / F1 80.46。相比 instant RAID full run，它显示 FP 控制明显更好（50 human 中仅 2 个 FP），但 recall 仍停留在 70%。由于样本量和采样口径不同，下一步必须跑完整 300-sample thinking SBD 才能判断是否真正反超基线。

## 4. Source Runs

| 结果 | summary_report |
|---|---|
| SBD M4 instant full | `output/0615/sbd_v2_asym/openai/gpt-5.1-instant_test_m4_sbd_v2_asym_round3/20260615_224428/summary_report.txt` |
| SBD RAID instant full | `output/0616/sbd_v2_asym/openai/gpt-5.1-instant_test_raid_sbd_v2_asym_round3/20260616_014527/summary_report.txt` |
| SBD RAID thinking ai-only + combined | `output/0616/sbd_v2_asym/openai/gpt-5.1-thinking_test_raid_sbd_v2_asym_round3_ai-only/20260616_123500/summary_report.txt` |
| Baseline summary | `docs/2026-06-10_llm-judge-and-cot-results.md` |

## 5. Tracking TODO

1. Run full 300-sample `gpt-5.1-thinking` SBD-v2-asym on RAID.
2. Add SBD-v2-asym results on DetectRL for the same 300-sample baseline comparison.
3. Report RAID-full / RAID-clean / RAID-homoglyph splits instead of only aggregate RAID.
4. Fix or separately report abnormal verdicts (`UNKNOWN`, `UNDETERMINED`, `REFUSED`, empty) so Acc is not inflated by treating abstentions as human predictions.
