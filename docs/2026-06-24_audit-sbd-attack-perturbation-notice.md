# 2026-06-24 — Audit-SBD 对抗扰动声明（RAID 攻击数据集）

## 问题

跑 RAID 攻击子集（`test_raid_attacks` / `text_attack`，攻击类型 `homoglyph` / `paraphrase` / `synonym` / `zero_width_space` / `perplexity_misspelling` / `upper_lower`）时，audit-sbd 的分析会**把攻击痕迹当成 AI 证据**。

例：`output/0622/.../gpt-5.1-instant_test_raid_attacks_homoglyph_.../samples/ai0.json`，整条链路（Initial Judge → Challenger → Defender → Auditor）都锚定在「pervasive systematic Cyrillic–Latin homoglyph substitutions → AI」，置信度 0.94/0.38/0.93。该样本 `true_label=ai` 恰好蒙对，但**换到带同种 homoglyph 攻击的 human 样本上，同样的推理会稳定产生 false positive**。

## 根因

1. **`--attack-type` 只用于数据加载和输出目录命名，完全不进入 prompt。** `dataloader.py` 用它读 `{attack_type}_human/machine.json`；`debate4detect.py` 用它拼输出路径。模型无从得知这些痕迹是注入的对抗扰动。
2. **关键 confound：RAID 把同一种攻击等量施加到 human 和 ai 文本上。** 因此「同形字替换 / 同义词替换 / 大小写混乱」等痕迹的存在与密度，对 human-vs-AI **零信号**——它们是噪声，不是证据。

## 方案

在**代码层**注入一段「对抗扰动声明」，当 `attack_type` 非空时，加到 audit-sbd 四个 agent 的 `meta_prompt`（system message）**顶部**。

设计决策（已确认）：
- **代码注入而非改 config**：audit-sbd 有 base + polished 两份 config（仅 framing 不同），代码注入一处生效，两份自动覆盖。
- **四个 agent 全加**：Defender/Auditor 会重新把痕迹当证据去辩护，只给 Initial Judge 挡不住链路回弹。
- **门控用 `self.attack_type is not None`**：这是「跑攻击数据」的现成精确信号。
- **泛化列表版**（不点名当前跑的攻击类型）：模型未必能正确辨认攻击类型，泛化原则更稳。
- **paraphrase 双重含义切干净**：polished config 把「AI 润色/改写」当 AI 信号，而 RAID 的 `paraphrase` 是施加于两类文本的扰动——声明里显式区分「对抗改写攻击」与「文本本身是否被 AI 润色」，避免模型自相矛盾。

## 注入的声明文本（加在四份 meta_prompt 顶部）

```
ADVERSARIAL-PERTURBATION NOTICE: Some texts here have been deliberately corrupted
with surface-level evasion attacks — e.g. homoglyph / look-alike character
substitution, synonym or word-level swapping, paraphrasing, character-level
misspelling, case (upper/lower) manipulation, or zero-width-space insertion.
The SAME attack is applied to human- and AI-written text alike, so the mere
presence, type, or density of such artifacts carries NO information about whether
the text is AI-generated; treat them as noise, not evidence. (An adversarial
"paraphrase attack" is a surface transformation; it is unrelated to whether the
underlying prose was itself AI-polished.) Do NOT cite these artifacts as evidence.
Mentally strip the perturbation layer and judge the underlying prose on
properties that survive it: meaning, sentence structure, vocabulary, fluency,
coherence, and stylistic consistency.
```

## 改动范围（`code/debate4detect.py`）

1. 模块级常量 `ATTACK_PERTURBATION_NOTICE`（声明文本）。
2. `DetectionDebate.__init__` 新增 `attack_type: str = None` 参数，存 `self.attack_type`。
3. `init_prompt()` 的 `audit_sbd_mode` 分支：当 `self.attack_type` 非空，把声明 prepend 到四个 `*_meta_prompt`。
4. 实例化处（`__main__` 内，约 861 行）传 `attack_type=args.attack_type`。

声明会随 `self.save_file` 写入 per-sample JSON 的 `*_meta_prompt` 字段，保证可复现/可审计。

## Baseline 接入（llm-judge / self-refine）

同样的声明也接入了两个 prompt-based baseline，但**用显式开关控制**（不传则不加）：

- Fast-DetectGPT 是统计方法、不走 prompt，不适用，**未接入**。
- 复用 `debate4detect.ATTACK_PERTURBATION_NOTICE`（单一来源；baseline 反向 import 主模块，无循环依赖——`debate4detect` 不 import baselines）。
- 新增 CLI `--attack-notice`（store_true，默认关）。开时把声明 prepend 到 system meta_prompt：
  - llm-judge：单 agent 的 meta_prompt。
  - self-refine：proposer 的 meta_prompt + critic 的 meta_prompt（critic 原本无 meta_prompt，仅在开关开时设为该声明）。
- 是否开启记录进各自 `config.json`（`attack_notice` 字段）。
- 门控与 audit-sbd 不同：audit-sbd 由 `attack_type` 自动触发；baseline 由 `--attack-notice` 显式触发（用户可对照「加 notice vs 不加」跑消融）。

改动文件：
- `code/baselines/llm_detector/detector.py`（import 常量、`__init__` 加 `attack_notice`、meta_prompt 条件 prepend、`--attack-notice` 参数、`main()` 透传、config 记录）。
- `code/baselines/self_refine/detector.py`（同上，且 critic 也加）。
- `scripts/run_baseline.sh`：顶部加 `ATTACK_NOTICE=1` 开关，raid 攻击循环用 `${ATTACK_NOTICE:+--attack-notice}` 透传（沿用脚本里 `${REASONING_EFFORT:+...}` 的既有写法）。

> 注：self-refine 原先 parse_args 缺 `--attack-type`，无法加载 `test_raid_attacks`；本次一并补上（parse_args 加 `--attack-type`，`build_output_dir` 输出路径带 `_{attack_type}` 后缀，与 llm-judge 对齐）。
