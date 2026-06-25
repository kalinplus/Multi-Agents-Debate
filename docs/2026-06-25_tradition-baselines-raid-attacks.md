# 2026-06-25 — Traditional baselines 接入 RAID 攻击数据集

## 背景

AHA / llm-judge / COT / Self-Refine 已支持 `test_raid_attacks`。本次把 LAPD / ImBD / ReMoDetect 三个 traditional baseline 也接上，补齐主对比表的 attack 行。沿用 `docs/2026-06-20_baseline-integration-spec.md` 的统一 schema / dump 约定，只在各仓库 adapter 分支上做「数据接入 + arg + 脚本」增量。

## 范围

- 数据集：`test_raid_attacks`，6 类攻击 `homoglyph / paraphrase / perplexity_misspelling / synonym / upper_lower / zero_width_space`。文件 `Test/raid_attacks/{type}_human.json` / `{type}_machine.json`，schema `{human_text|machine_text: [...], metadata}`。
- 不含 `text_attack`。
- 传统方法是统计 / 训练方法，不走 prompt，**不接 attack-notice**（同 Fast-DetectGPT）。

## 统一约定

- **flag**：三仓库统一用 `--raid_attack_type`。LAPD 已有该 arg 且 choices 已含 6 类（复用，零新增）；ImBD / ReMoDetect 各新增。
  - 注：LAPD 的 `--attack_type` 已被原生 `text_attack`（delete/dipper/insert/replace）占用，不能复用该名，否则破坏 text_attack。
- **输出路径 + JSON 字段**：`output_baselines/<method>/test_raid_attacks_<type>/raw_scores.json`，JSON 内 `"dataset"` 字段同为 `test_raid_attacks_<type>`。
  - 原因：`collect_metrics.py` 表格的 dataset 标签取自 JSON `dataset` 字段（非目录名），6 类攻击必须各自带后缀，否则撞成一行。
- score 翻转 / `{human_text,machine_text}` schema / `startswith("test_")` 门控全沿用各仓库现有 adapter 逻辑，不动。
- 不动：`collect_metrics.py`、`thresholds.json`（attack 不引入新 method）、本仓库 `code/`、各仓库原生输出 / 指标 / checkpoint。

## 各仓库改动（均在 `feat/baseline-*-mad-adapter` 分支）

### LAPD
- `method/dataloader/dataloader.py`：`_strategies` 加 `test_raid_attacks` → 用 `kwargs['raid_attack_type']` 拼 `Test/raid_attacks/{type}_*.json`；`load_data` 的 `test_*` 分支加 `test_raid_attacks`，透传 `raid_attack_type=args.raid_attack_type`。
- `method/args.py`：`--data_source` choices 加 `test_raid_attacks`。
- `method/utils/utils.py` `_mad_dump_raw_scores`：`dataset=='test_raid_attacks'` 时 `dataset=f"test_raid_attacks_{args.raid_attack_type}"`（同时影响 out_dir 与 JSON `dataset` 字段）。

### ImBD
- `spo/dataset.py` `CustomBenchmark.__init__`：加 `attack_type=None` 形参；`benchmark_name=='test_raid_attacks'` 时走 `Test/raid_attacks/{type}_*.json`。
- `spo/evaluation.py`：`--benchmark` choices 加 `test_raid_attacks`；新增 `--raid_attack_type`（6 choices）；`run()` 里 `eval_name` 在 test_raid_attacks 时带 `_{type}` 后缀（dump 用 eval_name）。

### ReMoDetect
- `scripts/data_builder.py` `load_benchmark_data`：加 `attack_type=None`；`name=='test_raid_attacks'` 时解析 `Test/raid_attacks/{type}_*.json`。
- `scripts/supervised.py`：`--benchmark` choices 加 `test_raid_attacks`；新增 `--raid_attack_type`；`load_data` 透传；`_dump_mad_raw_scores` 里 `dataset=f"{benchmark}_{attack_type}"`（test_raid_attacks 时）。

## 脚本 `scripts/run_traditions.sh`

- 顶部加 `RAID_ATTACK_TYPES=(...6类...)` 与总开关 `RUN_ATTACKS=1`。
- 三个 `run_*` 函数各加一段 attack 循环：
  - LAPD：`--data_source test_raid_attacks --raid_attack_type "$t"`（× 5 methods）
  - ImBD：`--benchmark test_raid_attacks --raid_attack_type "$t"`
  - ReMoDetect：`--benchmark test_raid_attacks --raid_attack_type "$t"`

## 验证

这些是 GPU 模型 baseline（falcon-7b / gpt-neo-2.7B / DeBERTa，需 ≥2 卡 + 专属 conda env），按 smoke-test 规矩不自己跑模型。改动后只做静态验证：`ast.parse` 语法检查 + 不依赖模型的小脚本验证三仓库 attack 文件路径解析与 `{human_text,machine_text}` 读取正确（N=1 级别）。真实多卡跑由用户执行。
