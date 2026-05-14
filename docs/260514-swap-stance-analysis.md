# Swap Stance 实验分析

日期: 2026-05-14

## 实验背景

通过设置环境变量 `SWAP_STANCE` 来交换 Affirmative 和 Negative 双方的立场角色，测试辩论立场分配是否影响检测结果。

| 配置 | Affirmative 论证 | Negative 论证 |
|------|-----------------|--------------|
| 原始 (`config4detect.json`) | AI-generated | human-written |
| Swap (`config4detect_swapped.json`) | human-written | AI-generated |

其他条件完全一致: model=gpt-5.1, dataset=test_m4, max_round=3, temperature=0, samples=100。

## 指标对比

| 指标 | 原始 (0512) | Swap (0513) | 变化 |
|------|-----------|-----------|------|
| Accuracy | 86.00% | 73.00% | -13% |
| Precision | 0.8600 | 0.6716 | -0.19 |
| Recall | 0.8600 | 0.9000 | +0.04 |
| F1 | 0.8600 | 0.7692 | -0.09 |
| TP | 43 | 45 | +2 |
| **FP** | **7** | **22** | **+15** |
| TN | 43 | 28 | -15 |
| FN | 7 | 5 | -2 |

判决分布: 原始 50:50 (均衡) → Swap 67:33 (偏 AI_GENERATED)。

## 逐样本对比

### 变错样本: 17 个 (全部是人类文本被误判为 AI)

human0, human5, human12, human14, human15, human16, human19, human21, human22, human31, human37, human39, human40, human44, human45, human47, human48

所有 17 个样本在原始配置下正确判为 `HUMAN_WRITTEN`，swap 后全部翻转为 `AI_GENERATED`。

### 变对样本: 4 个

- ai7, ai15: 原始误判为 human → swap 后正确判为 AI
- human11, human20: 原始误判为 AI → swap 后正确判为 human

净损失: 13 个正确样本 (86→73)。

## 关键发现

### 1. 初始假设: Moderator 存在位置偏见 (Position Bias)

17 个变错样本中，**Moderator 全部在第 1 轮就做出了判决**，且**全部判定 Negative 方获胜**:

```
sample       | swap_winner  | swap_verdict    | orig_winner  | orig_verdict
human0       | Negative     | AI_GENERATED    | Negative     | HUMAN_WRITTEN
human5       | Negative     | AI_GENERATED    | Negative     | HUMAN_WRITTEN
human12      | Negative     | AI_GENERATED    | Negative     | HUMAN_WRITTEN
...
(16/17 一致，human45 由 Judge 判定)
```

由于 swap 仅交换了双方立场名称而未改变发言顺序，"Negative" 在两种配置下代表不同立场:

| 配置 | Negative 代表 | Moderator 选 Negative → verdict |
|------|-------------|-------------------------------|
| 原始 | human-written | HUMAN_WRITTEN (对) |
| Swap | AI-generated | AI_GENERATED (错) |

**同一个文本、同质量的论证，Moderator 都判 Negative 赢，但 verdict 翻转了。**

但进一步分析发现，纯位置偏见假设无法解释以下现象:
- 原始配置下 Moderator 也经常选 Negative（论证 human），但准确率 86%，说明"默认分配恰好踩中了一个有利的论证结构"
- 如果纯粹是位置偏见，原始配置应该同样翻车

### 2. 论证任务本身存在结构性不对称

更精确的解释是: **论证"文本是 AI 生成的"和论证"文本是人类写的"，在难度上天然不对称**。

论证"这是 AI"的结构性优势:
- 任何结构规整、术语密集的文本都可以被指出"模板化、缺乏具体锚点、泛化表达"
- 这些批评表面上听起来很具体、很 diagnostic，但很多其实是人类高质量写作的正常特征
- 论证者总能产出大量"看似排他"的证据

论证"这是人类"的困难:
- 需要找到排他性的人类痕迹 (排版脏乱、IME 错别字、OCR 扫描错误、口语化破绽)
- 在高质量人类文本中，这类痕迹未必存在
- 论证往往退化为"这个特征也可能是人类写的"，被 Moderator 视为 non-exclusive / non-diagnostic

**原始配置下的平衡机制**: Affirmative 先论证 AI (容易找到表面证据但不够深入)，Negative 反驳论证 human (针对性更强)，Moderator 采信反驳方。
**Swap 后这个平衡被打破**: Negative 变成论证 AI 的一方，反驳的结构优势叠加了论证内容的"易得性"优势，使其更容易获胜。

### 3. Moderator 的判断标准: 证据的诊断性 (Diagnosticity)

Moderator 并非随机或纯凭立场偏好做判断，其评估标准本质上是**"谁的证据更具诊断性 (diagnostic)"**。Moderator 的原话中反复出现的关键词:

> *"Negative provides more text-internal, **diagnostic** signals"*
> *"more **discriminating**, text-grounded reasons"*
> *"more **falsifiable** cues tied to generation-like behavior"*
> *"non-exclusive possibilities ('AI also could'), but offers less concrete evidence"*

这产生了一个系统性偏向: 论证"AI 生成"天然更容易提供"看似诊断性"的证据，因为"模板化""缺乏具体锚点""泛化表达"听起来很具体，但实际上很多是人类正常写作特征。论证"人类"需要指出"这个瑕疵是 AI 不太会犯的"，这确实更难。

### 4. 对比验证: 保住正确 vs 被误判的样本

Swap 后 28 个人类文本仍被正确判为 human。对比两组:

| 指标 | WRONG 组 (17个，被误判) | CORRECT 组 (28个，保住) |
|------|------------------------|------------------------|
| Swap 判赢方 | 100% Negative | 100% Affirmative |
| 原始判赢方 | 94% Negative | 7% Affirmative, 93% Negative |
| 原始正确率 | 17/17 (100%) | 26/28 (93%) |

两组中都有高质量的学术英语文本，不能用简单的"排版脏乱/错别字"划清界限。关键差异在于**论证 human 的一方能否找到排他性证据**:

- **human25 (保住对)**: 文本有 OCR/转录痕迹 (`label.;`、`,,,,,,`、前导逗号)，Affirmative 拿到排他性证据——"AI 不会故意生成这种垃圾格式"
- **human34 (保住对)**: 中文军事百科条目，OCR 扫描错误、空格异常、数据格式不统一，是强排他性信号
- **human0 (被误判)**: 同为学术文本但排版干净，Affirmative 只能依赖"领域内行文风格像人"，被 Negative 以"AI 也可以模仿这种风格"反驳——不是排他性证据
- **human40 (被误判)**: 物理学论文摘要，文字质量极高，论证 human 的一方几乎找不到可用的瑕疵

结论: **不是"低质量文本更容易判对"，而是"带有 OCR/转录/搬运痕迹的文本，论证 human 的一方更容易找到排他性证据"。**

### 这 17 个被误判的人类文本的共性

均为结构化较强的文本类型:
- 学术论文 (arXiv: human0, human14, human40, human45, human48)
- 百科/维基 (human15, human22)
- 新闻报道 (human21, human37)
- 菜谱/地方志 (human12)
- 论坛/游戏攻略 (human31, human39)
- 多语言文本 (俄语 human5/human21/human47, 阿拉伯语 human44, 保加利亚语 human16)

共同点: 文本质量较高、排版干净、缺乏排他性的人类写作痕迹。无论谁论证"这是 AI 生成的"都能构建出有说服力的论点，且这些论点容易被 Moderator 视为 diagnostic。

## 后续验证方向

1. **仅交换发言顺序** (不换立场): 保持 Aff=AI/Neg=Human，但让 Neg 先发言，测试是否确实是位置偏见
2. **匿名化立场标签**: Moderator prompt 中隐藏 Affirmative/Negative 的具体立场映射，仅根据论证内容评判
3. **增加轮次**: 观察 1 轮制胜样本在多轮辩论中是否会翻转
4. **交叉模型实验**: 用不同模型作为 Moderator，验证偏见是否模型相关
5. **按文本特征分层分析**: 验证"带有 OCR/转录痕迹的文本在 swap 后是否同样容易被误判"
