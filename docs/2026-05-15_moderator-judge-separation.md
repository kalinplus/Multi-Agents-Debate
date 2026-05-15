# Moderator-Judge 职责分离设计

## 背景

### 问题：最后发言方偏差
Swap stance 实验表明，调换 Affirmative/Negative 立场后，结果显著偏向最后发言方：

| 配置 | RAID accuracy | M4 accuracy |
|------|:---:|:---:|
| 正常（Aff=AI, Neg=Human） | 89% | 86% |
| Swapped（Aff=Human, Neg=AI） | 66% | 73% |

### 原因分析
当前流程中，出 verdict 有两条路径，**不对等**：

1. **Moderator 提前终止**（多数情况）：看完双方论点 → 直接给 verdict，受最后发言方影响
2. **Judge 兜底**（少数情况）：先总结双方论点 → 再给 verdict，多了一步"总结"削弱了最后发言影响

## 新设计

将 Moderator 的"评估 + 给 verdict"拆分为"评估 + 总结"，verdict 始终由 Judge 给出：

- **Moderator**：判断信息是否充分 + 总结双方论点（一次调用完成），不再给 verdict。Moderator 能看到的内容与旧版一致：meta_prompt（含 source_text）+ 所有轮次的 aff/neg 论点（通过 memory 累积）。
- **Judge**：基于 Moderator 的总结 + 最新一轮双方论点 + source_text，给出最终 verdict（一次调用）

### Judge 的输入设计

Judge 是新建的 agent，没有历史 memory。它需要足够的信息做独立判断：

| 输入 | 来源 | 作用 |
|------|------|------|
| Moderator 总结 | `mod_ans["Summary"]` | 了解辩论全貌和演进 |
| 最新一轮 Aff 论点 | `affirmative.memory_lst[-1]` | 直接评估论据质量 |
| 最新一轮 Neg 论点 | `negative.memory_lst[-1]` | 直接评估论据质量 |
| source_text | meta_prompt | 验证论点是否准确 |

### 旧版 `memory_lst[2]` bug 备注

当前兜底 Judge 固定取 `affirmative.memory_lst[2]`（第一轮论点），因为 memory 结构是 `[0] system, [1] user(prompt), [2] assistant(第一轮回复), [3] user(rebuttal), [4] assistant(第二轮回复), ...]`，所以 `[2]` 永远是第一轮。快速修复可用 `[-1]` 取最新一轮，但新设计中 Judge 的输入方式会整体重构，该 bug 自然消除。

### 新流程

```
Round 1: Aff 发言 → Neg 发言 → Moderator（评估充分性 + 总结）
    ↓
  充分？
  ├── Yes → Judge verdict（结束）
  └── No  → 继续下一轮
        Round 2: Aff 反驳 → Neg 反驳 → Moderator（评估充分性 + 总结）
            ↓
          充分？
          ├── Yes → Judge verdict（结束）
          └── No → 继续下一轮 ...
              ...
              max_round 达到 → Judge verdict（结束）
```

所有 verdict 统一来自 Judge，且 Judge 只做一步（给 verdict），Moderator 的总结作为 Judge 的输入。

## 实现计划

### 1. 修改 `code/utils/config4detect.json`（以及 `config4detect_swapped.json`）

#### 1a. `moderator_prompt` — 改为信息充分性判断 + 总结

**当前输出格式**：
```json
{
  "Whether there is a preference": "Yes or No",
  "Supported Side": "Affirmative or Negative",
  "Reason": "",
  "verdict": "AI_GENERATED or HUMAN_WRITTEN"
}
```

**改为**：
```json
{
  "sufficient": "Yes or No",
  "Summary": "Summary of both sides' key arguments",
  "Reason": "Why sufficient or not"
}
```

Prompt 核心引导：
- 评估双方论点是否已经充分展开
- 是否有足够信息做出判断
- 继续辩论是否可能产生较多有价值的新论点
- 同时总结双方的关键论点
- 不需要判断谁更有说服力，不需要给出 verdict

#### 1b. `judge_prompt_last1` — 不再需要，可删除或保留不动

Moderator 已承担总结职责，Judge 不再需要自己总结。

#### 1c. `judge_prompt_last2` — 改为基于 Moderator 总结 + 最新论点给 verdict

需要新增 `##mod_summary##`、`##aff_ans##`、`##neg_ans##` 占位符：
```
The Moderator has summarized the debate as follows:
##mod_summary##

Here are the latest arguments from each side:

<affirmative_argument>
##aff_ans##
</affirmative_argument>

<negative_argument>
##neg_ans##
</negative_argument>

Based on the above summary and the latest arguments, make your final verdict on whether the following text is AI-generated or human-written:

<source_text>
##source_text##
</source_text>

Please output in JSON: {"verdict": "...", "confidence": 0.0-1.0, "Reason": "..."}
```

### 2. 修改 `code/debate4detect.py`

#### 2a. `init_agents()` (line 129-146)

Moderator 返回格式从 `{..., "verdict": "..."}` 改为 `{"sufficient": "Yes/No", "Summary": "...", "Reason": "..."}`。解析逻辑不变（eval）。

#### 2b. `run()` (line 163-204) — 核心改动

**当前**：
```python
# 循环条件：verdict 非空则 break
if self.mod_ans["verdict"] != '':
    break
...
# 循环后：verdict 非空则取 Moderator verdict，否则 Judge 兜底
if self.mod_ans["verdict"] != '':
    self.save_file.update(self.mod_ans)
    self.save_file['success'] = True
else:
    judge_player = ...
    aff_ans = self.affirmative.memory_lst[2]['content']  # bug: 固定取第一轮
    neg_ans = self.negative.memory_lst[2]['content']
    # judge_prompt_last1 + judge_prompt_last2（两次调用）
```

**改为**：
```python
# 循环条件：信息充分则 break
if self.mod_ans["sufficient"] == "Yes":
    break
...
# 循环后：统一走 Judge（无论 sufficient 还是 max_round）
judge_player = DebatePlayer(...)
judge_player.set_meta_prompt(self.save_file['moderator_meta_prompt'])
# 一次调用：基于 Moderator 总结 + 最新一轮论点给 verdict
latest_aff = self.affirmative.memory_lst[-1]['content']
latest_neg = self.negative.memory_lst[-1]['content']
judge_player.add_event(
    self.save_file['judge_prompt_last2']
    .replace('##mod_summary##', self.mod_ans["Summary"])
    .replace('##aff_ans##', latest_aff)
    .replace('##neg_ans##', latest_neg)
)
ans = judge_player.ask()
ans = eval(ans)
self.save_file.update(ans)
```

#### 2c. 删除旧的 Judge 两步调用逻辑

不再需要 judge_prompt_last1，不再需要分别取 aff/neg 的论点索引。`memory_lst[2]` 的硬编码 bug 随之消除。

### 3. 不需要改动的部分

- `debate_prompt`：不变
- `affirmative_prompt` / `negative_prompt`：不变
- `player_meta_prompt` / `moderator_meta_prompt`：不变
- `base_prompt`：不变
- 数据加载、输出、metrics 等外围代码：不变

## 改动范围总结

| 文件 | 改动 |
|------|------|
| `code/utils/config4detect.json` | `moderator_prompt` 重写；`judge_prompt_last2` 新增 `##mod_summary##`、`##aff_ans##`、`##neg_ans##` |
| `code/utils/config4detect_swapped.json` | 同上 |
| `code/debate4detect.py` | `run()` 循环条件改为 sufficient；结束逻辑统一为 Judge 一次调用；删除 Judge 两步兜底逻辑 |
