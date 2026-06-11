# SBD-v2 非对称辩论模式实现方案

## Context

SBD-v2 当前实现了 4 阶段**对称**辩论（Opening → Rebuttal → Free → Closing），每阶段双方看到相同的 `debate_history`，互看不到当轮发言。问题：缺乏真正对抗交锋，双方"各说各话"。

目标：实现非对称模式，让后发者看到先发者当轮发言，实现真正的交叉质证。保持 4 阶段结构 + 动态早停不变。

## 核心设计：非对称信息模型

```
Stage 1 — Opening (保持对称):
  Aff: source_text → aff_opening
  Neg: source_text → neg_opening  (互不可见)
  → Moderator check

Stage 2+ — Rebuttal/Free/Closing (非对称):
  先发方: debate_history(已完成阶段) → first_response
  后发方: debate_history + 先发方当轮发言 → second_response
  → Moderator check
```

## 设计决策

1. **发言顺序**: 默认 Aff 先发，通过 `--asym-swap` 参数可反转为 Neg 先发（用于量化位置偏差）
2. **Config**: 新建独立 `config4detect_sbd_v2_asym.json`，与对称配置隔离
3. **Opening**: 保持对称（双方互不可见，独立分析）

## 改动文件清单

| 文件 | 操作 | 说明 |
|------|------|------|
| `code/debate4detect.py` | 修改 | 新增 `_run_asymmetric_stage()`、`run_sbd_v2_asym()`、CLI 参数和调度逻辑 |
| `code/utils/config4detect_sbd_v2_asym.json` | 新建 | 基于 sbd_v2 配置，新增 `stage_prompt_asym` 模板 |
| `scripts/debate4detect_sbd_v2_asym.sh` | 新建 | 非对称模式 shell 入口 |

## 具体改动

### 1. `code/utils/config4detect_sbd_v2_asym.json`（新建）

基于 `config4detect_sbd_v2.json`，唯一新增：

```json
"stage_prompt_asym": "You are ##my_side## in this debate.\n\n##debate_history##\n\n##opponent_current_response##\n\nThis is the ##stage_name## stage. ##stage_instruction##"
```

- `stage_prompt`: 先发方使用（与对称模式相同，无 `##opponent_current_response##`）
- `stage_prompt_asym`: 后发方使用，在 debate_history 和 stage_instruction 之间插入对手当轮发言
- 其余 prompt（opening、moderator、judge）完全复用 sbd_v2

### 2. `code/debate4detect.py`（修改）

#### 2a. 构造函数 — 新增参数

```python
def __init__(self, ..., sbd_v2_asym_mode: bool = False, asym_swap_order: bool = False):
    self.sbd_v2_asym_mode = sbd_v2_asym_mode
    self.asym_swap_order = asym_swap_order
```

#### 2b. `__init__` 初始化分支（~line 102）

```python
if self.sbd_v2_asym_mode or self.sbd_v2_mode:
    self.init_agents_sbd_v2()  # Opening 相同，共用
```

#### 2c. 新增 `_run_asymmetric_stage(stage_name)` 方法

核心逻辑：
1. 根据 `self.asym_swap_order` 决定先发方/后发方
2. 先发方看到 `debate_history`（已完成阶段），用 `stage_prompt` 生成发言
3. 后发方看到 `debate_history` + `##opponent_current_response##`（先发方当轮发言），用 `stage_prompt_asym` 生成发言
4. 双方发言完成后，统一 append 到 `stage_history`（`aff_text`/`neg_text` 按 role 而非发言顺序存储，确保 `_build_debate_history()` 兼容）

#### 2d. 新增 `run_sbd_v2_asym()` 方法

与 `run_sbd_v2()` 结构完全一致，唯一区别：stage 2-4 调用 `_run_asymmetric_stage()` 而非 `_run_symmetric_stage()`。Moderator check 和 Judge 逻辑完全复用。

#### 2e. CLI 参数（`parse_args()`）

```python
parser.add_argument("--sbd-v2-asym", action="store_true")
parser.add_argument("--asym-swap", action="store_true")
```

#### 2f. `__main__` 调度

- Config 加载: `args.sbd_v2_asym` → `config4detect_sbd_v2_asym.json`
- 输出目录: `method_name = "sbd_v2_asym"`, `mode_suffix = "_sbd_v2_asym"`
- DetectionDebate 实例化: 传入 `sbd_v2_asym_mode` 和 `asym_swap_order`
- Run 调度: `args.sbd_v2_asym` → `debate.run_sbd_v2_asym()`

### 3. `scripts/debate4detect_sbd_v2_asym.sh`（新建）

基于 `scripts/debate4detect.sh`，关键差异：
- `--sbd-v2-asym` 参数
- 可选 `--asym-swap` 参数
- MODEL 默认值、DATASETS 配置

## 验证计划

1. **Smoke test**: test_m4, 2 samples, `--sbd-v2-asym` → 检查输出目录、sample JSON 中后发方 prompt 含 `opponent_current_response`、stage_history 正确
2. **Swap test**: `--sbd-v2-asym --asym-swap` → 检查发言顺序反转
3. **对比实验**: 同数据集同模型分别跑 symmetric 和 asymmetric，对比 acc/f1 和 stages_completed 分布
