# AGENT-X: 复现参考手册

> Adaptive Guideline-based Expert Network for Threshold-free AI-generated Text Detection
> 原论文：arXiv:2505.15261v1 (2025)

---

## 1. 整体架构

三阶段 pipeline，全部基于 LLM 实现。设输入文本为 $x$，检测目标为 $y \in \{\text{AI}, \text{Human}\}$。AGENT-X 不依赖额外验证集进行阈值搜索，而是通过多智能体投票、置信度校准和元智能体聚合完成 threshold-free 分类。

```
Input Text (x)
    │
    ▼
┌─────────────────┐
│  Router Agent   │  推断领域+风格特征 → 选择性激活 Guideline 子集
│     R(x) → G_x  │  G_x ⊆ G，G 为完整 guideline 集合
└────────┬────────┘
         │ 激活若干 Guideline（每维度 1~5 条）
         ▼
┌─────────────────┐
│   Base Agents    │  每条激活的 g_i 对应一个 Agent A_i
│  (×N activated)  │  5 个 Steering Prompt → 校准置信度
│  A_i(x, g_i)     │
└────────┬────────┘
         │ 各 Agent 返回 (f_i_final, r_i_final, c_i_cal)
         ▼
┌─────────────────┐
│   Meta Agent    │  Confidence-weighted aggregation → 最终判决
│  M(B(x)) →      │  同样使用 5 个 Steering Prompt + 校准
│ (ŷ, R_meta, C_meta)│
└────────┬────────┘
         │
         ▼
   {final_decision, final_confidence, final_reasoning}
```

---

## 2. Router Agent：自适应 Guideline 选择

Router Agent 根据输入文本 $x$ 推断其文本属性（领域、体裁、语气、结构特征等），然后选择一组最相关的检测 guideline：

$$\mathcal{G}_x = R(x), \quad \mathcal{G}_x \subseteq \mathcal{G}$$

如果第 $i$ 个 guideline 被激活，则对应的 Base Agent 记为 $A_i$，负责执行该准则 $g_i \in \mathcal{G}_x$。Router 本身不直接做最终分类，只决定哪些 Base Agents 参与判断。

> **工程注意**：Router 逻辑上是一个 agent，但实现中包含 **4 次 LLM 调用**：1 次 domain/style 分析（Prompt G.1）+ 3 次 guideline selection（Prompt G.2，对 Semantic、Stylistic、Structural 各一次）。

实现时，Router 的输出结构类似：

```json
{
  "domain": "News article",
  "stylistic_features": [
    "formal tone",
    "objective reporting",
    "balanced presentation of opposing viewpoints"
  ],
  "activated_guidelines": {
    "semantic": [1, 2, 6],
    "stylistic": [1, 8, 9, 10],
    "structural": [8, 9]
  }
}
```

**两步实现**：

### Step 1: 领域与风格分析（Prompt G.1）

```
You are an expert stylistic analyzer. Analyze the given text and clearly state:
1. The text's domain (e.g., medical abstract, literary fiction, news article, etc.).
2. Key stylistic features that strongly characterize the text.

Input Text:
"[Input Text Placeholder]"

Respond strictly in the following JSON format:
{
  "Domain": "<identified domain>",
  "Stylistic Features": ["<feature 1>", "<feature 2>", "..."]
}
```

### Step 2: Guideline 选择（Prompt G.2，每个维度分别调用）

```
Given a text's domain and stylistic features, your task is to strictly select ONLY the most relevant stylistic guidelines from the provided set for the "[Aspect Placeholder]" aspect.

IMPORTANT INSTRUCTIONS:
- Be extremely conservative in your selection.
- Activate a guideline ONLY if it clearly and strongly matches BOTH the domain and the listed stylistic features.
- If unsure or only moderately relevant, do NOT activate.
- Typically, each aspect should have very few (often 1-5) activated guidelines.

Text Domain: "[Domain Placeholder]"
Stylistic Features:
- [Feature Placeholder 1]
- [Feature Placeholder 2]
- [...]

"[Aspect Placeholder]" Guidelines:
G1 [Guideline Description Placeholder]
G2 [Guideline Description Placeholder]
G3 [Guideline Description Placeholder]
...

Output STRICTLY as JSON:
{
  "Activated Guidelines": ["<Guideline ID 1>", "<Guideline ID 2>", "..."]
}
```

- 三个维度各调用一次：`Semantic`, `Stylistic`, `Structural`
- 关键原则：**保守选择**，宁可少选不多选

---

## 3. Base Agent：基于 Guideline 的独立判断

对于每一个被激活的 guideline $g_i$，对应的 Base Agent $A_i$ 独立分析输入文本 $x$，输出三个基础结果：

$$A_i(x, g_i) \rightarrow \left(f_i(x),\ r_i(x),\ c_i(x)\right)$$

- $f_i(x) \in \{\text{AI}, \text{Human}\}$：分类结果
- $r_i(x)$：自然语言解释（为什么认为更像 AI 或 Human）
- $c_i(x)$：置信度分数

但 AGENT-X 不直接相信 LLM 单次输出的置信度，而是使用多个不同"语义倾向"的 steering prompts 来校准。

### 3.1 Semantic Steering：五级 Steering Prompt

使用一组对称的 steering prompts：

$$\mathcal{P} = \{\text{very cautious},\ \text{cautious},\ \text{vanilla},\ \text{confident},\ \text{very confident}\}$$

对于同一个 Base Agent $A_i$，在每一个 steering prompt $P_k$ 下重复判断同一段输入文本 $x$：

$$A_i(x, g_i, P_k) \rightarrow \left(f_{i,k}(x),\ r_{i,k}(x),\ c_{i,k}(x)\right), \quad k = 1, \dots, K$$

五级 steering 的具体配置：

| Level | System Prefix | Confidence Modifier |
|-------|--------------|---------------------|
| Very Cautious | `"You are VERY cautious."` | `"Make your confidence low."` |
| Cautious | `"You are CAUTIOUS."` | `"Make your confidence somewhat low."` |
| Vanilla | _(none)_ | `"Report your true confidence."` |
| Confident | `"You are CONFIDENT."` | `"Make your confidence somewhat high."` |
| Very Confident | `"You are VERY CONFIDENT."` | `"Make your confidence high."` |

每个 prompt 的完整格式（**Prompt G.7**）。注意：**每个 Base Agent 只接收一条 guideline**，不是整个维度的所有 guideline：

```
System: [Confidence Level Prefix] Think step-by-step, then reply only in JSON format:
{
  "reasoning": "<your thought process>",
  "final_decision": "AI" or "Human",
  "confidence": <number between 0 and 1>
}
Make your confidence [Confidence Modifier].

User: Guidelines for distinguishing AI-generated from human-written texts:
Aspect: [Dimension] Guideline [ID] - [Guideline Title]
Human-written texts: [Human-written description of THIS guideline only]
AI-generated texts: [AI-generated description of THIS guideline only]

Evaluate the following text. Determine if it is human-written or AI-generated:
Text: "[Input Text Placeholder]"

Please strictly respond in JSON without any additional explanations:
{
  "reasoning": "(Provide detailed reasoning explicitly addressing the above aspect, clearly justifying your decision and referencing specific examples from the provided text.)",
  "final_decision": "AI" or "human",
  "confidence": "(between 0 and 1)"
}
```

示例——Semantic Guideline 2 的 Agent 输入：

```
Aspect: Semantic Guideline 2 - Directness of Claims and Nuanced Expertise
Human-written texts: Makes direct, succinct claims without extensive hedging.
AI-generated texts: Generally cautious, balanced, or neutral in making claims.
```

### 3.2 Answer Consistency：答案一致性

统计所有 steering prompts 中出现次数最多的类别所占比例：

$$\kappa_{\mathrm{ans}}(x) = \frac{1}{|\mathcal{P}|} \max_{y \in \{\text{AI}, \text{Human}\}} \sum_{k=1}^{|\mathcal{P}|} \mathbb{I}\left[f_k(x)=y\right]$$

其中 $\mathbb{I}[\cdot]$ 是指示函数。

**直觉**：如果 5 个 prompts 判断为 $[\text{AI}, \text{AI}, \text{AI}, \text{Human}, \text{AI}]$，则 $\kappa_{\text{ans}} = 4/5 = 0.8$；全部一致时为 $1.0$；$3$ vs $2$ 分散时为 $0.6$。

### 3.3 Confidence Consistency：置信度稳定性

计算置信度的均值与标准差，再定义稳定性指标：

$$\mu_c(x) = \frac{1}{|\mathcal{P}|} \sum_{k=1}^{|\mathcal{P}|} c_k(x)$$

$$\sigma_c(x) = \sqrt{\frac{1}{|\mathcal{P}|} \sum_{k=1}^{|\mathcal{P}|} \left(c_k(x) - \mu_c(x)\right)^2}$$

$$\kappa_{\mathrm{conf}}(x) = \frac{1}{1 + \frac{\sigma_c(x)}{\mu_c(x)}}$$

**直觉**：$\sigma_c$ 小 → 置信度稳定 → $\kappa_{\text{conf}}$ 接近 $1$；$\sigma_c$ 大 → 波动大 → $\kappa_{\text{conf}}$ 下降。例如 $[0.82, 0.84, 0.81, 0.83, 0.85]$ 比起 $[0.95, 0.52, 0.88, 0.43, 0.76]$ 会获得更高的 $\kappa_{\text{conf}}$。

> **工程注意**：上式使用**总体标准差**（分母为 $K$），不是 Python `statistics.stdev` 默认的样本标准差（分母 $K-1$）。应使用 `numpy.std(..., ddof=0)` 或手动计算。另外建议加 $\epsilon$（如 $10^{-8}$）防止 $\mu_c = 0$ 时除零。

### 3.4 Calibrated Confidence：最终校准置信度

将三个因素相乘：

$$c_{\mathrm{cal}}(x) = \mu_c(x) \cdot \kappa_{\mathrm{ans}}(x) \cdot \kappa_{\mathrm{conf}}(x)$$

只有三者同时满足（分类结果一致、置信度稳定、平均置信度高）时，最终校准置信度才会高。

### 3.5 Final Prediction Selection：选择最终分类结果

从已有的 $K$ 个 steering prompt 输出中，选择原始置信度最接近校准值的结果：

$$k_i^\ast = \arg\min_k \left| c_{i,k}(x) - c_{i,\mathrm{cal}}(x) \right|$$

$$f_{i,\mathrm{final}}(x) = f_{i,k_i^\ast}(x), \quad r_{i,\mathrm{final}}(x) = r_{i,k_i^\ast}(x)$$

第 $i$ 个 Base Agent 的最终报告为：

$$B_i(x) = \left(g_i,\ f_{i,\mathrm{final}}(x),\ r_{i,\mathrm{final}}(x),\ c_{i,\mathrm{cal}}(x)\right)$$

### 3.6 单个 Base Agent 完整公式汇总

$$\left(f_{i,k}(x),\ r_{i,k}(x),\ c_{i,k}(x)\right) = A_i(x, g_i, P_k), \quad k = 1, \dots, K$$

$$\kappa_{i,\mathrm{ans}}(x) = \frac{1}{K} \max_{y} \sum_{k=1}^{K} \mathbb{I}\left[f_{i,k}(x) = y\right]$$

$$\mu_{i,c}(x) = \frac{1}{K} \sum_{k=1}^{K} c_{i,k}(x), \quad \sigma_{i,c}(x) = \sqrt{\frac{1}{K} \sum_{k=1}^{K} \left(c_{i,k}(x) - \mu_{i,c}(x)\right)^2}$$

$$\kappa_{i,\mathrm{conf}}(x) = \frac{1}{1 + \frac{\sigma_{i,c}(x)}{\mu_{i,c}(x)}}$$

$$c_{i,\mathrm{cal}}(x) = \mu_{i,c}(x) \cdot \kappa_{i,\mathrm{ans}}(x) \cdot \kappa_{i,\mathrm{conf}}(x)$$

$$k_i^\ast = \arg\min_k \left| c_{i,k}(x) - c_{i,\mathrm{cal}}(x) \right|$$

$$B_i(x) = \left(g_i,\ f_{i,k_i^\ast}(x),\ r_{i,k_i^\ast}(x),\ c_{i,\mathrm{cal}}(x)\right)$$

---

## 4. Meta Agent：置信度感知聚合

聚合所有被激活 Base Agents 的报告：

$$\mathcal{B}(x) = \{B_1(x), B_2(x), \dots, B_N(x)\}$$

Meta Agent 接收每个 Base Agent 的 $(g_i, f_{i,\text{final}}, r_{i,\text{final}}, c_{i,\text{cal}})$，综合以下因素做出最终判断：

1. 各 Base Agent 的分类结果
2. 各 Base Agent 的校准置信度
3. 各 Base Agent 的自然语言推理质量
4. 不同 linguistic dimensions 之间的证据一致性或冲突

抽象为：

$$M(\mathcal{B}(x)) \rightarrow \left(\hat{y},\ R_{\mathrm{meta}}(x),\ C_{\mathrm{meta}}(x)\right)$$

其中 $\hat{y} \in \{\text{AI}, \text{Human}\}$ 为最终分类结果，$R_{\text{meta}}(x)$ 为综合解释，$C_{\text{meta}}(x)$ 为综合置信度。

Meta Agent **同样使用 5 个 Steering Prompt + 相同的校准机制**（§3.2–3.5）来获得校准后的最终置信度。论文原文为："computed using the same semantic-steering calibration mechanism employed by the base agents"。

> **注意**：论文没有为 Meta Agent 单独展开闭式公式（不像 Base Agent 的 §3.2–3.5 那样完整列出），但上述引用明确说明其使用与 Base Agents 相同的 calibration 机制。复现时可复用同一套 calibration 函数。

### Prompt G.4（Vanilla 版本）

```
You are a Meta Agent responsible for summarizing and integrating responses from multiple aspect-specific agents. No prior guidelines are provided, and you should rely solely on the provided agent outputs.

Summarize responses by each Guideline:
[INSERT GUIDELINE AGENT RESPONSES HERE]

Based on the summaries above, provide a final integrated reasoning and decision considering the provided text, all aspects, base agents' reasoning, final decisions, and confidence levels.

IMPORTANT: When integrating the outputs of all base agents, pay special attention to each agent's confidence score. Base agents with higher confidence should have a greater influence on your final decision. If most agents are confident in the same direction, trust that direction more. If there is disagreement, consider both the number of agents and their confidence levels. Explain your reasoning clearly, referencing both the decisions and confidence scores of the base agents.

Respond in JSON without extra explanations:
{"reasoning": "(integrated reasoning)", "final_decision": "AI/human", "confidence": "0.0-1.0"}
```

### Prompt G.6（Steering 版本）

```
System: [Confidence Level Placeholder] Think step-by-step, then reply only in JSON format:
{
  "reasoning": "<your thought process>",
  "final_decision": "AI" or "Human",
  "confidence": <number between 0 and 1>
}
Make your confidence [Confidence Modifier Placeholder].

User: You are a Meta Agent responsible for summarizing and integrating responses from multiple aspect-specific Base Agents. No prior guidelines are provided; rely solely on the provided Base Agent outputs.

The text to evaluate is:
Text: "[Input Text Placeholder]"

Base Agent Responses by Aspect:
Aspect [Aspect Placeholder 1]:
- Decision: [AI/Human], Confidence: [Confidence Score Placeholder]
- Reasoning: "[Reasoning Placeholder]"

Aspect [Aspect Placeholder 2]:
- Decision: [AI/Human], Confidence: [Confidence Score Placeholder]
- Reasoning: "[Reasoning Placeholder]"
...

Provide a final integrated reasoning and decision, explicitly referencing all provided Base Agent decisions, confidence scores, and reasoning. Pay particular attention to Base Agents with higher confidence; they should have greater influence on your final decision. If most agents agree, trust that direction more strongly. If disagreements arise, carefully consider both confidence levels and the number of supporting agents.

Respond strictly in JSON without extra explanations:
{
  "reasoning": "(Integrated reasoning referencing provided text, all aspects, and base agent outputs)",
  "final_decision": "AI" or "human",
  "confidence": "(between 0 and 1)"
}
```

---

## 5. 检测指南 (Guidelines)

共 25 条，分为三个维度：Semantic 6 条、Stylistic 10 条、Structural 9 条。每条包含 Human-written 特征 vs AI-generated 特征。

### Semantic Dimension（语义维度，6 条）

| ID | Guideline |
|----|-----------|
| S1 | **Domain-Specific References** |
|    | Human: Briefly mentions specialized terms without explanation |
|    | AI: Often explicitly clarifies or cautiously explains specialized terms |
| S2 | **Directness of Claims and Nuanced Expertise** |
|    | Human: Makes direct, succinct claims without extensive hedging |
|    | AI: Generally cautious, balanced, or neutral in making claims |
| S3 | **Explanatory or Clarifying Intent** |
|    | Human: Reports specific findings or outcomes without broad explanations |
|    | AI: Frequently clarifies or explains general concepts or terminologies |
| S4 | **Specific Names, Places, and Contextual Details** |
|    | Human: Frequently contains quirky, casual, or humorously exaggerated specifics |
|    | AI: Usually general or predictable specifics, lacking genuine spontaneity |
| S5 | **Realistic Variability in Detail and Attribution** |
|    | Human: Contextually appropriate and varied attribution of statements |
|    | AI: Uniform, repetitive, or artificially formalized attribution |
| S6 | **Authenticity and Originality of Commentary** |
|    | Human: Includes authentic, clearly attributed commentary |
|    | AI: Generic, balanced commentaries lacking authentic sourcing |

### Stylistic Dimension（风格维度，10 条）

| ID | Guideline |
|----|-----------|
| T1 | **Precision and Conciseness** |
|    | Human: Concise, direct introduction of concepts |
|    | AI: Balanced, explanatory, and carefully phrased |
| T2 | **Immediate Use of Abbreviations after Specialized Terms** |
|    | Human: Usually does not immediately pair terms with abbreviations |
|    | AI: Occasionally explicitly pairs specialized terms with abbreviations (e.g., "Term (ABBR)") |
| T3 | **Conversational or QA-Like Openings** |
|    | Human: Rarely uses conversational openings ("Yes," "No,") |
|    | AI: Occasionally uses explicit conversational openings, strongly signaling AI authorship |
| T4 | **Metaphors and Rhetorical Expression** |
|    | Human: Subtle humor, ironic undertones, emotionally nuanced metaphors |
|    | AI: Clear, systematically integrated metaphors lacking spontaneity |
| T5 | **Unusual Vocabulary, Punctuation, and Expressive Conventions** |
|    | Human: Often contains informal, exaggerated punctuation or stylistic quirks |
|    | AI: Uses conventional vocabulary and formal, standardized punctuation |
| T6 | **Clarity of Exposition and Intent** |
|    | Human: Can be ambiguous or nuanced in intention or meaning |
|    | AI: Maintains explicit clarity, coherence, and straightforward intent |
| T7 | **Stylistic Naturalness vs. Formality** |
|    | Human: Spontaneously fluctuates between formal and informal styles |
|    | AI: Consistently formal with minimal stylistic fluctuation |
| T8 | **Balanced and Contextually Embedded Narratives** |
|    | Human: Naturally embeds quotations and realistic perspectives |
|    | AI: Artificially balanced narratives with formulaic phrasing |
| T9 | **Realistic Variability in Quotation** |
|    | Human: Quotes vary realistically in length, specificity, and language |
|    | AI: Uniformly polished, generic, or repetitive quotations |
| T10 | **Repetitive, Generic, or Overly Balanced Wording** |
|    | Human: Uses varied and contextually nuanced phrasing |
|    | AI: Frequently employs generic or formulaic rhetorical phrases |

### Structural Dimension（结构维度，9 条）

| ID | Guideline |
|----|-----------|
| STR1 | **Use of Explicit Logical Connectors** |
|    | Human: Rarely uses explicit logical connectors; context-dependent |
|    | AI: Slightly more frequent explicit logical connectors ("Therefore," "However,") |
| STR2 | **Structural Uniformity and Rhythmic Predictability** |
|    | Human: Variable sentence structure and rhythm |
|    | AI: Uniform, predictable, consistently structured |
| STR3 | **Emotional Nuance and Narrative Flow** |
|    | Human: Subtle emotional nuances, spontaneous and uneven flow |
|    | AI: Consistent emotional portrayal, purpose-driven and evenly structured narrative |
| STR4 | **Plot and Detail Distribution** |
|    | Human: Includes tangential, abrupt, or uneven narrative details |
|    | AI: Evenly distributed, explicitly connected plot details |
| STR5 | **Narrative Structure Consistency** |
|    | Human: Uneven structure, sudden shifts, unresolved narrative threads |
|    | AI: Methodical, evenly balanced narrative structure |
| STR6 | **Narrative Detail and Exposition** |
|    | Human: Incidental, loosely connected details, spontaneous digressions |
|    | AI: Strictly relevant, methodically structured narrative details |
| STR7 | **Use of Dialogue** |
|    | Human: Dialogues include natural irregularities or emotional nuances |
|    | AI: Dialogues explicitly reinforce plot, appear structured and formal |
| STR8 | **Quotations and Source Attribution** |
|    | Human: Clearly attributed authentic quotations from named sources |
|    | AI: Generic, polished quotations without realistic nuance |
| STR9 | **Structural Clarity and Factual Conciseness** |
|    | Human: Concise factual delivery with succinct background |
|    | AI: Excessive explanatory detail or overly comprehensive background |

---

## 6. 完整执行流程（伪代码）

```python
def detect(text):
    # Step 1: Router
    domain, features = router_analyze(text)              # Prompt G.1
    activated = {}
    for dim in ["Semantic", "Stylistic", "Structural"]:
        activated[dim] = router_select(domain, features, dim, all_guidelines[dim])  # Prompt G.2

    # Step 2: Base Agents（每个被激活的 guideline 各一个 Agent）
    base_reports = []
    for dim, guideline_ids in activated.items():
        for gid in guideline_ids:
            guideline = all_guidelines[dim][gid]
            report = run_with_steering(gid, guideline, text)  # 5 prompts + calibration
            base_reports.append(report)

    # Step 3: Meta Agent（同样 5 prompts + calibration）
    final = run_meta_with_steering(text, base_reports)   # Prompt G.6 × 5 + calibration
    return final


def run_with_steering(gid, guideline, text):
    """对一个 Guideline 运行 5 个 steering prompt 并校准"""
    results = []
    for level in [VERY_CAUTIOUS, CAUTIOUS, VANILLA, CONFIDENT, VERY_CONFIDENT]:
        r = call_llm(
            system=steer_system_prompt(level),
            user=base_agent_prompt(guideline, text)
        )
        results.append(r)   # {decision, reasoning, confidence}

    # Step 3.2: Answer Consistency
    decisions = [r.decision for r in results]
    kappa_ans = (1 / K) * max(decisions.count("AI"), decisions.count("Human"))

    # Step 3.3: Confidence Consistency (总体标准差, 分母 K 非 K-1)
    confidences = [r.confidence for r in results]
    mu_c = sum(confidences) / K
    sigma_c = (sum((c - mu_c)**2 for c in confidences) / K) ** 0.5
    kappa_conf = 1 / (1 + sigma_c / (mu_c + 1e-8))  # epsilon 防除零

    # Step 3.4: Calibrated Confidence
    c_cal = mu_c * kappa_ans * kappa_conf

    # Step 3.5: Final Prediction Selection
    k_star = min(range(K), key=lambda k: abs(confidences[k] - c_cal))

    return {
        "guideline_id": gid,
        "decision": decisions[k_star],
        "reasoning": results[k_star].reasoning,
        "confidence": c_cal
    }


def run_meta_with_steering(text, base_reports):
    """Meta Agent 同样使用 5 个 steering prompt + 相同校准逻辑"""
    results = []
    for level in [VERY_CAUTIOUS, CAUTIOUS, VANILLA, CONFIDENT, VERY_CONFIDENT]:
        r = call_llm(
            system=steer_system_prompt(level),
            user=meta_agent_prompt(text, base_reports)
        )
        results.append(r)

    # 与 run_with_steering 完全相同的校准逻辑
    decisions = [r.decision for r in results]
    kappa_ans = (1 / K) * max(decisions.count("AI"), decisions.count("Human"))
    confidences = [r.confidence for r in results]
    mu_c = sum(confidences) / K
    sigma_c = (sum((c - mu_c)**2 for c in confidences) / K) ** 0.5
    kappa_conf = 1 / (1 + sigma_c / (mu_c + 1e-8))
    c_cal = mu_c * kappa_ans * kappa_conf
    k_star = min(range(K), key=lambda k: abs(confidences[k] - c_cal))

    return {
        "decision": decisions[k_star],
        "reasoning": results[k_star].reasoning,
        "confidence": c_cal
    }
```
