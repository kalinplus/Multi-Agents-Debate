#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MODEL: all CoT variants below run on openai/gpt-5.1-instant (no model switch)
# or openai/gpt-5.1-thinking, accept "low"/"medium"/"high" reasoning effort (CoT-A)
MODEL=openai/gpt-5.1-instant

# MAX_SAMPLES: -1 for all, or a positive number
MAX_SAMPLES=-1

# CoT modes (mutually exclusive; leave both empty for plain zero-shot):
#   CoT-A (reasoning-effort): REASONING_EFFORT=medium  -> instant only accepts "medium" (low/high rejected); trace in result['thinking']
#   CoT-B (prompt-CoT)       : THEORY=cot              -> visible step-by-step reasoning; trace in result['raw_response']
REASONING_EFFORT="medium"
THEORY="polished"

# METHODS: "llm_detector" (zero-shot LLM / CoT via thinking model) | "self_refine" (Self-Refine) 
METHODS=("llm_detector")
# DATASETS=("test_m4" "test_raid" "test_detectrl_multillm" "test_cred" "test_apt" "test_imbd")
DATASETS=("test_apt" "test_imbd")

# # RAID attacks: one type per entry, 10 samples each
# RAID_ATTACK_TYPES=("homoglyph" "paraphrase" "perplexity_misspelling" "synonym" "upper_lower" "zero_width_space")
# RAID_ATTACK_SAMPLES=5

# # CRED
# CRED_SAMPLES=10

# Custom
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
            ${THEORY:+--theory "$THEORY"} \
            || echo "[ERROR] $method $dataset failed, continuing..."
        echo "===== Finished $method on $dataset ====="
        echo
    done
done

# # CRED
# for method in "${METHODS[@]}"; do
#     echo "===== Running $method on test_cred ====="
#     conda run --no-capture-output -n d2d python3 $MAD_PATH/code/baselines/$method/detector.py \
#         --data-source test_cred \
#         -o $MAD_PATH/output/$(date +%m%d) \
#         --max-samples "$CRED_SAMPLES" \
#         -m "$MODEL" \
#         -k "$OPENAI_API_KEY" \
#         -b "$OPENAI_BASE_URL" \
#         ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
#         || echo "[ERROR] $method test_cred failed, continuing..."
#     echo "===== Finished $method on test_cred ====="
#     echo
# done

# # RAID attacks
# for method in "${METHODS[@]}"; do
#     for attack_type in "${RAID_ATTACK_TYPES[@]}"; do
#         echo "===== Running $method on test_raid_attacks/$attack_type ====="
#         conda run --no-capture-output -n d2d python3 $MAD_PATH/code/baselines/$method/detector.py \
#             --data-source test_raid_attacks \
#             -o $MAD_PATH/output/$(date +%m%d) \
#             --max-samples "$RAID_ATTACK_SAMPLES" \
#             -m "$MODEL" \
#             -k "$OPENAI_API_KEY" \
#             -b "$OPENAI_BASE_URL" \
#             --attack-type "$attack_type" \
#             ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
#             || echo "[ERROR] $method test_raid_attacks/$attack_type failed, continuing..."
#         echo "===== Finished $method on test_raid_attacks/$attack_type ====="
#         echo
#     done
# done
