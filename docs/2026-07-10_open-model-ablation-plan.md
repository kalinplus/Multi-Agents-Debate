# 开源 / 国产模型消融实验方案 (2026-07-10)

## 1. 背景与目标

主线 AHA（Audit-SBD）的全部结果基于闭源模型（`gpt-5.1-instant` 为主），已有模型消融（`docs/_main-experiment-results.md` §3）只覆盖「闭源强→弱」梯度。本消融补两件事：

1. **泛化性**：审计框架（Initial Judge → Challenger → Defender → Auditor）换到开源/国产模型后，4 步审计的增益是否还在、还是反而有害。
2. **复现性**：闭源 API 会漂移，国产 API + 开源权重更可固化。

## 2. 选型

**主轴：阿里百炼（DashScope MaaS）Qwen3.5 MoE 三档**，构成「激活参数」梯度：

| 模型 | 激活参数 | 定位 |
|---|---|---|
| `qwen3.5-35b-a3b` | ~3B | 效果≈27B dense，梯度下限 |
| `qwen3.5-122b-a10b` | ~10B | 梯度中段 |
| `qwen3.5-397b-a17b` | ~17B | 旗舰，梯度上限 |

**参照**：`deepseek-v4-flash` / `-pro`（国产主流大模型，走现有网关）、`openai/gpt-5.1-instant`（闭源锚点，已有 M4 结果 AHA 86.33 / LLM-judge 80.67）。

## 3. 实验设置

- **全角色同模型整体替换**：Judge / Challenger / Defender / Auditor 均用同一被测模型——回答「整个方法换到该模型上是否 work」。
- **每模型双线**：LLM-judge（单次）= baseline；AHA（全角色同模型）= 完整方法；**差值 = 审计增益**。只报 AHA 绝对分数无法判断框架价值。
- **展示数据集 = M4 only**。可自行挑组合跑 RAID 作 sanity check，不进展示表。
- **样本量**：先小样本（如 5/类）看方向，再上 300 对齐主线口径。

## 4. 接入（百炼 + Qwen thinking 坑）

- **endpoint**：`https://llm-rpo27m07f09ge0p7.cn-beijing.maas.aliyuncs.com/compatible-mode/v1`（DashScope MaaS compatible-mode，带 workspace id）。`.env` 用 `DASHSCOPE_API_KEY` / `DASHSCOPE_BASE_URL`。
- **Qwen 默认 thinking 坑**：Qwen3.5-MoE 默认 thinking 开启，输出落 `message.reasoning_content`、`content` 为空，且 thinking 耗尽 max_tokens 致 AHA 每步空响应 + 超时。**必须传 `enable_thinking=False`**（百炼兼容端点认此参数），关后 content 直接是干净 JSON。
- **`code/utils/agent.py` 改动**：
  - `support_models` 加 3 个 MoE id；
  - `query()` 加 `is_open_model`（`qwen3.5-` 前缀）分支走标准 chat-completion（不传 `max_completion_tokens` / OpenAI 风格 `reasoning`），并传 `enable_thinking=False`；闭源逻辑包进 `else` 不变；
  - `ask()` 对开源模型 cap `max_tokens=4096`（避免 provider 默认上限过大、弱模型生成超长）。
- **路径 sanitize**：model id 若含 `/`，在输出路径构造处替换为 `_`（`debate4detect.py:965`、`baselines/llm_detector/detector.py:544`）。
- 脚本 `case` 按 `qwen3.5-*` 路由到 `DASHSCOPE_*`，其余走 `OPENAI_*`。

## 5. 实测（2026-07-10 smoke）

百炼延迟稳定（0.4–1.0s/调用）。三模型连通 + thinking 关闭 + content 干净 JSON 均正常；`qwen3.5-122b-a10b` M4 N=1 双线 Acc 1.0（AHA 4 步全通、verdict 正确）。

> 早先尝试硅基流动 dense 模型（Qwen3.5-4B/9B/27B），因延迟极不稳（p90 卡 ~10 分钟）弃用，改百炼 MoE。

## 6. 执行与预期

`scripts/debate4detect_open_ablation.sh`：顶部 `MODELS`（3 个 MoE）、`LINES=(judge aha)`、`DATASETS=(test_m4)`、`MAX_SAMPLES`（-1 全量 / 正数每类上限）。`bash scripts/debate4detect_open_ablation.sh`。

**关键观察**：审计增益随模型增强；关注弱档（`35b-a3b`）增益是否仍为正——若翻负即框架的可迁移性边界，是本消融最有价值的发现。
