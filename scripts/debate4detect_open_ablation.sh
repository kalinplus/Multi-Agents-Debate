#!/bin/bash
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MAX_SAMPLES: -1 for all, or a positive number (use 1 for a smoke test)
MAX_SAMPLES=-1

# Open-model ablation: substitute EVERY role (Judge / Challenger / Defender / Auditor)
# with the same open-weight / domestic model. M4 only by default.
#
# Alibaba Bailian (DashScope MaaS, one credential):
#   qwen3.5-35b-a3b (≈27B) | qwen3.5-122b-a10b | qwen3.5-397b-a17b
# Existing gateway (OPENAI_*): openai/gpt-5.1-instant | deepseek-v4-flash | deepseek-v4-pro
# MODELS=("qwen3.5-35b-a3b" "qwen3.5-122b-a10b" "qwen3.5-397b-a17b")
MODELS=("qwen3.5-35b-a3b")
# DATASETS=("test_m4" "test_raid")
DATASETS=("test_m4")

# LINES: "judge" (LLM-judge single call, baseline) | "aha" (Audit-SBD all-role same model)
LINES=("judge" "aha")

for model in "${MODELS[@]}"; do
    # provider routing by model id prefix
    case "$model" in
        qwen3.5-*) API_KEY="$DASHSCOPE_API_KEY"; BASE_URL="$DASHSCOPE_BASE_URL" ;;
        *)            API_KEY="$OPENAI_API_KEY";      BASE_URL="$OPENAI_BASE_URL" ;;
    esac

    for dataset in "${DATASETS[@]}"; do
        for line in "${LINES[@]}"; do
            echo "===== Running [$line] $model on $dataset ====="
            if [ "$line" = "judge" ]; then
                conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/baselines/llm_detector/detector.py" \
                    --data-source "$dataset" \
                    -o "$MAD_PATH/output/$(date +%m%d)" \
                    --max-samples "$MAX_SAMPLES" \
                    -m "$model" \
                    -k "$API_KEY" \
                    -b "$BASE_URL" \
                    || echo "[ERROR] judge $model $dataset failed, continuing..."
            else
                conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/debate4detect.py" \
                    -d "$dataset" \
                    -o "$MAD_PATH/output/$(date +%m%d)" \
                    -n "$MAX_SAMPLES" \
                    -m "$model" \
                    -k "$API_KEY" \
                    -b "$BASE_URL" \
                    --audit-sbd \
                    --sample-label both \
                    || echo "[ERROR] aha $model $dataset failed, continuing..."
            fi
            echo "===== Finished [$line] $model on $dataset ====="
            echo
        done
    done
done
