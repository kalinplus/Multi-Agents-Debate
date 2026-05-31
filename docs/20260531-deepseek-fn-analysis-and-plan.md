# DeepSeek-v4-flash MAD FN 分析 & 改进计划

日期: 2026-05-31

## 问题现象

0529 batch 使用 deepseek-v4-flash 跑 MAD，相比 0512 使用 gpt-5.1 的结果，recall 暴跌。

### M4 数据集对比 (50 human + 50 AI)

| 指标 | 0512 (gpt-5.1) | 0529 (deepseek-v4-flash) | 变化 |
|------|---------------|------------------------|------|
| Accuracy | 86.00% | 65.00% | -21% |
| Precision | 0.8600 | 0.7778 | -0.08 |
| Recall | 0.8600 | **0.4200** | **-0.44** |
| F1 | 0.8600 | 0.5455 | -0.31 |
| TP/FP/TN/FN | 43/7/43/7 | **21/6/44/29** | |

核心问题：FN 从 7 暴增到 29，大量 AI 文本被判为 human-written。

## 排除干扰因素

### 1. 代码差异：已排除

对比 0512 commit (`7a39b70`) 和当前 HEAD (`d538c57`)，`debate4detect.py` 和 `agent.py` 的改动全部是重构/功能扩展，检测逻辑完全一致：
- prompt 传入方式从文件改为 dict（纯重构）
- 禁用 base analysis（base_verdict 不参与辩论流程）
- 加 reasoning_effort 参数（未传则无影响）
- 报告生成方式改为函数调用（不影响结果）

### 2. Prompt 模板差异：已排除

两次运行的 prompt 模板有格式差异（XML 标签 vs `"""`），但无语义变化：
- moderator_prompt 加了 `<source_text>`（0512 没有），但这不应该导致偏向 human
- negative_prompt 参数顺序调整，但最终发给模型的内容一样
- 其余模板仅格式标签不同

### 3. 数据量差异：已排除

0529 M4 共 300 样本（150 human + 150 AI），取前 50+50 与 0512 的 50+50 对比，recall 依然只有 42%，排除数据量因素。

## 根因分析

### 关键发现：29 个 FN 中 28 个在 Round 1 结束，全部判给 Negative

```
FN ended at round 1: 28/29 (97%)
All FN supported Negative: 100%
```

问题定位：**deepseek-v4-flash 作为 Moderator 时极度容易被 Negative 方说服。**

### 辩论模式分析

从 FN 样本的辩论记录中提取出高度一致的模式：

1. **Affirmative 论证质量不差**：能指出公式化结构、重复用词、模糊表达、缺乏具体锚点等合理的 AI 特征
2. **Negative 反驳策略套路化**：每一条 AI 特征都说 "这也是人类写作的正常现象"——结构化→技术文档惯例，语法错误→人类编辑失误，模糊→学术摘要惯例
3. **Moderator 无条件采信 Negative**：Reason 中反复出现 "effectively counters"、"plausible human explanation"、"consistent with human conventions"

### 与 LLM Detector 结果的矛盾

LLM Detector 用同一个 deepseek-v4-flash 单独判断时，并不偏向 human：
- 6 个数据集中 4 个 AI_GENERATED 判定多于 HUMAN_WRITTEN
- m4 上 accuracy 78%，recall 90%，precision 72.6%（甚至偏 AI）

**说明问题不是模型本身 "认为文本是人类写的"，而是 deepseek-v4-flash 在辩论框架中作为 Moderator，把 "反驳方能给出合理解释" 等同于 "反驳方论点成立"。**

### 与 0514 Swap Stance 实验的关联

0514 文档 (`260514-swap-stance-analysis.md`) 已发现 gpt-5.1 存在类似但弱得多的现象：
- 原始配置 (Aff=AI, Neg=Human) 下 Moderator 也倾向选 Negative
- 但 gpt-5.1 准确率 86%，说明虽然偏向但判断质量足够
- Swap 后准确率降到 73%，FP 从 7 暴增到 22

deepseek-v4-flash 的问题可以看作是同一结构缺陷的放大版：**后手优势 (Neg 反驳 Aff) + 论证难度不对称 + 模型对反驳的轻信倾向** 三者叠加。

## 改进计划

### 实验 1：SWAP_STANCE=1 (验证后手优势假设)

**目的**：确认 deepseek-v4-flash 的问题是否主要由后手优势导致。

**假设**：
- 如果 swap 后 FN 大幅下降（同时 FP 上升），说明后手优势是主因，模型无关
- 如果 swap 后 FN 依然很高，说明问题在 deepseek-v4-flash 自身偏向

**配置**：`SWAP_STANCE=1`, model=deepseek-v4-flash, dataset=test_m4, round=3, 样本 50+50

**预期矩阵**：

| 结果 | 含义 | 后续方向 |
|------|------|---------|
| FN↓ FP↑，总 acc 基本持平 | 后手优势是主因 → 需要改流程 | 方向 A 或 B |
| FN↓ FP↑，但总 acc 下降 | 后手优势存在但非唯一原因 | 方向 A + C |
| FN 依然高 | 模型自身偏向 → 需要改 prompt | 方向 C |

### 基于实验 1 结果的后续方向

**方向 A：平等反驳机会（改流程）**

当前结构：Aff 论证 → Neg 逐条反驳 → 结束
改进结构：Aff 论证 → Neg 反驳 → Aff 再反驳 → 结束（每人都有回应机会）

风险：token 消耗翻倍，流程改动大

**方向 B：双方都做首发（改流程）**

两个变体并行：
- 变体 1：Aff=AI 先发言 (现有顺序)
- 变体 2：Aff=Human 先发言 (swap 顺序)
- 合并两个变体的判决（如投票、取置信度等）

**方向 C：Moderator 基于文本本身判断（改 prompt）**

当前 Moderator 仅基于双方发言做评判。
改进思路：让 Moderator 的判断以原文证据为主、双方发言为辅——辩论发言只是增强证据，不应替代独立判断。

具体 prompt 改动待定，需要实验 1 结果来辅助设计。

### 执行顺序

1. **先跑实验 1**（SWAP_STANCE=1, test_m4, 50+50）——快速验证假设
2. 根据结果决定走方向 A/B/C 或组合
3. 在 M4 上验证有效后，扩展到其他数据集

## 实验 1 结果 (0531)

### SWAP_STANCE=1 配置

- model: deepseek-v4-flash, dataset: test_m4, round=3, 50 human + 50 AI
- 输出: `output/0531/deepseek-v4-flash_test_m4_round3/20260531_113722/`

### 结果对比

| 指标 | 原始配置 (0529) | SWAP (0531) | 变化 |
|------|----------------|-------------|------|
| Accuracy | 65% | 55% | -10% |
| Precision | 0.7778 | 0.5275 | -0.25 |
| Recall (AI) | 0.4200 | **0.9600** | **+0.54** |
| F1 | 0.5455 | 0.6809 | +0.14 |
| TP | 21 | 48 | +27 |
| FP | 6 | **43** | +37 |
| TN | 44 | 7 | -37 |
| FN | **29** | **2** | -27 |
| AI 判定数 | 27 | **91** | +64 |
| Human 判定数 | 33 | 9 | -24 |

### 结论

实验结果符合预期矩阵中"**FN↓ FP↑，但总 acc 下降**"的模式。

**核心发现**：deepseek-v4-flash 作为 Moderator 存在极强的**后手偏见 (last-speaker bias)**——谁最后发言谁赢。

- 原始配置：Negative 最后反驳→说"这是人类写的"→大量 AI 文本被判 human（FN=29）
- Swap 配置：Affirmative 最后反驳→说"这是 AI 写的"→大量 human 文本被判 AI（FP=43）
- 总准确率从 65% 掉到 55%，说明模型不是在独立判断，而是在跟从最后发言者

**与 gpt-5.1 的对比**：0514 swap 实验中 gpt-5.1 的 acc 从 86%→73%（降幅 13%），而 deepseek-v4-flash 从 65%→55%（降幅 10%，绝对值更低）。说明后手偏见是模型相关的结构性问题，deepseek-v4-flash 的偏见程度远超 gpt-5.1。

**后续方向建议**：

- **方向 A（平等反驳机会）**：让 Aff 也有最后一次反驳机会，消除结构性后手优势——改动较大但治本
- **方向 C（改 prompt）**：强化 Moderator "基于原文独立判断" 的引导，降低对反驳方论点的轻信——改动小但 deepseek-v4-flash 的轻信倾向可能很难仅通过 prompt 纠正
- **两者结合**：先 C 试一下，效果不够再上 A
