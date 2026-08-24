# Inference Token Cost

Per-sample inference cost of each LLM-based method, measured as the average
**total tokens** reported by `response['usage']` — this includes the hidden
reasoning tokens that reasoning models emit internally and that never appear in
the saved text.

**Setting:** M4, N=20 (10 human + 10 AI). LLM-judge / Self-Refine / AHA use
`gpt-5.1-instant`; CoT uses `gpt-5.1-thinking` with `reasoning_effort=low`
(the main-table CoT configuration).

| Method      | #Calls | Avg tokens / sample |
|-------------|:------:|--------------------:|
| LLM-judge   |   1    |                 691 |
| CoT         |   1    |                 768 |
| Self-Refine |   3    |               2,759 |
| AHA         |   4    |               6,015 |

Relative to LLM-judge: **CoT 1.11×, Self-Refine 3.99×, AHA 8.70×.**

## Notes

- **CoT ≈ LLM-judge in cost (1.11×).** Both are a single call; the only overhead
  is the low-effort reasoning (~80 extra completion tokens). On `gpt-5.1-instant`
  the picture is even more extreme — instant only accepts `medium` effort and
  treats `effort=None` as medium, so an "LLM-judge" run on instant is already a
  medium-reasoning call and is indistinguishable in cost from CoT(medium).
- **Cost is driven by the number of LLM calls**, not by per-call reasoning:
  Self-Refine (3 calls) ≈ 4×, AHA (4 calls) ≈ 8.7×.
- **Cost / accuracy trade-off:** AHA spends ~8.7× the tokens of LLM-judge for
  +3.3 Acc on M4 (84.0 vs 80.7) and +2.7 on RAID (82.3 vs 79.7).

## Measurement

- Real `response['usage']`, logged by `code/utils/agent.py` (`total_usage`) and
  saved per sample by each detector (`usage` field).
- Baseline values above are recovered from the N=20 run as
  `last_sample.cumulative_usage / 20` (the agent's `total_usage` accumulated
  across the dataset before the per-sample reset fix); this is mathematically
  the mean per-sample cost and matches the post-fix per-sample values.
- Reproduce / extend at other N or datasets:
  `sh scripts/measure_token_cost.sh` (runs the four methods) then
  `python code/estimate_token_cost.py --from-usage --baseline <llm_judge_run> --runs <cot> <self_refine> <aha>`.
- Source runs: `output/0801_cost/`.
