# Main Experiment Results Summary (new-prompt batch, updated 2026-07-19)

> 本表为 2026-07-18 重建。**AHA (audit_sbd) 全部结果采用新 prompt 版本**（challenger / defender / auditor 的 prompt hash = `3e15cca0 / 3f671ec4 / a2454a67`），来自 `output/0713` / `0717` / `0718`。
>
> - 旧 prompt（标准版 + enhanced-attack 版）的全部结果已归档至 `docs/_main-experiment-results-archived.md`，**不再使用**。
> - 基线（LLM-judge / CoT / Self-Refine / Fast-DetectGPT）与 SBD-v2-asym 与 AHA 的 prompt 版本无关，**沿用原数据**作为对照锚点。
> - 本表**只放原始指标**（Acc / Precision / Recall / F1 / TP-FP-TN-FN）与 Source Runs；衍生分析（Confidence Calibration / Revision Structure）见 §7 Pending。

口径：正类 = AI；`empty` / `UNCERTAIN` / 异常 verdict 一律按 human 预测计（与 archived 旧表同口径）。所有 AHA run 为 4-step pipeline（Initial Judge → Challenger → Defender → Auditor），无 early stop，单轮（round1），N=300（主实验）/ N=200（RAID attack，100 AI + 100 human）。

## 0. Prompt 版本说明

AHA 历史上先后用过三版 audit prompt，仅 challenger / defender / auditor 三段有差异（initial judge 不变）。本表统一采用第三版。

| Prompt 版本 | challenger / defender / auditor hash | 用途 | 状态 |
|---|---|---|---|
| 标准版 | `71d5ce1b / 86e131f6 / 235239dc` | archived 旧表 §3 主表 + 各消融（0618/0619/0627/0629） | 废弃 |
| enhanced-attack 版 | `55d6f92e / dcef24fc / 75e4f0c6` | archived 旧表 §5 RAID attack 的 `AHA (enhanced)`（0625/0626） | 废弃 |
| **第三版（本表）** | `3e15cca0 / 3f671ec4 / a2454a67` | 本表全部 AHA run（0713/0717/0718） | **当前** |

注：第三版相对标准版整体抬升 Recall（CReD / DetectRL / RAID 均涨，M4 略降），详见 §3 / §5。

## 1. Baseline Context

LLM-judge / CoT / Self-Refine / Fast-DetectGPT 与 AHA prompt 版本无关，沿用 archived 旧表数据。注：LLM-judge RAID Acc 按 predict-human 口径修正为 79.67（archived 的 78.67 取自 summary_report 的 strict 行，与该行 P/R/F1 不自洽）；其余三集两口径同值或已用 predict-human。

| 方法 | 模型 | 数据集 | N | Acc | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| LLM-judge | gpt-5.1-instant | M4 | 300 | 80.67 | 88.33 | 70.67 | 78.52 |
| LLM-judge | gpt-5.1-instant | RAID | 300 | 79.67 | 84.50 | 72.67 | 78.14 |
| LLM-judge | gpt-5.1-instant | DetectRL | 300 | 87.33 | 93.08 | 80.67 | 86.43 |
| LLM-judge | gpt-5.1-instant | CReD | 300 | 82.67 | 99.00 | 66.00 | 79.20 |
| CoT (medium) | gpt-5.1-instant | M4 | 300 | 83.33 | 90.32 | 74.67 | 81.75 |
| CoT (medium) | gpt-5.1-instant | RAID | 300 | 79.67 | 85.60 | 71.33 | 77.82 |
| CoT (medium) | gpt-5.1-instant | DetectRL | 300 | 88.00 | 92.54 | 82.67 | 87.32 |
| CoT (medium) | gpt-5.1-instant | CReD | 300 | 81.67 | 97.98 | 64.67 | 77.91 |
| CoT (low) | gpt-5.1-thinking | M4 | 300 | 80.00 | 100.00 | 60.00 | 75.00 |
| CoT (low) | gpt-5.1-thinking | RAID | 300 | 78.67 | 95.74 | 60.00 | 73.77 |
| CoT (low) | gpt-5.1-thinking | DetectRL | 300 | 86.33 | 97.39 | 74.67 | 84.53 |
| CoT (low) | gpt-5.1-thinking | CReD | 300 | 75.00 | 100.00 | 50.00 | 66.67 |
| Self-Refine | gpt-5.1-instant | M4 | 300 | 82.67 | 91.53 | 72.00 | 80.60 |
| Self-Refine | gpt-5.1-instant | RAID | 300 | 81.00 | 85.50 | 74.67 | 79.72 |
| Self-Refine | gpt-5.1-instant | DetectRL | 300 | 84.33 | 91.20 | 76.00 | 82.91 |
| Self-Refine | gpt-5.1-instant | CReD | 300 | 74.33 | 90.22 | 55.33 | 68.60 |

Fast-DetectGPT（本地 falcon-7b，不调 LLM-judge，概率阈值二分，阈值 1.312）：

| 方法 | scoring / sampling model | 数据集 | N | Acc | F1 | ROC-AUC | PR-AUC |
|---|---|---:|---:|---:|---:|---:|---:|
| Fast-DetectGPT | falcon-7b-instruct / falcon-7b | M4 | 300 | 69.33 | 70.32 | 76.40 | 82.72 |
| Fast-DetectGPT | falcon-7b-instruct / falcon-7b | RAID | 300 | 71.33 | 71.52 | 73.68 | 80.13 |

## 2. SBD-v2-asym

与 AHA prompt 版本无关，沿用 archived 旧表（legacy 对比方法）。

| 方法 | 模型 | 数据集 | N | Report Acc | Strict Acc | Precision | Recall | F1 | TP/FP/TN/FN |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| SBD-v2-asym | gpt-5.1-instant | M4 | 300 | 82.33 | 81.00 | 92.92 | 70.00 | 79.85 | 105/8/142/45 |
| SBD-v2-asym | gpt-5.1-instant | RAID | 300 | 75.67 | 72.33 | 77.70 | 72.00 | 74.74 | 108/31/119/42 |
| SBD-v2-asym | gpt-5.1-thinking | RAID | 100 | 83.00 | 83.00 | 94.59 | 70.00 | 80.46 | 35/2/48/15 |

- `Report Acc`：非 `AI_GENERATED` 的 verdict 都按负类；`Strict Acc`：异常 verdict 一律算错。
- RAID thinking 为 50 AI + 50 human 合并，仅方向性参考。

## 3. AHA Results (new prompt)

### 3.1 主表：四数据集 standard AHA（gpt-5.1-instant, new prompt）

| 方法 | 模型 | 数据集 | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN | empty |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| AHA | gpt-5.1-instant | M4 | 300 | 84.00 | 91.80 | 74.67 | 82.35 | 112/10/140/38 | 0 |
| AHA | gpt-5.1-instant | RAID | 300 | 82.33 | 86.47 | 76.67 | 81.27 | 115/18/132/35 | 0 |
| AHA | gpt-5.1-instant | CReD | 300 | 89.67 | 90.48 | 88.67 | 89.56 | 133/14/136/17 | 0 |
| AHA | gpt-5.1-instant | DetectRL | 300 | 88.67 | 89.19 | 88.00 | 88.59 | 132/16/134/18 | 0 |

- 四数据集 **empty verdict 均为 0**（新 prompt + 单次 300 run，最干净的口径；DetectRL 不再是旧表的 human+ai-only 合并版）。
- 相对基线：CReD（+7.00 Acc vs LLM-judge 82.67）、DetectRL（+1.34）、RAID（+2.66）反超 LLM-judge；M4（84.00）略低于 CoT-medium（83.33 基本持平）但 Recall 74.67 偏低。
- 相对 archived 旧表标准 prompt：CReD（86.67→89.67）/ DetectRL（88.00→88.67）/ RAID（81.33→82.33）均升，M4（86.33→84.00）略降——新 prompt 整体抬 Recall。

### 3.2 Defender Stage Ablation（new prompt, 4 数据集）

去掉 Defender 阶段（`--audit-no-defender`，流程变 Initial Judge → Challenger → Auditor），检验 Defender 作用。

| 数据集 | 配置 | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN |
|---|---|---:|---:|---:|---:|---:|---|
| M4 | AHA (with Defender) | 300 | 84.00 | 91.80 | 74.67 | 82.35 | 112/10/140/38 |
| M4 | AHA (no Defender) | 300 | 84.67 | 91.27 | 76.67 | 83.33 | 115/11/139/35 |
| RAID | AHA (with Defender) | 300 | 82.33 | 86.47 | 76.67 | 81.27 | 115/18/132/35 |
| RAID | AHA (no Defender) | 300 | 77.00 | 78.72 | 74.00 | 76.29 | 111/30/120/39 |
| CReD | AHA (with Defender) | 300 | 89.67 | 90.48 | 88.67 | 89.56 | 133/14/136/17 |
| CReD | AHA (no Defender) | 300 | 91.67 | 95.62 | 87.33 | 91.29 | 131/6/144/19 |
| DetectRL | AHA (with Defender) | 300 | 88.67 | 89.19 | 88.00 | 88.59 | 132/16/134/18 |
| DetectRL | AHA (no Defender) | 300 | 85.33 | 87.32 | 82.67 | 84.93 | 124/18/132/26 |

- **Defender 必要性随数据集分化**：RAID（−5.33）/ DetectRL（−3.33）去掉 Defender 明显变差，Defender 必要；CReD（+2.00）/ M4（+0.67）去掉反而略好。
- **与 archived 旧表（标准 prompt）方向反转**：旧表 RAID 上 no-Defender 反超 with-Defender（Defender 有害），新 prompt 下 RAID 变成 Defender 必要（with 82.33 vs no 77.00）。说明 Defender 的作用是 **prompt 相关 + 数据集相关** 的，不能单独讲「必要性」。

### 3.3 Initial Judge Ablation（M4, new prompt）

固定 M4 / 300 samples、Auditor = gpt-5.1-instant，仅替换 Initial Judge 模型（Challenger / Defender / Auditor 仍为 gpt-5.1-instant）：

| Initial Judge | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN |
|---|---:|---:|---:|---:|---:|---|
| gpt-5.1-instant (default) | 300 | 84.00 | 91.80 | 74.67 | 82.35 | 112/10/140/38 |
| gpt-5.4 | 300 | 90.67 | 92.96 | 88.00 | 90.41 | 132/10/140/18 |
| anthropic/claude-sonnet-4.5 | 300 | 89.33 | 99.17 | 79.33 | 88.15 | 119/1/149/31 |
| gpt-4.1-mini | 300 | 78.00 | 82.31 | 71.33 | 76.43 | 107/23/127/43 |

- 新 prompt 下强 Judge（gpt-5.4 / claude）大幅领先默认（90.67 / 89.33 vs 84.00），claude 作 Judge 时 FP 仅 1（Precision 99.17）。
- gpt-4.1-mini 作 Judge 仍塌方（78.00 / F1 76.43），强度阈值效应不变。
- 注：run_config 未持久化 `judge_model` / `auditor_model`，judge 由目录名 `j=.../a=openai/gpt-5.1-instant` 编码。全角色同模型的 full-swap 对照见 §3.4 Backbone Scaling（全 qwen 骨干）。

### 3.4 Backbone Scaling（full-swap AHA, new prompt）

固定全角色同骨干（full-swap），6 个 Qwen 规格 × 4 数据集。M4 列来自 `output/0713`（+ 397b 来自 0717），RAID / CReD / DetectRL 列来自 `output/0717` / `0718`。**全部为新 prompt**（已核对 hash）。

**Acc 总览（N=300）：**

| 骨干(全角色) | M4 | RAID | CReD | DetectRL |
|---|---:|---:|---:|---:|
| qwen3-8b | 57.33 | 63.33 | 50.00 | 68.33 |
| qwen3-14b | 66.33 | 59.33 | 70.00 | 63.67 |
| qwen3-32b | 69.33 | 61.67 | 68.33 | 71.00 |
| qwen3.5-35b-a3b | 81.33 | 71.67 | 89.67 | 82.33 |
| qwen3.5-122b-a10b | 85.00 | 73.67 | 90.00 | 80.33 |
| qwen3.5-397b-a17b | 83.33 | 77.33 | 89.33 | 86.33 |
| _对照 gpt-5.1-instant_ | _84.00_ | _82.33_ | _89.67_ | _88.67_ |

**明细（Acc / P / R / F1 / TP-FP-TN-FN / empty）：**

| 骨干 | 数据集 | Acc | P | R | F1 | TP/FP/TN/FN | empty |
|---|---|---:|---:|---:|---:|---|---:|
| qwen3-8b | M4 | 57.33 | 62.79 | 36.00 | 45.76 | 54/32/118/96 | 0 |
| qwen3-8b | RAID | 63.33 | 73.26 | 42.00 | 53.39 | 63/23/127/87 | 1 |
| qwen3-8b | CReD | 50.00 | 50.00 | 0.67 | 1.32 | 1/1/149/149 | 1 |
| qwen3-8b | DetectRL | 68.33 | 88.73 | 42.00 | 57.01 | 63/8/142/87 | 1 |
| qwen3-14b | M4 | 66.33 | 60.25 | 96.00 | 74.04 | 144/95/55/6 | 1 |
| qwen3-14b | RAID | 59.33 | 56.03 | 86.67 | 68.06 | 130/102/48/20 | 1 |
| qwen3-14b | CReD | 70.00 | 66.67 | 80.00 | 72.73 | 120/60/90/30 | 0 |
| qwen3-14b | DetectRL | 63.67 | 58.65 | 92.67 | 71.83 | 139/98/52/11 | 1 |
| qwen3-32b | M4 | 69.33 | 62.61 | 96.00 | 75.79 | 144/86/64/6 | 3 |
| qwen3-32b | RAID | 61.67 | 57.71 | 87.33 | 69.50 | 131/96/54/19 | 1 |
| qwen3-32b | CReD | 68.33 | 61.32 | 99.33 | 75.83 | 149/94/56/1 | 1 |
| qwen3-32b | DetectRL | 71.00 | 63.76 | 97.33 | 77.04 | 146/83/67/4 | 1 |
| qwen3.5-35b-a3b | M4 | 81.33 | 87.30 | 73.33 | 79.71 | 110/16/134/40 | 2 |
| qwen3.5-35b-a3b | RAID | 71.67 | 79.82 | 58.00 | 67.18 | 87/22/128/63 | 3 |
| qwen3.5-35b-a3b | CReD | 89.67 | 96.85 | 82.00 | 88.81 | 123/4/146/27 | 0 |
| qwen3.5-35b-a3b | DetectRL | 82.33 | 95.33 | 68.00 | 79.38 | 102/5/145/48 | 1 |
| qwen3.5-122b-a10b | M4 | 85.00 | 83.44 | 87.33 | 85.34 | 131/26/124/19 | 0 |
| qwen3.5-122b-a10b | RAID | 73.67 | 71.26 | 79.33 | 75.08 | 119/48/102/31 | 1 |
| qwen3.5-122b-a10b | CReD | 90.00 | 84.48 | 98.00 | 90.74 | 147/27/123/3 | 0 |
| qwen3.5-122b-a10b | DetectRL | 80.33 | 80.13 | 80.67 | 80.40 | 121/30/120/29 | 1 |
| qwen3.5-397b-a17b | M4 | 83.33 | 89.68 | 75.33 | 81.88 | 113/13/137/37 | 3 |
| qwen3.5-397b-a17b | RAID | 77.33 | 84.75 | 66.67 | 74.63 | 100/18/132/50 | 1 |
| qwen3.5-397b-a17b | CReD | 89.33 | 94.03 | 84.00 | 88.73 | 126/8/142/24 | 0 |
| qwen3.5-397b-a17b | DetectRL | 86.33 | 93.60 | 78.00 | 85.09 | 117/8/142/33 | 2 |

- **失效模式分裂（dense 侧）**：8b 是 **FN 主导**（几乎全判 human，CReD Recall 仅 0.67%）；14b / 32b 是 **FP 主导**（over-predict AI，Recall 86–99% 但 Precision 56–63%）。同一 dense 家族偏移方向相反。
- **MoE 三档随规模单调改善**：35b→122b→397b 在 RAID（71.67→73.67→77.33）/ DetectRL（82.33→80.33→86.33，122b 略回调）/ CReD（~89–90 高位平台）整体上升；M4 上 122b 最优（85.00），397b 略低（83.33），「最强非最优」。
- **397b 在 DetectRL 86.33 / CReD 89.33 已接近 gpt-5.1-instant（88.67 / 89.67）**，是开源骨干里最接近闭源旗舰的规格。

### 3.5 Auditor Model Ablation（M4, new prompt）

固定 M4 / 300 samples、前三步（Initial Judge / Challenger / Defender）= gpt-5.1-instant 不变，仅替换 Auditor 模型（`replay_auditor.py` 重跑 auditor 一步，复用前三步存储输出，auditor prompt hash = `a2454a67`，口径与主表一致）。默认 auditor（= gpt-5.1-instant）即 §3.1 主表 M4 instant 原始 run。

| Auditor | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN |
|---|---:|---:|---:|---:|---:|---|
| gpt-5.1-instant (default, 原始 run) | 300 | 84.00 | 91.80 | 74.67 | 82.35 | 112/10/140/38 |
| gpt-4.1-mini (replay) | 300 | 84.67 | 92.62 | 75.33 | 83.09 | 113/9/141/37 |
| gpt-5.4 (replay) | 300 | 85.67 | 94.21 | 76.00 | 84.13 | 114/7/143/36 |
| anthropic/claude-sonnet-4.5 (replay) | 300 | 87.00 | 93.70 | 79.33 | 85.92 | 119/8/142/31 |

- **claude-sonnet-4.5 作 Auditor 最强**（87.00 / F1 85.92，+3.00 Acc / +3.57 F1 vs 默认），gpt-5.4 次之（85.67），gpt-4.1-mini 与默认基本持平（+0.67）。
- **与 §3.3 Initial Judge Ablation 对照（关键差异）**：gpt-4.1-mini 作 **Judge 塌方（78.00）**，但作 **Auditor 反而略好（84.67）**——auditor 复用了前三步的强证据，弱模型只做最终裁决也能 hold 住；而 Judge 是第一手判断，弱模型直接决定基调。
- **Auditor 强度的收益被前三步稀释**：作 Judge 时 gpt-5.4 / claude 比默认高 +6.67 / +5.33，作 Auditor 时只高 +1.67 / +3.00。说明第一手 Judge 的模型强度影响更大（定基调），Auditor 主要做修正，幅度有限。
- replay run 的 `auditor_model_name` 已由 `run_config.json` 持久化（与非 replay 的 §3.3 j=.../a=... run 不同，后者仅目录名编码）；gpt-4.1-mini replay 含 1 `UNABLE_TO_COMPLY` + 1 `UNDETERMINED`，按口径一律计 human。

### 3.6 AHA Revision Analysis（AHA vs LLM-judge，new prompt）

把 AHA 最终 verdict 与同骨干（gpt-5.1-instant）LLM-judge 初判逐样本对齐，分解四类翻转（C=correct / W=wrong vs true label；X→Y 表示 LLM-judge 判 X、AHA 改判 Y），量化 AHA 对 LLM-judge 的修正。

**Flip counts：**

| 数据集 | N | C→C | C→W | W→C | W→W | net | LLM-acc | AHA-acc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M4 | 300 | 228 | 14 | 24 | 34 | +10 | 80.67 | 84.00 |
| RAID | 300 | 230 | 9 | 17 | 44 | +8 | 79.67 | 82.33 |
| DetectRL | 300 | 248 | 14 | 18 | 20 | +4 | 87.33 | 88.67 |
| CReD | 300 | 232 | 16 | 37 | 15 | +21 | 82.67 | 89.67 |

**Revision rates：**

| 数据集 | Correction | Preservation | Rev Precision | Rev Coverage |
|---|---:|---:|---:|---:|
| M4 | 41.4 | 94.2 | 63.2 | 12.7 |
| RAID | 27.9 | 96.2 | 65.4 | 8.7 |
| DetectRL | 47.4 | 94.7 | 56.2 | 10.7 |
| CReD | 71.2 | 93.5 | 69.8 | 17.7 |

- **Correction** = N(W→C) / (N(W→C)+N(W→W)) —— of LLM-judge errors, AHA fixed
- **Preservation** = N(C→C) / (N(C→C)+N(C→W)) —— of LLM-judge corrects, AHA kept
- **Rev Precision** = N(W→C) / (N(W→C)+N(C→W)) —— of AHA flips, fraction correct
- **Rev Coverage** = (N(W→C)+N(C→W)) / N —— fraction of samples AHA flipped

- **net 全为正（+4 ~ +21）**：四数据集 AHA 均净改善 LLM-judge 初判；**CReD 收益最大**（net +21，Correction 71.2% / Coverage 17.7% 均最高），**DetectRL 最小**（+4，LLM-judge 本已 87.33 高位、修正空间小）。
- **Preservation 全 ≥93.5%**：AHA 几乎不把 LLM-judge 判对的翻错（C→W 仅 9–16）。
- **Rev Precision 中等（56–70%）**：AHA 实际翻转的样本里 30–44% 是把对的翻错（C→W），Revision 非无损；DetectRL（56.2）/ M4（63.2）的 C→W 占翻转比偏高。
- **RAID 口径已与主表统一**：原 AHA-acc 82.67 来自 `revision_rates.py` 的 `AHA_FIX`（把 ai114 的 `HUMAN_WRITTEN` 手改 TP）；新 prompt run 里 ai114 已是明确的错判 `HUMAN_WRITTEN`（非旧 run 的 refusal），人工救回理由不成立，已删除 `AHA_FIX` 回到 raw 82.33 = §3.1。LLM-judge 侧四集均用 predict-human 口径（`UNCERTAIN`→human），与 §1 / summary_report metrics 块一致（§1 RAID LLM-judge Acc 亦由 strict 的 78.67 修正为 79.67）。

## 4. RAID Attack Results (new prompt)

RAID 附加攻击子集，每类 100 AI + 100 human = 200 样本。基线（LLM-judge / CoT / Self-Refine）开 `attack_notice=True`，沿用 archived 旧表；AHA 走标准 4-step pipeline（不读 notice），新 prompt。

| 方法 | 模型 | 攻击类型 | N | Acc | Precision | Recall | F1 | TP/FP/TN/FN |
|---|---|---|---:|---:|---:|---:|---:|---|
| LLM-judge | gpt-5.1-instant | homoglyph | 200 | 81.50 | 77.88 | 88.00 | 82.63 | 88/25/75/12 |
| LLM-judge | gpt-5.1-instant | paraphrase | 200 | 74.50 | 79.52 | 66.00 | 72.13 | 66/17/83/34 |
| LLM-judge | gpt-5.1-instant | perplexity_misspelling | 200 | 78.00 | 98.28 | 57.00 | 72.15 | 57/1/99/43 |
| LLM-judge | gpt-5.1-instant | synonym | 200 | 69.50 | 63.83 | 90.00 | 74.69 | 90/51/49/10 |
| LLM-judge | gpt-5.1-instant | zero_width_space | 200 | 78.50 | 95.24 | 60.00 | 73.62 | 60/3/97/40 |
| CoT (medium) | gpt-5.1-instant | homoglyph | 200 | 86.00 | 83.33 | 90.00 | 86.54 | 90/18/82/10 |
| CoT (medium) | gpt-5.1-instant | paraphrase | 200 | 77.00 | 83.75 | 67.00 | 74.44 | 67/13/87/33 |
| CoT (medium) | gpt-5.1-instant | synonym | 200 | 68.50 | 63.12 | 89.00 | 73.86 | 89/52/48/11 |
| CoT (medium) | gpt-5.1-instant | zero_width_space | 200 | 77.50 | 93.65 | 59.00 | 72.39 | 59/4/96/41 |
| CoT (low) | gpt-5.1-thinking | homoglyph | 200 | 86.00 | 97.37 | 74.00 | 84.09 | 74/2/98/26 |
| CoT (low) | gpt-5.1-thinking | paraphrase | 200 | 74.50 | 91.53 | 54.00 | 67.92 | 54/5/95/46 |
| CoT (low) | gpt-5.1-thinking | perplexity_misspelling | 200 | 70.00 | 97.62 | 41.00 | 57.75 | 41/1/99/59 |
| CoT (low) | gpt-5.1-thinking | synonym | 200 | 67.00 | 63.28 | 81.00 | 71.05 | 81/47/53/19 |
| CoT (low) | gpt-5.1-thinking | zero_width_space | 200 | 72.00 | 97.83 | 45.00 | 61.64 | 45/1/99/55 |
| Self-Refine | gpt-5.1-instant | homoglyph | 200 | 80.00 | 75.86 | 88.00 | 81.48 | 88/28/72/12 |
| Self-Refine | gpt-5.1-instant | paraphrase | 200 | 74.50 | 78.82 | 67.00 | 72.43 | 67/18/83/33 |
| Self-Refine | gpt-5.1-instant | perplexity_misspelling | 200 | 77.00 | 96.55 | 56.00 | 70.89 | 56/2/98/44 |
| Self-Refine | gpt-5.1-instant | synonym | 200 | 65.50 | 61.31 | 84.00 | 70.89 | 84/53/47/16 |
| Self-Refine | gpt-5.1-instant | zero_width_space | 200 | 78.50 | 90.14 | 64.00 | 74.85 | 64/7/93/36 |
| **AHA (new prompt)** | gpt-5.1-instant | homoglyph | 200 | 87.00 | 97.44 | 76.00 | 85.39 | 76/2/98/24 |
| **AHA (new prompt)** | gpt-5.1-instant | paraphrase | 200 | 79.00 | 81.52 | 75.00 | 78.13 | 75/17/83/25 |
| **AHA (new prompt)** | gpt-5.1-instant | perplexity_misspelling | 200 | 84.00 | 98.57 | 69.00 | 81.18 | 69/1/99/31 |
| **AHA (new prompt)** | gpt-5.1-instant | zero_width_space | 200 | 81.50 | 92.00 | 69.00 | 78.86 | 69/6/94/31 |

- **synonym 新 prompt 下未跑**（所有 synonym AHA run 均为旧 prompt hash），见 §7 Pending。
- 基线的 TP/FP/TN/FN 由 archived 旧表 Acc/P/R 反推（N=200，正类=AI），仅作对照；AHA 行为新 prompt run 实测值。
- AHA 新 prompt 在 homoglyph（87.00，全场最高）/ paraphrase（79.00，与 CoT-medium 并列最高）/ perplexity（84.00，最高）上领先；zero_width_space（81.50）略低于 archived enhanced 版（82.00）。
- perplexity_misspelling 行的 AHA run 位于 `output/0713`（早于 0717 其余三类），但 hash 确认为新 prompt（`3e15cca0`），口径一致。

## 5. Takeaways

- **AHA（新 prompt）在 CReD / DetectRL / RAID 上反超 LLM-judge 基线**，CReD 最强（89.67，+7.00）；M4（84.00）与 CoT-medium 基本持平。四数据集 empty verdict 全 0，口径干净。
- **新 prompt 整体抬 Recall**：相对 archived 标准 prompt，CReD Recall 75.33→88.67、DetectRL 83.33→88.00、RAID 73.33→76.67；代价是 M4 略降（86.33→84.00）。
- **Defender 必要性 prompt 相关**：新 prompt 下 RAID / DetectRL 的 Defender 必要，CReD / M4 上去掉略好；与旧表 RAID 结论反转。
- **强 Judge 在新 prompt 下收益放大**：gpt-5.4 / claude 作 Judge 在 M4 达 90.67 / 89.33（远超默认 84.00），gpt-4.1-mini 仍塌方。
- **开源骨干 scaling 清晰但失效模式分裂**：MoE 随规模改善，397b 在 DetectRL/CReD 接近 gpt-5.1-instant；dense 侧 8b FN 塌方、14b/32b FP 主导，可迁移性模型相关。
- **RAID attack 4 类中 AHA 新 prompt 在 3 类领先**（homoglyph / paraphrase / perplexity），synonym 待补。
- **Auditor 模型强度对结果影响有限，且与 Judge 阶段不同**：M4 上换 auditor，claude-sonnet-4.5 最强（87.00，+3.00 vs 默认 84.00），gpt-5.4 次之（85.67），gpt-4.1-mini 持平（84.67）。与 §3.3 对照——弱模型 gpt-4.1-mini 作 Judge 塌方（78.00）但作 Auditor 持平：前三步的强证据已锁定基调，Auditor 主要做修正而非重判。

## 6. Source Runs

### AHA 主四数据集（new prompt, 0717）

| 结果 | summary_report |
|---|---|
| AHA M4 instant | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_round1/20260717_101904/summary_report.txt` |
| AHA RAID instant | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_raid_audit_sbd_round1/20260717_121507/summary_report.txt` |
| AHA CReD instant | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_cred_audit_sbd_round1/20260717_162349/summary_report.txt` |
| AHA DetectRL instant | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_detectrl_multillm_audit_sbd_round1/20260717_152324/summary_report.txt` |

### Defender Stage Ablation（new prompt, 0717）

| 结果 | summary_report |
|---|---|
| AHA M4 no-Defender | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_no_defender_round1/20260717_153024/summary_report.txt` |
| AHA RAID no-Defender | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_raid_audit_sbd_no_defender_round1/20260717_161434/summary_report.txt` |
| AHA CReD no-Defender | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_cred_audit_sbd_no_defender_round1/20260717_182336/summary_report.txt` |
| AHA DetectRL no-Defender | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_detectrl_multillm_audit_sbd_no_defender_round1/20260717_173948/summary_report.txt` |

### Initial Judge Ablation（M4, new prompt, 0717；auditor = gpt-5.1-instant）

| 结果 | summary_report |
|---|---|
| AHA M4 judge=gpt-5.4 | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_j=openai/gpt-5.4_a=openai/gpt-5.1-instant_round1/20260717_200124/summary_report.txt` |
| AHA M4 judge=gpt-4.1-mini | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_j=openai/gpt-4.1-mini_a=openai/gpt-5.1-instant_round1/20260717_200248/summary_report.txt` |
| AHA M4 judge=claude-sonnet-4.5 | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_j=anthropic/claude-sonnet-4.5_a=openai/gpt-5.1-instant_round1/20260717_200325/summary_report.txt` |

### Auditor Ablation（M4, new prompt, 0718 replay；前三步 = gpt-5.1-instant）

| 结果 | summary_report |
|---|---|
| AHA M4 auditor=gpt-4.1-mini (replay) | `output/0718/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_round1_replay_a=gpt-4.1-mini/20260718_120416/summary_report.txt` |
| AHA M4 auditor=claude-sonnet-4.5 (replay) | `output/0718/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_round1_replay_a=claude-sonnet-4.5/20260718_121947/summary_report.txt` |
| AHA M4 auditor=gpt-5.4 (replay) | `output/0718/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_round1_replay_a=gpt-5.4/20260718_130735/summary_report.txt` |

### Backbone Scaling（full-swap, new prompt）

| 骨干 | 数据集 | summary_report |
|---|---|---|
| qwen3-8b | M4 | `output/0713/audit_sbd/qwen3-8b_test_m4_audit_sbd_round1/20260713_180437/summary_report.txt` |
| qwen3-8b | RAID | `output/0717/audit_sbd/qwen3-8b_test_raid_audit_sbd_round1/20260717_175103/summary_report.txt` |
| qwen3-8b | CReD | `output/0717/audit_sbd/qwen3-8b_test_cred_audit_sbd_round1/20260717_175413/summary_report.txt` |
| qwen3-8b | DetectRL | `output/0717/audit_sbd/qwen3-8b_test_detectrl_multillm_audit_sbd_round1/20260717_185133/summary_report.txt` |
| qwen3-14b | M4 | `output/0713/audit_sbd/qwen3-14b_test_m4_audit_sbd_round1/20260713_150309/summary_report.txt` |
| qwen3-14b | RAID | `output/0717/audit_sbd/qwen3-14b_test_raid_audit_sbd_round1/20260717_185152/summary_report.txt` |
| qwen3-14b | CReD | `output/0717/audit_sbd/qwen3-14b_test_cred_audit_sbd_round1/20260717_194904/summary_report.txt` |
| qwen3-14b | DetectRL | `output/0717/audit_sbd/qwen3-14b_test_detectrl_multillm_audit_sbd_round1/20260717_210720/summary_report.txt` |
| qwen3-32b | M4 | `output/0713/audit_sbd/qwen3-32b_test_m4_audit_sbd_round1/20260713_150320/summary_report.txt` |
| qwen3-32b | RAID | `output/0717/audit_sbd/qwen3-32b_test_raid_audit_sbd_round1/20260717_202702/summary_report.txt` |
| qwen3-32b | CReD | `output/0717/audit_sbd/qwen3-32b_test_cred_audit_sbd_round1/20260717_222728/summary_report.txt` |
| qwen3-32b | DetectRL | `output/0717/audit_sbd/qwen3-32b_test_detectrl_multillm_audit_sbd_round1/20260717_235138/summary_report.txt` |
| qwen3.5-35b-a3b | M4 | `output/0713/audit_sbd/qwen3.5-35b-a3b_test_m4_audit_sbd_round1/20260713_211055/summary_report.txt` |
| qwen3.5-35b-a3b | RAID | `output/0717/audit_sbd/qwen3.5-35b-a3b_test_raid_audit_sbd_round1/20260717_222624/summary_report.txt` |
| qwen3.5-35b-a3b | CReD | `output/0718/audit_sbd/qwen3.5-35b-a3b_test_cred_audit_sbd_round1/20260718_011648/summary_report.txt` |
| qwen3.5-35b-a3b | DetectRL | `output/0718/audit_sbd/qwen3.5-35b-a3b_test_detectrl_multillm_audit_sbd_round1/20260718_020314/summary_report.txt` |
| qwen3.5-122b-a10b | M4 | `output/0713/audit_sbd/qwen3.5-122b-a10b_test_m4_audit_sbd_round1/20260713_180458/summary_report.txt` |
| qwen3.5-122b-a10b | RAID | `output/0717/audit_sbd/qwen3.5-122b-a10b_test_raid_audit_sbd_round1/20260717_231851/summary_report.txt` |
| qwen3.5-122b-a10b | CReD | `output/0718/audit_sbd/qwen3.5-122b-a10b_test_cred_audit_sbd_round1/20260718_024703/summary_report.txt` |
| qwen3.5-122b-a10b | DetectRL | `output/0718/audit_sbd/qwen3.5-122b-a10b_test_detectrl_multillm_audit_sbd_round1/20260718_033301/summary_report.txt` |
| qwen3.5-397b-a17b | M4 | `output/0717/audit_sbd/qwen3.5-397b-a17b_test_m4_audit_sbd_round1/20260717_121640/summary_report.txt` |
| qwen3.5-397b-a17b | RAID | `output/0718/audit_sbd/qwen3.5-397b-a17b_test_raid_audit_sbd_round1/20260718_000804/summary_report.txt` |
| qwen3.5-397b-a17b | CReD | `output/0718/audit_sbd/qwen3.5-397b-a17b_test_cred_audit_sbd_round1/20260718_041957/summary_report.txt` |
| qwen3.5-397b-a17b | DetectRL | `output/0718/audit_sbd/qwen3.5-397b-a17b_test_detectrl_multillm_audit_sbd_round1/20260718_061847/summary_report.txt` |

### RAID Attack（AHA new prompt）

| 结果 | summary_report |
|---|---|
| AHA RAID-attack homoglyph | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_raid_attacks_homoglyph_audit_sbd_round1/20260717_180830/summary_report.txt` |
| AHA RAID-attack paraphrase | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_raid_attacks_paraphrase_audit_sbd_round1/20260717_184905/summary_report.txt` |
| AHA RAID-attack perplexity_misspelling | `output/0713/audit_sbd/openai_gpt-5.1-instant_test_raid_attacks_perplexity_misspelling_audit_sbd_round1/20260713_150933/summary_report.txt` |
| AHA RAID-attack zero_width_space | `output/0717/audit_sbd/openai_gpt-5.1-instant_test_raid_attacks_zero_width_space_audit_sbd_round1/20260717_192823/summary_report.txt` |

### Baseline / SBD（沿用 archived，prompt 无关）

LLM-judge / CoT / Self-Refine / Fast-DetectGPT / SBD-v2-asym 的 run 路径见 `docs/_main-experiment-results-archived.md` §6 Source Runs。

## 7. Pending

新 prompt 下尚未覆盖、暂用 archived 旧表或留空的项：

1. **RAID attack synonym** — 新 prompt（`3e15cca0`）下未跑，所有 synonym AHA run 均为旧 prompt。需补跑 `test_raid_attacks_synonym`。
2. **Confidence Calibration（Judge → Auditor）** — 衍生分析，需 `code/calibration_analysis.py` 基于新 prompt run 重算；旧 prompt 结果见 archived §7。
3. **Revision Structure（LLM-Judge → AHA）** — 衍生分析，需 `code/viz/revision_rates.py` 基于新 prompt run 重算；旧 prompt 结果见 archived §3。
4. **Fix abnormal verdict reporting** — 沿用 archived §8 TODO：empty / UNCERTAIN / 异常 verdict 当前一律按 human 预测计，可能虚高 Acc。
