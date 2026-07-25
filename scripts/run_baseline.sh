#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MODEL: all CoT variants below run on openai/gpt-5.1-instant / openai/gpt-5-mini (no model switch)
# or openai/gpt-5.1-thinking, accept "low"/"medium"/"high" reasoning effort (CoT-A)
# MODELS: iterate over models; provider (OPENAI_* / DASHSCOPE_*) is auto-selected in Python.
#   gpt-5.1 / openai/gpt-5.1-instant / openai/gpt-5.1-thinking / openai/gpt-5-mini / openai/gpt-5.4 / openai/gpt-4.1 / openai/gpt-4.1-mini / anthropic/claude-sonnet-4.5 / deepseek-v4-flash / deepseek-v4-pro / kimi-k2.5 / kimi-k2.6 / glm-5.1 / glm-5.2 / qwen3.5-35b-a3b / qwen3.5-122b-a10b / qwen3.5-397b-a17b / qwen3-8b / qwen3-14b / qwen3-32b / qwen3-235b-a22b
# MODELS=("qwen3-8b" "qwen3-14b" "qwen3-32b" "qwen3-235b-a22b")
MODELS=("openai/gpt-5.1-instant")

# MAX_SAMPLES: -1 for all, or a positive number
MAX_SAMPLES=-1

# CoT modes (mutually exclusive; leave both empty for plain zero-shot):
#   CoT-A (reasoning-effort): REASONING_EFFORT=medium  -> instant only accepts "medium" (low/high rejected); trace in result['thinking']
#   CoT-B (prompt-CoT)       : THEORY=cot              -> visible step-by-step reasoning; trace in result['raw_response']
REASONING_EFFORT=""
# aha_init: prompt aligned 1:1 with AHA (Audit-SBD) Initial Judge -> baseline == AHA's
# single-shot InitJudge, used as the revision anchor. Use "none" for the plain zero-shot baseline.
THEORY="aha_init"

# METHODS: "llm_detector" (zero-shot LLM / CoT via thinking model) | "self_refine" (Self-Refine) 
METHODS=("llm_detector")
# DATASETS=("test_m4" "test_raid" "test_detectrl_multillm" "test_cred" "test_apt" "test_imbd")
DATASETS=("test_cred")

# Custom
for model in "${MODELS[@]}"; do
    for method in "${METHODS[@]}"; do
        for dataset in "${DATASETS[@]}"; do
            echo "===== Running $model $method on $dataset ====="
            conda run --no-capture-output -n d2d python3 $MAD_PATH/code/baselines/$method/detector.py \
                --data-source "$dataset" \
                -o $MAD_PATH/output/$(date +%m%d) \
                --max-samples "$MAX_SAMPLES" \
                -m "$model" \
                ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
                ${THEORY:+--theory "$THEORY"} \
                || echo "[ERROR] $model $method $dataset failed, continuing..."
            echo "===== Finished $model $method on $dataset ====="
            echo
        done
    done
done

# # "homoglyph" "paraphrase" "perplexity_misspelling" "synonym" "upper_lower" "zero_width_space"
# RAID_ATTACK_TYPES=("perplexity_misspelling")
# RAID_ATTACK_SAMPLES=-1

# # ATTACK_NOTICE: prepend the adversarial-perturbation notice on RAID attack runs (llm_detector / self_refine), leave emtpy for not using
# ATTACK_NOTICE=1

# # RAID attacks
# for model in "${MODELS[@]}"; do
#   for method in "${METHODS[@]}"; do
#     for attack_type in "${RAID_ATTACK_TYPES[@]}"; do
#         echo "===== Running $model $method on test_raid_attacks/$attack_type ====="
#         conda run --no-capture-output -n d2d python3 $MAD_PATH/code/baselines/$method/detector.py \
#             --data-source test_raid_attacks \
#             -o $MAD_PATH/output/$(date +%m%d) \
#             --max-samples "$RAID_ATTACK_SAMPLES" \
#             -m "$model" \
#             --attack-type "$attack_type" \
#             ${ATTACK_NOTICE:+--attack-notice} \
#             ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
#             || echo "[ERROR] $model $method test_raid_attacks/$attack_type failed, continuing..."
#         echo "===== Finished $model $method on test_raid_attacks/$attack_type ====="
#         echo
#     done
#   done
# done
