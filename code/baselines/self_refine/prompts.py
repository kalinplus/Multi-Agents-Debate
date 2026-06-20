"""
Detection prompts for Self-Refine baseline detector.

PROPOSER_INITIAL_PROMPT mirrors the zero-shot LLM-judge prompt (same
verdict / confidence / reasoning schema), so Self-Refine's first call is
comparable to the LLM-judge baseline and the refinement loop is the only
thing it adds.
"""

# TODO: 有点怀疑 brief explanation 表达会不会让 proposer 的回复太过简单，从而给 critic 太多可反驳的点
PROPOSER_INITIAL_PROMPT = """\
Analyze the following text and determine whether it is AI-generated or human-written.

<source_text>
{text}
</source_text>

Respond ONLY with a valid JSON object: {{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0, "reasoning": "Brief explanation citing key evidence"}}
"""

# 如果 Critic 完全按原文只说 "how to improve"，对于二元分类任务，"改进"的唯一含义是强化现有 reasoning 的表达——几乎不可能触发 verdict flip，Self-Refine 退化成带注释的 single-pass，不是一个有意义的 baseline。
# 如果 Critic 被改造成显式地挑战 verdict，它就开始向 AHA 的 Challenger 靠拢，失去作为 Self-Refine 的身份。
# 关键是搞清楚对于二元分类任务来说，"improve" 究竟指的是什么？指的是能否向正确分类靠拢。那应该允许 critic，如果当前论证有问题，那指出弱点和批评；如果足够好，那也可以认为已经足够好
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
