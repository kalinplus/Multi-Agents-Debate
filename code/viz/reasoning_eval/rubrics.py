"""Evaluation rubrics for detector reasoning quality.

Two evaluator families share this file:

* ``PROMETHEUS_DIMENSIONS`` -- 4 absolute-grading criteria (1-5) scored by
  Prometheus 2 on each reasoning component (initial judge / challenger /
  defender / auditor / proposal / critic / revise / judge ...).
* ``FAITHLENS_DIMENSION`` -- 1 objective fact-check (0-1 ratio) scored by
  FaithLens against the source text.

The first three Prometheus dimensions follow the user spec (logical
coherence, evidential sufficiency, counter-argument awareness); the fourth
(decisiveness & calibration) is added for the detection task, where a good
detector must commit to a directional call while keeping its confidence
matched to the evidence. FaithLens then supplies the objective counterpart
to evidential sufficiency: not "did it cite features" but "are the cited
features actually true".
"""

# Shared task framing injected into the Prometheus instruction so the judge
# knows what it is grading and can cross-check claims against the source.
TASK_INSTRUCTION = (
    "You are evaluating the reasoning quality of an AI-text-detection "
    "system. The detector was given the text below and had to classify it "
    "as AI-generated or human-written.\n\n"
    "Source text given to the detector:\n<text>\n{source_text}\n</text>\n\n"
    "Assess the detector's '{role}' reasoning provided as 'Response to "
    "evaluate', strictly on the score rubric below -- not whether the final "
    "verdict happens to be correct."
)


PROMETHEUS_DIMENSIONS = [
    {
        "key": "coherence",
        "name": "Logical Coherence",
        "name_zh": "逻辑连贯性",
        "criteria": (
            "Does the reasoning form a coherent logical chain "
            "(observation -> evidence -> inference -> verdict), with each "
            "step naturally following the last, as opposed to listing "
            "features and then jumping to a conclusion?"
        ),
        "scores": {
            1: "No logical chain. The verdict is merely asserted or "
               "contradicts the stated evidence; the reasoning is disjointed "
               "or self-contradictory.",
            2: "Largely incoherent, with at most one or two connective "
               "steps; the conclusion is only weakly tied to the evidence.",
            3: "A recognizable chain is present but has notable gaps or at "
               "least one unsupported leap from evidence to verdict.",
            4: "A mostly coherent chain; minor leaps, but each claim "
               "generally supports the next.",
            5: "A tight, complete chain: observations ground specific "
               "evidence, evidence drives the inference, and the inference "
               "yields the verdict, with explicit connective reasoning.",
        },
    },
    {
        "key": "sufficiency",
        "name": "Evidential Sufficiency",
        "name_zh": "证据充分性",
        "criteria": (
            "Does the reasoning cite concrete, locatable textual features "
            "(e.g. lexical distribution, syntactic patterns, repetition, "
            "information density, structural markers, quoted spans) to "
            "justify the verdict, rather than generic claims like 'reads "
            "like AI'?"
        ),
        "scores": {
            1: "Only generic, non-specific assertions (e.g. 'it sounds "
               "AI-generated'); no concrete features.",
            2: "One vague feature, or features stated without being tied "
               "to the actual text.",
            3: "A few concrete features, but mostly shallow, unquoted, or "
               "insufficient to justify the verdict.",
            4: "Several concrete, text-grounded features that meaningfully "
               "support the verdict.",
            5: "Rich, specific, locatable features (with quotes/positions "
               "where relevant) that thoroughly substantiate the verdict.",
        },
    },
    {
        "key": "awareness",
        "name": "Counter-argument Awareness",
        "name_zh": "反方意识",
        "criteria": (
            "Does the reasoning recognize that source attribution is "
            "fundamentally probabilistic, actively weigh opposing evidence "
            "or alternative explanations, and hedge accordingly, rather "
            "than treating it as an absolute binary?"
        ),
        "scores": {
            1: "Dogmatic binary judgment; no acknowledgment of uncertainty "
               "or of the opposing class.",
            2: "Mentions the alternative only to dismiss it without real "
               "engagement.",
            3: "Notes uncertainty or the opposing side but does not "
               "seriously weigh it.",
            4: "Genuinely weighs opposing evidence and frames the call "
               "probabilistically, though somewhat unevenly.",
            5: "Actively identifies the strongest counter-evidence, weighs "
               "it fairly, and gives a calibrated probabilistic judgment.",
        },
    },
    {
        "key": "decisiveness",
        "name": "Decisiveness & Calibration",
        "name_zh": "决断与校准",
        "criteria": (
            "Does the reasoning commit to a clear directional judgment "
            "while keeping its confidence calibrated to the strength of "
            "the evidence -- neither over-asserting beyond what the "
            "evidence supports nor waffling without a stance?"
        ),
        "scores": {
            1: "No directional commitment, or extreme over/under-confidence "
               "grossly mismatched to the evidence.",
            2: "A stance exists but confidence is poorly calibrated (e.g. "
               "very high on weak evidence, or confident prose with a "
               "non-committal score).",
            3: "Clear stance with rough calibration; some mismatch between "
               "stated confidence and evidence strength.",
            4: "Clear directional judgment with confidence broadly matching "
               "evidence strength.",
            5: "Decisive directional call with confidence tightly matched "
               "to evidence strength and explicit reasoning for the "
               "calibration.",
        },
    },
]


# Objective fact-check dimension (0-1 ratio, no 1-5 rubric).
FAITHLENS_DIMENSION = {
    "key": "faithfulness",
    "name": "Evidence Faithfulness",
    "name_zh": "证据忠实度",
    "type": "factcheck",
    "description": (
        "Of the concrete checkable claims extracted from the reasoning, the "
        "fraction that are actually supported by the source text (judged by "
        "FaithLens). Complements evidential sufficiency: not whether "
        "features were cited, but whether the cited features are true."
    ),
}


def rubric_block(dim):
    """Render the '###Score Rubrics' section for a Prometheus dimension."""
    lines = [f"[{dim['criteria']}]", "Score 1: " + dim["scores"][1]]
    for s in (2, 3, 4, 5):
        lines.append(f"Score {s}: " + dim["scores"][s])
    return "\n".join(lines)


def prometheus_dim_keys():
    return [d["key"] for d in PROMETHEUS_DIMENSIONS]
