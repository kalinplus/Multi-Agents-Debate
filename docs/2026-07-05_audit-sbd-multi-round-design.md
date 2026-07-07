# Audit-SBD Multi-Round Challenge-Defense Design

Date: 2026-07-05

## Overview

扩展 Audit-SBD 支持 N 轮 Challenger-Defender 交互（通过 `--cd-rounds` 参数控制，默认 1）。研究目标：观察增加辩论轮次对检测结果的影响。

## Pipeline

```
Initial Judge → [Challenger → Defender] × N → Auditor
```

- `--cd-rounds 1`（默认）：与原单轮行为完全一致
- `--cd-rounds 2`：Challenge1 → Defense1 → Challenge2 → Defense2 → Audit

## Cross-Round Context Mechanism

每个角色（Challenger / Defender）在多轮中复用**同一个 `DebatePlayer` 实例**。`Agent` 基类维护 `memory_lst`（消息列表），所有历史消息自动累积。

**同角色跨轮上下文（自动）**：Agent 的 `memory_lst` 在轮次间持续累积，`ask()` 每次发送完整历史给 API。例如 Challenger 在 Round 2 的 `ask()` 会包含 Round 1 的 user/assistant 消息对。

**跨角色上下文（手动注入）**：不同角色的 Agent 实例各自独立，`memory_lst` 互不可见。通过 prompt 模板的 `##variable##` 占位符注入对方角色的最新回复：
- Round 2 的 Challenger 模板（`challenger_prompt_r2`）注入 `##defense##` / `##defender_qualified##` / `##defender_revised_verdict##`
- Round 2 的 Defender 模板（`defender_prompt_r2`）注入同 Round 1 相同的 `##challenge##` 等占位符

**Auditor 的多轮上下文**：Auditor 只调用一次（在所有 Challenger-Defender 轮次结束后），通过 `##rounds_history##` 占位符接收所有轮次的格式化摘要。该摘要由 `_format_cd_round()` 生成，内容是 `extract_json()` 解析后的**结构化字段值**（`challenge`、`target_verdict`、`confidence`、`defense`、`qualified`、`revised_verdict`），而非 LLM 的完整原始回复。未被 JSON 结构覆盖的内容（如额外 reasoning）不包含在内。这与单轮 Auditor 模板只传解析后字段的设计保持一致。

## Prompt Templates

| Key | Used When |
|-----|-----------|
| `challenger_prompt` / `defender_prompt` | Round 1 |
| `challenger_prompt_r2` / `defender_prompt_r2` | Round 2+（r2 模板含上一轮 defense 上下文） |
| `auditor_prompt` / `auditor_prompt_no_defender` | 单轮审计 |
| `auditor_prompt_r2` / `auditor_prompt_no_defender_r2` | 多轮审计（使用 `##rounds_history##`） |

## Backward Compatibility

- `--cd-rounds` 默认 1，不传参数时走原有单轮代码路径，行为完全不变
- `save_file` 标量字段（challenge, defense 等）存最新轮，replay 等工具无需改动
- `save_file["rounds_history"]` 和 `save_file["cd_rounds"]` 仅在多轮时写入
