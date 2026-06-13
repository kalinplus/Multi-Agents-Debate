# SBD V2 Pipeline Implementation (2026-06-13)

## 1. 改动目标

根据 `docs/2026-06-13_sbd-v2-analysis-and-pipeline-redesign.md` 的分析结论，对 SBD V2 的 pipeline 进行简化：

- 移除 Closing stage（数据分析显示 93% 为纯重复）
- 移除 Rebuttal/Free 后的 Moderator 检查（每次只省 1 个 call，ROI 低）
- 移除 Moderator 提前终止时的 `_moderator_analyze` 额外调用
- Judge 始终给出最终 verdict
- 仅保留 Opening 后的 Moderator sufficiency 检查，用于决定是否需要 Rebuttal + Free
- 新增 `--mod-unified` CLI 选项，控制 Moderator 在 sufficient 时是否直接给出 verdict

## 2. 当前 Pipeline

### 2.1 Split 模式（默认，推荐）

```
Opening ──▶ Moderator(sufficient?)
              │
              ├─ Yes ──▶ Judge(final verdict)              [4 calls]
              │
              └─ No  ──▶ Rebuttal ──▶ Free ──▶ Judge       [8 calls]
                          (sym/asym)
```

- Moderator 只判断 `sufficient`，不决定最终 verdict
- Judge 始终运行，其 verdict 为最终结果
- 当 Opening 已足够清晰时，走 early path，省 3 个 call

### 2.2 Unified 模式（`--mod-unified`）

```
Opening ──▶ Moderator(sufficient? + verdict)
              │
              ├─ Yes ──▶ use Moderator verdict directly     [3 calls]
              │
              └─ No  ──▶ Rebuttal ──▶ Free ──▶ Judge       [8 calls]
```

- Moderator 在返回 `sufficient=true` 时同时给出 `verdict`、`confidence`、`reason`
- 直接采用 Moderator 的输出作为最终结果，不再调用 Judge
- 不充分的样本仍走 Rebuttal → Free → Judge

### 2.3 旧 Pipeline（0610 dynamic） vs 新 Pipeline

| 维度 | 旧 4-stage dynamic | 新 3-stage split | 新 3-stage unified |
|---|---|---|---|
| Stages | Opening → Rebuttal → Free → Closing | Opening → Rebuttal → Free | Opening → Rebuttal → Free |
| Moderator 检查 | Opening / Rebuttal / Free 后 | 仅 Opening 后 | 仅 Opening 后 |
| sufficient 时 verdict | Moderator | Judge | Moderator |
| `_moderator_analyze` | 调用 | 不调用 | 不调用 |
| Full path calls | 9 | 8 | 7 |
| Early path calls | 4 | 4 | 3 |

## 3. 代码改动汇总

仅修改 `code/debate4detect.py`。

### 3.1 `DetectionDebate.__init__()`

新增参数与属性：

```python
def __init__(self,
        ...,
        asym_swap_order: bool = False,
        mod_unified: bool = False
    ) -> None:
    ...
    self.asym_swap_order = asym_swap_order
    self.mod_unified = mod_unified
```

### 3.2 `parse_args()`

新增命令行参数：

```python
parser.add_argument("--mod-unified", action="store_true", default=False,
    help="Unified moderator: returns verdict directly when sufficient (no Judge)")
```

### 3.3 `__main__` 传参

```python
debate = DetectionDebate(..., mod_unified=args.mod_unified)
```

### 3.4 新增 `_judge_final()` 方法

提取 Judge 逻辑为公共方法，被 `run_sbd_v2()` 和 `run_sbd_v2_asym()` 复用：

```python
def _judge_final(self):
    """Judge reviews debate history and gives final verdict."""
    print(f"===== SBD-v2 Judge Final Verdict =====\n")
    judge_player = DebatePlayer(...)
    judge_player.set_meta_prompt(self.save_file['moderator_meta_prompt'])

    debate_history = self._build_debate_history()
    judge_prompt = self.save_file['judge_final_prompt'] \
        .replace('##debate_history##', debate_history)
    judge_player.add_event(judge_prompt)
    ans = judge_player.ask()
    judge_player.add_memory(ans)

    ans = extract_json(ans)
    if ans is not None and ans.get("verdict", ""):
        self.save_file['success'] = True
        self.save_file.update(ans)
    self.players.append(judge_player)
```

### 3.5 `run_sbd_v2()` 简化

- `STAGES` 从 `["rebuttal", "free", "closing"]` 改为 `["rebuttal", "free"]`
- 移除 Rebuttal/Free 后的 moderator check
- 移除 `_moderator_analyze()` 调用
- sufficient 分支根据 `self.mod_unified` 选择路径：
  - `mod_unified=True`：直接用 Moderator verdict
  - `mod_unified=False`：调用 `_judge_final()`

### 3.6 `run_sbd_v2_asym()` 简化

与 `run_sbd_v2()` 完全同理，仅将 symmetric stage 替换为 asymmetric stage。

### 3.7 `STAGE_GUIDANCE` 精简

仅保留 Opening guidance：

```python
STAGE_GUIDANCE = {
    "Opening": (
        "Only the opening statements have been presented. "
        "Judge as sufficient if one side presents clearly stronger and more convincing arguments."
    ),
}
```

### 3.8 `_moderator_analyze()`

方法保留但不再被调用，仅作为兼容/备用。

## 4. CLI 使用方式

```bash
# Split 模式（默认）
conda run -n d2d python code/debate4detect.py \
    -d test_m4 \
    -o output/ \
    -n 50 \
    -m openai/gpt-5.1-instant \
    -k $OPENAI_API_KEY \
    --sbd-v2

# Unified 模式
conda run -n d2d python code/debate4detect.py \
    -d test_m4 \
    -o output/ \
    -n 50 \
    -m openai/gpt-5.1-instant \
    -k $OPENAI_API_KEY \
    --sbd-v2 \
    --mod-unified

# Asymmetric 模式（默认 split）
conda run -n d2d python code/debate4detect.py \
    -d test_m4 \
    -n 50 \
    -m openai/gpt-5.1-instant \
    -k $OPENAI_API_KEY \
    --sbd-v2-asym

# Asymmetric + unified
conda run -n d2d python code/debate4detect.py \
    -d test_m4 \
    -n 50 \
    -m openai/gpt-5.1-instant \
    -k $OPENAI_API_KEY \
    --sbd-v2-asym \
    --mod-unified
```

## 5. 输出字段说明

### 5.1 样本 JSON 关键字段

| 字段 | 含义 |
|---|---|
| `source_text` | 待检测文本 |
| `true_label` | 真实标签（`human` / `ai`） |
| `verdict` | 最终裁决（`AI_GENERATED` / `HUMAN_WRITTEN` / `""`） |
| `confidence` | 置信度 0.0-1.0 |
| `Reason` | 裁决理由 |
| `stages_completed` | 完成 stage 数（1 或 3） |
| `success` | 是否成功得到 verdict |
| `players` | 各 agent 的完整 memory |

### 5.2 不同模式下的行为

**Split 模式且 stages_completed=1**：
- `verdict` / `confidence` / `Reason` 来自 Judge
- Moderator 的 `sufficient` 只决定走哪条路径

**Unified 模式且 stages_completed=1**：
- `verdict` / `confidence` / `Reason` 来自 Moderator
- 不调用 Judge，少 1 个 API call

**任何模式且 stages_completed=3**：
- `verdict` / `confidence` / `Reason` 来自 Judge
- 无论 `mod_unified` 是什么，只要 insufficient 就走完整 Rebuttal → Free → Judge

## 6. 后续可做的消融实验

1. **Split vs Unified**：在同样的 50 样本上对比 accuracy/F1 和 API call 数
2. **Opening check 有无**：对比始终走 Rebuttal → Free → Judge（always 8 calls）与当前 early-stop 设计
3. **Free stage 有无**：对比 Rebuttal → Judge（5 calls）与 Rebuttal → Free → Judge（8 calls）
4. **Asym vs Sym**：在新 pipeline 下重新评估 asym 的优势

## 7. 未改动文件

- `code/utils/config4detect_sbd_v2.json`
- `code/utils/config4detect_sbd_v2_asym.json`
- `scripts/debate4detect_sbd_v2.sh`
- `scripts/debate4detect_sbd_v2_asym.sh`

现有 prompt 兼容新逻辑，`judge_final_prompt` 的 `##debate_history##` 同时兼容 partial history（early path）和 full history（full path）。
