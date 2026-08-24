#!/usr/bin/env bash
# Evaluate detector reasoning quality with Prometheus 2 (rubric grading)
# and FaithLens (claim fact-checking). Runs on local HF checkpoints, so it
# uses the `test` env (torch + transformers), NOT the API `d2d` env.
#
# Output: output_reasoning/<ts>/{scores.jsonl, summary.json, run_config.json}
set -euo pipefail

# ---------------------------------------------------------------------------
# Config (edit here, not via CLI args -- repo convention)
# ---------------------------------------------------------------------------
MAD_PATH="/data1/wujunxi/kailin/Multi-Agents-Debate"
PROMETHEUS_PATH="/data1/wujunxi/kailin/cache/prometheus-7b-v2.0"
FAITHLENS_PATH="/data1/wujunxi/kailin/cache/FaithLens"
DEVICE="cuda:1"                       # a free 24G GPU
OUTPUT_ROOT="${MAD_PATH}/output_reasoning"
MAX_SAMPLES=-1                        # per run; set 1 for a smoke test

# Runs to evaluate. Method is auto-detected from the path; force it with
# --methods aha,llm_judge if auto-detection ever misfires.
RUN_DIRS=(
  # AHA (4 components: initial_judge / challenger / defender / auditor)
  "${MAD_PATH}/output/0712/audit_sbd/qwen3-32b_test_m4_audit_sbd_round1/20260712_111315"
  # LLM-judge (1 component: judge)
  "${MAD_PATH}/output/0710/llm_detector/test_m4/qwen3.5-122b-a10b/T0.0/none/run_20260710_214502"
  # Self-Refine (3 components: proposal / critic / revise)
  # "${MAD_PATH}/output/0620/self_refine/test_detectrl_multillm/openai_gpt-5.1-instant/T0.0_r1/run_20260620_171327"
)

# ---------------------------------------------------------------------------
source "${MAD_PATH}/.env" 2>/dev/null || true

RUN_ARGS=()
for d in "${RUN_DIRS[@]}"; do
  RUN_ARGS+=(--run-dir "$d")
done

cd "${MAD_PATH}"
conda run --no-capture-output -n test python3 \
  code/viz/reasoning_eval/pipeline.py \
  "${RUN_ARGS[@]}" \
  --prometheus-path "${PROMETHEUS_PATH}" \
  --faithlens-path "${FAITHLENS_PATH}" \
  --device "${DEVICE}" \
  --output-root "${OUTPUT_ROOT}" \
  --max-samples "${MAX_SAMPLES}"
