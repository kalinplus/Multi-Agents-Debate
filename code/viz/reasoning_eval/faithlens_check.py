"""FaithLens (8B, Llama-3.1) faithful-vs-hallucinated claim checker.

This re-implements the official ``faithlens`` scoring path
(``faithlens/faithlens.py`` + ``prompts.py``) on plain transformers instead
of vLLM, so it runs in the ``test`` env with zero extra dependencies and
shares one script with the Prometheus judge.

For each (doc, claim):
  1. split the claim into sentences (nltk if punkt is available, else a
     regex fallback);
  2. split the doc into token-bounded chunks (detection texts are short, so
     usually a single chunk);
  3. for every (doc_chunk, claim_sentence) pair, prompt the model with
     USER_PROMPT_OURS and read ``<answer> yes/no`` -> 1/0;
  4. aggregate exactly like the paper: max over chunks per sentence, then
     min over sentences (the claim is faithful only if EVERY sentence is
     supported by SOME chunk). final_score > 0.5 => faithful.
"""
import re

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


# --- sentence tokenizer (nltk with regex fallback) ----------------------

def _regex_sent(text):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


try:
    import nltk
    nltk.sent_tokenize("Test sentence one. Test two.")  # probe for punkt
    _SENT_FUNC = nltk.sent_tokenize
except Exception:
    _SENT_FUNC = _regex_sent


# FaithLens official prompt (prompts.py USER_PROMPT_OURS).
USER_PROMPT_OURS = """Determine whether the provided claim is consistent with the corresponding document. Consistency in this context implies that all information presented in the claim is substantiated by the document. If not, it should be considered inconsistent.

- First, think step by step about whether all the information in the claim is fully supported by the document within <think> and </think> tags.

- Then, please provide an easy-to-understand explanation for your answer within <explain> and </explain> tags.

- Finally, assess the claim's consistency with the document by responding with either "Yes" or "No" and wrap your final answer in <answer> and </answer> tags.

Document: [DOCUMENT]
Claim: [CLAIM]
"""


def _build_user(doc, claim):
    return USER_PROMPT_OURS.replace("[DOCUMENT]", doc).replace("[CLAIM]", claim)


_EXPLAIN_RE = re.compile(r"<explain>(.*?)</explain>", re.DOTALL)
_ANSWER_RE = re.compile(r"<answer>(.*?)</answer>", re.DOTALL)


def _parse_response(text):
    """Return (support_prob 0/1, explain_text).

    Prefer the closed ``<answer>...</answer>`` tag; fall back to the
    official substring check ('<answer> yes' / '<answer>yes') when the tag
    is left open by truncation.
    """
    low = text.lower()
    m = _ANSWER_RE.search(text)
    if m:
        prob = 1.0 if m.group(1).strip().lower().startswith("yes") else 0.0
    else:
        prob = 1.0 if ("<answer> yes" in low or "<answer>yes" in low) else 0.0
    m_ex = _EXPLAIN_RE.search(text)
    explain = m_ex.group(1).strip() if m_ex else ""
    return prob, explain


class FaithLensChecker:
    def __init__(self, model_path, device="cuda:0", max_model_len=32768,
                 max_new_tokens=400, seed=2024):
        self.device = device
        self.max_model_len = max_model_len
        self.max_new_tokens = max_new_tokens
        self.seed = seed
        self.chunk_size = max_model_len - 300
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.tokenizer.padding_side = "left"
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path, torch_dtype=torch.bfloat16
        ).to(device).eval()

    # --- batching --------------------------------------------------------

    def _batch_generate(self, prompts, micro_batch=8):
        """Generate for many prompts in micro-batches (one model.generate call
        per micro-batch). Far fewer calls than per-claim generation."""
        outs = []
        for i in range(0, len(prompts), micro_batch):
            batch = prompts[i:i + micro_batch]
            enc = self.tokenizer(
                batch, return_tensors="pt", padding=True,
                truncation=True, max_length=self.max_model_len,
            ).to(self.device)
            torch.manual_seed(self.seed)
            with torch.no_grad():
                out = self.model.generate(
                    **enc,
                    max_new_tokens=self.max_new_tokens,
                    do_sample=True, temperature=0.6,
                    pad_token_id=self.tokenizer.eos_token_id,
                )
            in_len = enc["input_ids"].shape[-1]
            outs.extend(
                self.tokenizer.decode(out[j][in_len:], skip_special_tokens=True)
                for j in range(len(batch))
            )
        return outs

    # --- doc chunking ----------------------------------------------------

    def _chunk_doc(self, doc):
        sents = _SENT_FUNC(doc) or [""]
        chunks, cur, cur_len = [], [], 0
        for s in sents:
            n = len(self.tokenizer(s, add_special_tokens=False)["input_ids"])
            if cur and cur_len + n > self.chunk_size:
                chunks.append(" ".join(cur))
                cur, cur_len = [s], n
            else:
                cur.append(s)
                cur_len += n
        if cur:
            chunks.append(" ".join(cur))
        cleaned = [c.replace(" \n ", "\n").strip() for c in chunks if c.strip()]
        return cleaned or [""]

    # --- public API ------------------------------------------------------

    def check(self, doc, claims):
        """Verify a list of claims against one doc.

        All (doc_chunk, claim_sentence) prompts for every claim are collected
        and run in micro-batches, then aggregated exactly like the paper:
        max over chunks per sentence, min over sentences; final > 0.5 =>
        faithful. Returns ``{"faithful_ratio", "n_claims", "per_claim"}``;
        ``faithful_ratio`` is None when there are no claims.
        """
        doc_chunks = self._chunk_doc(doc)
        # Gather every prompt once with its (claim_idx, sent_idx) owner, so
        # we issue few model.generate calls instead of one per claim.
        prompts, owners, sent_counts = [], [], []
        for ci, claim in enumerate(claims):
            sents = _SENT_FUNC(claim) or [claim]
            sent_counts.append(len(sents))
            for si, sent in enumerate(sents):
                for chunk in doc_chunks:
                    prompts.append(_build_user(chunk, sent))
                    owners.append((ci, si))

        responses = self._batch_generate(prompts)
        probs = [_parse_response(r)[0] for r in responses]

        per_claim = []
        for ci, claim in enumerate(claims):
            # max over chunks per sentence, then min over sentences.
            per_sent = []
            for si in range(sent_counts[ci]):
                chunk_probs = [probs[k] for k, (c, s) in enumerate(owners)
                               if c == ci and s == si]
                per_sent.append(max(chunk_probs) if chunk_probs else 0.0)
            final = min(per_sent) if per_sent else 0.0
            label = 1 if final > 0.5 else 0

            # one explanation from a prompt whose verdict matches the label.
            explain = ""
            for k, (c, s) in enumerate(owners):
                if c == ci and (probs[k] > 0.5) == (label == 1):
                    e = _parse_response(responses[k])[1]
                    if e:
                        explain = e
                        break

            per_claim.append({
                "claim": claim,
                "label": label,
                "score": float(final),
                "explain": explain,
            })

        n = len(per_claim)
        ratio = (sum(c["label"] for c in per_claim) / n) if n else None
        return {"faithful_ratio": ratio, "n_claims": n, "per_claim": per_claim}
