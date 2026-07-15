# Main Experiment Results Summary (updated 2026-06-29)

本文档维护当前主实验结果。LLM-judge <!-- / CoT --> 基线的数据来源和被测样本说明见 `docs/2026-06-10_llm-judge-and-cot-results.md`；Fast-DetectGPT 与 Self-Refine 基线见本节下方子表。这里重点汇总 SBD-v2-asym 与 AHA 的最新结果，并给出与基线的关系。

## 1. Baseline Context

| 方法 | 模型 | 数据集 | N | Acc | Precision | Recall | F1 | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| LLM-judge | gpt-5.1-instant | M4 | 300 | 80.67 | 88.33 | 70.67 | 78.52 | 0.059 |
| LLM-judge | gpt-5.1-instant | RAID | 300 | 78.67 | 84.50 | 72.67 | 78.14 | 0.063 |
| LLM-judge | gpt-5.1-instant | DetectRL | 300 | 87.33 | 93.08 | 80.67 | 86.43 | 0.091 |
| LLM-judge | gpt-5.1-instant | CReD | 300 | 82.67 | 99.00 | 66.00 | 79.20 | 0.173 |

<!-- | CoT | gpt-5.1-thinking | M4 | 300 | 83.00 | 95.41 | 69.33 | 80.31 | -->
<!-- | CoT | gpt-5.1-thinking | RAID | 300 | 81.67 | 94.39 | 67.33 | 78.60 | -->
<!-- | CoT | gpt-5.1-thinking | DetectRL | 300 | 89.00 | 96.80 | 80.67 | 88.00 | -->

Acc 采用既有 baseline 文档中的口径；Precision / Recall / F1 来自各 `summary_report.txt`。ECE 基于 `detection_score`（== 模型自报对 verdict 方向的 `confidence`，0–1），排除 `UNCERTAIN`，20 个等宽 bin；口径与 §3 AHA 一致（见 `code/viz/plot_ece_main.py`）。

### CoT (gpt-5.1-instant, reasoning_effort=medium) Baseline

| 方法 | 模型 | 数据集 | N | Acc | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| CoT | gpt-5.1-instant (medium) | M4 | 300 | 83.33 | 90.32 | 74.67 | 81.75 |
| CoT | gpt-5.1-instant (medium) | RAID | 300 | 79.67 | 85.60 | 71.33 | 77.82 |
| CoT | gpt-5.1-instant (medium) | DetectRL | 300 | 88.00 | 92.54 | 82.67 | 87.32 |
| CoT | gpt-5.1-instant (medium) | CReD | 300 | 81.67 | 97.98 | 64.67 | 77.91 |

- CoT 即同一 `llm_detector` 单次调用，仅把 `reasoning_effort` 从 `none`（LLM-judge）提到 `medium`（模型作答前内部推理），同模型、同 300 样本；Acc / Precision / Recall / F1 均取各 `summary_report.txt` 的 Evaluation Metrics 块，与 LLM-judge 同口径。
- 相对 LLM-judge：M4 提升最大（Acc +2.66 / F1 +3.23 / Recall +4.00），DetectRL 小幅提升（Acc +0.67 / F1 +0.89），RAID 基本持平（Acc +1.00 / F1 -0.32），**CReD 略降**（Acc -1.00 / Recall -1.33）——medium 推理强度的收益集中在 M4 的 recall，其余数据集不明显。
- 与 AHA 相比四个数据集全面落后或持平：M4（Acc -3.00）/ RAID（-1.66）/ CReD（-5.00）/ DetectRL（Acc 同为 88.00，F1 -0.09），审计式多步框架相对单次 CoT 仍有稳定增益。
- 与注释中旧的 `gpt-5.1-thinking` CoT（M4 83.00 / RAID 81.67 / DetectRL 89.00，无 CReD）相比，本实现（instant+medium）在 RAID / DetectRL 上略弱但覆盖全部四个数据集，且 instant 单价更低。
- 各数据集均有少量 `UNCERTAIN`（M4×1 / RAID×3 / DetectRL×1 / CReD×3）；DetectRL / CReD 的 `Correct predictions` 计数与 metrics 块 accuracy 差 1 个样本，此处统一采用 metrics 块口径。

### CoT (gpt-5.1-thinking, reasoning_effort=low) Baseline

| 方法 | 模型 | 数据集 | N | Acc | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| CoT | gpt-5.1-thinking (low) | M4 | 300 | 80.00 | 100.00 | 60.00 | 75.00 |
| CoT | gpt-5.1-thinking (low) | RAID | 300 | 78.67 | 95.74 | 60.00 | 73.77 |
| CoT | gpt-5.1-thinking (low) | DetectRL | 300 | 86.33 | 97.39 | 74.67 | 84.53 |
| CoT | gpt-5.1-thinking (low) | CReD | 300 | 75.00 | 100.00 | 50.00 | 66.67 |

- 另一种 CoT 实现：`llm_detector` 单次调用换用 `gpt-5.1-thinking` + `reasoning_effort=low`，同 300 样本；四个数据集均无 `UNCERTAIN`，`Correct predictions` 与 metrics 块 accuracy 一致。
- 行为**过度保守**：Precision 接近 100（M4/CReD 达 100），但 Recall 仅 50–75（CReD 低至 50）——low effort 下模型倾向不给出 AI 判定，系统性漏检 AI 样本。
- 相对 instant+medium CoT 全面更差（Acc -1.00 ~ -6.67，F1 -2.79 ~ -11.24，CReD 差距最大）；相对 LLM-judge 在 M4/RAID/DetectRL 基本持平、**CReD 明显落后**（Acc -7.67 / Recall -16.00）；相对 AHA 四个数据集全面落后（CReD -11.67 Acc，M4 Acc -6.33）。
- 表明 thinking 模型在 low effort 下并不优于 instant+medium，反而因过度保守拖垮 recall；与注释中旧的 thinking CoT（M4 83.00 / RAID 81.67 / DetectRL 89.00，推测更高 effort）也全面更弱。

### Fast-DetectGPT (falcon-7b) Baseline

| 方法 | scoring / sampling model | 数据集 | N | Acc | F1 | ROC-AUC | PR-AUC |
|---|---|---:|---:|---:|---:|---:|---:|
| Fast-DetectGPT | falcon-7b-instruct / falcon-7b | M4 | 300 | 69.33 | 70.32 | 76.40 | 82.72 |
| Fast-DetectGPT | falcon-7b-instruct / falcon-7b | RAID | 300 | 71.33 | 71.52 | 73.68 | 80.13 |

- Fast-DetectGPT 是本地 zero-shot 检测器，不调用 LLM-judge，指标来自 `fast_summary.json`。
- 由于它输出的是概率阈值二分结果，没有独立的 Precision / Recall；这里用 Acc / F1 / AUC 作为参考。
- 二分类阈值直接采用原仓库报告的最优 Bayes 阈值 `1.312`（见 `code/baselines/fast/detector.py:32`），未在当前数据集上重新搜索。

### Self-Refine (gpt-5.1-instant) Baseline

| 方法 | 模型 | 数据集 | N | Acc | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| Self-Refine | gpt-5.1-instant | M4 | 300 | 82.67 | 91.53 | 72.00 | 80.60 |
| Self-Refine | gpt-5.1-instant | RAID | 300 | 81.00 | 85.50 | 74.67 | 79.72 |
| Self-Refine | gpt-5.1-instant | DetectRL | 300 | 84.33 | 91.20 | 76.00 | 82.91 |
| Self-Refine | gpt-5.1-instant | CReD | 300 | 74.33 | 90.22 | 55.33 | 68.60 |

- Self-Refine 为迭代 proposer-critic 基线（`code/baselines/self_refine/detector.py`），单轮 refine（`rounds=1`），与 LLM-judge 同模型、同采样、同 300 样本。
- Acc 取各 `summary_report.txt` 的 `Correct predictions` 口径；Precision / Recall / F1 取 `metrics.json`。
- CReD 出现 2 个 `UNCERTAIN` verdict（按 human 预测计）；严格正确计数 223/300，对应上表 Acc 74.33。若按 `metrics.json` 把 abstention 计为 human 预测，Acc 为 74.67。
- 与 LLM-judge 相比涨跌互现：M4（+2.00 / +2.08）、RAID（+2.33 / +1.58）小幅领先，DetectRL（-3.00 / -3.52）落后；**CReD 明显崩塌**（Acc -8.34 / Recall 仅 55.33，远低于 LLM-judge 的 66.00），refine 把更多 AI 样本推向 `UNCERTAIN` 拖垮 recall。
- 与 AHA 相比四个数据集全面落后（AHA：M4 86.33 / RAID 81.33 / DetectRL 88.00 / CReD 86.67），CReD 差距最大（-12.34 Acc）。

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

## 3. AHA Results

| 方法 | 模型 | 数据集 | N | Acc | Precision | Recall | F1 | ECE | TP/FP/TN/FN | 备注 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| AHA | gpt-5.1-instant | M4 | 300 | 86.33 | 92.25 | 79.33 | 85.30 | 0.108 | 119/10/140/31 | round1, 无异常 verdict |
| AHA (2 rounds) | gpt-5.1-instant | M4 | 300 | 79.00 | 78.43 | 80.00 | 79.21 | - | 120/33/117/30 | Challenger+Defender 各 2 轮 |
| AHA | gpt-5.1-instant | RAID | 300 | 81.33 | 87.30 | 73.33 | 79.71 | 0.038 | 110/16/134/40 | ai114 refusal 计为 TP |
| AHA | gpt-5.1-instant | DetectRL | 300 | 88.00 | 91.91 | 83.33 | 87.41 | 0.063 | 125/11/139/25 | round1, 无异常 verdict |
| AHA | gpt-5.1-instant | CReD | 300 | 86.67 | 97.41 | 75.33 | 84.96 | 0.110 | 113/3/147/37 | round1, 无异常 verdict |

Notes:

- `AHA` 每个样本走 Initial Judge → Challenger → Defender → Auditor 单轮审计循环，无 early stop，最终由 Auditor 决定是否接受初始判断。
- M4 结果优于 SBD-v2-asym instant（Acc 82.33 / F1 79.85）<!-- 和 CoT 基线（Acc 83.00 / F1 80.31）-->；RAID 结果也反超 SBD-v2-asym instant（Acc 75.67 / F1 74.74）<!-- ，接近 CoT 基线（Acc 81.67 / F1 78.60）-->。M4 新 run（0627）Acc 86.33，相比旧 run（0617）Acc 87.00 略降 0.67。
- RAID 的 `ai114`（true=ai）在 Initial Judge 阶段 refusal 得到 `UNDETERMINABLE`，经人工复核计为正确的 AI 判定（TP）；故主表与下文 Defender 消融的 RAID with-Defender 行均已含该修正（Acc 81.33 / F1 79.71），原始 per-sample JSON 未改动。
- DetectRL 结果由 human run（150）与 ai 部分中断后重跑的 ai-only run（150）合并得到；已核对两轮 `source_text` 同序，合并后 300 样本指标由各 `samples/*.json` 重新计算。

### Revision Structure: LLM-Judge → AHA

将 AHA 最终判定（Auditor）与独立的 LLM-judge 基线逐样本配对（按 `(label, idx)` + `input_text/source_text` 校验，四家 300/300、0 mismatch），考察 AHA 对 LLM-judge 判定的修订结构。C = 判对，W = 判错（相对 true label）。原始计数里 C→C 占 75%+、差异被淹没，故主表报告四个比率（脚本 `code/viz/revision_rates.py`）：

| 数据集 | Correction | Preservation | Rev Precision | Rev Coverage |
|---|---:|---:|---:|---:|
| M4 | 50.0 | 95.0 | 70.7 | 13.7 |
| RAID | 31.1 | 94.1 | 57.6 | 11.0 |
| DetectRL | 36.8 | 95.4 | 53.8 | 8.7 |
| CReD | 48.1 | 94.8 | 65.8 | 12.7 |

- **Correction Rate** = N(W→C)/(N(W→C)+N(W→W))：LLM-judge 判错的样本中，AHA 纠回的比例。
- **Preservation Rate** = N(C→C)/(N(C→C)+N(C→W))：LLM-judge 判对的样本中，AHA 保留的比例。
- **Revision Precision** = N(W→C)/(N(W→C)+N(C→W))：AHA 推翻 LLM-judge 的样本中，翻对的比例。
- **Revision Coverage** = (N(W→C)+N(C→W))/N：AHA 推翻的样本占总数的比例（须与 Precision 同报，否则只翻 1 个且翻对也得 100% Precision）。

原始计数（C→C / C→W / W→C / W→W）：M4 230/12/29/29、RAID 225/14/19/42、DetectRL 250/12/14/24、CReD 235/13/25/27。

口径：verdict→pred 取 `AI_GENERATED`→ai、`HUMAN_WRITTEN`→human、其它（`UNCERTAIN`/`UNDETERMINABLE`/空）→ predict human（LLM-judge 侧 9 个、AHA 侧 0~1 个）；RAID `ai114` 依上方备注计为 TP。该口径下 LLM-judge / AHA acc 复现主表（80.67/86.33、79.67/81.33、87.33/88.00、82.67/86.67）。数据来源：LLM-judge runs（M4/RAID/DetectRL 见 `docs/2026-06-10_llm-judge-and-cot-results.md`，CReD 见 §6）+ AHA runs（§6）。

- **Preservation 94–95%（四家一致）**：AHA 极少破坏 LLM-judge 已判对的样本（每家仅翻错 12–14 个），审计偏保守。
- **Correction 31–50%**：AHA 纠回 1/3~1/2 的 LLM-judge 错误，M4/CReD 最高（≈50%），RAID 最低（31%，42 个 W→W 顽固错误，homoglyph 等对 AHA 亦难）。
- **Rev Precision 54–71%**：AHA 推翻时多数正确（均 >50%），M4 最高（70.7%），DetectRL 最低（53.8%）。
- **Rev Coverage 9–14%**：AHA 仅动 9–14% 样本，DetectRL 最保守（8.7%）；配合 Precision 看，AHA 是「少而精」地翻案，而非漫无目的推翻。

### Defender Stage Ablation

去掉 Defender 阶段（`--audit-no-defender`，流程变为 Initial Judge → Challenger → Auditor），用于检验 Defender 的作用。M4 与 RAID 对比（gpt-5.1-instant, 300 samples）：

| 数据集 | 配置 | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN |
|---|---|---:|---:|---:|---:|---:|---:|---|
| M4 | AHA (with Defender) | 300 | 86.33 | 92.25 | 79.33 | 85.30 | 119/10/140/31 |
| M4 | AHA (no Defender) | 300 | 84.67 | 97.27 | 71.33 | 82.31 | 107/3/147/43 |
| RAID | AHA (with Defender) | 300 | 81.33 | 87.30 | 73.33 | 79.71 | 110/16/134/40 |
| RAID | AHA (no Defender) | 300 | 82.33 | 90.76 | 72.00 | 80.30 | 108/11/139/42 |

**M4**：去掉 Defender 后 Acc -1.66 / F1 -2.99，**损失集中在 Recall（-8.00）**：FN 从 31 升到 43，即约 12 个真 AI 样本在缺少 Defender 反驳时被 Challenger 翻成 HUMAN；同时 Precision 反升（92.25 → 97.27，FP 10→3），说明去掉 Defender 对少数 Initial Judge 误判为 AI 的真 Human 样本反而是"纠错"。但 FN 的大幅增加远大于 FP 的减少，整体 Acc 和 F1 均下降。这验证了在 M4 上 Defender 的反向辩论是必要的——没有它，Auditor（当前 prompt 是 Challenger-centric）更容易被 Challenger 说服、把正确的 AI 初判翻成 HUMAN，导致 recall 严重下降。

**RAID（方向与 M4 相反）**：去掉 Defender 后 Acc +1.00 / F1 +0.59，**收益集中在 Precision（+3.46）**：FP 从 16 降到 11，TN 对称升 5（134→139），Recall 几乎不变（73.33→72.00，TP 110→108）。即约 5 个真 human 样本在有 Defender 时被翻成 AI，去掉 Defender 后被纠正回 HUMAN。这与 RAID human 样本中的 homoglyph / 编码伪影有关：这些伪影更容易让 Initial Judge 误判为 AI，Defender 随后 defending 这个（错误的）AI 初判，反而锁死 FP；没有 Defender 时 Challenger 的 HUMAN 立场阻力更小，Auditor 更容易把误判纠正回来。因此 **Defender 的作用是数据集相关的**：在 Initial Judge 较可靠的 M4 上，它主要保护正确的 AI 初判、提升 recall；在 Initial Judge 更易出错的 RAID 上，它反而放大了初始误判。

注意：RAID 上 no-Defender 在 Acc / Precision / F1 上同时反超 with-Defender，与 M4 的结论冲突，单独讲 Defender 的「必要性」站不住，因此**暂定不纳入主表 / 论文正文**，仅作为消融分析保留。此外现有 `auditor_prompt` 并未显式利用 Defender 的 `qualified` / `revised_verdict`（见 Tracking TODO），重调 prompt 后该消融结论可能改变。

### Initial Judge & Role-Model Ablation

固定 M4 / 300 samples、Auditor = gpt-5.1-instant，仅替换 Initial Judge 模型（Challenger / Defender / Auditor 仍为 gpt-5.1-instant）：

| Initial Judge | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN |
|---|---:|---:|---:|---:|---:|---|
| gpt-5.1-instant (default) | 300 | 86.33 | 92.25 | 79.33 | 85.30 | 119/10/140/31 |
| gpt-5.4 | 300 | 86.33 | 95.04 | 76.67 | 84.87 | 115/6/144/35 |
| anthropic/claude-sonnet-4.5 | 300 | 85.67 | 94.21 | 76.00 | 84.13 | 114/7/143/36 |
| gpt-4.1-mini | 300 | 80.00 | 85.71 | 72.00 | 78.26 | 108/18/132/42 |

再把所有角色一起替换（Judge + Challenger + Defender + Auditor 同模型），对比「只换 Judge」与「全角色换」（同为 gpt-4.1-mini）：

| 配置 | Judge | Challenger/Defender/Auditor | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN |
|---|---|---|---:|---:|---:|---:|---:|---|
| AHA default | gpt-5.1-instant | gpt-5.1-instant | 300 | 86.33 | 92.25 | 79.33 | 85.30 | 119/10/140/31 |
| judge-only swap | gpt-4.1-mini | gpt-5.1-instant | 300 | 80.00 | 85.71 | 72.00 | 78.26 | 108/18/132/42 |
| full swap | gpt-4.1-mini | gpt-4.1-mini | 300 | 71.00 | 83.16 | 52.67 | 64.49 | 79/16/134/71 |

- **Initial Judge 存在强度阈值**：gpt-5.4 / gpt-5.1-instant / claude-sonnet-4.5 三个强模型作 Judge 时 Acc 集中在 85.67–86.33、F1 84.13–85.30，差距很小；降到 gpt-4.1-mini 明显塌方（Acc 80.00 / F1 78.26，FP 18、FN 42）。即 Judge 强度跨过 gpt-5.1-instant 这档后收益递减，但弱到 mini 会显著拖累。
- **claude-sonnet-4.5 作 Judge 与默认基本持平**（Acc 85.67 vs 86.33）。注：该 run 原 300 样本有 12 个 empty——Claude 把 prompt 里 `"analysis": "List 2-3 ..."` 的 "List" 字面输出成 JSON 数组，下游 `.replace()` 拿到 list 崩溃（Challenger 阶段抛 `TypeError`，未走到 Auditor）。已修 prompt 措辞（`List` → `Briefly describe`）+ analysis list 归一化后重跑这 12 个并合并（见 run 目录 provenance），此处为修复后口径。
- **强 Judge 提 Precision 不提 Recall**：gpt-5.4 作 Judge 时 FP 仅 6（Precision 95.04，全场最低误报），但 Recall 76.67 略低于默认 79.33——更强的初判更保守，少误报但漏判略多。
- **全角色换 vs 只换 Judge（同 gpt-4.1-mini）**：只换 Judge（Auditor 仍 gpt-5.1-instant）Acc 80.00，全角色换 Acc 崩到 71.00，差 9pt；Recall 从 72.00 掉到 52.67（FN 42 → 71）。说明审计框架的收益主要来自「强模型做最终裁决」——弱 Auditor 无法纠正 Challenger / Defender 的错误，强 Auditor 能救回相当一部分弱 Judge 的初判错误。换言之，**Auditor 的模型强度至少与 Judge 同等重要**。

### Auditor Model Ablation

固定 M4 / 300 samples、Judge + Challenger + Defender = gpt-5.1-instant，仅替换 Auditor 模型（通过 `replay_auditor.py` 重跑 Auditor 步骤，前三步历史结果不变）：

| Auditor | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN |
|---|---:|---:|---:|---:|---:|---|
| gpt-5.1-instant (default) | 300 | 86.33 | 92.25 | 79.33 | 85.30 | 119/10/140/31 |
| gpt-5.4 | 300 | 84.33 | 96.40 | 71.33 | 81.99 | 107/4/146/43 |
| anthropic/claude-sonnet-4.5 | 300 | 84.00 | 83.12 | 85.33 | 84.21 | 128/26/124/22 |
| gpt-4.1-mini | 300 | 86.00 | 92.19 | 78.67 | 84.89 | 118/10/140/32 |

- **默认 Auditor（gpt-5.1-instant）综合最优**（F1 85.30，Precision / Recall 最均衡）。
- **gpt-5.4 作 Auditor 过度保守**：Precision 全场最高（96.40，FP 仅 4），但 Recall 塌到 71.33（FN 43，比默认多 12 个）——更强的模型更倾向接受初始判断，不愿被 Challenger 说服推翻初判。
- **claude-sonnet-4.5 作 Auditor 方向相反**：Recall 最高（85.33，比默认 +6），但 Precision 显著下降（83.12，FP 26，比默认多 16）——更容易被 Challenger 说服推翻正确的初始判断，导致 FP 增加。
- **gpt-4.1-mini 作 Auditor 意外接近默认**（Acc 86.00 / F1 84.89，FP 10 与默认相同），说明 Auditor 角色的模型敏感度低于 Judge。
- **Auditor 消融的 F1 极差（85.30 vs 81.99）远小于 Judge 消融（85.30 vs 78.26）**，验证了前文的结论：Auditor 模型强度有影响但小于 Judge，审计框架本身的结构增益（Challenger/Defender 辩论 → Auditor 裁决）比单角色的模型选择更关键。

### Open-Source Backbone Ablation

固定 M4 / 300 samples，把 AHA 的全部四个角色（Judge + Challenger + Defender + Auditor）一起换成同一家开源模型（`-m` 即全角色，未单独指定 `--judge-model` / `--auditor-model`），考察 AHA 迁移到非 GPT 骨干上的表现。三个 Qwen3.5 MoE 规格（35B-A3B / 122B-A10B / 397B-A17B，激活参数递增）：

| 方法 | 骨干(全角色) | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN | 备注 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| AHA | qwen3.5-35b-a3b | 300 | 74.33 | 73.25 | 76.67 | 74.92 | 115/42/108/35 | 8 empty |
| AHA | qwen3.5-122b-a10b | 300 | 82.67 | 78.16 | 90.67 | 83.95 | 136/38/112/14 | 无异常 |
| AHA | qwen3.5-397b-a17b | 300 | 71.33 | 70.25 | 74.00 | 72.08 | 111/47/103/39 | 1 empty |

注：empty verdict 按 metrics 口径计负类（同 §3 主表）。对照本方法在 GPT 上的基准 gpt-5.1-instant AHA = 86.33 / 85.30。

**模型范围**：当前重点为本地可部署的 Qwen 骨干（≤122B：35B-A3B / 122B-A10B，dense qwen3-8b / 14b / 32b，见下节）。**397B-A17B 超出本地部署规模，仅作 scaling 参考、暂非重点**。

- **AHA 迁移到开源骨干仍有效**：122B 达到 Acc 82.67 / F1 83.95，接近 gpt-5.1-instant 的 AHA（86.33 / 85.30）；35B 74.33、397B 71.33 略低但仍处于可用区间。说明 AHA 不绑定特定闭源模型，换到开源骨干上也能保持不错的效果。
- **并非模型越强效果越好（倒 U 形）**：三档呈 74.33 → 82.67 → 71.33，**最强的 397B 反而最差**（Precision 也最低 70.25）。这与前文 Judge / Auditor 消融的结论一致——更强的模型在审计框架里并不更优（gpt-5.4 作 Auditor 过度保守、F1 反低于默认 instant），**结构增益胜过单角色强度**。该「更强≠更好」的非单调性在跨家族（GPT → Qwen）开源模型上同样成立。
- **结论**：AHA 可迁移到开源骨干，中等规格（122B）已接近 GPT 水平；骨干 scaling 非单调，最强的 397B 并非最优，再次印证审计框架的收益来自结构而非堆模型。

### Open-Source Backbone Audit-Failure Analysis (FN-driven)

> 记录日期 2026-07-12。扩大开源骨干覆盖（0711–0712 批次：Qwen3 dense / DeepSeek-V4 / Kimi-K2 / GLM-5），发现 AHA 在多数「先进」开源模型上**显著失效**，失效模式高度一致：**FN 飙升、Recall 塌方**。
>
> **模型范围**：当前重点 = 本地可部署 Qwen（≤122B），即表内 qwen3-8b / qwen3-14b（+ 上节 35b / 122b，qwen3-32b 待跑）；**deepseek / kimi / glm 为远程旗舰，仅作记录、暂非重点**。本节为诊断记录，**是否写入论文正文待讨论**（见末尾）。

固定 M4 / 300 samples、全角色同骨干（full-swap AHA），并与同骨干单次 LLM-judge 对照（ΔAcc = AHA − LLM-judge）：

| 骨干(全角色) | 范围 | AHA Acc | AHA Recall / FN | AHA F1 | LLM-judge Acc | LLM-judge Recall | ΔAcc |
|---|---|---:|---|---:|---:|---:|---:|
| qwen3-8b | 本地 ✓ | 64.00 | 61.33 / 58 | 63.01 | 63.00 | 33.33 | +1.00 |
| qwen3-14b | 本地 ✓ | 56.67 | 34.00 / 99 | 43.97 | — | — | n/a |
| deepseek-v4-flash | 远程 | 57.67 | 71.33 / 43 | 62.76 | 77.67 | 92.00 | −20.00 |
| deepseek-v4-pro | 远程 | 66.00 | 64.00 / 54 | 65.31 | 74.67 | 97.33 | −8.67 |
| kimi-k2.5 | 远程 | 44.67 | 34.00 / 99 | 38.06 | 83.00 | 74.00 | −38.33 |
| kimi-k2.6 | 远程 | 49.00 | 28.00 / 108 | 35.44 | 84.00 | 76.67 | −35.00 |
| glm-5.1 | 远程 | 53.67 | 35.33 / 97 | 43.27 | 83.67 | 71.33 | −30.00 |
| glm-5.2 | 远程 | 63.00 | 46.00 / 81 | 55.42 | 81.67 | 65.33 | −18.67 |

对照基准：gpt-5.1-instant AHA 86.33 vs LLM-judge 80.67（**+5.66**），claude-sonnet-4.5 作 Judge 时 AHA 85.67（§3）。qwen3-14b 无同骨干 LLM-judge run（标 —）。qwen3.5-397b-a17b 另有一次 0711 重跑 Acc 68.67（0710 run 71.33，两次相近，temp-0 复现性约 ±2.7pt），其 FP/FN 基本均衡（47/47）非 FN 主导，故不列入本失效表。

**范围**：「本地 ✓」= 当前重点（qwen3-8b / 14b，FN 58 / 99）；「远程」= deepseek / kimi / glm，仅记录、暂非重点。FN 塌方在两类上都出现，**本地侧以 qwen3-14b 最严重（FN 99 / Recall 34）**，是 v2 prompt 改动（见下）的首要验证对象。

- **失效模式：FN 主导、Recall 塌方**。kimi-k2.5/k2.6、glm-5.1/5.2、qwen3-14b 五个模型 AHA 的 FN 高达 81–108（Recall 仅 28–46%），即 150 个真 AI 样本里漏掉过半。这与这些 run 的 verdict 分布**严重偏向 HUMAN** 一致（kimi-k2.6 87 AI vs 213 HUMAN、glm-5.1 95 vs 205、qwen3-14b 82 vs 218）——**Auditor 系统性地把判定推向 HUMAN**。
- **机制假设：Auditor 被 Challenger 说服后轻易翻转立场**。AHA 的 Challenger 专门「反驳初始判断」；当 Initial Judge 判 AI 时 Challenger 主张 HUMAN。这些开源模型的 Auditor 在 Defender 反驳面前稳不住，倾向采纳 Challenger 的 HUMAN 立场，把正确的 AI 初判翻成 HUMAN → FN。GPT 与 Claude 作 Auditor 时则更「稳得住」（gpt-5.4 甚至过度保守到不愿被说服，见 §3 Auditor 消融，方向相反）。即**审计框架有效的前提是 Auditor 能抵抗 Challenger**，而这些开源模型缺乏该特性。
- **反差：同骨干单次 LLM-judge 仍正常**。这批模型单次判断 Acc 普遍 74–84%（kimi-k2.6 84.00 / glm-5.1 83.67 / glm-5.2 81.67 / kimi-k2.5 83.00），Recall 也健康（65–97%）。说明**模型本身具备检测能力，是多步审计循环把它弄坏的**——这是方法×模型的交互失效，而非模型能力不足。ΔAcc 一列：除 qwen3-8b 持平（+1.00）外，AHA 全部跑输同骨干 LLM-judge，kimi/glm 尤其惨烈（−18 ~ −38）。
- **例外：deepseek-v4-flash 是 FP 主导（相反方向）**。其 verdict 偏 AI（191:109）、FP 84，Auditor 反而过度采纳 AI 立场——同一框架在不同模型上的偏移方向并不一致，但都导致 AHA 弱于单次判断。
- **与 §3「Open-Source Backbone Ablation」(0710 Qwen3.5 MoE) 的关系**：0710 批次（35b/122b/397b）AHA 相对正常（71–83%），是开源骨干里的「好」样本；0711–0712 显示这只是**部分家族**的现象，kimi/glm/qwen3-dense 等先进模型上 AHA 反而拖累检测。两批合看，AHA 的可迁移性是**模型相关**的，并非普遍成立。

**⚠️ 是否呈现待讨论**：本节揭示 AHA 在主流开源模型（尤其 Kimi/GLM）上失效，与论文「AHA 可迁移、审计增益稳定」的主张存在张力。三种处理：(1) 不纳入正文，仅作内部诊断（解释为何主实验锁定 GPT/Claude）；(2) 纳入但限定 scope——明确 AHA 适用于「Auditor 能抵抗 Challenger 的模型」，开源模型失效作为 method limitation 讨论；(3) 作为 model-selection criterion / future work（AHA 需 stance-stable 的 Auditor）。

### Backbone Scaling (0713 统一批次)

固定 M4 / 300 samples、全角色同骨干（full-swap AHA），5 个 Qwen 规格按参数量排序（dense 8B/14B/32B + MoE 35B-A3B / 122B-A10B），同批次同配置跑出、口径一致，用作 backbone scaling 曲线原材料。

| 方法 | 骨干(全角色) | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN | empty |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| AHA | qwen3-8b | 300 | 57.33 | 62.79 | 36.00 | 45.76 | 54/32/118/96 | 0 |
| AHA | qwen3-14b | 300 | 66.33 | 60.25 | 96.00 | 74.04 | 144/95/55/6 | 1 |
| AHA | qwen3-32b | 300 | 69.33 | 62.61 | 96.00 | 75.79 | 144/86/64/6 | 3 |
| AHA | qwen3.5-35b-a3b | 300 | 81.33 | 87.30 | 73.33 | 79.71 | 110/16/134/40 | 2 |
| AHA | qwen3.5-122b-a10b | 300 | 85.00 | 83.44 | 87.33 | 85.34 | 131/26/124/19 | 0 |

- empty verdict 按 metrics 口径计负类（同上方各节）。对照基准：gpt-5.1-instant AHA 86.33 / 85.30。
- **与 §3 上方 0710/0711 旧批次同模型重跑后数值差异较大**：dense 侧 qwen3-8b Recall 61.33→36.00（FN 58→96）、qwen3-14b Recall 34.00→96.00（FN 99→6，方向反转，0711「FN 塌方」失效案例在 0713 不复现）；MoE 侧 qwen3.5-35b-a3b Acc 74.33→81.33（FP 42→16）、qwen3.5-122b-a10b Acc 82.67→85.00。旧批次表与分析暂保留待复核，scaling 曲线以本表 0713 数据为准。

## 4. Current Takeaways

### M4: AHA 反超基线

AHA on M4 达到 Acc 86.33 / F1 85.30，同时超过 SBD-v2-asym（Acc 82.33 / F1 79.85）<!-- 和 CoT 基线（Acc 83.00 / F1 80.31）-->。其 Precision 92.25 很高，Recall 79.33 也比 SBD-v2-asym 的 70.00 有提升。这表明把辩论框架重新定位为”审计初始假设”在 M4 上取得了稳定收益。

### RAID: AHA 回到基线水平

AHA on RAID 达到 Acc 81.33 / F1 79.71，优于 SBD-v2-asym instant（Acc 75.67 / F1 74.74）<!-- ，接近 CoT（Acc 81.67 / F1 78.60）-->。FP 从 SBD-v2-asym 的 31 降到 16，说明审计机制抑制了 homoglyph 等伪影被过早放大<!-- ；但仍高于 CoT 的 FP 水平-->。RAID 仍是方法差异最显著的数据集。

### Fast-DetectGPT 作为低成本参考基线

Fast-DetectGPT（falcon-7b）在 M4 / RAID 上分别为 Acc 69.33 / F1 70.32 和 Acc 71.33 / F1 71.52，显著低于所有 LLM-judge / SBD 方法。它适合作为不调用 API 的低成本参考；当前 LLM-based 方法仍保持 10 个百分点以上的 Acc 优势。

### SBD-v2-asym 在 M4 有效但未反超基线

SBD-v2-asym on M4 达到 Report Acc 82.33 / F1 79.85，优于 LLM-judge 的 F1 78.52。Recall 70.00 与 LLM-judge 基线基本同档。

### SBD-v2-asym 在 RAID 明显弱于基线

SBD-v2-asym instant 在 RAID 上只有 Report Acc 75.67 / F1 74.74，低于 LLM-judge <!-- 和 CoT -->。严格口径 Acc 进一步降到 72.33。结合 `docs/2026-06-16_sbd-v2-raid-homoglyph-analysis.md`，主要问题是 RAID human 样本中的 homoglyph / 编码伪影被 Affirmative 放大为 AI 证据，Opening 后早停锁死误判，导致 FP=31。

### Thinking 模型可能降低 RAID FP，但需要完整验证

RAID thinking 的 100-sample 合并结果为 Acc 83.00 / Precision 94.59 / Recall 70.00 / F1 80.46。相比 instant RAID full run，它显示 FP 控制明显更好（50 human 中仅 2 个 FP），但 recall 仍停留在 70%。由于样本量和采样口径不同，下一步必须跑完整 300-sample thinking SBD 才能判断是否真正反超基线。

### CReD: AHA 反超基线

AHA on CReD 达到 Acc 86.67 / F1 84.96（TP/FP/TN/FN = 113/3/147/37），明显优于 LLM-judge 基线（Acc 82.67 / F1 79.20）。Recall 从基线的 66.00 提升到 75.33，同时 FP 仅 3（Precision 97.41）。这是 AHA 在 M4/RAID 之外第三个数据集上反超 LLM-judge 基线。

### DetectRL: AHA 小幅反超基线

AHA on DetectRL 达到 Acc 88.00 / F1 87.41（TP/FP/TN/FN = 125/11/139/25），优于 LLM-judge 基线（Acc 87.33 / F1 86.43）。收益集中在 Recall（80.67 → 83.33，+2.66），代价是 Precision 略降（93.08 → 91.91，FP 11）。这是 AHA 第四个反超 LLM-judge 基线的数据集（M4/RAID/CReD/DetectRL），也是四个数据集中绝对 Acc 最高的一个。

### Self-Refine 基线：涨跌互现，CReD 崩塌

Self-Refine（`rounds=1`，同 gpt-5.1-instant）相对 LLM-judge 在 M4（Acc 82.67 / F1 80.60，+2.08）和 RAID（Acc 81.00 / F1 79.72，+1.58）小幅领先，DetectRL 落后（Acc 84.33 / F1 82.91，-3.52），**CReD 明显崩塌**（Acc 74.33 / Recall 55.33 / F1 68.60，远低于 LLM-judge 的 82.67 / 66.00 / 79.20）——迭代 refine 把更多 AI 样本推向 `UNCERTAIN`，recall 被拖垮。整体上单轮 refine 相对单次 LLM-judge 没有稳定收益，且四个数据集全面落后于 AHA（CReD 差距最大 -12.34 Acc，M4 -3.66 Acc），说明辩论式审计比自我精炼带来更稳定的增益。

### CoT 基线（instant + medium）：收益集中在 M4，整体弱于 AHA

CoT（同一 `llm_detector` 单次调用，`reasoning_effort=medium`）相对 LLM-judge（`none`）只在 M4 上有明显提升（Acc 80.67 → 83.33 / F1 78.52 → 81.75 / Recall +4.00），DetectRL 小幅提升，RAID 持平，CReD 略降（Acc -1.00）。说明把 reasoning effort 从 none 调到 medium 对单次检测的增益偏弱且数据集相关。与 AHA 相比四个数据集全面落后或持平（M4 Acc 83.33 vs 86.33 / DetectRL Acc 同为 88.00），审计式多步框架相对单次 CoT 仍有稳定增益。

### CoT 基线（thinking + low）：过度保守，recall 崩塌

另一种 CoT（`gpt-5.1-thinking` + `reasoning_effort=low`）行为过度保守：Precision 接近 100（M4/CReD 达 100），但 Recall 仅 50–75（CReD 低至 50），low effort 下模型系统性不愿给出 AI 判定。相对 instant+medium CoT 全面更差（F1 -2.79 ~ -11.24），相对 LLM-judge 在 CReD 上明显落后（Acc -7.67 / Recall -16.00），相对 AHA 四个数据集全面落后（CReD -11.67 Acc）。结论：thinking 模型在 low effort 下并不优于 instant+medium，过度保守反而拖垮 recall。

### AI-Polished 场景(APT / ImBD,`polished` prompt):暂不纳入主实验

`polished` 是 `llm_detector` 的一套独立 prompt(`code/baselines/llm_detector/prompts.py:99`),把判定从「人 vs AI 原生生成」改成「纯人类撰写 vs 经 AI 润色 / 扩写 / 改写」,并规定 AI revising 一律判 `AI_GENERATED`,对应两个新数据集 `test_apt`、`test_imbd`。在该场景下对齐 LLM-judge 与 AHA(均 gpt-5.1-instant, reasoning_effort=medium, 300 samples,metrics 口径):

| 方法(prompt) | 数据集 | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN |
|---|---|---:|---:|---:|---:|---:|---|
| LLM-judge (polished) | test_apt | 300 | 79.00 | 89.91 | 65.33 | 75.68 | 98/11/139/52 |
| AHA (polished) | test_apt | 300 | 79.00 | 93.07 | 62.67 | 74.90 | 94/7/143/56 |
| LLM-judge (polished) | test_imbd | 300 | 84.67 | 81.71 | 89.33 | 85.35 | 134/30/120/16 |
| AHA (polished) | test_imbd | 300 | 81.00 | 76.57 | 89.33 | 82.46 | 134/41/109/16 |

- AHA 在 polished 场景下相对单次 LLM-judge **没有增益**:test_apt 持平(Acc 79.00 vs 79.00,F1 -0.78),test_imbd 反而倒退(Acc -3.67 / F1 -2.89,FP 30→41)。这与主实验(M4/RAID/DetectRL/CReD)上 AHA 全面反超基线的结论相反。
- 推测原因:polished 把「人类内容 + AI 表达」也判为 AI,判定边界本身更模糊,审计式多步框架在这种边界模糊任务上不优于单次判断,Challenger/Defender 辩论反而引入噪声。
- **决策:AI-polished 场景效果不好,暂不纳入主实验考量。** 相关 run 见第 5 节末尾标注项。

## 5. RAID Attack Results

RAID 附加攻击子集（homoglyph / paraphrase / perplexity_misspelling / synonym / zero_width_space）上的对比，每类攻击 100 AI + 100 human = 200 样本。所有基线方法均开启 `attack_notice=True`，AHA（audit_sbd）走标准 4-step pipeline。Acc / Precision / Recall / F1 取各 `summary_report.txt` 的 Evaluation Metrics 块。

### Overview

| 方法 | 模型 | 攻击类型 | N | Acc | Precision | Recall | F1 |
|------|------|---------|---:|----:|----------:|-------:|---:|
| LLM-judge | gpt-5.1-instant | homoglyph | 200 | 81.50 | 77.88 | 88.00 | 82.63 |
| LLM-judge | gpt-5.1-instant | paraphrase | 200 | 74.50 | 79.52 | 66.00 | 72.13 |
| LLM-judge | gpt-5.1-instant | perplexity_misspelling | 200 | 78.00 | 98.28 | 57.00 | 72.15 |
| LLM-judge | gpt-5.1-instant | synonym | 200 | 69.50 | 63.83 | 90.00 | 74.69 |
| LLM-judge | gpt-5.1-instant | zero_width_space | 200 | 78.50 | 95.24 | 60.00 | 73.62 |
| CoT (medium) | gpt-5.1-instant | homoglyph | 200 | 86.00 | 83.33 | 90.00 | 86.54 |
| CoT (medium) | gpt-5.1-instant | paraphrase | 200 | 77.00 | 83.75 | 67.00 | 74.44 |
| CoT (medium) | gpt-5.1-instant | synonym | 200 | 68.50 | 63.12 | 89.00 | 73.86 |
| CoT (medium) | gpt-5.1-instant | zero_width_space | 200 | 77.50 | 93.65 | 59.00 | 72.39 |
| CoT (low) | gpt-5.1-thinking | homoglyph | 200 | 86.00 | 97.37 | 74.00 | 84.09 |
| CoT (low) | gpt-5.1-thinking | paraphrase | 200 | 74.50 | 91.53 | 54.00 | 67.92 |
| CoT (low) | gpt-5.1-thinking | perplexity_misspelling | 200 | 70.00 | 97.62 | 41.00 | 57.75 |
| CoT (low) | gpt-5.1-thinking | synonym | 200 | 67.00 | 63.28 | 81.00 | 71.05 |
| CoT (low) | gpt-5.1-thinking | zero_width_space | 200 | 72.00 | 97.83 | 45.00 | 61.64 |
| Self-Refine | gpt-5.1-instant | homoglyph | 200 | 80.00 | 75.86 | 88.00 | 81.48 |
| Self-Refine | gpt-5.1-instant | paraphrase | 200 | 74.50 | 78.82 | 67.00 | 72.43 |
| Self-Refine | gpt-5.1-instant | perplexity_misspelling | 200 | 77.00 | 96.55 | 56.00 | 70.89 |
| Self-Refine | gpt-5.1-instant | synonym | 200 | 65.50 | 61.31 | 84.00 | 70.89 |
| Self-Refine | gpt-5.1-instant | zero_width_space | 200 | 78.50 | 90.14 | 64.00 | 74.85 |
| AHA (enhanced) | gpt-5.1-instant | homoglyph | 200 | 86.00 | 92.86 | 78.00 | 84.78 |
| AHA (enhanced) | gpt-5.1-instant | paraphrase | 200 | 77.00 | 78.72 | 74.00 | 76.29 |
| AHA (enhanced) | gpt-5.1-instant | perplexity_misspelling | 200 | 84.00 | 98.57 | 69.00 | 81.18 |
| AHA (enhanced) | gpt-5.1-instant | synonym | 200 | 67.00 | 61.81 | 89.00 | 72.95 |
| AHA (enhanced) | gpt-5.1-instant | zero_width_space | 200 | 82.00 | 87.21 | 75.00 | 80.65 |

Notes:

- LLM-judge 在 homoglyph / paraphrase / perplexity_misspelling / zero_width_space 上各有 2–5 个 `UNCERTAIN` verdict；CoT (medium) 在 paraphrase / synonym / zero_width_space 上各有 2–4 个；Self-Refine 在 paraphrase / perplexity_misspelling / synonym 上各有 1–3 个；AHA 在 perplexity_misspelling 上有 3 个空 verdict；CoT (low) 无 `UNCERTAIN`。所有指标统一采用 Evaluation Metrics 块口径（`UNCERTAIN` / 空 verdict 按 human 预测处理）。
- CoT (medium) 即 LLM-judge 单次调用 + `reasoning_effort=medium`；CoT (low) 换用 `gpt-5.1-thinking` + `reasoning_effort=low`。与主实验 Section 1 的 CoT 基线为同一配置。
- AHA 为 audit_sbd 4-step pipeline（Initial Judge → Challenger → Defender → Auditor），无 early stop，与主实验 Section 3 同配置。
- Self-Refine 为单轮 proposer-critic（`rounds=1`），与主实验 Section 1 同配置。
- `AHA (enhanced)` 为强化后的 audit_sbd 4-step pipeline（与主实验 Section 3 的标准 AHA 相比，Challenger / Defender / Auditor prompt 经过针对性优化）。相比原始 AHA，强化版整体 Precision 下降但 Recall 大幅提升（homoglyph +9 / paraphrase +12 / synonym +7 / zero_width_space +13），Acc 和 F1 在 3/4 已有原始对照的攻击上改善（synonym Acc 略降 2.50 但 F1 基本持平）。perplexity_misspelling 为 0713 新增攻击结果，暂不纳入这组原始 AHA 对照差分。

### Per-Attack Analysis

**Homoglyph**：CoT (medium) 最佳（Acc 86.00 / F1 86.54），相比 LLM-judge 提升 +4.50 Acc / +3.91 F1。CoT (low) 同 Acc 但 F1 低 2.45（P 极高 97.37 但 R 仅 74.00，过度保守）。AHA (enhanced) 紧随其后（Acc 86.00 / F1 84.78），Recall 从原始 AHA 的 69.00 大幅提升到 78.00（+9），Precision 从 100 降到 92.86（6 FP），整体 F1 提升 +3.12——强化 prompt 显著缓解了审计流程对 homoglyph 伪影的过度审慎，在保持低 FP 的同时大幅减少 FN。Self-Refine 弱于所有 CoT 变体（Acc 80.00）。

**Paraphrase**：AHA (enhanced) 和 CoT (medium) 并列最佳（均 Acc 77.00），AHA F1 更高（76.29 vs 74.44，Recall 74.00 vs 67.00）。LLM-judge / Self-Refine / CoT (low) 均为 74.50，但 CoT (low) 的 F1 明显更低（67.92 vs 72.13–72.43），recall 仅 54.00。AHA 强化后相对原始版本（Acc 76.50 / F1 72.51）F1 提升 +3.78，Recall 从 62.00 提升到 74.00（+12）。

**Perplexity_misspelling**：AHA (enhanced) 最佳（Acc 84.00 / F1 81.18），明显高于 LLM-judge（78.00 / 72.15）、Self-Refine（77.00 / 70.89）和 CoT (low)（70.00 / 57.75）。该攻击下各方法 Precision 都很高（96.55–98.57），主要差异来自 Recall：AHA 达到 69.00，LLM-judge / Self-Refine 分别为 57.00 / 56.00，CoT (low) 仅 41.00。说明 misspelling 型扰动不会显著抬高 FP，但会让单次判断和 self-refine 更保守，AHA 的审计流程在召回上更稳。

**Synonym**：所有方法表现最差（最高 Acc 仅 69.50），LLM-judge 最佳（69.50），CoT (medium) 略低（68.50），AHA (enhanced) 67.00。但 AHA 强化后 Recall 从 82.00 提升到 89.00（+7，所有方法中最高），代价是 Precision 降到 61.81（55 FP）、Acc 略降 2.50。Synonym 替换对检测器干扰最大——替换后的词汇仍在语料库中，语义几乎不变，各方法均难以区分。Self-Refine 最弱（Acc 65.50 / F1 70.89）。

**Zero_width_space**：AHA (enhanced) 最佳（Acc 82.00 / F1 80.65），相比原始 AHA（80.00 / 75.61）提升 +2.00 Acc / +5.04 F1，Recall 从 62.00 大幅提升到 75.00（+13）。Self-Refine / LLM-judge 持平（78.50），CoT (medium) 略低（77.50）。CoT (low) 明显崩塌（Acc 72.00 / F1 61.64，recall 仅 45.00）。AHA 强化后在该攻击上展示了多步审计的稳定收益：Precision 87.21，FP 仅 11。

### Cross-Method Takeaways

1. **Synonym 是最难检测的攻击**：所有方法 Acc 均低于 70，F1 低于 75。Synonym 替换几乎不改变语义分布，检测器缺乏区分信号。
2. **Perplexity_misspelling 上 AHA 优势最大**：AHA 相对 LLM-judge 提升 +6.00 Acc / +9.03 F1，相对 CoT (low) 提升 +14.00 Acc / +23.43 F1，收益主要来自更高 Recall。
3. **CoT (medium) 整体最稳（已跑四类攻击）**：homoglyph 和 paraphrase 最佳，synonym 接近最佳，zero_width_space 略低于 AHA。与主实验结论一致——单次 CoT 在 reasoning_effort=medium 下提供稳定增益。perplexity_misspelling 暂缺 CoT (medium) run，后续补跑后再比较。
4. **AHA (enhanced) 在 homoglyph 上取得 Precision-Recall 更好平衡**：原始 AHA 的 0 FP / 31 FN（TP/FP/TN/FN = 69/0/100/31）变为强化版的 6 FP / 22 FN（78/6/94/22），Precision 从 100 降到 92.86 但 Recall 从 69.00 提升到 78.00，F1 +3.12。强化 prompt 有效缓解了审计流程对伪影的过度审慎。
5. **CoT (low) 在 encoding / spelling 类攻击上崩塌**：zero_width_space recall 仅 45.00，perplexity_misspelling 仅 41.00，homoglyph 也仅 74.00。Thinking 模型 low effort 的过度保守在表层扰动攻击上被放大——模型倾向忽略或降低可疑信号权重。
6. **Self-Refine 在攻击场景下全面弱于 CoT / AHA**：已跑的五类攻击中，Self-Refine 没有取得最佳；在 synonym 和 paraphrase 上甚至低于 LLM-judge。自我精炼在攻击干扰下的增益不如单次 CoT 推理或 AHA 审计。
7. **AHA 强化后 Recall 全面提升，Precision-Recall trade-off 整体正向**：四种已有原始对照的攻击 Recall 均提升（+7 ~ +13），F1 在 3/4 攻击上改善（homoglyph +3.12 / paraphrase +3.78 / zero_width_space +5.04），synonym 基本持平（+0.06）。新增 perplexity_misspelling 中 AHA 同样是当前最佳（Acc 84.00 / F1 81.18）。强化 prompt 的核心收益是减少审计流程对边缘 case 的过度审慎，降低 FN 而不显著增加 FP。

## 6. Source Runs

| 结果 | summary_report |
|---|---|
| Fast-DetectGPT M4 falcon-7b | `output/0603/fast/test_m4_falcon-7b/20260603_115409/fast_summary.json` |
| Fast-DetectGPT RAID falcon-7b | `output/0603/fast/test_raid_falcon-7b/20260603_120057/fast_summary.json` |
| AHA M4 instant full | `output/0627/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_round1/20260627_091914/summary_report.txt` |
| AHA (2 rounds) M4 instant full | `output/0705/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_round2/20260705_171916/summary_report.txt` |
| AHA RAID instant full | `output/0617/audit_sbd/openai/gpt-5.1-instant_test_raid_audit_sbd_round1/20260617_103803/summary_report.txt` |
| SBD M4 instant full | `output/0615/sbd_v2_asym/openai/gpt-5.1-instant_test_m4_sbd_v2_asym_round3/20260615_224428/summary_report.txt` |
| SBD RAID instant full | `output/0616/sbd_v2_asym/openai/gpt-5.1-instant_test_raid_sbd_v2_asym_round3/20260616_014527/summary_report.txt` |
| SBD RAID thinking ai-only + combined | `output/0616/sbd_v2_asym/openai/gpt-5.1-thinking_test_raid_sbd_v2_asym_round3_ai-only/20260616_123500/summary_report.txt` |
| AHA CReD instant full | `output/0618/audit_sbd/openai/gpt-5.1-instant_test_cred_audit_sbd_round1/20260618_163857/summary_report.txt` |
| AHA M4 auditor=claude-sonnet-4.5 ablation (replay) | `output/0629/audit_sbd/gpt-5.1-instant_test_m4_audit_sbd_round1_replay_a=claude-sonnet-4.5/20260629_112648/summary_report.txt` |
| AHA M4 auditor=gpt-4.1-mini ablation (replay) | `output/0629/audit_sbd/gpt-5.1-instant_test_m4_audit_sbd_round1_replay_a=gpt-4.1-mini/20260629_111220/summary_report.txt` |
| AHA M4 auditor=gpt-5.4 ablation (replay) | `output/0629/audit_sbd/gpt-5.1-instant_test_m4_audit_sbd_round1_replay_a=gpt-5.4/20260629_121717/summary_report.txt` |
| AHA DetectRL instant (human + ai-only 合并) | `output/0618/audit_sbd/openai/gpt-5.1-instant_test_detectrl_multillm_audit_sbd_round1/20260618_160517/summary_report.txt` |
| AHA M4 no-Defender ablation | `output/0618/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_no_defender_round1/20260618_164729/summary_report.txt` |
| AHA RAID no-Defender ablation | `output/0619/audit_sbd/openai/gpt-5.1-instant_test_raid_audit_sbd_no_defender_round1/20260619_101915/summary_report.txt` |
| AHA M4 qwen3.5-35b-a3b (full-swap 开源骨干消融) | `output/0710/audit_sbd/qwen3.5-35b-a3b_test_m4_audit_sbd_round1/20260710_214150/summary_report.txt` |
| AHA M4 qwen3.5-122b-a10b (full-swap 开源骨干消融) | `output/0710/audit_sbd/qwen3.5-122b-a10b_test_m4_audit_sbd_round1/20260710_215728/summary_report.txt` |
| AHA M4 qwen3.5-397b-a17b (full-swap 开源骨干消融) | `output/0710/audit_sbd/qwen3.5-397b-a17b_test_m4_audit_sbd_round1/20260710_225207/summary_report.txt` |
| AHA M4 qwen3.5-397b-a17b 0711 重跑 (full-swap) | `output/0711/audit_sbd/qwen3.5-397b-a17b_test_m4_audit_sbd_round1/20260711_012122/summary_report.txt` |
| AHA M4 qwen3-8b (full-swap 开源失效分析) | `output/0711/audit_sbd/qwen3-8b_test_m4_audit_sbd_round1/20260711_105803/summary_report.txt` |
| AHA M4 qwen3-14b (full-swap 开源失效分析) | `output/0711/audit_sbd/qwen3-14b_test_m4_audit_sbd_round1/20260711_115840/summary_report.txt` |
| AHA M4 deepseek-v4-flash (full-swap 开源失效分析) | `output/0711/audit_sbd/deepseek-v4-flash_test_m4_audit_sbd_round1/20260711_160126/summary_report.txt` |
| AHA M4 deepseek-v4-pro (full-swap 开源失效分析) | `output/0711/audit_sbd/deepseek-v4-pro_test_m4_audit_sbd_round1/20260711_173520/summary_report.txt` |
| AHA M4 kimi-k2.5 (full-swap 开源失效分析) | `output/0711/audit_sbd/kimi-k2.5_test_m4_audit_sbd_round1/20260711_200249/summary_report.txt` |
| AHA M4 kimi-k2.6 (full-swap 开源失效分析) | `output/0712/audit_sbd/kimi-k2.6_test_m4_audit_sbd_round1/20260712_000645/summary_report.txt` |
| AHA M4 glm-5.1 (full-swap 开源失效分析) | `output/0712/audit_sbd/glm-5.1_test_m4_audit_sbd_round1/20260712_045214/summary_report.txt` |
| AHA M4 glm-5.2 (full-swap 开源失效分析) | `output/0712/audit_sbd/glm-5.2_test_m4_audit_sbd_round1/20260712_073505/summary_report.txt` |
| AHA M4 qwen3-8b (0713 scaling 批次) | `output/0713/audit_sbd/qwen3-8b_test_m4_audit_sbd_round1/20260713_180437/summary_report.txt` |
| AHA M4 qwen3-14b (0713 scaling 批次) | `output/0713/audit_sbd/qwen3-14b_test_m4_audit_sbd_round1/20260713_150309/summary_report.txt` |
| AHA M4 qwen3-32b (0713 scaling 批次) | `output/0713/audit_sbd/qwen3-32b_test_m4_audit_sbd_round1/20260713_150320/summary_report.txt` |
| AHA M4 qwen3.5-35b-a3b (0713 scaling 批次) | `output/0713/audit_sbd/qwen3.5-35b-a3b_test_m4_audit_sbd_round1/20260713_211055/summary_report.txt` |
| AHA M4 qwen3.5-122b-a10b (0713 scaling 批次) | `output/0713/audit_sbd/qwen3.5-122b-a10b_test_m4_audit_sbd_round1/20260713_180458/summary_report.txt` |
| LLM-judge M4 qwen3-8b (开源失效分析对照) | `output/0711/llm_detector/test_m4/qwen3-8b/T0.0/none/run_20260711_105023/summary_report.txt` |
| LLM-judge M4 deepseek-v4-flash (开源失效分析对照) | `output/0711/llm_detector/test_m4/deepseek-v4-flash/T0.0/none/run_20260711_160014/summary_report.txt` |
| LLM-judge M4 deepseek-v4-pro (开源失效分析对照) | `output/0711/llm_detector/test_m4/deepseek-v4-pro/T0.0/none/run_20260711_161834/summary_report.txt` |
| LLM-judge M4 kimi-k2.5 (开源失效分析对照) | `output/0711/llm_detector/test_m4/kimi-k2.5/T0.0/none/run_20260711_164716/summary_report.txt` |
| LLM-judge M4 kimi-k2.6 (开源失效分析对照) | `output/0711/llm_detector/test_m4/kimi-k2.6/T0.0/none/run_20260711_172104/summary_report.txt` |
| LLM-judge M4 glm-5.1 (开源失效分析对照) | `output/0711/llm_detector/test_m4/glm-5.1/T0.0/none/run_20260711_174415/summary_report.txt` |
| LLM-judge M4 glm-5.2 (开源失效分析对照) | `output/0711/llm_detector/test_m4/glm-5.2/T0.0/none/run_20260711_181621/summary_report.txt` |
| LLM-judge CReD instant | `output/0618/llm_detector/test_cred/openai/gpt-5.1-instant/T0.0/none/run_20260618_160754/summary_report.txt` |
| CoT M4 instant+medium | `output/0620/llm_detector/test_m4/openai/gpt-5.1-instant/T0.0/none/run_20260620_101736/summary_report.txt` |
| CoT RAID instant+medium | `output/0619/llm_detector/test_raid/openai/gpt-5.1-instant/T0.0/none/run_20260619_114259/summary_report.txt` |
| CoT DetectRL instant+medium | `output/0619/llm_detector/test_detectrl_multillm/openai/gpt-5.1-instant/T0.0/none/run_20260619_120012/summary_report.txt` |
| CoT CReD instant+medium | `output/0620/llm_detector/test_cred/openai/gpt-5.1-instant/T0.0/none/run_20260620_103422/summary_report.txt` |
| CoT M4 thinking+low | `output/0620/llm_detector/test_m4/openai/gpt-5.1-thinking/T0.0/none/run_20260620_101700/summary_report.txt` |
| CoT RAID thinking+low | `output/0619/llm_detector/test_raid/openai/gpt-5.1-thinking/T0.0/none/run_20260619_114326/summary_report.txt` |
| CoT DetectRL thinking+low | `output/0619/llm_detector/test_detectrl_multillm/openai/gpt-5.1-thinking/T0.0/none/run_20260619_120836/summary_report.txt` |
| CoT CReD thinking+low | `output/0620/llm_detector/test_cred/openai/gpt-5.1-thinking/T0.0/none/run_20260620_103931/summary_report.txt` |
| Self-Refine M4 instant full | `output/0620/self_refine/test_m4/openai_gpt-5.1-instant/T0.0_r1/run_20260620_162823/summary_report.txt` |
| Self-Refine RAID instant full | `output/0620/self_refine/test_raid/openai_gpt-5.1-instant/T0.0_r1/run_20260620_104608/summary_report.txt` |
| Self-Refine DetectRL instant full | `output/0620/self_refine/test_detectrl_multillm/openai_gpt-5.1-instant/T0.0_r1/run_20260620_171327/summary_report.txt` |
| Self-Refine CReD instant full | `output/0620/self_refine/test_cred/openai_gpt-5.1-instant/T0.0_r1/run_20260620_175758/summary_report.txt` |
| LLM-judge test_apt polished (暂不纳入主实验) | `output/0621/llm_detector/test_apt/openai/gpt-5.1-instant/T0.0/polished/run_20260621_212445/summary_report.txt` |
| LLM-judge test_imbd polished (暂不纳入主实验) | `output/0621/llm_detector/test_imbd/openai/gpt-5.1-instant/T0.0/polished/run_20260621_214114/summary_report.txt` |
| AHA test_apt polished (暂不纳入主实验) | `output/0621/audit_sbd/openai/gpt-5.1-instant_test_apt_audit_sbd_polished_round1/20260621_212256/summary_report.txt` |
| AHA test_imbd polished (暂不纳入主实验) | `output/0621/audit_sbd/openai/gpt-5.1-instant_test_imbd_audit_sbd_polished_round1/20260621_221259/summary_report.txt` |
| Baseline summary | `docs/2026-06-10_llm-judge-and-cot-results.md` |
| LLM-judge RAID attack homoglyph | `output/0624/llm_detector/test_raid_attacks_homoglyph/openai/gpt-5.1-instant/T0.0/none/run_20260624_195159/summary_report.txt` |
| LLM-judge RAID attack paraphrase | `output/0624/llm_detector/test_raid_attacks_paraphrase/openai/gpt-5.1-instant/T0.0/none/run_20260624_211352/summary_report.txt` |
| LLM-judge RAID attack perplexity_misspelling | `output/0713/llm_detector/test_raid_attacks_perplexity_misspelling/openai_gpt-5.1-instant/T0.0/none/run_20260713_151146/summary_report.txt` |
| LLM-judge RAID attack synonym | `output/0624/llm_detector/test_raid_attacks_synonym/openai/gpt-5.1-instant/T0.0/none/run_20260624_212421/summary_report.txt` |
| LLM-judge RAID attack zero_width_space | `output/0624/llm_detector/test_raid_attacks_zero_width_space/openai/gpt-5.1-instant/T0.0/none/run_20260624_213537/summary_report.txt` |
| CoT (medium) RAID attack homoglyph | `output/0625/llm_detector/test_raid_attacks_homoglyph/openai/gpt-5.1-instant/T0.0/none/run_20260625_091003/summary_report.txt` |
| CoT (medium) RAID attack paraphrase | `output/0625/llm_detector/test_raid_attacks_paraphrase/openai/gpt-5.1-instant/T0.0/none/run_20260625_092350/summary_report.txt` |
| CoT (medium) RAID attack synonym | `output/0625/llm_detector/test_raid_attacks_synonym/openai/gpt-5.1-instant/T0.0/none/run_20260625_093528/summary_report.txt` |
| CoT (medium) RAID attack zero_width_space | `output/0625/llm_detector/test_raid_attacks_zero_width_space/openai/gpt-5.1-instant/T0.0/none/run_20260625_094717/summary_report.txt` |
| CoT (low) RAID attack homoglyph | `output/0625/llm_detector/test_raid_attacks_homoglyph/openai/gpt-5.1-thinking/T0.0/none/run_20260625_091022/summary_report.txt` |
| CoT (low) RAID attack paraphrase | `output/0625/llm_detector/test_raid_attacks_paraphrase/openai/gpt-5.1-thinking/T0.0/none/run_20260625_093025/summary_report.txt` |
| CoT (low) RAID attack perplexity_misspelling | `output/0713/llm_detector/test_raid_attacks_perplexity_misspelling/openai_gpt-5.1-thinking/T0.0/none/run_20260713_164828/summary_report.txt` |
| CoT (low) RAID attack synonym | `output/0625/llm_detector/test_raid_attacks_synonym/openai/gpt-5.1-thinking/T0.0/none/run_20260625_094718/summary_report.txt` |
| CoT (low) RAID attack zero_width_space | `output/0625/llm_detector/test_raid_attacks_zero_width_space/openai/gpt-5.1-thinking/T0.0/none/run_20260625_100658/summary_report.txt` |
| Self-Refine RAID attack homoglyph | `output/0625/self_refine/test_raid_attacks_homoglyph/openai_gpt-5.1-instant/T0.0_r1/none/run_20260625_091135/summary_report.txt` |
| Self-Refine RAID attack paraphrase | `output/0625/self_refine/test_raid_attacks_paraphrase/openai_gpt-5.1-instant/T0.0_r1/none/run_20260625_094319/summary_report.txt` |
| Self-Refine RAID attack perplexity_misspelling | `output/0713/self_refine/test_raid_attacks_perplexity_misspelling/openai_gpt-5.1-instant/T0.0_r1/none/run_20260713_164719/summary_report.txt` |
| Self-Refine RAID attack synonym | `output/0625/self_refine/test_raid_attacks_synonym/openai_gpt-5.1-instant/T0.0_r1/none/run_20260625_101317/summary_report.txt` |
| Self-Refine RAID attack zero_width_space | `output/0625/self_refine/test_raid_attacks_zero_width_space/openai_gpt-5.1-instant/T0.0_r1/none/run_20260625_104325/summary_report.txt` |
| AHA (enhanced) RAID attack homoglyph | `output/0625/audit_sbd/openai/gpt-5.1-instant_test_raid_attacks_homoglyph_audit_sbd_round1/20260625_212308/summary_report.txt` |
| AHA (enhanced) RAID attack paraphrase | `output/0626/audit_sbd/openai/gpt-5.1-instant_test_raid_attacks_paraphrase_audit_sbd_round1/20260626_091005/summary_report.txt` |
| AHA (enhanced) RAID attack perplexity_misspelling | `output/0713/audit_sbd/openai_gpt-5.1-instant_test_raid_attacks_perplexity_misspelling_audit_sbd_round1/20260713_150933/summary_report.txt` |
| AHA (enhanced) RAID attack synonym | `output/0626/audit_sbd/openai/gpt-5.1-instant_test_raid_attacks_synonym_audit_sbd_round1/20260626_113018/summary_report.txt` |
| AHA (enhanced) RAID attack zero_width_space | `output/0626/audit_sbd/openai/gpt-5.1-instant_test_raid_attacks_zero_width_space_audit_sbd_round1/20260626_104638/summary_report.txt` |

## 7. Confidence Calibration (Judge → Auditor)

> 分析日期 2026-07-08。脚本 `code/calibration_analysis.py`（`--main`）。每个 Audit-SBD 样本按 `verdict` vs `true_label` 分判对/判错，分别考察 Initial Judge (`initial_confidence`) 与 Auditor (最终 `confidence`) 的置信度。每 run 就地生成 `<run_dir>/calibration.png`（左：判对/判错分布 hist+KDE；右：reliability diagram，柱上数字为该置信度 bin 的样本数，ECE = 期望校准误差）。汇总见 `output/figures/calibration_delta_ece.png`，其中 ΔECE = Judge ECE − Auditor ECE，正值表示审计改善了校准。

| run | n | acc | Judge ECE | Auditor ECE | Δ(J−A) |
|---|---|---|---|---|---|
| AHA M4 instant | 300 | 0.863 | 0.061 | 0.091 | −0.030 |
| AHA M4 instant (2 rounds) | 300 | 0.790 | 0.061 | 0.057 | +0.004 |
| AHA RAID instant | 299 | 0.813 | 0.067 | 0.035 | +0.032 |
| AHA CReD instant | 300 | 0.867 | 0.161 | 0.094 | +0.067 |
| AHA DetectRL instant | 300 | 0.880 | 0.129 | 0.046 | +0.083 |
| AHA M4 auditor=claude-sonnet-4.5 (replay) | 300 | 0.840 | 0.038 | 0.098 | −0.060 |
| AHA M4 auditor=gpt-4.1-mini (replay) | 300 | 0.860 | 0.058 | 0.048 | +0.010 |
| AHA M4 auditor=gpt-5.4 (replay) | 300 | 0.843 | 0.042 | 0.106 | −0.064 |
| AHA M4 no-Defender | 300 | 0.847 | 0.083 | 0.046 | +0.037 |
| AHA RAID no-Defender | 300 | 0.823 | 0.116 | 0.031 | +0.085 |
| AHA test_apt polished | 300 | 0.790 | 0.141 | 0.034 | +0.107 |
| AHA test_imbd polished | 300 | 0.810 | 0.151 | 0.072 | +0.079 |
| AHA RAID-attack homoglyph | 200 | 0.860 | 0.083 | 0.111 | −0.028 |
| AHA RAID-attack paraphrase | 199 | 0.769 | 0.044 | 0.034 | +0.010 |
| AHA RAID-attack synonym | 200 | 0.670 | 0.141 | 0.145 | −0.004 |
| AHA RAID-attack zero_width_space | 200 | 0.820 | 0.081 | 0.075 | +0.006 |

### Takeaways

- **审计整体改善校准**：16 个 run 中 11 个 Auditor ECE 低于 Initial Judge。Judge 本身校准差的 run 改善最大（test_apt polished +0.107、RAID no-Defender +0.085、DetectRL +0.083、test_imbd polished +0.079、CReD +0.067）——审计环节把初始判断的过度自信拉回了对角线。
- **Auditor 模型选择影响显著**：ablation 中 gpt-4.1-mini 作 auditor 改善校准，但 claude-sonnet-4.5（−0.060）与 gpt-5.4（−0.064）反而使 ECE 上升——更强的 auditor 更易过度自信。注：3 个 replay 的 Judge ECE 本应相同（replay 固定 Initial Judge），实测 0.038 / 0.042 / 0.058 存在差异，疑似 replay 样本口径/覆盖不同，待核对。
- **多轮审计修正单轮过自信**：M4 单轮 Auditor ECE 0.091（高于 Judge 0.061），2 轮降到 0.057（低于 Judge）。
- **攻击场景最难校准**：synonym（ECE 0.141 / 0.145，Acc 仅 0.67）与 homoglyph（0.083 → 0.111）下模型既不准又过度自信，是校准的主要失败模式。

## 8. Tracking TODO

1. Fix or separately report abnormal verdicts (`UNKNOWN`, `UNDETERMINED`, `REFUSED`, empty) so Acc is not inflated by treating abstentions as human predictions.
