"""
Detection prompts for Self-Refine baseline detector.

PROPOSER_INITIAL_PROMPT mirrors the zero-shot LLM-judge prompt (same
verdict / confidence / reasoning schema), so Self-Refine's first call is
comparable to the LLM-judge baseline and the refinement loop is the only
thing it adds.
"""

# 有点怀疑 brief explanation 表达会不会让 proposer 的回复太过简单，从而给 critic 太多可反驳的点，不过这个更多是 gpt-5.1-instant 的问题
PROPOSER_INITIAL_PROMPT = """\
Analyze the following text and determine whether it is AI-generated or human-written.

<source_text>
{text}
</source_text>

Respond ONLY with a valid JSON object: {{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0, "reasoning": "Brief explanation citing key evidence"}}
"""

# # Critic 用原版 Self-Refine 的 "how to improve" 语义（提改进建议，不挑弱点）。对二元分类可能很少触发 verdict flip，退化为带注释的 single-pass，作为忠实复现 baseline 保留。
# CRITIC_PROMPT = """\
# You are a critical reviewer focusing on improving the judgment. If the judgment is already well-supported, indicate that no revision is needed.
# DO NOT to provide your own verdict.

# <source_text>
# {text}
# </source_text>

# <current_judgment>
# {current_judgment}
# </current_judgment>

# Respond ONLY with a valid JSON object: {{"critique": "<your feedback on the judgment>"}}
# """

# PROPOSER_REFINE_PROMPT = """\
# Analyze the following text and determine whether it is AI-generated or human-written.

# <source_text>
# {text}
# </source_text>

# <prior_history>
# {history}
# </prior_history>

# Consider the latest judgment above in light of the reviewer's critique.
# Revise your verdict and reasoning based on the reviewer's suggestions; if your prior reasoning is already sound, you may maintain it.
# Respond ONLY with a valid JSON object: {{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0, "reasoning": "Brief explanation citing key evidence"}}
# """

# ---- 改动前版本（critic 为"指出弱点"语义），保留备查 ----
CRITIC_PROMPT = """\
You are a critical reviewer evaluating the quality of a text-origin judgment. Your task is to identify weaknesses and gaps in the reasoning. If the reasoning is already well-supported, indicate that no revision is needed.
DO NOT to provide your own verdict.

<source_text>
{text}
</source_text>

<current_judgment>
{current_judgment}
</current_judgment>

Respond ONLY with a valid JSON object: {{"critique": "<your feedback on the judgment>"}}
"""

PROPOSER_REFINE_PROMPT = """\
Analyze the following text and determine whether it is AI-generated or human-written.

<source_text>
{text}
</source_text>

<prior_history>
{history}
</prior_history>

Consider the latest judgment above in light of the reviewer's critique.
Revise your verdict and reasoning if the critique identifies valid gaps; if your prior reasoning is already sound, you may maintain it.
Respond ONLY with a valid JSON object: {{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0, "reasoning": "Brief explanation citing key evidence"}}
"""

# -- Polished variants (APT / IMDB polished-vs-human) --
# Same task framing as the LLM-judge `polished` theory: AI-assisted production
# or revision counts as AI_GENERATED.
PROPOSER_INITIAL_PROMPT_POLISHED = """\
Analyze the following text and determine whether it is purely human-written or has been produced or revised with AI assistance (like polishing, expanding or rewriting). For this kind of AI revising, classify it as AI_GENERATED.

<source_text>
{text}
</source_text>

Respond ONLY with a valid JSON object: {{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0, "reasoning": "Brief explanation citing key evidence"}}
"""

PROPOSER_REFINE_PROMPT_POLISHED = """\
Analyze the following text and determine whether it is purely human-written or has been produced or revised with AI assistance (like polishing, expanding or rewriting). For this kind of AI revising, classify it as AI_GENERATED.

<source_text>
{text}
</source_text>

<prior_history>
{history}
</prior_history>

Consider the latest judgment above in light of the reviewer's critique.
Revise your verdict and reasoning if the critique identifies valid gaps; if your prior reasoning is already sound, you may maintain it.
Respond ONLY with a valid JSON object: {{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0, "reasoning": "Brief explanation citing key evidence"}}
"""

# -- Prompt registry (mirrors llm_detector.THEORY_PROMPTS) --
# Critic is theory-agnostic (reviews judgment quality, not the task framing), shared across theories.
THEORY_PROMPTS = {
    "none": {
        "proposer_initial": PROPOSER_INITIAL_PROMPT,
        "critic": CRITIC_PROMPT,
        "proposer_refine": PROPOSER_REFINE_PROMPT,
    },
    "polished": {
        "proposer_initial": PROPOSER_INITIAL_PROMPT_POLISHED,
        "critic": CRITIC_PROMPT,
        "proposer_refine": PROPOSER_REFINE_PROMPT_POLISHED,
    },
}
