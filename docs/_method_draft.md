# Method: Adversial Hypothesis Audit (AHA)

## Overview

We propose **Adversial Hypothesis Audit**, a multi-agent framework that improves LLM-based AI-generated text detection through structured adversarial deliberation. Rather than relying on a single LLM call for binary classification, SBD organizes multiple LLM agents into an audit pipeline where each agent plays a distinct role with carefully designed prompts. The framework decomposes the detection task into four sequential stages: an **Initial Judge** provides a first-pass verdict, a **Challenger** adversarially audits that verdict, a **Defender** responds to the challenge, and a final **Auditor** synthesizes all evidence to reach the definitive conclusion.

The key design principle is **role specialization with asymmetric information access**: each agent receives only the information relevant to its role (prior agents' structured outputs, not raw prompts), and its output is constrained to a fixed JSON schema. This prevents agents from simply deferring to or copying each other, and ensures that the final verdict emerges from genuine deliberation rather than rhetorical persuasion.

We further provide a **no-Defender variant** (three-stage pipeline: Initial Judge → Challenger → Auditor) as an ablation to study the Defender's contribution. In this variant, the Auditor evaluates only the Initial Judge and Challenger, using a streamlined prompt that omits all Defender-related guidance.

## Initial Judge

The Initial Judge receives the source text and produces a first-pass binary verdict (AI\_GENERATED or HUMAN\_WRITTEN) along with a confidence score and a textual analysis.

**Role design.** The meta-prompt frames the Initial Judge as an "expert AI text detector" and instructs it to use "careful, text-grounded analysis" while "considering both stylistic evidence and alternative explanations for visible artifacts." The explicit instruction to consider alternative explanations is critical: it prevents the Initial Judge from over-interpreting ambiguous features (e.g., polished phrasing that could result from either human editing or LLM revision) and grounds its analysis in uncertainty awareness from the outset.

**Structured output.** The Initial Judge outputs a JSON object with three fields:
- `verdict`: the binary classification (AI\_GENERATED or HUMAN\_WRITTEN);
- `confidence`: a numeric score in [0, 1];
- `analysis`: 2--3 specific textual features as evidence with explanation.

**Design rationale.** The Initial Judge operates without any knowledge of subsequent stages. Its analysis serves as the "hypothesis" that the rest of the pipeline will scrutinize. By requiring concrete textual features in the analysis, we ensure the Initial Judge commits to explicit evidence that later agents can challenge or defend, rather than producing vague or unfalsifiable reasoning.

## Challenger and Defender

### Challenger

The Challenger receives the Initial Judge's complete output (verdict, confidence, and analysis) and the source text, and produces an adversarial audit.

**Role design.** The meta-prompt frames the Challenger as an "adversarial auditor" whose task is to "present a complete alternative assessment when the initial judgment may be wrong." The Challenger is instructed to provide "textual evidence the Initial Judge missed or misinterpreted" and to explain "why your evidence is more diagnostic." This wording serves two purposes: (1) it forces the Challenger to ground its alternative assessment in specific textual features rather than generic skepticism, and (2) it sets a high bar — the Challenger must argue that its evidence is *more* diagnostic, not merely different.

**Structured output.** The Challenger outputs a JSON object with:
- `challenge`: a complete alternative assessment with text-grounded evidence;
- `target_verdict`: the Challenger's proposed verdict (always the opposite of the Initial Judge's verdict, since its role is adversarial);
- `confidence`: numeric score in [0, 1].

### Defender

The Defender receives the Initial Judge's output and the Challenger's output, and produces a defense of the Initial Judge's verdict.

**Role design.** The Defender occupies a nuanced position: it is tasked with defending the Initial Judge, but is also explicitly instructed to "acknowledge valid points" from the Challenger and "state what specific conditions or uncertainties they introduce." This design prevents the Defender from becoming a pure advocate that mechanically rejects all challenges. Instead, the Defender is expected to give an honest assessment of whether the Initial Judge's verdict holds.

**Structured output.** The Defender outputs a JSON object with three fields that encode a spectrum of responses:
- `defense`: the response text, which should address both the defense and the Challenger's concerns;
- `qualified` (boolean): indicates whether the Defender has substantive reservations about the Initial Judge's verdict. When `qualified=true`, the defense should identify which aspects of the Initial Judge's judgment are weakened and what uncertainties remain. When `qualified=false`, the Challenger's points are acknowledged but the Initial Judge's verdict still holds on balance;
- `revised_verdict` (optional): set only when the Defender believes the Initial Judge's verdict should be changed entirely.

The three output fields create a graduated response structure:
1. **qualified=false, no revised\_verdict**: full defense — the Initial Judge's verdict stands.
2. **qualified=true, no revised\_verdict**: qualified defense — the verdict is weakened but not overturned; the defense text reveals specific uncertainties.
3. **revised\_verdict is set**: concession — the Defender agrees the verdict should change.

This graduated structure is critical because it gives the downstream Auditor richer signals than a simple accept/reject binary. In particular, `qualified=true` without `revised_verdict` captures the common case where the challenge reveals real weaknesses but does not provide sufficient evidence to overturn the judgment entirely.

## Auditor

The Auditor receives the complete audit record — the Initial Judge's verdict and analysis, the Challenger's alternative assessment, and (if present) the Defender's response — plus the original source text, and produces the final verdict.

**Role design.** The meta-prompt frames the Auditor as the "final auditor" whose task is to "analyze the original text, compare the evidence from both sides, and reach the final verdict." The emphasis on analyzing the original text ensures that the Auditor does not degenerate into a mere judge of argument quality — it must ground its decision in the text itself.

**Reasoning procedure.** The Auditor prompt specifies a four-step reasoning chain:
1. **Anchor on the text**: identify 1--2 diagnostic textual features from the original text. This forces text-first reasoning, preventing the Auditor from being swayed by whichever agent presents a more rhetorically compelling argument.
2. **Treat the Initial Judge's verdict as a hypothesis**: the Initial Judge's verdict has no inherent priority. The Auditor evaluates both sides' arguments on their merits against the text.
3. **Evaluate the Challenger**: assess whether its textual evidence genuinely supports an alternative assessment, not merely whether it sounds persuasive.
4. **Evaluate the Defender's response** (when present): if `revised_verdict` is set, this is a strong signal that the challenge has merit; if `qualified=true`, the defense text itself reveals where the Initial Judge's judgment is weakened.

**No-Defender variant.** When the Defender stage is omitted (for ablation), the Auditor's prompt follows the same chain but stops after step 3, producing a three-step reasoning process: anchor on text → treat initial verdict as hypothesis → evaluate Challenger.

**Structured output.** The Auditor outputs a JSON object with:
- `accept_initial` (boolean): whether the Initial Judge's verdict is accepted;
- `verdict`: the final binary verdict (AI\_GENERATED or HUMAN\_WRITTEN);
- `confidence`: numeric score in [0, 1];
- `reason`: the reasoning for the final verdict.

**Information flow.** A key design choice is that each agent receives only the structured JSON outputs of prior agents, not their raw prompts. The Initial Judge sees only the text; the Challenger sees the Initial Judge's verdict, confidence, and analysis; the Defender sees both prior outputs; the Auditor sees all prior outputs. This asymmetric information access, combined with role-specific meta-prompts, ensures that each agent's reasoning is shaped by its designated role rather than by awareness of how other agents were prompted. The final verdict is thus a product of genuine multi-perspective deliberation.
