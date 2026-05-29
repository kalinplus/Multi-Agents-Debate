#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MODEL: gpt-5 / deepseek-v4-flash / deepseek-v4-pro
MODEL=deepseek-v4-flash

# MAX_SAMPLES: -1 for all, or a positive number
MAX_SAMPLES=-1

# REASONING_EFFORT: none (disable thinking) / low / medium / high (leave empty for default)
REASONING_EFFORT=none

METHODS=("llm_detector" "self_refine")
DATASETS=("test_m4" "test_raid" "test_detectrl" "test_detectrl_multillm" "test_realdet" "test_evobench")
# DATASETS=("test_raid")

for method in "${METHODS[@]}"; do
    for dataset in "${DATASETS[@]}"; do
        echo "===== Running $method on $dataset ====="
        conda run --no-capture-output -n d2d python3 $MAD_PATH/code/baselines/$method/detector.py \
            --data-source "$dataset" \
            -o $MAD_PATH/output/$(date +%m%d) \
            --max-samples "$MAX_SAMPLES" \
            -m "$MODEL" \
            -k "$OPENAI_API_KEY" \
            -b "$OPENAI_BASE_URL" \
            ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
            || echo "[ERROR] $method $dataset failed, continuing..."
        echo "===== Finished $method on $dataset ====="
        echo
    done
done
