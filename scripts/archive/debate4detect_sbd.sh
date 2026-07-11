#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MAX_SAMPLES: -1 for all, or a positive number
MAX_SAMPLES=1

# MODEL: gpt-5.1 / openai/gpt-5-mini / deepseek-v4-flash / deepseek-v4-pro / kimi-k2.5 / kimi-k2.6 / glm-5.1 / glm-5.2 / qwen3.5-35b-a3b / qwen3.5-122b-a10b / qwen3.5-397b-a17b / qwen3-8b / qwen3-14b / qwen3-32b / qwen3-235b-a22b
MODEL=openai/gpt-5.1-instant

# REASONING_EFFORT: none (disable thinking) / low / medium / high (leave empty for default)
REASONING_EFFORT=

# MAX_ROUND: number of rebuttal phases (2 = Phase 2 + optional Phase 3)
# MAX_ROUND=1

# DATASETS=("test_m4" "test_raid" "test_detectrl_multillm" "test_detectrl" "test_realdet" "test_evobench" "test_cred")
DATASETS=("test_m4")

# # RAID attacks: one type per entry, 10 samples each
# RAID_ATTACK_TYPES=("homoglyph" "paraphrase" "perplexity_misspelling" "synonym" "upper_lower" "zero_width_space")
# RAID_ATTACK_SAMPLES=5

# # CRED
# CRED_SAMPLES=10

# Custom
for dataset in "${DATASETS[@]}"; do
    echo "===== Running $dataset (SBD mode) ====="
    conda run --no-capture-output -n d2d python3 $MAD_PATH/code/debate4detect.py \
        -d "$dataset" \
        -o $MAD_PATH/output/$(date +%m%d) \
        -n "$MAX_SAMPLES" \
        -m "$MODEL" \
        -k "$OPENAI_API_KEY" \
        -b "$OPENAI_BASE_URL" \
        --sbd \
        --max-round "$MAX_ROUND" \
        ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
        || echo "[ERROR] $dataset failed, continuing..."
    echo "===== Finished $dataset ====="
    echo
done

# # CRED
# echo "===== Running test_cred (SBD mode) ====="
# conda run --no-capture-output -n d2d python3 $MAD_PATH/code/debate4detect.py \
#     -d test_cred \
#     -o $MAD_PATH/output/$(date +%m%d) \
#     -n "$CRED_SAMPLES" \
#     -m "$MODEL" \
#     -k "$OPENAI_API_KEY" \
#     -b "$OPENAI_BASE_URL" \
#     --sbd \
#     --max-round "$MAX_ROUND" \
#     ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
#     || echo "[ERROR] test_cred failed, continuing..."
# echo "===== Finished test_cred ====="
# echo

# # RAID attacks
# for attack_type in "${RAID_ATTACK_TYPES[@]}"; do
#     echo "===== Running test_raid_attacks/$attack_type (SBD mode) ====="
#     conda run --no-capture-output -n d2d python3 $MAD_PATH/code/debate4detect.py \
#         -d test_raid_attacks \
#         -o $MAD_PATH/output/$(date +%m%d) \
#         -n "$RAID_ATTACK_SAMPLES" \
#         -m "$MODEL" \
#         -k "$OPENAI_API_KEY" \
#         -b "$OPENAI_BASE_URL" \
#         --attack-type "$attack_type" \
#         --sbd \
#         --max-round "$MAX_ROUND" \
#         ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
#         || echo "[ERROR] test_raid_attacks/$attack_type failed, continuing..."
#     echo "===== Finished test_raid_attacks/$attack_type ====="
#     echo
# done
