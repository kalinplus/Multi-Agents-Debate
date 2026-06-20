# Baseline 接入与统一评测设计 (2026-06-20)

把已有的外部 baseline 接入本仓库评测体系，用于和 Audit-SBD / SBD 系列主方法做公平对比。
核心原则：**所有 baseline 已在外部 sibling 仓库实现，不从零实现**；每个外部仓库只产出统一 schema 的原始分数 JSON，最终指标在本仓库集中计算。

## 0. 目标与范围

- 各外部 baseline 仓库**开新分支打补丁**：改数据接入 + 改输出，不移植代码进本仓库。
- 各仓库只 dump **统一 schema 的 raw-score JSON**；AUROC / F1 等指标**不在各仓库算**，统一在本仓库算。
- 阈值调优（clean 集 + 固定阈值）**本期不做**，但评测脚本的 `F1@固定阈值` 列保留占位。

### Baseline 清单

| 类别 | 方法 | 代码位置 | 备注 |
|---|---|---|---|
| training-free | Fast-DetectGPT | 本仓库 `code/baselines/fast/`（已适配） | 已在主表，口径参照；按 §4.5 不动 |
| training-free | Fast-DetectGPT (LAPD) | `LAPD/method/baselines/fast_detect_gpt.py` | 与其他 LAPD baseline 同分支统一 dump；method 名 `fast` |
| training-free | Binoculars | `LAPD/method/baselines/binoculars/` | 复用已缓存的 falcon-7b / falcon-7b-instruct |
| training-free | LASTDE | `LAPD/method/baselines/lastde/` | 本地方法 |
| training-free | DNA-DetectLLM | `LAPD/method/baselines/dna_detectllm/` | 本地方法 |
| training-based | Roberta | `LAPD/method/baselines/roberta.py` | 用公开/已有 checkpoint，logits→softmax |
| training-based | ImBD | `/data1/wujunxi/kailin/ImBD/` | 用 `models/` 训练好的 checkpoint |
| training-based | ReMoDetect | `/data1/wujunxi/kailin/ReMoDetect/` | 用 `trained/` checkpoint |

备选（时间够再加）：IRM (`irm.py`)、LAPD（LAPD仓库主方法）。

### Checkpoint 与运行入口（调查结果 2026-06-20）

| 方法 | 仓库 / git 状态 | checkpoint / 模型 | 原生运行入口 |
|---|---|---|---|
| fast_detect_gpt | LAPD `main` clean | scoring=falcon-7b-instruct + sampling=falcon-7b（已缓存） | `python run_baselines.py --method fast --data_source <s> --dataset <d>` |
| binoculars | LAPD `main` clean | observer=falcon-7b + performer=falcon-7b-instruct（已缓存） | `python run_baselines.py --method binoculars --data_source <s> --dataset <d>` |
| lastde | LAPD `main` clean | 参考+评分两个 falcon；依赖 `fastmde` | `python run_baselines.py --method lastde --embed_size 4 --epsilon 8 --tau_prime 15` |
| dna_detectllm | LAPD `main` clean | falcon-7b + falcon-7b-instruct | `python run_baselines.py --method dna_detectllm ...` |
| roberta | LAPD `main` clean | `roberta-base-openai-detector`（HF 下到 cache） | `python run_baselines.py --method roberta_base` |
| ImBD | ImBD `main` clean (+1) | base=`models/gpt-neo-2.7B/` + LoRA=`models/ImBD-inference/` | `python spo/evaluation.py --benchmark <b> --data_root /data1/wujunxi/kailin/data` |
| ReMoDetect | ReMoDetect `main` clean (+1) | `trained/trained_model/`（DeBERTa-v3-large reward model） | `python scripts/supervised.py --reward --model_name trained/trained_model --benchmark <b>` |

- 三个仓库当前都在 `main`、工作区 clean，可安全开新分支。
- 原生 benchmark map 现指向 `/data1/wujunxi/kailin/data/{M4,RAID,DetectRL,RealDet}`（full pool 1000）；需补 `test_xxx` → `data/Test/*` 子集（150）映射。
- 运行环境（conda，按方法分）：LAPD 的 fast/binoculars/lastde/dna/roberta 用 `test`；ImBD 用 `ImBD`；ReMoDetect 用 `ImBD`（不行试 `detect`）。
- 多数方法需**双卡**（observer+performer / 参考+评分 / base+LoRA 副本）。运行前先 `nvidia-smi` 看占用，用 `CUDA_VISIBLE_DEVICES` 暴露 **≥2 张空闲卡**，不要占用别人在用的。
- 依赖：ReMoDetect pin `transformers==4.28.1`、ImBD 需 `peft`/`trl==0.12.1`、lastde 需 `fastmde`，各自在对应环境里装好。

## 1. 数据接入约定

各外部仓库的补丁读本仓库 test 子集：

- 数据根：`/data1/wujunxi/kailin/data/Test/`
- 数据集 key：`test_m4` / `test_raid` / `test_detectrl_multillm` / `test_cred`（与主实验一致，各 150 human + 150 ai）。
- 文件 schema：`{"human_text": [...], "machine_text": [...]}`（见 `code/dataloader.py`）。
- **顺序约定**：human 段在前、ai 段在后，保持原顺序，保证 `id` 跨方法对齐。

补丁既可把本仓库 `code/dataloader.py` 拷过去用，也可直接读 JSON 文件，二选一，保证顺序一致即可。

## 2. 统一 raw-score JSON schema（各仓库产出）

每个 `(method, dataset)` 一次 run 产出一个文件。

路径：`/data1/wujunxi/kailin/Multi-Agents-Debate/output_baselines/<method>/<dataset>/raw_scores.json`
（外部仓库通过环境变量 `MAD_OUTPUT_BASELINES` 指向该根，默认即上式绝对路径。）

```json
{
  "method": "binoculars",
  "method_family": "training_free",
  "dataset": "test_m4",
  "model_or_checkpoint": "falcon-7b + falcon-7b-instruct",
  "run_timestamp": "20260620_153000",
  "n_samples": 300,
  "score_semantics": "higher_is_more_ai",
  "config": {},
  "samples": [
    {"id": "human_0", "label": 0, "score": 0.1234, "verdict": "HUMAN_WRITTEN"},
    {"id": "ai_0",    "label": 1, "score": 0.9871, "verdict": "AI_GENERATED"}
  ]
}
```

字段约定（**强制**）：

- `label`：`0=human, 1=ai`，正类 = AI。
- `score`：连续值，**越大越像 AI**。各仓库补丁必须把原生分数 normalize/翻转到此语义。
  - 例：Binoculars 原生分数「越小越像 AI」（threshold ~0.909，低于阈值判 AI），需翻转（如 `1/(1+raw)` 或 `threshold - raw`）。
  - DNA / Roberta 这类 P(AI) 本就 higher=AI，无需翻转。
- `id`：`<class>_<index>`，即 `human_0..human_149`、`ai_0..ai_149`。跨方法同一 id 对应同一文本。
- `verdict`：可选，方法自己的离散判断。
- abstention：无法打分时 `score: null, verdict: "ABSTAIN"`。
- `source_text`：默认**不内含**（省空间）；调试需要时各仓库可加开关写入，但 collection 不依赖它。

### 分数语义与翻转（调查结果，强制 higher=AI）

| 方法 | 原生分数 | 原生语义 | 接入处理 |
|---|---|---|---|
| fast_detect_gpt | 采样差异 discrepancy | 越大越像 AI（threshold 1.312） | 无需翻转 |
| binoculars | ppl/x_ppl | 越小越像 AI | LAPD handle 已翻转，无需再处理 |
| lastde | 采样差异 z-score | 越大越像 AI | 无需翻转 |
| dna_detectllm | ppl/(2·x_ppl) | 越小越像 AI | **需翻转**（取负或倒数） |
| roberta | softmax[0]=P(AI/Fake) | 越大越像 AI | 无需翻转（id2label {0:Fake,1:Real}） |
| ImBD | sampling discrepancy | 越大越像 AI | 无需翻转 |
| ReMoDetect | reward logit | 越大越像 AI | 无需翻转 |

## 3. 统一评测（本仓库集中算）

### 脚本 `code/baselines/eval/collect_metrics.py`

- 扫描 `output_baselines/*/*/raw_scores.json`。
- 读 `output_baselines/thresholds.json`（各方法固定阈值；暂时可缺）。
- 对每个 `(method, dataset)` 计算：
  - `AUROC`、`PR-AUC`（score-based，阈值无关）。
  - `Accuracy / Precision / Recall / F1 @ per-dataset 最优阈值`（遍历所有阈值取 F1 最大；**明示是 oracle / 有测试集泄露，仅作上限**）。
  - `F1 @ 固定阈值`（从 `thresholds.json` 读该方法阈值；缺则标 `pending`）。
  - `abstention` 数量。
- abstention 处理：AUROC/PR-AUC 丢弃 abstention；Acc/P/R/F1 把 abstention 当作预测 human（score=−∞），与本仓库 `summary_report.txt` 口径一致。
- 正类一律 AI；score 一律 higher=AI（依赖 §2 的 schema 约定）。
- 产出：`output_baselines/comparison_table.md` + `comparison_table.csv`。

### `thresholds.json`

```json
{"fast_detect_gpt": null, "binoculars": null, "lastde": null, "dna_detectllm": null,
 "roberta": null, "imbd": null, "remodetect": null}
```

本期全部 `null`（固定阈值列 pending），等 clean 集调优后填具体数值。

### Skill 包装 `.claude/skills/collect-baseline-results/SKILL.md`

触发后跑 `collect_metrics.py`，把 `comparison_table.md` 贴出来，并可选追加到 `docs/_main-experiment-results.md`。
**脚本是核心，skill 只是调用入口**（脚本本身可独立 `python` 运行，不依赖 Claude）。

## 4. 各仓库实施方案（开新分支，避免影响原实现）

通用：每个仓库 `git checkout -b feat/baseline-<repo>-mad-adapter`，在新分支上只加/改「数据接入 + 统一 JSON dump」，**不动原生指标与输出逻辑、不算最终指标**（指标交本仓库 §3 集中算）。共 **3 个分支**：LAPD 一个分支覆盖 fast_detect_gpt/binoculars/lastde/dna/roberta，ImBD、ReMoDetect 各一。

### 4.1 LAPD（fast_detect_gpt / binoculars / lastde / dna_detectllm / roberta）

- 分支：`feat/baseline-lapd-mad-adapter`。
- 数据接入：`method/dataloader/dataloader.py` 已支持 `{human_text, machine_text}`；补 4 个 `test_xxx` 数据源指向 `data/Test/{m4,raid,detectrl_multillm,cred}/...`（各 150）。fast 复用同一 dataloader，无需额外数据改动。
- 跑：`conda run -n test python run_baselines.py --method <m> --data_source test_<x> ...`，4 数据集 × 5 方法（method 名：`fast`/`binoculars`/`lastde`/`dna_detectllm`/`roberta_base`）。
- 分数归一：fast/binoculars/lastde 已是 higher=AI；**dna_detectllm 取负、roberta 取 P(AI)**（见 §2 翻转表）。
- dump：在 `run_baselines.py` 的 save 处把 `predictions.real`/`predictions.samples` 转成统一 `raw_scores.json`（§2 schema），写到 `output_baselines/<method>/<dataset>/`。

### 4.2 ImBD

- 分支：`feat/baseline-imbd-mad-adapter`。
- 数据接入：`spo/dataset.py` 的 `BENCHMARK_FILE_MAP` 补 `test_m4/test_raid/test_detectrl_multillm/test_cred` → `data/Test/*`。
- 跑：`conda run -n ImBD python spo/evaluation.py --benchmark test_<x> --data_root /data1/wujunxi/kailin/data`，加载 `models/gpt-neo-2.7B` + `models/ImBD-inference` LoRA。
- 分数：`crit_real`/`crit_sampled`（discrepancy），higher=AI，无需翻转。
- dump：在 `spo/evaluation.py` 写结果处，把 `crit_real`/`crit_sampled` 转成统一 `raw_scores.json`。

### 4.3 ReMoDetect

- 分支：`feat/baseline-remodetect-mad-adapter`。
- 数据接入：`scripts/data_builder.py` 的 `BENCHMARK_FILES`/`load_data` 补 4 个 `test_xxx` → `data/Test/*`（已支持 dict 格式）。
- 跑：`conda run -n ImBD python scripts/supervised.py --reward --model_name trained/trained_model --benchmark test_<x>`（环境不行试 `-n detect`）。
- 分数：`predictions.real`/`predictions.samples`（reward logit），higher=AI，无需翻转。
- dump：在 `supervised.py` 写结果处，转成统一 `raw_scores.json`。

### 4.4 dump 统一约定（所有仓库共用）

各仓库算完分数后额外写一个文件（原生输出可保留作 sanity）：`$MAD_OUTPUT_BASELINES/<method>/<dataset>/raw_scores.json`，schema 见 §2。`id` = `<class>_<idx>`（human 段在前），`score` 已归一为 higher=AI，`label` 0/1。

### 4.5 不动什么（保护原实现）

只做 §4.1–4.4 的「数据接入 + 统一 dump」，以下一律不改：

- **不改各仓库原生指标与输出**：保留它们自己算的 AUROC/F1 和原生 JSON；统一 `raw_scores.json` 是额外加的，不替换原生输出。
- **不改模型权重 / checkpoint**：ImBD base+LoRA、ReMoDetect `trained_model`、roberta/falcon 只读加载，不微调、不覆写。
- **不跑训练**：training-based（ImBD/ReMoDetect/roberta）只做推理评测，不重训。
- **不改各仓库原有 full-pool benchmark 映射**：只新增 `test_xxx` 条目，不动 `m4/raid/detectrl/realdet` 等 full pool 映射。
- **不动主仓库 Multi-Agents-Debate 现有代码**：辩论主流程、`code/dataloader.py`、已有 baseline（`fast`/`llm_detector`/`self_refine`）一律不碰；新增只落在 `code/baselines/eval/`（`collect_metrics.py`）、`.claude/skills/`、`output_baselines/`、`thresholds.json`。
- **不在任何仓库为 score-based 方法调阈值 / 重算最终指标**：阈值与 F1 统一在 §3 集中算。
- **分支隔离**：所有改动只在各自 `feat/baseline-*-mad-adapter` 分支，不直接动 `main`、不跨分支混改。

## 5. 阈值方案（recap）

- **per-dataset 最优 F1**：每个数据集各自搜最优阈值（oracle 上限）——直接从 raw_scores 算，零额外成本。
- **固定阈值**：从独立 clean 集（4 个 benchmark 源池 disjoint 抽样 + 外部数据，human/ai 平衡，3–5k/类）调优得到每方法一个阈值，跨数据集复用。**本期不做**，列保留 pending。
- 两个阈值都报，**固定阈值为主表口径**（公平），最优 F1 作上限参考。

## 6. 范围外 / 后续

- clean 集构建 + 固定阈值调优（deferred，单独 spec）。
- DetectGPT / IRM / LAPD 备选 baseline。
- ImBD / ReMoDetect 从 checkpoint 复现训练。
- LASTDE / LAPD / IRM 的论文出处与引用（填表时确认）。

## 7. 待确认（实现前）

- LASTDE 论文出处（引用用）。
- 环境依赖：`test` 需含 lastde 的 `fastmde`；`ImBD`/`detect` 需满足 ReMoDetect `transformers==4.28.1` 与 ImBD `peft`/`trl==0.12.1`。
- JSON 是否默认内含 `source_text`（当前默认不含）。
