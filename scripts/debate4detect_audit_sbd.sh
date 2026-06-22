#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MAX_SAMPLES: -1 for all, or a positive number
MAX_SAMPLES=-1

# MODEL: gpt-5.1 / openai/gpt-5.1-instant / openai/gpt-5.1-thinking / deepseek-v4-flash / deepseek-v4-pro
MODEL=openai/gpt-5.1-instant

# REASONING_EFFORT: none (disable thinking) / low / medium / high (leave empty for default)
REASONING_EFFORT=
# "none" (default) or "polished"
THEORY="polished"

# SAMPLE_LABEL: both / human / ai
SAMPLE_LABEL=both

# AUDIT_NO_DEFENDER: "" (default, with Defender) / "--audit-no-defender" (ablation: skip Defender stage)
AUDIT_NO_DEFENDER=""

# DATASETS=("test_m4" "test_raid" "test_detectrl_multillm" "test_cred" "test_apt" "test_imbd")
DATASETS=("test_apt" "test_imbd")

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
        --sample-label "$SAMPLE_LABEL" \
        ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
        ${THEORY:+--theory "$THEORY"} \
        || echo "[ERROR] $dataset failed, continuing..."
    echo "===== Finished $dataset ====="
    echo
done
