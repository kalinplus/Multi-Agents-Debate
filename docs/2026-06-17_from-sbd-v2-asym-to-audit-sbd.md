# 从 SBD-v2-asym 到 Audit-SBD：问题分析与方法演进

日期：2026-06-17

## 1. 背景

我们在 M4 和 RAID 两个 benchmark 上对比了传统多智能体辩论（SBD-v2-asym）、单模型 LLM-judge 基线，以及后来提出的 Audit-SBD。SBD-v2-asym 在 M4 上有效，但在 RAID 上明显弱于单模型基线；正是为了修复这一结构性缺陷，我们设计了 Audit-SBD。

## 2. SBD-v2-asym 的实验结果

### 2.1 结果汇总

| 方法 | 模型 | 数据集 | N | Report Acc | Strict Acc | Precision | Recall | F1 | FP | 异常 verdict | Early-stop |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SBD-v2-asym | gpt-5.1-instant | M4 | 300 | 82.33 | 81.00 | 92.92 | 70.00 | 79.85 | 8 | 15 | 31 (10.3%) |
| SBD-v2-asym | gpt-5.1-instant | RAID | 300 | 75.67 | 72.33 | 77.70 | 72.00 | 74.74 | 31 | 18 | 64 (21.3%) |
| LLM-judge | gpt-5.1-instant | RAID | 300 | 79.67 | 78.67 | 84.50 | 72.67 | 78.14 | 15 | - | - |

- SBD-v2-asym on RAID **严格口径 Acc 72.33%**，低于 LLM-judge 的 79.67%。
- 净亏损：与 LLM-judge 对齐后，SBD 错而基线对 25 个，基线错而 SBD 对 15 个，净亏 10 个。
- 错误集中在 **FP**（把人类文本判成 AI），且 report accuracy 被异常 verdict 白捡了 10 个 TN，虚高到 75.67%。

### 2.2 早停是 FP 主产区

| | M4 | RAID |
|---|---|---|
| 早停率 | 10.3% | 21.3% |
| 早停组 FP | 0 | 16 |
| 早停组占全部 FP 比例 | 0% | 51.6% |

RAID 上超过一半的 FP 来自早停样本：Moderator 在 Opening 后就认为证据充分，直接结束辩论，没有 Rebuttal / Free / Judge 的复核机会。

## 3. 根因分析：homoglyph / 编码伪影 + 对抗结构放大

对 RAID 上 SBD-v2-asym 全部 31 个 FP 统计：

| 子集 | homoglyph / 编码异常占比 |
|---|---|
| 全部 FP | 48% (15/31) |
| 早停组 FP | 62% (10/16) |
| 满轮组 FP | 33% (5/15) |
| 对照：FN | 10% (4/42) |

典型误判样本：
- `human108.json`：新闻文本含 Cyrillic-Latin 同形字替换。
- `human76.json`：Dota 论坛帖，含同形字 + 俚语。
- `human91.json` / `human118.json`：食谱，分数格式损坏（`12 cup` 实际应为 `1/2 cup`）。

**为什么 SBD 反而比单模型差？**

1. **Affirmative 放大单一强特征**：它的任务就是从文本里找 AI 证据。homoglyph 这种“系统性、客观可见、非自然”的特征对它而言是完美弹药，Opening 就提出 “systematic homoglyph substitutions, highly atypical of human writing, strongly indicative of automated generation”。
2. **Negative 难以反驳客观伪影**：Negative 主张 human，面对真实存在的同形字/编码损坏只能弱辩“可能是编码问题”，说服力不足。
3. **开局早停锁死纠偏**：`--mod-unified` 下 Moderator 在 Opening 后就可能早停，没有后续复核。早停组 FP 里 62% 是 homoglyph。
4. **单模型保留正确先验**：LLM-judge 把这类异常正确归因为 “character-encoding corruption / copy-paste encoding issues”，从而判 human。

简言之：**SBD 的对抗结构 + 开局早停，把 RAID 人类文本上的编码伪影这种“看起来强但与 AI 无关”的特征，放大成了误判 AI 的铁证**。

## 4. 从问题到设计：Audit-SBD 的思路

针对 SBD-v2-asym 的三个结构性问题，Audit-SBD 做了对应改造：

| SBD-v2-asym 的问题 | Audit-SBD 的设计 |
|---|---|
| Affirmative 必须站队找 AI 证据 | **Initial Judge**：先做中性、完整的 CoT 式判断，不设对抗立场 |
| Negative 被迫为 human 辩护，遇到伪影只能硬辩 | **Challenger**：只需要判断“初始判断哪里可能错了”，不需要站死某一方 |
| Moderator 早停把错误锁死 | **固定审计流程**：Initial → Challenger → Defender → Auditor，无早停 |
| 最终看“哪边辩论赢” | **Auditor 看“质疑是否足以推翻初始假设”** |

核心变化是：把“正反方辩论”重新框架化为“**对初始假设的对抗式审计**”。关键决策不是谁赢了辩论，而是 Challenger 是否提供了足够强的文本证据让 Auditor 拒绝 Initial Judge 的初始判断。

## 5. Audit-SBD 流程

每个样本走四步：

1. **Initial Judge**：强单模型给出 verdict、confidence、reasoning。
2. **Challenger**：审计初始判断，提出 strongest challenge 和 target_verdict。
3. **Defender**：回应质疑，判断初始判断是否需要限定或修正。
4. **Auditor**：综合前三步，决定接受或推翻初始判断，输出最终 verdict。

设计要点：
- 单轮审计循环（`audit_round1`），无早停。
- Auditor 的决策标准是“初始判断是否存在可被文本证据支持的实质性缺陷”。
- 保留所有中间结果，便于后续分析“初始错误被修正”vs“正确初始被推翻”。

## 6. Audit-SBD 结果

| 方法 | 模型 | 数据集 | N | Acc | Precision | Recall | F1 | FP | 备注 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Audit-SBD | gpt-5.1-instant | M4 | 300 | 87.00 | 96.64 | 76.67 | 85.50 | 4 | 无异常 verdict |
| Audit-SBD | gpt-5.1-instant | RAID | 300 | 81.00 | 87.20 | 72.67 | 79.27 | 16 | 1 个 UNDETERMINABLE |
| SBD-v2-asym | gpt-5.1-instant | M4 | 300 | 82.33 | 92.92 | 70.00 | 79.85 | 8 | - |
| SBD-v2-asym | gpt-5.1-instant | RAID | 300 | 75.67 | 77.70 | 72.00 | 74.74 | 31 | - |
| LLM-judge | gpt-5.1-instant | M4 | 300 | 80.67 | 88.33 | 70.67 | 78.52 | - |
| LLM-judge | gpt-5.1-instant | RAID | 300 | 79.67 | 84.50 | 72.67 | 78.14 | 15 | - |

- **M4**：Audit-SBD Acc 87.00 / F1 85.50，超过 SBD-v2-asym（Acc 82.33 / F1 79.85）和 LLM-judge（Acc 80.67 / F1 78.52）。
- **RAID**：Audit-SBD Acc 81.00 / F1 79.27，超过 SBD-v2-asym（Acc 75.67 / F1 74.74），也超过 LLM-judge（Acc 79.67 / F1 78.14）。FP 从 SBD-v2-asym 的 31 降到 16，说明审计机制确实抑制了 homoglyph 等伪影被过早放大。

## 7. 关键结论

1. **SBD-v2-asym 的缺陷是结构性的**：对抗辩论 + 早停会把“看起来像 AI 的统计伪影”放大成“确实是 AI”的误判，尤其在 RAID 这种含 homoglyph / 编码攻击的数据集上。
2. **Audit-SBD 通过重新框架化解决了这个问题**：从“辩论输赢”转向“审计初始假设是否站得住脚”，消除了 Affirmative 必须站队、Negative 必须硬辩、Moderator 早停锁死的病理。
3. **模型一致性很重要**：为了保证方法间可比，所有主实验应使用同一模型（当前为 `gpt-5.1-instant`）。因此不再用 thinking 模型作为 CoT 基线；未来如需 stronger Initial Judge，应同样基于 instant 模型或统一升级为 thinking。
4. **RAID 仍是最具区分性的数据集**：即使 Audit-SBD 在 RAID 上反超了 SBD-v2-asym 和 LLM-judge，FP 仍集中在含 homoglyph / 编码异常的样本上。后续应做 RAID-full / RAID-clean / RAID-homoglyph 分层报告，量化攻击类型影响。

## 8. 下一步

1. 用统一模型（instant）跑完整 DetectRL 的 SBD-v2-asym 和 Audit-SBD，补全 baseline 对比。
2. 对 RAID 按“含 homoglyph / 编码异常” vs “干净”做分层报告，不要直接删除攻击样本。
3. 单独报告异常 verdict（`UNDETERMINABLE`、`UNKNOWN` 等），避免 accuracy 被 abstention 虚高。
4. 考虑把 Audit-SBD 的 Initial Judge 替换为更强的 prompt 或模型，但在跨方法比较时必须保持模型一致。

## 参考文档

- `docs/2026-06-16_sbd-v2-raid-homoglyph-analysis.md`：SBD-v2-asym 在 RAID 上的详细根因分析。
- `docs/2026-06-16_audit-sbd-implementation-plan.md`：Audit-SBD 实现方案。
- `docs/_main-experiment-results.md`：当前主实验结果汇总。
- `code/baselines/fast/detector.py:32`：Fast-DetectGPT 阈值 `THRESHOLD = 1.312`。
