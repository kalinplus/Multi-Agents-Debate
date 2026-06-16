# SBD-v2-asym 在 RAID 上的表现分析（2026-06-16）

## 1. 背景

对比以下三个在 `test_raid`（300 样本）上的 run：

| 方法 | 模型 | 路径（前缀 `output/`） |
|---|---|---|
| SBD-v2-asym | `openai/gpt-5.1-instant` | `0616/sbd_v2_asym/openai/gpt-5.1-instant_test_raid_sbd_v2_asym_round3/20260616_014527` |
| LLM-judge | `openai/gpt-5.1-instant` | `0609/llm_detector/test_raid/openai/gpt-5.1-instant/T0.0/none/run_20260609_122656` |
| CoT | `openai/gpt-5.1-thinking` | `0609/llm_detector/test_raid/openai/gpt-5.1-thinking/T0.0/none/run_20260609_201429` |

三方通过 `source_text` / `input_text` 的文本 hash 对齐，**N=300** 完全对齐。

## 2. 异常 verdict 的指标计算方式

在 `code/debate4detect.py:692` 中，预测类别的逻辑为：

```python
pred = ''
if verdict == 'AI_GENERATED':
    pred = 'ai'
elif verdict == 'HUMAN_WRITTEN':
    pred = 'human'
```

而 `code/utils/utils.py:4` 的 `compute_metrics(positive='ai')` 只判断 `pred == 'ai'`：

```python
tp = sum(1 for p, l in zip(all_preds, all_labels) if p == positive and l == positive)
fp = sum(1 for p, l in zip(all_preds, all_labels) if p == positive and l != positive)
tn = sum(1 for p, l in zip(all_preds, all_labels) if p != positive and l != positive)
fn = sum(1 for p, l in zip(all_preds, all_labels) if p != positive and l == positive)
```

因此：
- `empty`、`REFUSED`、`UNKNOWN`、`UNDETERMINED`、`UNABLE_TO_COMPLY`、`UNDETERMINABLE` 等异常 verdict **全部被当成 "预测为 human（负类）"**。
- 若真实标签为 `human`，异常 verdict 会白捡一个 `tn`，虚高 accuracy。
- 若真实标签为 `ai`，异常 verdict 会算作 `fn`，拉低 recall。

以 RAID 0616 run 为例：
- report 给出 accuracy = 227/300 = 75.67%，这是 `tp + tn` 口径，其中 **10 个是异常 verdict 撞上真实 human 白捡的 tn**。
- 严格按 `pred == label` 口径，真实有效 accuracy 为 **217/300 = 72.3%**。

## 3. RAID 上 SBD 反而不如基线

### 3.1 三方对齐后的准确率

| 方法 | 严格口径 acc | 备注 |
|---|---|---|
| SBD-v2-asym | 217/300 = **72.3%** | report 口径 75.67%，含 10 个白捡 |
| LLM-judge | 236/300 = **78.7%** | 与 docs/2026-06-10 记录一致 |
| CoT | 245/300 = **81.7%** | 与 docs/2026-06-10 记录一致 |

### 3.2 净亏损

| 对比 | SBD 错 & 基线对 | 基线错 & SBD 对 | 净亏 |
|---|---|---|---|
| SBD vs LLM-judge | 25（fp 15 + fn 10） | 15 | **10** |
| SBD vs CoT | 34（fp 25 + fn 9） | 16 | **18** |

SBD 相对于单模型基线**净亏**，且错误集中在 **fp（把人类文本误判为 AI）**。

## 4. 根因：homoglyph / 编码伪影 + 开局早停

### 4.1 早停率高且是 fp 主产区

SBD-v2-asym 采用 `--mod-unified`：Opening 后 Moderator 判 sufficient 就直接用 Moderator verdict 结束，不走后续 Rebuttal/Free/Judge。

| | M4 (0615) | RAID (0616) |
|---|---|---|
| 早停率 | 10.3% | **21.3%** |
| 早停组准确率 | 100.0% | 73.4% |
| 早停组 fp | 0 | **16** |

RAID 上早停率高了一倍，且早停组 fp=16，占了全部 31 个 fp 的 **一半以上**。

### 4.2 根因：homoglyph / 编码损坏

对 SBD 全部 31 个 fp（误判 AI / 实际 human）统计，**homoglyph / 编码异常** 是主导：

| 子集 | homoglyph/编码异常占比 |
|---|---|
| 全部 fp | **48%** (15/31) |
| 早停组 fp | **62%** (10/16) |
| 满轮组 fp | 33% (5/15) |
| 对照：fn（漏判 AI） | 仅 10% (4/42) |

**代表性样本**（均为 `label=human`，SBD 判 `AI_GENERATED`，judge & CoT 均判 `HUMAN_WRITTEN`）：

- `human108.json`：新闻文本含 Cyrillic-Latin 同形字替换。
- `human76.json`：Dota 论坛帖，含同形字 + 俚语。
- `human91.json` / `human118.json`：食谱，分数格式损坏（`12 cup` 实际是 `1/2 cup`）。

### 4.3 为什么辩论反而比单模型差

1. **Affirmative 角色放大单一强特征**：Affirmative 的任务就是找 AI 证据。homoglyph 这种"系统性、客观可见、非自然"的特征对它而言是完美弹药，它在 Opening 就提出 "systematic homoglyph substitutions, highly atypical of human writing, strongly indicative of automated generation"。
2. **Negative 难以反驳**：Negative 主张 human，面对客观存在的同形字只能弱辩"可能是编码问题"，Opening 一轮就被压倒。
3. **开局早停锁死纠偏**：`--mod-unified` 下 Moderator 在 Opening 后认为"充分"就早停，没有 Rebuttal/Free/Judge 的复核机会。早停组 fp 里 62% 是 homoglyph。
4. **单模型保留正确先验**：LLM-judge / CoT 把这类异常正确归因为 "character-encoding corruption / copy-paste encoding issues"，从而判 human。

简言之：**SBD 的对抗结构 + 开局早停，把 RAID 人类文本上的编码伪影这种"看起来强但与 AI 无关"的特征，放大成了误判 AI 的铁证**。

## 5. 可尝试的方向（不修改方法本身）

### 5.1 换 thinking 模型做辩论（最推荐）

- 单模型已证明 `gpt-5.1-thinking` 在 RAID 上远强于 instant（acc 81.67% vs 78.67%，P 94.39% vs 84.50%）。
- 若换 thinking 后 debate 反超基线，说明问题主要是 instant 模型能力不够；若 still 差，则证明架构问题更根本。
- 实现：改 `scripts/debate4detect_sbd_v2_asym.sh` 顶部 `MODEL=openai/gpt-5.1-thinking`。

### 5.2 把 RAID 受攻击样本分层报告，而不是直接删掉

- **RAID-full**：保持主实验不变（300 样本）。
- **RAID-clean**：不含 homoglyph/编码异常的人类文本，看 debate 在干净子集上的表现。
- **RAID-homoglyph**：含 homoglyph/编码异常的子集，单独作为鲁棒性分析。

不要简单"筛掉"攻击样本，否则会削弱 benchmark 代表性。分层报告能既保留数据，又量化攻击类型的影响。

### 5.3 其他低成本补充

- 仅把 **Moderator / Judge** 换成 thinking，debater 保留 instant：成本比全换低，若病灶在早停/判案环节，可能以小代价解决。
- 对 RAID 按攻击类型进一步分层（paraphrase、homoglyph 等），定位 debate 的弱点谱。

## 6. 下一步建议

**优先跑 B（thinking 模型辩论）**：用 `gpt-5.1-thinking` 重跑 `test_raid` 的 SBD-v2-asym，看 fp 是否显著回落、accuracy 是否反超基线。

**随后做分层报告**：在现有 instant run 上按"含 homoglyph / 不含 homoglyph"拆分，出一个小表量化该攻击类型的影响。

如果 B 就能把 accuracy 拉回并反超，说明当前问题主要是模型能力问题；如果 B 也拉不回，就必须回头修改架构或早停逻辑。
