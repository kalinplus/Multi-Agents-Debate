# AHA 攻击数据集失败分析与改进方案

## 一、核心问题

AHA 在 RAID 攻击数据集上效果不好（homoglyph Acc 84.5, synonym 69.5），部分攻击类型不如 CoT (medium)。根因：

1. **Initial Judge 是唯一瓶颈**：179 个错误中 162 个（90.5%）源自 IJ 初始误判且未被纠正。
2. **Auditor "material flaw" 标准过高**：pipeline 输出 ≈ 单步 LLM-judge，Challenger 的纠错作用形同虚设。
3. **Synonym 攻击的特殊陷阱**：词汇替换产生"流畅文本 + 系统性事实错误"，agents 误读为 AI 幻觉（43 FP）。

## 二、IJ 置信度分布

错误样本在 homoglyph/paraphrase/ZW 上集中在低置信（中位 ≤0.635）；synonym 例外（中位 0.74），IJ 高置信判错。

| 攻击类型 | 正确样本 IJ conf (mean/median) | 错误样本 IJ conf (mean/median) |
|---------|:--:|:--:|
| homoglyph | 0.780 / 0.790 | 0.665 / 0.630 |
| paraphrase | 0.702 / 0.730 | 0.616 / 0.630 |
| synonym | 0.753 / 0.780 | 0.679 / 0.740 |
| zero_width_space | 0.778 / 0.820 | 0.637 / 0.635 |
| M4 (主) | 0.793 / 0.820 | 0.702 / 0.720 |
| RAID (主) | 0.783 / 0.820 | 0.649 / 0.720 |

## 三、CoT 在 homoglyph 上反超的原因

CoT (medium) 有 attack_notice，但仍然在 thinking 中将 homoglyph 字符异常作为 AI 信号（thinking 中 92% 提到 character 异常）。策略本质是 "strange characters = AI"——在 homoglyph 上有效但产生 18 个 FP（human+homoglyph 误判 AI），precision 仅 83%。Notice 未能阻止这条捷径的原因待查。

AHA 的 attack_notice 成功禁止了这条捷径，precision=100 但 recall=69。

## 四、改进方案（均保持黑盒）

### 改进 1：Notice 增加"伪幻觉"条款

当前 notice 告诉 agent "攻击同时应用于 human 和 AI，不要把 artifacts 当证据"。但 synonym 攻击的后果——系统性事实错误——没有被 notice 覆盖。

在统一 notice 中追加一段（不分层、不暴露攻击类别）：

> Word-level substitution attacks can replace proper nouns, quantities, and domain terms with semantically-related but factually incorrect alternatives, producing systematic factual inconsistencies that superficially resemble AI hallucination. Do NOT treat "fluent text + factual errors" as strong AI evidence unless you can identify additional non-factual indicators of AI generation.

### 改进 2：Auditor 低置信翻案

当 IJ confidence 低时，不给 IJ 默认正确的优先地位。Auditor prompt 新增：

> If the Initial Judge's confidence is low, treat the initial verdict as a hypothesis rather than a default — choose whichever side presents stronger text-grounded evidence.

### 改进 3：Challenger 看到 IJ confidence 并被引导攻击

Challenger prompt 保持不变（已有 `##initial_confidence##`），但在 meta_prompt 中增加指导：

> When the Initial Judge's confidence is low, focus on why your alternative explanation better fits the specific textual evidence, rather than merely proposing that alternatives are possible.

### 改进 4：Auditor 利用 Defender qualified 信号

Auditor prompt 新增：

> If the Defender qualified the initial judgment (qualified=true), this indicates acknowledged weakness — give proportionally more weight to the Challenger's evidence.

### 改进 5：Challenger 从"质疑者"升级为"替代判断者" + Auditor 从"找缺陷"改为"比较证据"

Challenger 角色：不只是"argue why the initial verdict may be wrong"，而是提出完整的替代判断。

Auditor 角色：从 "accept unless material flaw" 改为 "compare evidence quality from both sides"。

## 五、预期效果

| 改进 | 目标攻击类型 | 预期收益 |
|-----|-----------|---------|
| Notice 伪幻觉条款 | synonym | FP 显著减少 |
| Auditor 低置信翻案 | homoglyph / ZW / paraphrase | 低置信 FN 挽回 |
| Challenger 引导 | 全部 | 提升 challenge 精准度 |
| Auditor 利用 qualified | 全部 | 边际提升 |
| 角色重定义 | 全部 | 系统性提升翻案率 |

## 六、已实施的改进（2025-06-25）

### 改进 1：Initial Judge 输出格式强化

**问题**：IJ 被要求输出 "Brief explanation"，导致泛泛而谈，给 Challenger 留下太多"看起来更有道理"的空间。

**修改**：IJ output format 从 `"Brief explanation citing key evidence"` 改为 `"List 2-3 specific textual features as evidence and briefly explain why the alternative verdict is less likely"`。

**预期**：IJ 被迫列举具体文本特征，而不是体裁概括。这样 Challenger 更难靠泛泛论证压倒 IJ（如果 IJ 先把这些点列为"支持己方的证据"，Challenger 就无法再拿来反转）。

### 改进 2：Auditor 独立分析能力

**问题**：Auditor 只是"比较两边的摘要"，容易被 Challenger 的修辞密度误导。

**修改**：Auditor prompt 新增："Before comparing the arguments, identify 1-2 textual features you find most diagnostic from your own reading of the text. Then evaluate which side's reasoning better aligns with these observations." Output format 也从 `"Brief explanation..."` 改为 `"Cite the most diagnostic textual feature and explain which side's argument it supports"`。

**预期**：Auditor 有独立观察后不会被 Challenger 的修辞密度误导，能更好地识别 genre convention vs 真实 AI 信号。

### 改进 3：Attack Notice 缩窄为字符级攻击

**问题**：原有 notice 覆盖所有攻击类型（包括 synonym/paraphrase），对 factual errors 的处理是单向压制 AI 检出。但 AI hallucination 和 synonym 攻击的机制相似（semantically-related but wrong content），单方面压制导致 AI 样本大量 FN。

**修改**：ATTACK_PERTURBATION_NOTICE 缩窄为仅字符级攻击（homoglyph、zero-width space、misspelling、case manipulation），去掉 synonym/paraphrase/word-level 相关内容。

**预期**：
- homoglyph/ZW/misspelling/case：仍有 notice 保护，维持现有 precision
- synonym/paraphrase：模型回到 baseline 水平，factual errors 可正常作为 AI 信号 → FN 应显著减少
- synonym human 样本的 FP 可能略升，但比全面压制 AI 检出的损失小得多

### 改进 4：Defender qualified 信号精确定义

**问题**：在样本 ai1.json 中，Defender 承认了 Challenger 的 genre convention 论点，触发 `qualified=true`，但 Defense 结论仍是维护原判。Auditor 却按 "qualified=true → 给 Challenger 加权" 的规则执行，导致正确 IJ 被推翻。

**修改**：Defender prompt 明确："Set qualified=true if you have substantive reservations about the initial verdict's correctness. If you acknowledge the Challenger's points but still stand by the initial judgment, set qualified=false."

**预期**：Defender 不会因为承认对方论点就设 qualified=true，只有实质性保留意见时才触发。

### 改进 5：Auditor 逻辑从 boolean 规则改为内容评估

**问题**：同上，`qualified=true` 的硬规则覆盖了 Auditor 对 defense 内容的独立判断。

**修改**：Auditor prompt 从 "If qualified=true, give additional weight to Challenger's evidence" 改为："If the Defender explicitly revised the verdict (revised_verdict is not null), this indicates acknowledgment that the challenge has merit — give this consideration. If qualified=true but revised_verdict is null, read the actual defense content to assess whether the Defender still stands by the initial judgment."

**预期**：Auditor 不再机械执行 boolean 规则，而是基于 `revised_verdict` 和 defense 内容做判断。

### 待查问题

**CoT/LLM-judge 的 attack_notice 未能阻止 homoglyph 被用作证据**

CoT (medium) 有 attack_notice，但 thinking 中 92% 仍提到 character 异常作为 AI 信号。可能原因：
- reasoning model 的 thinking 阶段对 system prompt 约束遵从度低
- notice 在 system prompt 中位置太靠前被忽略
- 模型"看到"异常字符后 override 了 notice 指令

需要进一步调查 baseline 那边的 notice 注入方式是否与 audit-sbd 一致。

## 七、注意事项

- 不做分层 attack notice（暴露攻击类别 = 白盒，与 tradition baselines 对比不公平）
- confidence 阈值不写死数字，用 "low" 让模型自行判断
- 主数据集（M4/RAID/DetectRL/CReD）上 AHA 已经全面反超基线，改进必须验证不会在主数据集上退步
