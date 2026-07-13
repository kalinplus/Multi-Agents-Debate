"""Prometheus 2 (7B) absolute-grading judge + local claim extractor.

Loads ``prometheus-7b-v2.0`` with transformers (the tokenizer already ships
a Mistral-Instruct chat template, so no fastchat is needed) and:

* ``score(source_text, role, component_text, dim)`` -- grades one reasoning
  component on one rubric dimension, returns an int 1-5 (or None if the
  ``[RESULT] N`` marker cannot be parsed).
* ``extract_claims(source_text, component_text)`` -- reuses the same loaded
  model to pull checkable factual claims out of the reasoning, so FaithLens
  has something to verify. Returns a list of claim strings (empty on
  failure -- the caller skips faithfulness for that component).
"""
import json
import re

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from rubrics import PROMETHEUS_DIMENSIONS, TASK_INSTRUCTION, rubric_block

SYSTEM_MSG = (
    "You are a fair judge assistant tasked with providing clear, objective "
    "feedback based on specific criteria, ensuring each assessment reflects "
    "the absolute standards set for performance."
)

# Absolute-grading template from the Prometheus 2 README.
PROMPT_TEMPLATE = """###Task Description:
An instruction (might include an Input inside it), a response to evaluate, a reference answer that gets a score of 5, and a score rubric representing a evaluation criteria are given.
1. Write a detailed feedback that assess the quality of the response strictly based on the given score rubric, not evaluating in general.
2. After writing a feedback, write a score that is an integer between 1 and 5. You should refer to the score rubric.
3. The output format should look as follows: \"Feedback: (write a feedback for criteria) [RESULT] (an integer number between 1 and 5)\"
4. Please do not generate any other opening, closing, and explanations.

###The instruction to evaluate:
{instruction}

###Response to evaluate:
{response}

###Reference Answer (Score 5):
N/A

###Score Rubrics:
{rubric}

###Feedback: """

_RESULT_RE = re.compile(r"\[RESULT\]\s*([1-5])")

_DIM_BY_KEY = {d["key"]: d for d in PROMETHEUS_DIMENSIONS}


def dimension(key):
    return _DIM_BY_KEY[key]


def parse_score(text):
    m = _RESULT_RE.search(text)
    if not m:
        return None
    return int(m.group(1))


def _first_json_list(text):
    """Best-effort extraction of the first JSON array in free-form text.

    Tries strict JSON first; if the array is truncated before the closing
    ``]`` (a common failure when the model runs past max_new_tokens), falls
    back to pulling out every quoted element via regex.
    """
    start = text.find("[")
    if start == -1:
        return None
    end = text.rfind("]")
    if end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    # Truncated list: salvage the quoted elements that did get generated.
    return re.findall(r'"((?:[^"\\]|\\.)*)"', text[start:])


class PrometheusJudge:
    def __init__(self, model_path, device="cuda:0", max_new_tokens=512):
        self.device = device
        self.max_new_tokens = max_new_tokens
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path, torch_dtype=torch.bfloat16
        ).to(device).eval()

    def _generate(self, system_content, user_content, max_new_tokens=None,
                  do_sample=False, temperature=1.0):
        messages = [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ]
        prompt = self.tokenizer.apply_chat_template(
            messages, add_generation_prompt=True, tokenize=False
        )
        ids = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        with torch.no_grad():
            out = self.model.generate(
                **ids,
                max_new_tokens=max_new_tokens or self.max_new_tokens,
                do_sample=do_sample,
                temperature=temperature,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        return self.tokenizer.decode(
            out[0][ids["input_ids"].shape[-1]:], skip_special_tokens=True
        )

    def build_prompt(self, source_text, role, component_text, dim):
        instruction = TASK_INSTRUCTION.format(
            source_text=source_text, role=role
        )
        return PROMPT_TEMPLATE.format(
            instruction=instruction,
            response=component_text,
            rubric=rubric_block(dim),
        )

    def score(self, source_text, role, component_text, dim_key):
        dim = dimension(dim_key)
        user = self.build_prompt(source_text, role, component_text, dim)
        text = self._generate(SYSTEM_MSG, user)
        score = parse_score(text)
        if score is None:
            print(f"[WARN] prometheus: no [RESULT] score for "
                  f"{role}/{dim_key}; raw tail: {text[-160:]!r}")
        return score

    # --- claim extraction (feeds FaithLens) ------------------------------

    EXTRACT_SYS = "You are a precise information-extraction assistant."

    EXTRACT_USER = """From the detector reasoning below, extract every concrete, CHECKABLE factual claim about the source text that can be verified as true or false against the text itself (e.g. "the text repeats the phrase 'X'", "the text uses the sequence First / Secondly / Finally", "the text is a single paragraph"). Ignore subjective opinions, hedging, and the final verdict.

Source text:
<source>
{source_text}
</source>

Detector reasoning ({role}):
<reasoning>
{component_text}
</reasoning>

Output ONLY a JSON list of short declarative claim strings. If there are no checkable factual claims, output [].

Examples:
reasoning: "The text repeats 'it is likely that' several times." -> ["The text repeats the phrase 'it is likely that'."]
reasoning: "The prose feels artificial and robotic." -> []
reasoning: "It opens with 'In this study' and lists points as First, Secondly, Finally." -> ["The text opens with the phrase 'In this study'.", "The text lists points as First, Secondly, Finally."]
Now output the JSON list:"""

    def extract_claims(self, source_text, role, component_text, max_claims=8):
        user = self.EXTRACT_USER.format(
            source_text=source_text, role=role, component_text=component_text
        )
        text = self._generate(
            self.EXTRACT_SYS, user,
            max_new_tokens=640, do_sample=False, temperature=1.0,
        )
        parsed = _first_json_list(text)
        if not isinstance(parsed, list):
            print(f"[WARN] claim extraction returned no list for {role}; "
                  f"raw tail: {text[-160:]!r}")
            return []
        claims = [str(c).strip() for c in parsed if str(c).strip()]
        return claims[:max_claims]
