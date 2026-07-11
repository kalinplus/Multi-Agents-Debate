#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MAX_SAMPLES: -1 for all, or a positive number
MAX_SAMPLES=-1

# MODELS: iterate over models; provider (OPENAI_* / DASHSCOPE_*) is auto-selected in Python.
#   gpt-5.1 / openai/gpt-5.1-instant / openai/gpt-5.1-thinking / openai/gpt-5-mini / openai/gpt-5.4 / openai/gpt-4.1 / openai/gpt-4.1-mini / anthropic/claude-sonnet-4.5 / deepseek-v4-flash / deepseek-v4-pro / kimi-k2.5 / kimi-k2.6 / glm-5.1 / glm-5.2 / qwen3.5-35b-a3b / qwen3.5-122b-a10b / qwen3.5-397b-a17b / qwen3-8b / qwen3-14b / qwen3-32b / qwen3-235b-a22b
# MODELS=("qwen3-8b" "qwen3-14b" "qwen3-32b" "qwen3-235b-a22b")
MODELS=("deepseek-v4-flash" "deepseek-v4-pro" "kimi-k2.5" "kimi-k2.6" "glm-5.1" "glm-5.2" "qwen3-235b-a22b")
# JUDGE_MODEL=openai/gpt-5.1-instant
# AUDITOR_MODEL=openai/gpt-5.1-instant

# REASONING_EFFORT: none (disable thinking) / low / medium / high (leave empty for default)
REASONING_EFFORT=
# "none" (default) or "polished"
THEORY=""

# SAMPLE_LABEL: both / human / ai
SAMPLE_LABEL=both

# AUDIT_NO_DEFENDER: "" (default, with Defender) / "--audit-no-defender" (ablation: skip Defender stage)
AUDIT_NO_DEFENDER=""

# CD_ROUNDS: number of challenge-defend rounds (default: 1, set to 2 for multi-round ablation)
CD_ROUNDS=1

# DATASETS=("test_m4" "test_raid" "test_detectrl_multillm" "test_cred" "test_apt" "test_imbd")
DATASETS=("test_m4")

for model in "${MODELS[@]}"; do
    for dataset in "${DATASETS[@]}"; do
        echo "===== Running $model on $dataset (Audit-SBD) ====="
        conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/debate4detect.py" \
            -d "$dataset" \
            -o "$MAD_PATH/output/$(date +%m%d)" \
            -n "$MAX_SAMPLES" \
            -m "$model" \
            --audit-sbd \
            $AUDIT_NO_DEFENDER \
            --cd-rounds "$CD_ROUNDS" \
            --sample-label "$SAMPLE_LABEL" \
            ${JUDGE_MODEL:+--judge-model "$JUDGE_MODEL"} \
            ${AUDITOR_MODEL:+--auditor-model "$AUDITOR_MODEL"} \
            ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
            ${THEORY:+--theory "$THEORY"} \
            || echo "[ERROR] $model $dataset failed, continuing..."
        echo "===== Finished $model $dataset ====="
        echo
    done
done

# # "homoglyph" "paraphrase" "perplexity_misspelling" "synonym" "upper_lower" "zero_width_space"
# RAID_ATTACK_TYPES=("zero_width_space" "synonym")
# RAID_ATTACK_SAMPLES=-1

# # RAID attacks (Audit-SBD)
# for model in "${MODELS[@]}"; do
#   for attack_type in "${RAID_ATTACK_TYPES[@]}"; do
#     echo "===== Running $model Audit-SBD on test_raid_attacks/$attack_type ====="
#     conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/debate4detect.py" \
#         -d test_raid_attacks \
#         -o "$MAD_PATH/output/$(date +%m%d)" \
#         -n "$RAID_ATTACK_SAMPLES" \
#         -m "$model" \
#         --attack-type "$attack_type" \
#         --audit-sbd \
#         $AUDIT_NO_DEFENDER \
#         --cd-rounds "$CD_ROUNDS" \
#         --sample-label "$SAMPLE_LABEL" \
#         ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
#         ${THEORY:+--theory "$THEORY"} \
#         || echo "[ERROR] $model test_raid_attacks/$attack_type failed, continuing..."
#     echo "===== Finished $model Audit-SBD on test_raid_attacks/$attack_type ====="
#     echo
#   done
# done