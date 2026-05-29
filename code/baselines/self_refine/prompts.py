"""
Detection prompts for Self-Refine baseline detector.
"""

PROPOSER_INITIAL_PROMPT = """\
Analyze the following text and determine whether it is AI-generated or human-written. Provide your reasoning and verdict.

<source_text>
{text}
</source_text>

Respond ONLY with a valid JSON object: {{"reasoning": "<your reasoning>", "label": "AI_GENERATED or HUMAN_WRITTEN"}}
"""

CRITIC_PROMPT = """\
You are a strict and critical reviewer specializing in AI-generated text detection. Review the following judgment: point out blind spots, logical flaws, overlooked evidence, or biases. Do NOT provide your own verdict. Only point out problems with the current judgment.

<source_text>
{text}
</source_text>

<current_judgment>
{current_judgment}
</current_judgment>

Respond ONLY with a valid JSON object: {{"critique": "<your critique pointing out issues, blind spots, and weaknesses in the current judgment>"}}
"""

PROPOSER_REFINE_PROMPT = """\
You previously judged a text. A reviewer has critiqued your judgment. Now refine your judgment considering the critique.

<source_text>
{text}
</source_text>

<history>
{history}
</history>

Respond ONLY with a valid JSON object: {{"reasoning": "<your refined reasoning, considering the critique>", "label": "AI_GENERATED or HUMAN_WRITTEN"}}
"""
