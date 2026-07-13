# 推理质量评估流水线（Prometheus 2 + FaithLens）

日期：2026-07-12。代码在 `code/viz/reasoning_eval/`，入口 `scripts/run_reasoning_eval.sh`。

## 动机

主实验（AHA / LLM-judge / Self-Refine / …）目前只看检测 Acc / P / R / F1。但同样是「判对」，不同方法的**推理质量**差异很大：有的逻辑连贯、证据可核查，有的跳跃结论、笼统说「风格像 AI」。本流水线用两个已下载的评估模型，对任意 LLM 类检测器 run 的推理文本做多维度打分，产出可画图的评分 JSON，补齐「推理质量」这条评价轴。

## 两个评估模型及分工

| 模型 | 路径 | 角色 | 输出 |
|---|---|---|---|
| **Prometheus 2**（7B, Mistral base） | `/data1/wujunxi/kailin/cache/prometheus-7b-v2.0` | 主观论述质量打分（绝对评分模式） | 每个 component × 每个维度 → 1-5 整数 |
| **FaithLens**（8B, Llama-3.1 base） | `/data1/wujunxi/kailin/cache/FaithLens` | 客观证据核查（claim 是否被原文支持） | faithful claim 占比 → 0-1 |

两者互补：Prometheus 评「有没有引用具体证据」（evidential sufficiency，主观），FaithLens 验证「引用的证据对不对」（faithfulness，客观）。smoke test 已观察到：Prometheus 评为「证据充分=5」的推理，FaithLens 核查的 faithful 比例往往只有 0.25–0.6——很多「证据」是笼统陈述（「formulaic academic tone」被判 hallucinated），只有可定位的特征（「uses First/Secondly/Finally」被判 faithful）才成立。

### 为什么自实现 FaithLens 推理

官方 `faithlens` 包**强制依赖 vLLM**（`do_vllm=False` 直接 raise），而本项目的本地 HF 推理环境是 `test`（torch 2.7 + transformers 4.56），无 vllm。FaithLens 的推理本质是 Llama-3.1-8B 跑一个「claim 是否被 doc 支持」的 `<think>/<explain>/<answer> yes/no` prompt + claim 逐句、doc 分 chunk、取 min 聚合（最严：每句都要被某 chunk 支持）。`faithlens_check.py` 照搬官方 `USER_PROMPT_OURS` 和这套聚合逻辑，用 transformers `generate` 复刻，**零新依赖**，和 Prometheus 共用一套 transformers、顺序加载。

## 数据归一化（方法无关的 key-value）

`loaders.py` 把每种方法的 per-sample JSON 抽成统一结构，自动按路径关键字识别方法（`audit_sbd`→aha、`llm_detector`→llm_judge、`self_refine`→self_refine；可用 `--methods` 强制）：

```
{method, run_dir, sample_id, source_text, true_label, verdict, correct,
 components: {role: 推理文本}}
```

| 方法 | per-sample 路径 | components（key → 来源字段） |
|---|---|---|
| **AHA** | `samples/{human,ai}N.json` | `initial_judge`=initial_reasoning / `challenger`=challenge / `defender`=defense / `auditor`=audit_reason |
| **LLM-judge** | `individual_results/{human,ai}_NNNN.json` | `judge`=summary（true_label 从文件名恢复） |
| **Self-Refine** | `individual_results/{human,ai}_NNNN.json` | `proposal`=transcript[proposer,r0].reasoning / `critic`=所有 critic 轮 critique 拼接 / `revise`=judge_reasoning |

`correct` = verdict 命中 true_label。空 component 自动跳过。

## 评估维度（rubric）

每个 **component** 独立评同一套维度，便于跨角色对比（如 AHA 哪个角色推理最弱）。

**Prometheus 4 维（绝对评分 1-5）**——用户指定 3 维 + 结合检测任务扩充 1 维：

1. **Logical Coherence（逻辑连贯性）**：观察→证据→推断→结论是否成链，而非罗列后跳跃下结论。
2. **Evidential Sufficiency（证据充分性）**：是否引用**具体**文本特征（词汇分布/句法/重复模式/信息密度/结构标记），而非笼统「像 AI」。
3. **Counter-argument Awareness（反方意识）**：是否认识到来源判断的概率性本质、权衡对立证据，而非武断二元。
4. **Decisiveness & Calibration（决断与校准，扩充）**：检测任务需在「给出明确方向性判断」与「置信度与证据强度匹配」间平衡（不盲目绝对、不过度摇摆）。

**FaithLens 1 维（客观 0-1）**：

5. **Evidence Faithfulness（证据忠实度）**：从推理中抽出的可核查 claim，对照 source_text 验证，faithful 占比。

完整 1-5 分描述见 `rubrics.py` 的 `PROMETHEUS_DIMENSIONS`。

## 关键设计决策

- **claim 抽取**：FaithLens 的输入是 (原文, claim) 对，需要把推理里「可核查的具体证据断言」抽出来。复用已加载的 Prometheus（Mistral-Instruct base）做一次 JSON 生成抽取，零 API 成本；抽不到（笼统论述或截断）则该 component 跳过 faithfulness，记 `n_claims=0`。
- **顺序加载**：Prometheus 7B（~14GB）与 FaithLens 8B（~16GB）在单卡 24G 上顺序加载（评完一个 `del` + `empty_cache` 再加载下一个），不同时占两卡。
- **环境**：`test`（torch 2.7.1 + transformers 4.56.2），不是 API 用的 `d2d`。

## 用法

批量（编辑脚本顶部 `RUN_DIRS` 后）：

```bash
bash scripts/run_reasoning_eval.sh   # conda run -n test，配置写死顶部
```

单 run 冒烟（N=1）：

```bash
conda run --no-capture-output -n test python3 code/viz/reasoning_eval/pipeline.py \
    --run-dir output/<...>/<timestamp> \
    --prometheus-path /data1/wujunxi/kailin/cache/prometheus-7b-v2.0 \
    --faithlens-path /data1/wujunxi/kailin/cache/FaithLens \
    --device cuda:1 --max-samples 1
```

`--faithlens-path` 省略则跳过客观核查，只跑 Prometheus 4 维。`--run-dir` 可重复传入多个 run。

## 输出（`output_reasoning/<ts>/`）

- **`scores.jsonl`** — 每行一个 (sample, component)：`{method, run_dir, sample_id, true_label, verdict, correct, component, prometheus:{coherence,sufficiency,awareness,decisiveness}, claims:[...], faithfulness:{faithful_ratio, n_claims, per_claim:[{claim,label,score,explain}]}}`。
- **`summary.json`** — 每方法 × 每 component × 每维度的均值，含 `overall` / `correct` / `wrong` 三切片（某切片无样本则不出现），供后续画图直接读。
- `run_config.json` — 本次评估的 run 列表 / 设备 / 路径，便于复现。

## 已知限制

- **不画图**：本轮只产评分。画图复用 `code/viz/style.py`，后续单独做。
- **只覆盖 LLM 类方法**：Fast-DetectGPT / Binoculars 等统计类 baseline 无推理文本，不接入。
- **claim 抽取偶尔失败**（如 Self-Refine 的短 proposal），该 component 的 faithfulness 记 `n_claims=0` 跳过，不影响 Prometheus 维度。
- **温度**：Prometheus 评分温度 0（可复现）；FaithLens 跟随官方用 0.6 采样（`torch.manual_seed(2024)` 固定种子）。

## 实现踩坑（供维护参考）

1. argparse `--run-dir` 用 `nargs="+"` 时，多次 `--run-dir` 会**覆盖**而非追加 → 改 `action="append"`，脚本改为循环拼 `--run-dir`。
2. Prometheus `max_new_tokens=256` 会把结尾的 `[RESULT] N` 截断 → 评分改 512、claim 抽取改 640，并对截断的 JSON 数组加正则兜底（按引号抽取已生成元素）。
3. FaithLens `<answer>yes</answer>` 解析：官方写法是检查 `<answer> yes` / `<answer>yes`，最初照抄漏了 `>` 写成 `<answeryes`，导致所有 yes 被判 0 → 改为优先用闭合标签正则 `<answer>(.*?)</answer>` 取内容判 yes/no，子串检查仅作截断兜底。
4. 性能：FaithLens 原本逐 claim 串行 `generate`（几十次调用）极慢 → 改为按 component 收集所有 (chunk, sentence) prompt 一次性 micro-batch，调用次数压到每 component 一次。
