#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MAX_SAMPLES: -1 for all, or a positive number
MAX_SAMPLES=50

# MODEL: gpt-5.1 / openai/gpt-5-mini / deepseek-v4-flash / deepseek-v4-pro / kimi-k2.5 / kimi-k2.6 / glm-5.1 / glm-5.2 / qwen3.5-35b-a3b / qwen3.5-122b-a10b / qwen3.5-397b-a17b / qwen3-8b / qwen3-14b / qwen3-32b / qwen3-235b-a22b
MODEL=openai/gpt-5.1-thinking

# REASONING_EFFORT: none (disable thinking) / low / medium / high (leave empty for default)
REASONING_EFFORT=

# ASYM_ORDER: "" for Aff first (default), "--asym-swap" for Neg first
ASYM_ORDER=""

# MOD_UNIFIED: "" for Judge final verdict, "--mod-unified" for Moderator final verdict
MOD_UNIFIED="--mod-unified"

# SAMPLE_LABEL: both / human / ai
SAMPLE_LABEL=ai

# DATASETS=("test_m4" "test_raid" "test_detectrl_multillm" "test_detectrl" "test_realdet" "test_cred")
DATASETS=("test_raid")

for dataset in "${DATASETS[@]}"; do
    echo "===== Running $dataset (SBD-v2 Asymmetric, order=$ASYM_ORDER) ====="
    conda run --no-capture-output -n d2d python3 $MAD_PATH/code/debate4detect.py \
        -d "$dataset" \
        -o $MAD_PATH/output/$(date +%m%d) \
        -n "$MAX_SAMPLES" \
        -m "$MODEL" \
        -k "$OPENAI_API_KEY" \
        -b "$OPENAI_BASE_URL" \
        --sbd-v2-asym \
        $ASYM_ORDER \
        $MOD_UNIFIED \
        --sample-label "$SAMPLE_LABEL" \
        ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
        || echo "[ERROR] $dataset failed, continuing..."
    echo "===== Finished $dataset ====="
    echo
done
