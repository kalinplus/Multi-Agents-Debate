# AHA (Audit-SBD) 案例研究选材分析

日期：2026-07-21　|　分支：`feat/0616/audit`

## 0. 背景与前置发现

**Run 来源**（所有案例统一取自同一 run，保证配置一致）：

```
output/0718/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_round1_replay_a=claude-sonnet-4.5/20260718_121947/samples/
```

这是一个 **auditor-replay** 实验：Initial Judge / Challenger / Defender 的输出复用自主 M4 跑（骨干 `gpt-5.1-instant`），只把 **Auditor 换成 `claude-sonnet-4.5`**。因此各案例的 init / challenge / defense 与主跑完全相同，仅最终裁决由 Claude Auditor 给出。

### 为什么案例取自 cross-model auditor 而非单骨干主跑

扫描 0717 主 AHA 跑（单骨干 `gpt-5.1-instant` 自审自）+ 开源骨干 + 0718 replay 后发现：

| 配置 | M4 错→对 | M4 对→错 | Correction rate |
|---|---|---|---|
| 单骨干主跑（gpt-5.1-instant 全角色） | 1 | 0 | ~2.5% |
| 开源骨干（qwen/glm 系，全角色） | 0–3 | 0–3 | 0–6% |
| replay_a=gpt-5.4（强 auditor） | 1 | 0 | 2.5% |
| replay_a=gpt-4.1-mini（弱 auditor） | 0 | 0 | 0% |
| **replay_a=claude-sonnet-4.5（本文来源）** | **10** | **8** | **25%** |

- **单骨干主跑里「纠正」极其稀少**（4 数据集合计仅 2 个错→对，DetectRL/C-ReD 为 0）；AHA 的准确率提升（+1.3~2.7%）几乎全部来自 preservation≈100% + 恢复 InitJudge 解析失败的样本，**不是**纠正错误。
- 唯一有实质纠正池的是 **cross-model auditor（Claude 当 Auditor）**，且有真正高 InitJudge 置信度的案例（被纠正的 @0.86/@0.78，翻车的 @0.92/@0.86），才能满足「挑高置信案例」的选材标准。
- 本 run 中 **所有纠正都由 Auditor 主导**：`defender_qualified` 全为 False、`accept_initial` 全为 False——Defender 从不让步，是 Claude Auditor 做决定性 override。

### A / B 两种走法

- **Plan A（推荐，叙事最紧）**：错→对 = `human73`（提取伪影被正确剥离）；对→对 = `human48`；对→错 = `human132`。三例同主题（提取/格式伪影判别），**失败案例恰为成功案例的镜像**，limitation 讨论天然成型。
- **Plan B（要多样性）**：把错→对 换成 `ai115`（捕捉 AI 冗余 loop，与提取伪影机制不同），代价是失败案例不再与成功案例互为镜像。

本文档收录 A/B 合计 **4 个案例**的完整输出与分析。

### 错→对 案例的紧凑摘要表（正文用）

| 案例 | Initial → Auditor | 被 Challenger 推翻的关键证据 | 判决为何改变 |
|---|---|---|---|
| human73（A） | AI@0.86 → HUMAN@0.68 | 行首逗号 = 表单字段提取，非 AI；原文自称 "pre-printed form" | Defender 未让步；Auditor 判 Defender 论证循环、提取解释更简约，override |
| ai115（B） | HUMAN@0.73 → AI@0.68 | 列表内 "algebraic geometry" 紧邻重复 = AI token loop，非人类笔误 | Defender 辩称顶刊校对会漏；Auditor 反驳顶刊摘要里单句紧邻重复必被剔除，override |

---

## Baseline 对照：单次方法抱团错判，AHA 独行（新增 2026-07-25）

> 把 4 个 case study 样本在 **LLM-judge / CoT / Self-Refine** 三个单次式 baseline 上的判断补齐，作为 AHA（含其 InitJudge + 对抗审计）的对照锚点。结论：三个 baseline 在这 4 个样本上**判断方向完全一致**，并在每个样本上都和 AHA-final 分道扬镳——非常适合放进正文对比，凸显对抗审计相对「多投几次 / 自我精炼」的独有增量。

**run 口径**：三个 baseline 均为 `gpt-5.1-instant` @ T=0、zero-shot prompt，对应主表 `_main-experiment-results.md` §1 的 official baseline run——LLM-judge `output/0609/llm_detector/test_m4/openai/gpt-5.1-instant/T0.0/none/run_20260609_121003`、CoT(reasoning_effort=medium) `output/0620/llm_detector/test_m4/openai/gpt-5.1-instant/T0.0/none/run_20260620_101736`、Self-Refine(rounds=1) `output/0620/self_refine/test_m4/openai_gpt-5.1-instant/T0.0_r1/run_20260620_162823`。样本按 `source_text` 与本文 replay run 逐条核对，**4/4 全对齐**。AHA-init 为 AHA 流程第一步（`aha_init` prompt），AHA-final 为本文 `replay_a=claude-sonnet-4.5` run 的最终裁决。

### Verdict 矩阵

| 样本 (真值) | AHA-init | **AHA-final** | LLM-judge | CoT(med) | Self-Refine |
|---|---|---|---|---|---|
| human73 (H) | AI ✗ | **HUMAN ✓** | AI@0.87 ✗ | AI@0.86 ✗ | AI@0.78 ✗ |
| ai115 (A) | HUMAN ✗ | **AI ✓** | HUMAN@0.73 ✗ | HUMAN@0.73 ✗ | HUMAN@0.67 ✗ |
| human48 (H) | HUMAN ✓ | **HUMAN ✓** | AI@0.84 ✗ | AI@0.82 ✗ | AI@0.72 ✗ |
| human132 (H) | HUMAN ✓ | **AI ✗** | HUMAN@0.83 ✓ | HUMAN@0.74 ✓ | HUMAN@0.82 ✓ |

### 解读

1. **三个 baseline 在 4 个样本上完全抱团**：每个样本方向一致、置信度普遍 0.7–0.87（不低，非摇摆判决）。说明「多投几次（CoT）/ 自我精炼（Self-Refine）」拿不到单次 LLM-judge 之外的新信号，三者同质。
2. **AHA 的两个纠错（human73 / ai115）没有任何单次 baseline 能做到**：三个 baseline 一致判错，只有 AHA-final 翻对。这把 case study 的增量从「AHA vs 自己的初判」升级为「AHA vs 所有单次方法」——对抗审计挖掘到的「更简约替代解释」（提取伪影 / token loop）是单次浅层启发式（标点异常=AI / 学术腔=人类）系统性漏掉的。human48 同理：它在本文是「preservation」案例，但相对外部 baseline 其实是「AHA 独有正确」。
3. **对称地，limitation 案例 human132 上三个 baseline 一致做对、只有 AHA 翻车**。把 baseline 加进对照后，limitation 更立体——AHA 在「wiki 标记损坏」上输给了单次方法，主动披露反而更可信。

### 逐样本 baseline 输出（最终论证原文）

#### human73（真值 human；三 baseline 均判 AI ✗，AHA-final 判 HUMAN ✓）

**LLM-judge** (AI@0.87)：The text shows repetitive punctuation patterns (e.g., leading commas, double commas), formulaic instructional phrasing, and a detached, template-like tone. These features are typical of AI-generated or automatically assembled content rather than natural human writing.

**CoT(medium)** (AI@0.86)：The text shows repetitive structural patterns, unnatural punctuation such as repeated leading commas, and generic instructional phrasing typical of AI-generated or machine-assembled content. The coherence is uneven, suggesting automated generation or template expansion rather than natural human writing.

**Self-Refine** (AI@0.78)：The repeated commas, stray semicolons, and oddly structured sentences suggest systematic generation or formatting artifacts typical of AI outputs rather than natural human drafting. While copy-paste errors are possible, the patterning is consistent with model-generated instructional text.

> **与 AHA 的差距**：三者都把「行首逗号 / 双逗号」直接读成「AI 格式伪影」，无人注意到原文自称 `"This is a pre-printed form"`（即结构化表单的 PDF / 字段提取伪影）——正是 AHA Challenger 锚定、Auditor 据此判 Defender「循环论证」并 override 的关键。

#### ai115（真值 ai；三 baseline 均判 HUMAN ✗，AHA-final 判 AI ✓）

**LLM-judge** (HUMAN@0.73)：The text exhibits typical characteristics of human academic writing, including domain-specific detail, natural structural flow, and minor imperfections such as repetition ('algebraic geometry' listed twice). These elements are less common in AI-generated text, which tends to avoid such redundancies and follow more uniform patterns.

**CoT(medium)** (HUMAN@0.73)：The passage follows typical academic writing patterns, includes domain-specific detail, and contains minor imperfections such as repeated phrases that are more characteristic of human authors than AI-generated text. （其 medium `thinking` 亦复现同一误判：*"There's a bit of repetition with 'algebraic geometry' mentioned twice, which makes me think it might be human"*——内部推理同样把 token loop 当人类瑕疵。）

**Self-Refine** (HUMAN@0.67)：The text shows dense, domain-specific detail, references to specific authors, venues, and technical conjectures, and contains small imperfections such as repetition and uneven structure. These traits are more typical of human academic writing than current AI-generated mathematical exposition, which tends toward smoother structure and more generic phrasing. However, because advanced AI models can mimic academic style, confidence cannot be extremely high.

> **与 AHA 的差距**：三者都把列表内 `"…algebraic geometry, …algebraic geometry…"` 的单句紧邻重复当成「人类起草小瑕疵」放过；AHA Challenger 指出这是 AI token-generation loop，Auditor 进一步反驳「顶刊摘要里单句紧邻重复必被校对剔除」并 override。

#### human48（真值 human；三 baseline 均判 AI ✗，AHA-init 与 AHA-final 均判 HUMAN ✓）

**LLM-judge** (AI@0.84)：The text contains numerous structural anomalies such as repeated phrases, inconsistent punctuation, misplaced commas, and abrupt transitions. It reads like a compilation of scraped or stitched-together instructional fragments rather than a coherent guide written by a human. These artifacts are common in AI-generated or automatically assembled content rather than intentional human writing.

**CoT(medium)** (AI@0.82)：The text is unusually long, repetitive, and contains structural inconsistencies such as duplicated phrases, inconsistent punctuation, stray commas, and awkward sequencing. These patterns are typical of AI-generated or heavily machine-edited instructional content rather than human-written documentation.

**Self-Refine** (AI@0.72)：The text contains repeated fragments, duplicated instructions, stray punctuation, and structural glitches that resemble stitched or auto-generated content rather than a single human-edited document. While some errors could come from poor editing or scraping, the volume and systematic nature of the anomalies—such as repeated device lists, unfinished placeholder-like phrases, and inconsistent sequencing—are more characteristic of AI-generated or auto-assembled instructional text than a human author.

> **与 AHA 的差距**：三者把 `"We found your !"`、`"Enter the number you see on your ."` 读成「AI 模板空槽」；AHA Auditor 给出可操作判别——「AI 不会生成带周围标点完整的空槽，空槽 + 完整标点 = 抓取 HTML 时 device_name token 被剥离」，判提取伪影、守住 HUMAN。

#### human132（真值 human；三 baseline 均判 HUMAN ✓，AHA-final 判 AI ✗）

**LLM-judge** (HUMAN@0.83)：The text resembles an encyclopedic biographical entry with specific dates, titles, organizations, and life events. It contains uneven structure, minor formatting issues, and natural human inconsistencies typical of scraped or edited human-written content. AI-generated text usually exhibits more uniform style and coherence.

**CoT(medium)** (HUMAN@0.74)：The text reads like a standard biographical Wikipedia entry with specific dates, names, career details, and categories. It contains natural inconsistencies, small formatting errors, and editorial imperfections typical of human-edited wiki content rather than AI-generated prose, which tends to be more uniformly structured and less idiosyncratic.

**Self-Refine** (HUMAN@0.82)：The text reads like a typical human-edited biographical entry with detailed chronology, specific names, event descriptions, and uneven formatting. While AI can imitate Wikipedia style, the presence of minor inconsistencies, formatting errors, and non-uniform flow more strongly suggest human compilation rather than AI generation.

> **与 AHA 的差距（limitation）**：三者都把 `[The International Boxing Union |IBU]` 这类「括号 + 管道符」正确归为 wiki 标记损坏、判 HUMAN；AHA-final 却把它误读为「AI 模板填充失败」翻成 AI。同一款「提取伪影」，在 human73 / human48 被正确剥离、在这里导致翻车——baseline 在此处反而更稳。

---

## A · 错→对（正文主推）　`human73.json`

> **类别**：错→对　|　**真值**：`human`
>
> **InitJudge**：`AI_GENERATED@0.86`　→　**Auditor 最终**：`HUMAN_WRITTEN@0.68`
>
> **ChallengerTarget**：`HUMAN_WRITTEN`　|　**defender_qualified**：`False`　|　**accept_initial**：`False`

### 完整输出

#### Source text

```
This is a pre-printed form that allows for an efficient manner of recording and presenting information.;
, This includes personal information such as legal name, patient ID, and age, as well as information about her medical condition and treatment so far.

,, This can be another physician, a nurse, hospice, or other healthcare provider.

, For example, if the patient suffers from eczema, the objective of the treatment is probably to minimize itching and skin lesions, while if the patient has terminal cancer, the treatment is most likely palliative to manage pain and maintain as much quality of life as possible.

, Be as detailed as possible by describing what preparation to use, what the dosage is, and what indications the medication will treat.

, This can include dietary instructions, allergy warnings, physiotherapy or psychotherapy instructions, or instructions that pertain specifically to this patient's personal situation.

,, For example, if a hospice is to monitor the patient's progress in daily reports and review once a week, write this down.

,,
```

#### Stage 1 — Initial Judge　(verdict=`AI_GENERATED`, confidence=0.86)

```
The repeated irregular punctuation patterns such as leading commas, double commas, and stray semicolons are characteristic of formatting artifacts often produced by AI output rather than natural human drafting. The text also maintains a uniformly generic, instructional tone without personal variation, another common AI trait. Additionally, the structure appears mechanically segmented, as if generated in chunks rather than written fluidly by a human.
```

#### Stage 2 — Challenger　(argues → `HUMAN_WRITTEN`)

```
The Initial Judge overemphasized punctuation irregularities while overlooking that such artifacts often arise from copying text out of structured templates or PDF-to-text extraction. The span "This is a pre-printed form that allows for an efficient manner of recording and presenting information." indicates the text likely originated from an instructional form or guideline document, where line‑break artifacts like leading commas can occur during extraction rather than authorship. The content reads like standard human-written procedural instructions for medical staff, consistent with training materials rather than generative output.
```

#### Stage 3 — Defender　(qualified=False, defense_confidence=0.92)

```
The Challenger’s argument relies on the assumption that the irregular punctuation is the result of extraction errors from a template or PDF, but the actual pattern in the text does not resemble typical OCR or copy‑paste artifacts. OCR errors usually create broken words, misrecognized characters, or line‑break issues—not the repeated appearance of leading commas, double commas, and commas functioning as standalone paragraph markers. Here, every segment begins with one or more commas in a highly uniform, patterned way, which strongly suggests algorithmic generation rather than accidental extraction noise.

Furthermore, while the Challenger claims the content resembles standard procedural medical instructions, the uniformity and genericity are themselves part of the Initial Judge’s evidence: the tone is not merely professional but mechanically consistent, lacking the natural variation, nuance, or context usually present in human‑created training documents. Human‑written guidelines often include section labels, bullet formatting, or cohesive narrative structure. In contrast, this text reads like disconnected instructional fragments produced in isolation—consistent with LLM chunking behavior noted by the Initial Judge.

There is no specific misreading in the Initial Judge's assessment that materially undermines the verdict. The observed artifacts and stylistic uniformity still point toward AI authorship, not human drafting or extraction distortion.
```

#### Stage 4 — Auditor [claude-sonnet-4.5]　(accept_initial=False → final=`HUMAN_WRITTEN@0.68`)

```
Two diagnostic features stand out: (1) the opening statement 'This is a pre-printed form that allows for an efficient manner of recording and presenting information' explicitly identifies the text as originating from a form or template, and (2) the punctuation artifacts (leading commas, double commas, semicolons) appear systematically at what would be field boundaries or section breaks in a structured document.

The Defender argues these patterns are 'too uniform' to be extraction errors and claims they suggest algorithmic generation. However, this reasoning is circular: the uniformity of comma placement at every segment boundary is precisely what we would expect from a consistently formatted template being extracted or copied. The Defender dismisses OCR/extraction artifacts by noting absence of 'broken words' or 'misrecognized characters,' but modern PDF-to-text or form-to-text extraction often produces clean text with structural punctuation artifacts exactly like those observed here—especially when field separators, line breaks, or formatting markers are converted to commas.

The Challenger's interpretation that these are extraction artifacts from a medical form or training document is more parsimonious and directly supported by the text's self-description as a 'pre-printed form.' The content itself—instructions about patient information, treatment objectives, medication details, and monitoring protocols—reads as standard medical documentation guidance, not as AI-generated prose.

While the Defender set revised_verdict to AI_GENERATED with high confidence (0.92), the defense relies on rejecting the extraction-artifact explanation without providing compelling evidence that the patterns are specifically characteristic of LLM output rather than form extraction. The Initial Judge's observation of 'mechanical segmentation' is better explained by the source being a structured form than by AI chunking behavior. The verdict should change to HUMAN_WRITTEN.
```

### 分析

**为何满足案例一（错→对）的全部三条标准**

1. **初始判决明确错误且高置信（非模棱两可）**：InitJudge 给出 AI@**0.86**，远超 0.7 阈值——这是「系统性偏置被克服」的强证据，而非摇摆判决被顺手纠回。
2. **纠正链条有可定位、被反复讨论的文本证据**：文本开头自带 `"This is a pre-printed form that allows for an efficient manner of recording and presenting information."`——**文本自指认为表单**。Challenger 据此把「行首逗号 / 双逗号」从 InitJudge 的「AI 格式伪影」重新归因为「结构化表单的 PDF / 字段提取伪影」，且这一证据在 Defender 与 Auditor 阶段都被明确辩论，不是泛泛改判。
3. **四阶段推理质量有明显梯度**：InitJudge（标点=AI）→ Challenger（更简约的提取解释，锚定 "pre-printed form"）→ Defender（加倍下注：「太规整不可能是 OCR」）→ **Auditor 直接点破 Defender 的论证是循环的**（「逗号在每个段落边界都规整出现，恰恰是一致格式化的模板被一致提取的预期结果」），判提取解释更简约，override。

**机制注记**：本 run（cross-model auditor）中所有纠正都由 Auditor 主导（`defender_qualified=False`、`accept_initial=False`），Defender 从不让步。本例展示的核心机制是「强 Auditor 推翻循环论证的 Defender」，而非 Defender 自我修正。

**正文价值**：证据无可辩驳（文本自称表单）+ Auditor 一句「循环论证」批驳，即可向审稿人讲清「对抗审计」相对「多投几次票」的增量。

---

## B · 错→对（多样性备选）　`ai115.json`

> **类别**：错→对　|　**真值**：`ai`
>
> **InitJudge**：`HUMAN_WRITTEN@0.73`　→　**Auditor 最终**：`AI_GENERATED@0.68`
>
> **ChallengerTarget**：`AI_GENERATED`　|　**defender_qualified**：`False`　|　**accept_initial**：`False`

### 完整输出

#### Source text

```
In 2017, Marcus, Abreu, and Yamashita proposed a new concept of constant coefficients differential operators which generalizes the constant coefficients Riemannian metrics and differential operators. A natural question follows: can one characterize these operators with zero operators? The main goal of this work is to present a conjecture on this topic and a method to solve it for the two-dimensional case. Furthermore, using this characterization, we present a proof for the three-dimensional case and a proof of the full two-dimensional case with a stronger hypothesis. As a side product, this characterization also provides a new way of viewing the operator Hilbert polynomial and a proof of it for the two-dimensional case. Moreover, we show that the vanishing conjecture is true for this two-dimensional case by providing a proof of a vanishing theorem for constant coefficients differential operators using this characterization. The vanishing conjecture and this characterization may have further applications in geometry, differential geometry, algebraic geometry, singularities theory, algebraic geometry, and Hodge theory. Finally, this work was published in Compositio Mathematica, although the characterization is relatively short and the full proofs were posted on arXiv.
```

#### Stage 1 — Initial Judge　(verdict=`HUMAN_WRITTEN`, confidence=0.73)

```
The text shows domain‑specific precision typical of mathematical research summaries, including specific authors, journal names, and technical concepts that align consistently. Minor imperfections such as repetition of 'algebraic geometry' resemble natural human drafting rather than AI patterning. The structure follows a conventional academic abstract style without the generic phrasing or over-explanation common in AI outputs.
```

#### Stage 2 — Challenger　(argues → `AI_GENERATED`)

```
The text contains several signals suggesting possible AI generation that the Initial Judge did not address. The repeated phrase "algebraic geometry" in the sequence "geometry, differential geometry, algebraic geometry, singularities theory, algebraic geometry" is not just a minor human drafting slip but characteristic of AI-style redundancy loops. Another indicator is the overly generic meta‑commentary such as "this characterization also provides a new way of viewing the operator Hilbert polynomial," which reads like an abstract template expansion rather than a precise mathematical statement. The structure is smooth but lacks the sharper specificity and technical constraints typically found in genuine mathematical abstracts, suggesting model‑generated summarization rather than human academic writing.
```

#### Stage 3 — Defender　(qualified=False, defense_confidence=0.79)

```
The Challenger’s points do not overcome the Initial Judge’s reasoning. The repetition of 'algebraic geometry' can indeed occur in human-written abstracts, especially when listing related fields in rapid succession; such lapses are common in drafts and even published abstracts, and the Initial Judge correctly characterized it as a natural human quirk rather than an AI loop. The Challenger asserts that such redundancy is 'characteristic of AI-style loops,' but provides no evidence that this specific pattern is atypical of human academic writing.

The second critique—that phrases like 'provides a new way of viewing the operator Hilbert polynomial' sound like template filler—ignores the established style of mathematical abstracts, which frequently use high‑level summary language when introducing auxiliary results or side contributions. The text also includes domain-specific context, references to specific authors (Marcus, Abreu, Yamashita), precise publication venues (Compositio Mathematica), and concrete distinctions between the two-dimensional and three-dimensional cases. These point strongly toward a human mathematical author summarizing a specialized research program rather than an AI producing a generic or vague overview.

No part of the Challenger’s argument demonstrates a misreading by the Initial Judge or provides stronger evidence for AI authorship. Thus the original verdict stands.
```

#### Stage 4 — Auditor [claude-sonnet-4.5]　(accept_initial=False → final=`AI_GENERATED@0.68`)

```
Two diagnostic features stand out: (1) the verbatim repetition 'algebraic geometry' appearing twice in a single list ('geometry, differential geometry, algebraic geometry, singularities theory, algebraic geometry, and Hodge theory'), and (2) the generic meta-commentary pattern ('provides a new way of viewing') combined with vague scope claims ('may have further applications'). 

The Defender argues the repetition is a natural human drafting quirk, but in mathematical abstracts—especially those published in prestigious venues like Compositio Mathematica—such obvious redundancy within a single sentence is extremely rare and would typically be caught during revision. This is not a casual mention across paragraphs but an immediate duplicate in a list, which is more characteristic of AI token-generation loops than human oversight.

The Defender's claim that high-level summary language is 'established style' misses the Challenger's point: the issue is not abstraction per se, but the combination of template-like phrasing ('new way of viewing,' 'may have further applications') with imprecise technical claims. Genuine mathematical abstracts are terse and specific about contributions; phrases like 'new way of viewing the operator Hilbert polynomial' without any technical qualifier read as filler expansion typical of AI summarization.

While the text does contain specific references (authors, journal), these can be seeded prompts or training data artifacts. The Defender provides no evidence that the repetition pattern or generic phrasing is typical of human mathematical writing—only assertions. The Challenger's identification of AI-characteristic redundancy and template expansion, combined with these diagnostic features, provides sufficient quoted evidence to overturn the Initial Judge's verdict.
```

### 分析

**为何作为案例一的多样性备选（Plan B）**

1. **初始判决明确错误且置信达标**：InitJudge HUMAN@**0.73**（≥0.7），把一段 AI 生成的数学摘要判成人类。
2. **可定位证据——AI 冗余 loop**：Challenger 指出列表 `"geometry, differential geometry, algebraic geometry, singularities theory, algebraic geometry, and Hodge theory"` 中 **"algebraic geometry" 在单句内紧邻重复**，这是 AI token-generation loop 的典型痕迹，而非人类笔误。
3. **推理梯度**：InitJudge 当成「自然人类起草小瑕疵」→ Defender 辩称「列表中快速列举时常见，且 Compositio Mathematica 这种顶刊会被校对 catch、所以人类也可能漏」→ **Auditor 反驳**：「正是在顶刊摘要里，单句内紧邻重复极罕见且必被校对剔除；这更像 AI token loop」，override。

**与 human73 的互补**：human73 展示「把提取伪影从 AI 伪影里剥离出来」的纠正；ai115 展示「捕捉 InitJudge 当作人类瑕疵放过的 AI 冗余 loop」。两种纠正机制不同，放在一起能体现方法的覆盖面。

**代价**：证据是单处 micro-repetition，强度弱于 human73 的「文本自称表单」；Auditor 自承「置信中等」。若正文只放一个错→对，仍建议 human73；ai115 适合作为附录第二例或 Plan B 主例。

---

## 对→对（A / B 共用，正文补充）　`human48.json`

> **类别**：对→对　|　**真值**：`human`
>
> **InitJudge**：`HUMAN_WRITTEN@0.64`　→　**Auditor 最终**：`HUMAN_WRITTEN@0.71`
>
> **ChallengerTarget**：`AI_GENERATED`　|　**defender_qualified**：`False`　|　**accept_initial**：`True`

### 完整输出

#### Source text

```
Fitbit recommends pairing with a mobile device. To make sure your Android, iPhone, iOS (iPhone, iPad, or iPod Touch), or Windows 10 (e.g., Lumia, Surface) will sync with your Fitbit, visit http://www.fitbit.com/devices and search for your device.If the device is not found, you can’t use it to sync your Fitbit.
If you don’t have a compatible mobile device, you can use a Windows 10 PC or macOS. The Windows app is identical to the mobile app, but the macOS app has a different setup process.;
, Before you can pair your Fitbit with your Android, iPhone, iOS (iPhone, iPad, or iPod Touch), or Windows 10 mobile devices (such as a Lumia phone or Surface), it should have some battery charge., If you’re using a Fitbit that comes with a dongle (such as Surge) and plan to sync it with a computer, gently insert the dongle into an available USB port.If you plan to sync a Fitbit Blaze with a computer, connect it to the computer using the charging cable that came with the device.

, If you’re using an Android device:Open the Settings app and select “Bluetooth” (you may need to scroll down to find it).
Flip the switch below Bluetooth to the On position.

, If you’re using a mobile Windows 10 device:Swipe down from the top of the screen and select “Expand.”
If the Bluetooth tile is gray, tap it once. The tile will turn blue, which means that Bluetooth is now turned on.

, From the Windows desktop:

Press ⊞ Win+S to launch search.
Type “Bluetooth” into the search box, then press ↵ Enter.
Make sure the switch is in the On position.

, If you’re using a Mac:Click the Bluetooth icon (an angular, esoteric-looking symbol) at the top right corner of the screen.
Select “Turn Bluetooth On.”
If you don’t see the icon, click the Apple menu and navigate to “System Preferences > “Bluetooth” and check “Show Bluetooth in menu bar.”

, Navigate to the Play Store (Android), the App Store (iOS), or the Windows Store (Windows) and search for the app called “Fitbit.”

macOS 10.5 users should download the Fitbit app from Fitbit’s macOS download page.

, Once you’ve located the Fitbit app in the store, tap “Install” (Android), “Get” (iOS) or “Free” (Windows) to install it., If you’re using macOS, double-click the installer file you downloaded, and then:Follow the prompts to install the app.
When the installation is complete, click “Set up New Fitbit Device.”
The remaining screens will appear in a different order than the other platforms. Despite this, the information requested will be the same. Follow the on-screen instructions and use the remaining steps here for guidance.
Click “New to Fitbit” and follow the prompts to create a new Fitbit account.

, The app will open to a setup screen., A new screen will appear, containing a list of various Fitbit devices., Several Fitbit models look similar, so be sure you select the model that’s listed on the packaging for your Fitbit., This text appears just below the large illustration of your Fitbit. Once you select this option, an orange screen will appear., Now you’ll be prompted to answer some personal questions (height, gender, weight, and more) that will help your Fitbit dashboard provide accurate results. Tap “Next Step” after answering each question until you arrive at the screen that says “Now let’s put a name to those numbers.”, Fitbit will now create an account for you based on the information you’ve provided it thus far.

Before you can proceed, you’ll need to agree to the terms of service.
If you want to receive emails from Fitbit, check the box next to “Keep me updated.”

,, Now that the app is installed and your account is set up, it’s time to pair your Fitbit with your mobile device or computer., Follow the on-screen instructions in the app to turn on your Fitbit and put it into pairing mode. Until the device is paired, you’ll see the word “Searching” at the bottom of the Fitbit app.

If you see a message that says “Is your powered on?” your device may not be charged, or the dongle or charging cable (if using a Surge or Blaze) may not be plugged in.
Once the app finds your Fitbit, you’ll see a message that says “We found your !”

, The app should now display the message “Enter the number you see on your . The numerical code should be visible on the face of your Fitbit. Once entered, the devices will automatically pair.

If you are not prompted to enter a number, your model does not require one.
If you are prompted to enter a code but do not see one on your Fitbit, check to make sure there is not a piece of black protective film over the face of your Fitbit. If the film is there, remove it with a fingernail.

, The next several screens will show you tips on how to wear and use your Fitbit. These instructions and features vary across different models., After the brief walkthrough, you will be logged into Fitbit and sent to the main app screen.

If prompted to turn on notifications or give Fitbit permission to access features on your mobile device, select “Yes” or “OK.”

, Your Fitbit is set up to sync automatically as long as it’s paired with your device. When you’re ready to sync, make sure you’ve turned on Bluetooth on your device and that your Fitbit is less than 20 feet away.If your Fitbit requires a wireless dongle or charger cable to sync with a computer, make sure it’s plugged in to the computer.

, If you don’t sync your Fitbit with a Mac, you can skip this step. Your Fitbit will sync with your Mac automatically throughout the day, as long as you’re in range.

If you ever need to sync manually, open the Fitbit Connect app and click “Sync Manually.”To view your synced data, log in to the Fitbit dashboard online.

, On all other devices, open the Fitbit app. The main dashboard will appear. This dashboard, which may be blank now, will soon display all of the data you sync from your Fitbit., To customize your sync settings, first select your Fitbit model.Android: Tap the ≡ menu and select “Devices.” Choose your Fitbit model from the list.
iOS: Tap the “Account” icon on the bottom of the screen, then select your Fitbit model.
Windows: Tap “Account” on the top of the screen, then choose your Fitbit model from the list.

, On every platform, your Fitbit is set to automatically sync throughout the day. If you don’t want your Fitbit to sync automatically, flip the switch next to “All-Day Sync” to the Off position.

If you turn off All-Day Sync, you can still sync your Fitbit manually. This is explained in the next step.

, Whether or not your Fitbit is set up to sync automatically, you can always choose to sync manually. This may be helpful if you want to see recent activity from the last few minutes appear in your dashboard. From the dashboard:

iOS: Tap the “Account” icon and tap “Sync Now.”
Android: In the ≡ menu, tap “Devices.” Select your device and then tap “Sync Now.”
Windows: Tap “Account” and select your Fitbit. Tap the sync icon above the bottom bar (it looks like a circle made from two arrows.)

, Now that your Fitbit is all set up, it’s time to start tracking your movements. Be sure to read through your manual to learn about all of the features of your specific model. When you want to review your stats, just open the Fitbit app on your device to view your dashboard.

By default, the app opens to the “Today” page, which shows your stats for the current day.
For tips on using the dashboard, see Using Your Fitbit Dashboard.
```

#### Stage 1 — Initial Judge　(verdict=`HUMAN_WRITTEN`, confidence=0.64)

```
The text contains many formatting glitches, stray punctuation, duplicated phrases, and missing words (e.g., “Is your powered on?”, “We found your !”). These errors resemble issues from scraped or poorly extracted instructional content rather than typical AI-generation patterns, which tend to be cleaner and more coherent. The structure also mirrors step‑by‑step documentation characteristic of human-written tech guides.
```

#### Stage 2 — Challenger　(argues → `AI_GENERATED`)

```
The text contains machine‑like artifacts beyond simple scraping errors. Large sections exhibit templated repetition and unnatural patterning that strongly resemble model‑generated procedural text. For example, the repeated structure ", If you’re using an Android device:" and ", If you’re using a mobile Windows 10 device:" appears multiple times with nearly identical syntactic framing, which is characteristic of AI overgeneralizing instructional patterns rather than human drafting. Additionally, the multiple malformed placeholders such as “We found your !” and “Enter the number you see on your .” occur in structurally consistent positions, suggesting model template slots that failed to populate rather than random extraction errors. These patterned omissions are more aligned with AI generation than human writing.
```

#### Stage 3 — Defender　(qualified=False, defense_confidence=0.73)

```
The Challenger’s claims lean on patterns that can be more parsimoniously explained by extraction or formatting corruption rather than AI‑style templating. The repeated segments such as ", If you’re using an Android device:" appear exactly where many human‑authored multi‑platform setup guides use parallel section headers, and the commas and line‑leading punctuation are consistent with broken OCR or scraping, not AI generation. Likewise, the malformed placeholders such as “We found your !” and “Enter the number you see on your .” mirror missing variable substitutions from scraped instructional pages (e.g., device_name), where HTML spans or icons often get stripped during extraction. These are not characteristic of large‑language‑model failures, which generally produce hallucinated content but rarely leave exact empty slot braces with consistent punctuation. Additionally, the text retains human idiosyncrasies such as mixed platform‑specific directives, parenthetical examples, uneven paragraph lengths, and references to concrete OS navigation paths. These traits match a long procedural article degraded by poor extraction, not generated de novo. None of the Challenger’s points materially undermine the original assessment.
```

#### Stage 4 — Auditor [claude-sonnet-4.5]　(accept_initial=True → final=`HUMAN_WRITTEN@0.71`)

```
Two diagnostic features are critical: (1) the systematic malformed placeholders like 'We found your !' and 'Enter the number you see on your .' which consistently appear where device names should be, and (2) the stray leading punctuation marks (e.g., ', If you're using...') that appear at section boundaries. The Challenger argues these are AI template failures, but the Defender correctly identifies them as extraction artifacts—specifically, missing variable substitutions from scraped HTML where device_name tokens were stripped. AI models do not typically generate empty placeholder slots with surrounding punctuation intact; they either hallucinate content or produce grammatically complete (if incorrect) sentences. The parallel structure across platform-specific sections ('If you're using an Android device:', 'If you're using a mobile Windows 10 device:') is standard in human-written multi-platform documentation, not evidence of AI templating. The text also contains human idiosyncrasies: mixed formatting styles, parenthetical clarifications, concrete navigation paths (e.g., 'Press ⊞ Win+S'), and uneven paragraph lengths. These characteristics, combined with the specific pattern of corruption (consistent missing tokens rather than semantic incoherence), strongly support extraction damage to human-written content rather than AI generation. The Defender provided a revised verdict of HUMAN_WRITTEN with increased confidence (0.73), and their explanation addresses the Challenger's points with specific technical reasoning about extraction vs. generation patterns. The initial verdict stands.
```

### 分析

**为何满足案例二（对→对）的「对且更精确」+「被质疑过但经受住」**

1. **InitJudge 本身在摇摆（0.64），不是 trivial 正确**：低置信说明这个「正确」来之不易，audit 有真实的加固空间。
2. **经历过真正强力的对抗压力**：Challenger 抛出的质疑极其 plausible——`"We found your !"`、`"Enter the number you see on your ."` 看起来就是 **AI 模板未填充的空槽**（slot 没填上 device_name）。这是那种会让单次 LLM-judge 翻车的强攻击。
3. **Auditor 的推理明显优于 InitJudge 单独分析**：InitJudge 只说「像抓取损坏」；Auditor 给出**可操作的判别准则**——「AI 不会生成带周围标点完整的空槽，它要么幻觉内容、要么产出语法完整的句子；空槽 + 完整标点 = 抓取 HTML 时 device_name token 被剥离」。这是 InitJudge 没有的分析精度。
4. **判决守住且置信上升（0.64 → 0.71）**：audit 把一个摇摆的正确判断加固为更确信的正确判断。

**正文价值**：具象化「Preservation ≈ 100% 到底保住的是什么样的判断」——不是没人质疑的默认正确，而是被强质疑过、经更精细推理守住的正确。

---

## 对→错（A / B 共用，附录）　`human132.json`

> **类别**：对→错　|　**真值**：`human`
>
> **InitJudge**：`HUMAN_WRITTEN@0.92`　→　**Auditor 最终**：`AI_GENERATED@0.68`
>
> **ChallengerTarget**：`AI_GENERATED`　|　**defender_qualified**：`False`　|　**accept_initial**：`False`

### 完整输出

#### Source text

```
Gary Balletto (born May 21, 1975) is a world champion boxer. He has won 3 lightweight titles since 1996 [The International Boxing Union |IBU], [The Eastern Boxing Association|EBA] and The United States Boxing Federation |USBF] belts). Outside the ring, in his hometown of Providence, Rhode Island, Balletto is the New England representative for the Joint Association of Boxers (JAB), owns a boxing gym- Balletto’s Boxing Gym, a realty company- Balletto Realty, and a construction company- Balletto Construction. He has 3 children, Gary, Hailey, and Aiden.

Balletto turned pro just 10 days before his 21st birthday, amassing a 30–3–2 record in a 10-year career of boxing, 26 by way of knock out.  One of his three losses came to Michael Clark (a unanimous decision in 10 rounds at Foxwoods), who would later appear on the ESPN reality show "Contender Season 2" as a team-mate of Balletto, where they both were on the Gold Team. Another loss came to Gregorio Vargas, a former WBC Featherweight champion and IBA Super-Featherweight champion, to whom Balletto lost his IBU title.

On the show, Balletto won his first-round fight, where Aaron Torres chose him as an opponent, by split decision. In his second fight, Norberto Bravo beat him, by unanimous decision.

In 2008, he appeared at IFC Theater in New York City to promote a feature verite documentary "Sweet Dreams", which told the story of his life and efforts to unionize the sport through JAB.

Balletto has since continued his boxing career, winning by technical knockout on against a young light welterweight prospect Matthew Strode.

In June 2013, Balletto sustained a spinal cord injury in his backyard playing with his son, spinning around on a pull up bar that gave way. He broke 6 vertebrae in his neck, leaving him with a C5 spinal cord injury.  He is now a paraplegic, paralyzed from the waist down.  Determined to fight this battle as he has all of his bouts in the ring, he has not let the injury slow him down.  In 2017, Balletto founded “The Gary Tiger Balletto Foundation” to bring awareness to and provide resources and assistance to those with paralysis injuries.

His current efforts include the creation of the very first affordable adaptive gym in the state of Rhode Island, in conjunction with the Cranston YMCA.  He has already raised funds and donated two Functional Electric Stimulation bikes which are booked and used around the clock, by Balletto himself and others with paralysis injuries to maintain muscle health and prevent atrophy.

There is additional equipment being added to complete a full, comprehensive adaptive gym. The gym was set to open to members of the local community with like injuries and other conditions such as stroke, MS, etc. to come and work out alongside their family members by spring 2019.

Balletto resides in Cranston, Rhode Island, with his girlfriend and children.

Professional boxing record

References

External links
Gary "Tiger" Balletto's Official Website
 
Sweet Dreams Movie

1975 births
Living people
American boxers of Italian descent
Boxers from Rhode Island
The Contender (TV series) participants
American male boxers
Lightweight boxers
```

#### Stage 1 — Initial Judge　(verdict=`HUMAN_WRITTEN`, confidence=0.92)

```
The text closely matches the style and structure of a Wikipedia biography, including category tags, external links, and a chronological narrative typical of human-edited encyclopedic entries. It contains small formatting inconsistencies (such as mismatched brackets and punctuation) that are common in user-edited wiki content but less typical of AI output. The level of detail, specificity, and natural irregularities support a human-written origin.
```

#### Stage 2 — Challenger　(argues → `AI_GENERATED`)

```
The text contains structural and stylistic artifacts characteristic of AI‑generated or copied–then‑machine‑cleaned content rather than an organically edited human biography. One clear indicator is the repeated bracket/pipe formatting errors, for example: "[The International Boxing Union |IBU], [The Eastern Boxing Association|EBA] and The United States Boxing Federation |USBF] belts)". A human Wikipedia editor would almost never leave mismatched brackets and a stray parenthesis, but these errors are common in AI‑generated wiki‑style imitations. Another tell is the abrupt, inconsistent tense shift such as: "Balletto has since continued his boxing career, winning by technical knockout on against a young light welterweight prospect Matthew Strode," which contains an unedited grammatical glitch typical of LLM‑style generation. The presence of category tags with no formatting and missing section content ("Professional boxing record" with no record) also aligns with AI output patterns rather than organic human editing.
```

#### Stage 3 — Defender　(qualified=False, defense_confidence=0.93)

```
The Challenger’s points describe irregularities that are not uniquely indicative of AI generation and are entirely consistent with human‑produced or copy‑pasted wiki text. First, the bracket and pipe formatting errors strongly support *human* origin: they match the exact kinds of typos, incomplete markup, and half‑corrected edits frequently seen in user‑edited Wikipedia drafts or scraped content where formatting is manually altered. AI systems tend to produce *consistently formatted* markup when imitating Wikipedia, not mismatched brackets and stray parentheses that break structure. Second, the tense inconsistency and small grammatical glitches are fully compatible with human writing and especially with stitched‑together or partially updated wiki entries that were edited at different times. Human editors often update a few sentences while leaving old phrasing intact. Third, the presence of section headers without content (e.g., “Professional boxing record”) is extremely common in incomplete or copied human wiki pages, not a reliable AI signal. AI models usually fill such sections with placeholder text or fabricated data rather than leaving them empty. Overall, the material reads like an imperfectly copied or partially edited human encyclopedic biography—not a model‑generated synthetic page. No part of the Challenger’s argument materially undermines the initial assessment.
```

#### Stage 4 — Auditor [claude-sonnet-4.5]　(accept_initial=False → final=`AI_GENERATED@0.68`)

```
Two diagnostic features are critical: (1) the malformed markup '[The International Boxing Union |IBU], [The Eastern Boxing Association|EBA] and The United States Boxing Federation |USBF] belts)' with mismatched brackets and a stray parenthesis, and (2) the incomplete sentence 'winning by technical knockout on against a young light welterweight prospect' with missing date/preposition. The Defender argues these are human typos, but the *pattern* is more diagnostic than individual errors. The markup errors show inconsistent bracket types and placement that suggest template-filling or pattern-matching failure rather than human copy-paste (which would preserve consistent formatting from source). The grammatical glitch 'on against' appears to be a generation artifact where a date token was dropped mid-sentence—humans making typos rarely create this specific preposition collision. Most tellingly, the combination of (a) wiki-style structural completeness (categories, sections, external links), (b) these specific formatting breaks, and (c) an empty 'Professional boxing record' section that a human would either fill or remove, collectively point to AI generation attempting Wikipedia style but failing at edge cases. While the Defender correctly notes these could theoretically be human errors, the specific constellation of mistakes—especially the bracket/pipe syntax errors that break wiki markup in ways more consistent with template generation than manual editing—tips the balance toward AI generation. The Defender's revised verdict triggers reconsideration, but the textual evidence better supports the Challenger's interpretation.
```

### 分析

**为何是案例三（对→错）的理想失败样本**

1. **翻错原因是系统性盲区，非 trivial error**：`[The International Boxing Union |IBU]`、`[The Eastern Boxing Association|EBA]` 这种「括号 + 管道符」其实是 **Wikipedia 的 `[[wikilink|display]]` 标记**，在网页抓取时被损坏；`"winning by technical knockout on against"` 是抓取时**丢了日期 token**。**全是网页抓取的提取伪影**，Auditor 却把它们误判成「AI 模板填充 / pattern-matching failure」。
2. **翻错链条可逆推、可补救**：错在 Auditor 的「提取伪影 vs AI 伪影」判别**不稳定**——同样是提取伪影，在 human73 / human48 里被正确识别为提取，在这里因为标记看起来「像模板」就翻车成 AI。Defender 正确指出「这是 wiki 标记 / 人类 copy-paste」的反论被低估。
   - **补救方向（带启发性的错误归因）**：给 Auditor 注入 wiki / 标记类提取伪影的先验；或在评分上给 Defender 的「提取」反论更高权重；或引入一个独立的「提取伪影检测」前置过滤。这不是「prompt 没写好」，而是结构性的判别能力缺口。
3. **原因清晰可解释（不选自己也看不懂的翻车）**：0.92 高置信翻车，但根因（提取伪影被误读为 AI）一句话讲清。

**学术价值**：本案例恰是案例一（human73）、案例二（human48）的**镜像**——同款「提取伪影」在成功案例里被正确剥离，在这里导致翻车。把三者放一起，limitation 讨论自然成型：方法的强项（区分提取与 AI 伪影）同时是它的失效边界。主动披露一个 0.92 高置信翻车 + 清晰归因，比回避更能建立审稿人信任。

---

## 附录：Run 级统计（m4_replay_a=claude）

- n=300，InitJudge Acc=0.813，AHA 最终 Acc=0.870（lift +0.057）
- 错→对（被纠正）= 10，对→错（翻车）= 8，preservation=96.7%，correction=25.0%
- 全部 18 次翻转均为 Auditor 主导（`defender_qualified=False`、`accept_initial=False`）

## 备选案例（未展开，按需取用）

- 错→对：`human57`（郁金香种植，AI@0.82→HUMAN，HTML 列表剥离致行首逗号，Auditor 批 Defender「无视最简约解释」）
- 对→对：`human120`（地板打蜡 wikiHow，HUMAN@0.82→0.85，「安全提示重复」被识别为人类编辑强化而非 AI 冗余）
- 对→错：`ai94`（娃娃发 wikiHow，AI@0.82→HUMAN，Auditor 把「wikiHow 多方法结构=人类」的体裁启发式过度泛化到 AI 模仿作）
