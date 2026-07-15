# 为什么 LLM-based 检测方法高 Precision、低 Recall？

> 分析日期 2026-07-15。针对主实验上一个跨方法、跨数据集的稳定现象：**所有 LLM-based 方法（LLM-judge / CoT / Self-Refine / AHA）都呈现 Precision ≫ Recall，FN（把真 AI 判成 human）显著多于 FP**。本文用 M4 / CReD / RAID 三个数据集的逐样本数据拆解根因，并修正若干旧归因。

## 1. 现象量化（gpt-5.1-instant, 300 samples）

| 方法 | M4 P→R | RAID P→R | DetectRL P→R | CReD P→R |
|---|---|---|---|---|
| LLM-judge | 88.33→**70.67** | 84.50→**72.67** | 93.08→**80.67** | 99.00→**66.00** |
| CoT (medium) | 90.32→**74.67** | 85.60→**71.33** | 92.54→**82.67** | 97.98→**64.67** |
| Self-Refine | 91.53→**72.00** | 85.50→**74.67** | 91.20→**76.00** | 90.22→**55.33** |
| AHA | 92.25→**79.33** | 87.30→**73.33** | 91.91→**83.33** | 97.41→**75.33** |

四个方法 P−R 的形态高度一致（P 比 R 普遍高 12–33 个点），最强的方法 AHA 也不例外（M4 上 FN=31 vs FP=10，FN 是 FP 的 3 倍）。**这是整类方法共享的结构性偏置，不是某个方法的 bug。**

## 2. 根因框架：决策门槛的非对称

LLM-based 检测器对「判 AI」用**高门槛、一票否决**逻辑，对「判 human」几乎无门槛：

- 判 AI 需要多个 AI 特征**同时压倒性**出现；
- 只要文本带**任何一个**人类合法特征（错误、口语、不均匀、领域精确、意识流…），就退回 human。

而 LLM 用来「证明是人类」的特征，**恰好是现代高质量 AI 文本也具备的特征**。统计上必然产生高 P 低 R：
- 真 human 鲜少同时凑齐多个 AI 特征 → 极少误报（P 高）；
- 真 AI 只要带一点「人类味」就漏网（R 低）。

把 AHA 三个数据集的 FN 逐个拆开（按 `initial_verdict → final verdict` 的翻转路径），可以看到这个偏置在 **三个环节** 上各自贡献多少：

| 数据集 | AHA FN | 层1：初始即判 human，审计未救回 | 层2：初始判 AI，被审计翻成 human | 层3：abstention（UNCERTAIN/空） | 文本长度特征 |
|---|---:|---|---|---|---|
| M4    | 31 | 22 (**71%**) | 9 (29%) | 0 | — |
| CReD  | 37 | 25 (**68%**) | 12 (32%) | 0 | **FN median 214 vs TP 476；62% FN < 300 字** |
| RAID† | 40 | 38 (**95%**) | 3 (7%)  | (1 UNDETERMINABLE，人工计 TP) | 文本均长，无显著差异 |

† RAID 的 41 个非-AI 预测里有 1 个是 `ai114` 的 `UNDETERMINABLE`（Initial Judge 阶段 refusal），按 §3 主表口径人工计为 TP，故严格 FN=40。

**结论速览**：无论哪个数据集，**层1（单次 LLM-judge 的保守先验）都是主因（68–95%）**。AHA 的多步审计只能修回其中一部分。

## 3. 层1 详解：保守先验（主因）

三个数据集的 FN reasoning 句式几乎完全统一：

> "Although the text contains 〔某 AI 特征〕, it also shows 〔某 human 特征〕, which is **not strong enough to outweigh** the human attributes."

几个典型案例（AHA 最终判 human，实际为 AI）：

- **ai75 (M4)**：非母语用词、malapropism、逻辑矛盾 → "strongly indicate human drafting"。
- **ai80 (M4)**：天体物理数值内部一致 → "LLMs often struggle to maintain"（**这个先验在 GPT-5 时代已过时，但模型仍在据此判 human**）。
- **ai69 (M4)**：意象密集、梦境式跳跃 → "consistent with human"。
- **ai122 (CReD)**：initial 依赖 stylistic cues → "common in Chinese tech commentary and do not uniquely indicate AI"。
- **ai0 (RAID)**：tabloid 风格、自然变异 → "do not outweigh the natural variation"。

LLM 找的「人类特征」与高质量 AI 文本的特征高度重叠，于是 AI 文本被系统性放走。这与 §3 Revision Structure 一致：LLM-judge 判错的样本里 AHA 只能纠回 31–50%（M4 的 W→C=29 / W→W=29，一半纠不动）——**高 P 低 R 主要是被单次判断带进来的，框架只能修一部分。**

## 4. 层2 详解：Challenger 翻转（数据集相关）

AHA 的 Challenger 职责就是反驳初始判断；初始判 AI 时它主张 human。Auditor 若不够「稳」，会把对的初判翻错：

- **M4 / CReD**：翻转占 FN 的 ~30%（9/31、12/37）。GPT/Claude 的 Auditor 还能反向纠回相当一部分（M4 W→C=29），所以主实验上 R 仍被抬高。
- **RAID**：翻转仅占 **7%**（3/40）。低的原因是 RAID 的层1 本身极重（Initial Judge 大量判 human），「没什么可翻」。换言之 **Challenger 翻转风险在 Initial Judge 相对可靠的数据集上更高**，这是个交互效应。
- **开源骨干上放大**：Kimi/GLM/Qwen-dense 的 Auditor 抵抗不住 Challenger，把层2 从 ~30% 放大成 FN 塌方（qwen3-14b FN=99 / Recall 34，见 `docs/_main-experiment-results.md` §3「Open-Source Backbone Audit-Failure Analysis」）。**AHA 有效的前提是 Auditor 能抵抗 Challenger。**

## 5. 层3 修正：abstention 实际很弱（纠正旧归因）

之前一度认为「Self-Refine 在 CReD 上 recall 崩塌是 abstention 主导」。逐样本核对后**否定了这个归因**：

| 方法 (CReD) | AI 样本 verdict 分布 | FN | Recall |
|---|---|---|---|
| LLM-judge  | 99 AI / 50 HUMAN / 1 UNCERTAIN | 51 | 0.660 |
| Self-Refine | 83 AI / **66 HUMAN** / 1 UNCERTAIN | 67 | 0.553 |

Self-Refine 的 UNCERTAIN 数量**没增加**（仍 1 个），recall 掉是因为 self-critic 把 **16 个原本判 AI 的样本保守化成了 HUMAN_WRITTEN**（99→83 AI，50→66 HUMAN）。这是**层1 保守先验被强化**，不是 abstention。`docs/_main-experiment-results.md` §1 末尾「refine 把更多 AI 样本推向 UNCERTAIN 拖垮 recall」的措辞不准确，应改为「推向 HUMAN_WRITTEN」。

整体看 abstention 是很弱的次要因素：
- **AHA 三个数据集 abstention 占 FN 的 0–2%**（AHA 无 early-stop、强制输出 verdict，设计上就不 abstain）；
- baseline 的 UNCERTAIN 也很少（CReD LLM-judge/Self-Refine 各 1 个）；
- 只有 **CoT (thinking, low)** 那种极端保守才显著——但那也不是 abstention，而是模型直接不愿输出 AI 判定（CReD R=50、zero_width_space R=45），本质仍是层1。

`code/baselines/llm_detector/detector.py:348` 与 `code/debate4detect.py:1035` 的口径（`verdict == 'AI_GENERATED'` 才算正类，其余一律 human）确实只能造 FN、不能造 FP，但在当前各 run 上它贡献的 FN 很少。

## 6. FP 的数据集特异性

低 FP 是高 P 的另一面（判 AI 门槛高）。但 FP 的**来源**因数据集而异：

- **CReD FP=3**：极少且零散，保守先验的直接产物。
- **RAID FP=16**：**几乎全是 homoglyph / 系统性字符替换伪影**。8/8 抽样的 FP reasoning 都指向同一信号：
  - `human112`: "fully systematic homoglyph substitution"
  - `human16`: "substitutions are exhaustive"
  - `human116`: "high density and systematic nature of the incoherences"
  - `human125`: "pattern and density of errors align with AI-typical failures"

  即 RAID 的 human 样本含 homoglyph/编码伪影，其「系统性」被 LLM 误读为 AI 强信号 → FP。这与 SBD-v2-asym 在 RAID 上的 homoglyph 过判（见 memory `sbd-v2-raid-homoglyph-overpredict`）同源。**这类 FP 不能靠调判断门槛解决，需要字符级预处理消音**（与 `code/debate4detect.py:46` 的 `ATTACK_PERTURBATION_NOTICE`「字符级消音」方向一致，见 memory `synonym-attack-llm-blindspot`）。

## 7. CReD 的短文本效应（可操作的改进点）

CReD 的 FN 有强烈的「短文本」特征：FN median **214** 字符 vs TP median **476**，**62% 的 FN 短于 300 字符**（M4/RAID 的 FN 文本均长，无此现象）。短文本 AI 信号密度不足，是 CReD recall 偏低的结构性原因。可针对性处理（短文本降判 AI 门槛 / 拼接上下文 / 专门 prompt）。

## 8. 改进方向（按层，附代价）

| 目标 | 方向 | 代价 / 风险 |
|---|---|---|
| 救层1（主因） | 降判 AI 的证据门槛；修正过时先验（"LLM 做不到领域精确"）；短文本专项（CReD） | P 必然掉；门槛调过头会把层3 abstention 变误报 |
| 救层1（异质信号） | 给 LLM 补 likelihood/perplexity 侧信道 | 工程量大；但 synonym 类盲区只能这么救（见 memory `synonym-attack-llm-blindspot`）|
| 救层2 | Auditor stance-stabilize | 仅在换开源骨干时需要；GPT/Claude 已稳 |
| 救 RAID FP | 字符级预处理消音 homoglyph | 不影响判断逻辑；局部收益 |

注：这些是 trade-off 路线，需用户拍方向后再细化/实验。

## 9. 数据来源与复现

逐样本分析对象（AHA，字段 `true_label` / `initial_verdict` / `verdict` / `Reason` / `source_text`）：

- M4:   `output/0627/audit_sbd/openai/gpt-5.1-instant_test_m4_audit_sbd_round1/20260627_091914/samples/`
- CReD: `output/0618/audit_sbd/openai/gpt-5.1-instant_test_cred_audit_sbd_round1/20260618_163857/samples/`
- RAID: `output/0617/audit_sbd/openai/gpt-5.1-instant_test_raid_audit_sbd_round1/20260617_103803/samples/`

baseline verdict 分布（字段 `verdict`，目录 `individual_results/ai_*.json`）：

- LLM-judge CReD:  `output/0618/llm_detector/test_cred/openai/gpt-5.1-instant/T0.0/none/run_20260618_160754/`
- Self-Refine CReD:`output/0620/self_refine/test_cred/openai_gpt-5.1-instant/T0.0_r1/run_20260620_175758/`

主表指标见 `docs/_main-experiment-results.md` §1/§3。本分析为只读逐样本统计，未跑任何新实验。
