---
title: SBD 简化 & Judge 评估方案调研
date: 2026-06-07
---

# SBD 简化 & Judge 评估方案调研

## 1. SBD 流程简化

### 变更

移除 Moderator 信息穷尽评估，固定为 Opening → 1 轮 Symmetric Rebuttal → Judge 裁决。

### 原因

对 0603 实验中 74 个 SBD 样本的 transcript 分析发现：
- **全部 74 个样本**（跑完的）在首轮反驳后被 Moderator 判定为 `exhausted: true`，无一触发第二轮
- Moderator 的 reason 均指出"双方已覆盖所有特征维度，后续只会重复解读"
- 1 轮对称反驳后，双方确实已充分覆盖结构、语言风格、具体文本证据等维度

**结论**：对称反驳的目的（消除后发优势）1 轮即达成，Moderator 评估是多余的 API 调用。

### 代码变更

- `debate4detect.py`：`init_agents_sbd()` 去掉 Moderator 初始化；`run_sbd()` 去掉 for 循环和 exhaustion 评估，固定 1 轮 rebuttal 直接连 Judge
- `config4detect_sbd.json`：删除 `moderator_eval_prompt`
- 每个样本省 1 次 API 调用（Moderator exhaustion eval）

### 命名调整

"Blind Opening" → "Opening"（不做隔离时双方本来也是独立的），同步更新文档。

## 2. EvoBench 排除

对 EvoBench、M4、RAID 数据特征的对比分析确认 EvoBench 效果差的根本原因是数据特性：

| 指标 | EvoBench | M4 | RAID |
|------|----------|-----|------|
| 平均文本长度（词） | 86 | 605 | 280 |
| <300 chars 比例 | ~29% | 3% | 0.7% |
| Human/Machine 长度比 | 0.93 | 2.38 | 1.13 |
| 内容类型 | 社交媒体短帖 | 维基百科/学术 | 小说/新闻 |
| 领域 | COVID 占 43% | 多领域 | 多领域 |

**决定**：排除 EvoBench。

## 3. Judge 评估方案调研

### 3.1 Prometheus-7B-v2.0

**核心能力**：开源 LLM-as-a-Judge 模型（KAIST AI），专门为评估 LLM 输出而微调。

**两种评分模式**：
- **Absolute Grading**：给单条回复按 rubric 打分（1-5 分 + 理由）
- **Relative Grading**：对比两条回复，选出更优者

**自定义 Rubric 用法**：
```python
from prometheus_eval import PrometheusEval

judge = PrometheusEval(model="prometheus-eval/prometheus-7b-v2.0")

results = judge.single_judge(
    prompt="Your evaluation rubric here: criteria, score1..score5 descriptions",
    response=judge_response_to_evaluate,
    mode="absolute"
)
```

Rubric 格式示例：
```
Criteria: The response should accurately identify whether text is AI-generated
Score 1: Completely wrong verdict with no relevant analysis
Score 2: Wrong verdict but identifies some relevant features
Score 3: Partially correct analysis, some valid points
Score 4: Correct verdict with solid reasoning
Score 5: Correct verdict with detailed, insightful multi-dimensional analysis
```

**适用维度**：用自定义 rubric 评估 Judge 的论证质量——论证深度、文本证据引用准确性、逻辑连贯性、是否综合考量双方论点等。本地运行，7B 模型显存需求小。

### 3.2 FaithLens

**核心能力**：检测 LLM 输出中的幻觉（hallucination）——生成内容与给定上下文/source material 不一致的部分。

**基本原理**：给定 source text 和 LLM 生成文本，识别生成内容中哪些部分忠实于源文本、哪些是编造的。

**典型用法**：
```python
from transformers import pipeline

detector = pipeline("faithfulness-detection", model="S1s-Z/FaithLens")
result = detector(source_text="原文...", generated_text="LLM生成的分析...")
# 返回: 每个片段的 faithfulness 标注
```

**适用维度**：评估 Judge 在裁决时是否"编造"了原文中不存在的特征。例如 Judge 说"文中使用了排比句式 XXX"，但原文并无此句——即为幻觉。

### 3.3 互补关系

| 维度 | Prometheus | FaithLens |
|------|-----------|-----------|
| 评估内容 | 论证质量、逻辑深度、综合判断 | 事实忠实度、是否编造文本证据 |
| 输入 | Judge 的完整裁决（verdict + reason） | 原文 + Judge 的 reason |
| 输出 | 分数 + 理由 | 幻觉片段标注 |
| 自定义程度 | 完全自定义 rubric | 固定模型 |

### 3.4 建议评估方案

1. **FaithLens**：扫描 Judge 的 `Reason` 字段，检测是否幻觉引用了原文中不存在的具体内容
2. **Prometheus**：用自定义 rubric 评估 Judge 的论证质量（论证是否引用双方论点、推理是否严密、结论是否与证据一致）

## 4. DetectRL 数据集分析与 SBD 表现

### 4.1 数据集特征

两个子集各 150 human + 150 machine = 300 条。

**Multidomain（名不副实，实际单一领域）**：
- Human：100% BBC 新闻，英国主题
- Machine：95.3% 新闻生成 + 4.7% 拒绝回答垃圾文本

**Multillm（真正的多领域）**：
- Human：学术摘要(arXiv) 22.7%、Yelp 评论 28.0%、BBC 新闻 26.7%、创意写作 19.3%
- Machine：学术 24.7%、评论 24.0%、新闻 24.7%、创意写作 24.7%

**文本长度**：

| 子集 | Human 均长 | Machine 均长 | 比例 |
|------|-----------|------------|------|
| multidomain | 1470 chars | 956 chars | 1.54 |
| multillm | 1300 chars | 1190 chars | 1.09 |

### 4.2 SBD vs LLM Detector 对比

| 数据集 | 方法 | Accuracy | Precision | Recall | F1 |
|--------|------|----------|-----------|--------|-----|
| test_detectrl | SBD | 80% | 1.00 | 0.60 | 0.75 |
| test_detectrl | LLM detector | **90%** | 1.00 | **0.80** | **0.89** |
| test_detectrl_multillm | SBD | 100% | 1.00 | 1.00 | 1.00 |
| test_detectrl_multillm | LLM detector | 100% | 1.00 | 1.00 | 1.00 |

两个数据集上均零 False Positive，所有 human 样本全部正确。

### 4.3 为什么 DetectRL 上准确率普遍偏高

**核心发现：Human 和 Machine 文本在完全不同的维度上暴露身份，缺乏"模糊地带"。**

**Machine 端的检测信号**（150 条 multillm machine 文本统计）：

| AI 痕迹 | 数量 | 占比 |
|---------|------|------|
| 指令回显前缀（"Here is a 5 sentence story..."） | 42 | 28% |
| 冒号后缺空格 | 38 | 25% |
| Unicode 同形字替换 | 20 | 13% |
| 字符级替换（随机大写如 `examinatioG`） | 15 | 10% |
| Summary/Conclusion 标记 | 24 | 16% |
| **至少一种明显痕迹** | **77** | **51%** |

- 28% 直接泄漏生成指令，任何检测器都能秒杀
- DetectRL 的对抗扰动（Unicode 替换、随机大写）反而成为最强检测信号——人类写作中不可能出现这些

**Human 端的检测信号**：

| 特征 | Human | Machine |
|------|-------|---------|
| `nn` 换行遗留（网页抓取痕迹） | 33/150 | 0/150 |
| BBC 署名/网站残留 | 15/150 | 0/150 |
| 第一人称 "I" 总量 | 674 | 348 |
| 感叹号 | 71 | 16 |
| 问号 | 105 | 20 |
| 缩写词密度 (don't, I'm) | 2.33/篇 | 1.32/篇 |
| UK 拼写 | 25 篇 | 18 篇 |

- Human 文本来自 BBC/Yelp/arXiv，有明确的**来源平台指纹**（网页格式遗留、PDF 提取缺陷）
- Machine 文本暴露的是**生成过程指纹**（指令回显、对抗扰动）
- 两种信号维度完全不重叠，LLM 只需识别表面信号即可区分

### 4.4 SBD 的额外 FN 分析

SBD 在 multidomain 上比 LLM detector 多犯 1 个 FN（2 vs 1），说明多轮辩论在 DetectRL 上**未带来增益反而引入噪音**。两个 FN 都是短新闻文本（<1000 chars），AI 高度仿真了真实新闻的客观风格和事实准确性，双方辩论后 Judge 在"同证据不同解读"的竞争中倾向于判为 human。

### 4.5 结论

DetectRL 的 machine 文本质量偏低（51% 有明显 AI 痕迹），human 文本自带来源平台指纹，数据集缺乏真正的模糊地带。作为 benchmark 区分度有限，**M4/RAID 是更可靠的主要 benchmark**。

## 5. 待办

- [ ] 确定数据集：M4、RAID 已确定，CReD 讨论中，DetectRL 区分度有限（作为辅助参考）
- [ ] 实现评估脚本：FaithLens + Prometheus 评估 Judge 质量
- [ ] 用简化后的 SBD 跑全量实验
- [ ] 排除 EvoBench
- [ ] 调研 AI 文本编辑相关数据集，测试 SBD 在编辑文本上的检测效果
