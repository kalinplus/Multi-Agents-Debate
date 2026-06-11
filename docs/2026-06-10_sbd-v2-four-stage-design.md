# SBD-v2: 四阶段对称辩论 + 动态提前终止

## Context

当前 MAD 框架已有标准模式和 SBD（对称辩论）模式，但方法偏简单（SBD 只有 Opening + Rebuttal + Judge，固定 3 次调用）。需要增加结构化程度以应对 reviewer 质疑，同时通过 moderator 动态终止控制开销。

新方法：4 阶段结构化对称辩论（Opening → Rebuttal → Free → Closing），前 3 阶段后 moderator 判断信息充足性，充足则提前结束，第 4 阶段后直接 Judge 裁决。

## 四阶段流程

每一阶段都是**对称**的：双方基于**已完成阶段的所有内容**独立发言，互不看到对方当轮发言。

```
Stage 1 — Opening
  Aff: 看到 source_text → aff_opening
  Neg: 看到 source_text → neg_opening
  → Moderator: 判断信息充足性 → sufficient? 结束

Stage 2 — Rebuttal
  Aff: 看到 opening → aff_rebuttal
  Neg: 看到 opening → neg_rebuttal
  → Moderator: 判断信息充足性 → sufficient? 结束

Stage 3 — Free
  Aff: 看到 opening+rebuttal → aff_free
  Neg: 看到 opening+rebuttal → neg_free
  → Moderator: 判断信息充足性 → sufficient? 结束

Stage 4 — Closing
  Aff: 看到 opening+rebuttal+free → aff_closing
  Neg: 看到 opening+rebuttal+free → neg_closing
  → Judge: 全部内容 → final verdict
```

## 调用次数

| 实际阶段数 | LLM 调用次数 |
|-----------|-------------|
| 1（Opening 后结束） | 3 (Aff+Neg+Mod) |
| 2 | 5 |
| 3 | 7 |
| 4（Closing + Judge） | 11 |

## Prompt 设计

- `player_meta_prompt` / `moderator_meta_prompt`：同现有 SBD
- `aff_opening_prompt` / `neg_opening_prompt`：同现有 SBD
- `stage_prompt`：Rebuttal/Free/Closing 共享模板（`##my_side##`, `##debate_history##`, `##stage_name##`, `##stage_instruction##`）
- `stage_instruction_*`：三个阶段的指令文本（rebuttal/free/closing）
- `moderator_sufficiency_prompt`：判断信息充足性 + verdict
- `judge_final_prompt`：看到全部阶段内容，最终裁决

## 改动文件

| 文件 | 操作 |
|------|------|
| `code/utils/config4detect_sbd_v2.json` | 新建 |
| `code/debate4detect.py` | 修改 |
| `scripts/debate4detect_sbd_v2.sh` | 新建 |

## Smoke Test 结果 (2026-06-10)

- 数据集: `test_m4`, 2 个样本 (1 human + 1 ai)
- 模型: `gpt-5.1`
- 结果: Accuracy 2/2 = 100%
- Moderator 在 Opening 后全部提前终止 (`stages_completed=1`, 仅 3 次 LLM 调用)
- 输出路径: `output/0610/sbd_v2/openai/gpt-5.1_test_m4_sbd_v2_round3/20260610_224039/`

## 下一步

1. **扩大测试样本**：跑 10-20 个样本，观察 `stages_completed` 分布。如果全部在 Stage 1 终止，说明 moderator prompt 偏松，需要提高门槛让部分 case 进入 Rebuttal/Free 阶段
2. **调节 moderator prompt**：目标是大多数 case 在 1-2 阶段结束，少数进入 3-4 阶段
3. **多数据集验证**：在 `test_raid`、`test_detectrl` 等数据集上测试准确率
