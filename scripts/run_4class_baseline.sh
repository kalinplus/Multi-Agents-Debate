#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# 4-class detection on HART (classify each text into level0-3).
# Only "llm_detector" supports --theory 4class; do NOT add "self_refine".

# MODEL: openai/gpt-5.1-instant / openai/gpt-5-mini (no model switch)
# or openai/gpt-5.1-thinking, accept "medium" reasoning effort (CoT-A)
MODEL=openai/gpt-5.1-instant

# MAX_SAMPLES: -1 for all (600), or a positive number to subsample per run
MAX_SAMPLES=-1

# THEORY is fixed to 4class for this script (uses the level0-3 prompt template).
# NOTE: prompt-CoT (THEORY=cot) is incompatible with 4class — for chain-of-thought
#       use REASONING_EFFORT (CoT-A) below instead.
THEORY=4class

# CoT-A (optional): REASONING_EFFORT=medium -> instant only accepts "medium"
REASONING_EFFORT=

# Only llm_detector implements 4-class detection
METHODS=("llm_detector")
DATASETS=("test_hart")
# NOTE: test_apt / test_imbd are binary (human vs AI-polished), not 4-class; use run_baseline.sh for them.

for method in "${METHODS[@]}"; do
    for dataset in "${DATASETS[@]}"; do
        echo "===== Running $method ($THEORY) on $dataset ====="
        conda run --no-capture-output -n d2d python3 $MAD_PATH/code/baselines/$method/detector.py \
            --data-source "$dataset" \
            -o $MAD_PATH/output/$(date +%m%d) \
            --max-samples "$MAX_SAMPLES" \
            -m "$MODEL" \
            -k "$OPENAI_API_KEY" \
            -b "$OPENAI_BASE_URL" \
            --theory "$THEORY" \
            ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
            || echo "[ERROR] $method $THEORY $dataset failed, continuing..."
        echo "===== Finished $method ($THEORY) on $dataset ====="
        echo
    done
done
