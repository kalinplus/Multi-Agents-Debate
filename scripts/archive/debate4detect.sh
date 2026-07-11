#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# SWAP_STANCE=1 (swap aff/neg stances -> aff=human, neg=ai) (default: 0, aff=ai, neg=human)
# export SWAP_STANCE=0

# MAX_SAMPLES: -1 for all, or a positive number
MAX_SAMPLES=5

# MODEL: gpt-5 / openai/gpt-5-mini / deepseek-v4-flash / deepseek-v4-pro / kimi-k2.5 / kimi-k2.6 / glm-5.1 / glm-5.2 / qwen3.5-35b-a3b / qwen3.5-122b-a10b / qwen3.5-397b-a17b / qwen3-8b / qwen3-14b / qwen3-32b / qwen3-235b-a22b
MODEL=gpt-5.1

# REASONING_EFFORT: none (disable thinking) / low / medium / high (leave empty for default)
REASONING_EFFORT=

# DATASETS=("test_m4" "test_raid" "test_detectrl" "test_detectrl_multillm" "test_realdet" "test_evobench" "test_cred")
DATASETS=("test_m4")

for dataset in "${DATASETS[@]}"; do
    echo "===== Running $dataset ====="
    conda run --no-capture-output -n d2d python3 $MAD_PATH/code/debate4detect.py \
        -d "$dataset" \
        -o $MAD_PATH/output/$(date +%m%d) \
        -n "$MAX_SAMPLES" \
        -m "$MODEL" \
        -k "$OPENAI_API_KEY" \
        -b "$OPENAI_BASE_URL" \
        ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
        || echo "[ERROR] $dataset failed, continuing..."
    echo "===== Finished $dataset ====="
    echo
done
