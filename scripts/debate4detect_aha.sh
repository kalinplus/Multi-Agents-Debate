#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MAX_SAMPLES: -1 for all, or a positive number
MAX_SAMPLES=-1

# MODEL: gpt-5.1 / openai/gpt-5.1-instant / openai/gpt-5.1-thinking / openai/gpt-5-mini / openai/gpt-5.4 / openai/gpt-4.1 / openai/gpt-4.1-mini / anthropic/claude-sonnet-4.5 / deepseek-v4-flash / deepseek-v4-pro
MODEL=openai/gpt-5.1-instant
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
CD_ROUNDS=2

# DATASETS=("test_m4" "test_raid" "test_detectrl_multillm" "test_cred" "test_apt" "test_imbd")
DATASETS=("test_m4")

for dataset in "${DATASETS[@]}"; do
    echo "===== Running $dataset (Audit-SBD) ====="
    conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/debate4detect.py" \
        -d "$dataset" \
        -o "$MAD_PATH/output/$(date +%m%d)" \
        -n "$MAX_SAMPLES" \
        -m "$MODEL" \
        -k "$OPENAI_API_KEY" \
        -b "$OPENAI_BASE_URL" \
        --audit-sbd \
        $AUDIT_NO_DEFENDER \
        --cd-rounds "$CD_ROUNDS" \
        --sample-label "$SAMPLE_LABEL" \
        ${JUDGE_MODEL:+--judge-model "$JUDGE_MODEL"} \
        ${AUDITOR_MODEL:+--auditor-model "$AUDITOR_MODEL"} \
        ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
        ${THEORY:+--theory "$THEORY"} \
        || echo "[ERROR] $dataset failed, continuing..."
    echo "===== Finished $dataset ====="
    echo
done

# # "homoglyph" "paraphrase" "perplexity_misspelling" "synonym" "upper_lower" "zero_width_space"
# RAID_ATTACK_TYPES=("zero_width_space" "synonym")
# RAID_ATTACK_SAMPLES=-1

# # RAID attacks (Audit-SBD)
# for attack_type in "${RAID_ATTACK_TYPES[@]}"; do
#     echo "===== Running Audit-SBD on test_raid_attacks/$attack_type ====="
#     conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/debate4detect.py" \
#         -d test_raid_attacks \
#         -o "$MAD_PATH/output/$(date +%m%d)" \
#         -n "$RAID_ATTACK_SAMPLES" \
#         -m "$MODEL" \
#         -k "$OPENAI_API_KEY" \
#         -b "$OPENAI_BASE_URL" \
#         --attack-type "$attack_type" \
#         --audit-sbd \
#         $AUDIT_NO_DEFENDER \
#         --cd-rounds "$CD_ROUNDS" \
#         --sample-label "$SAMPLE_LABEL" \
#         ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
#         ${THEORY:+--theory "$THEORY"} \
#         || echo "[ERROR] test_raid_attacks/$attack_type failed, continuing..."
#     echo "===== Finished Audit-SBD on test_raid_attacks/$attack_type ====="
#     echo
# done