set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# SWAP_STANCE=1 (swap aff/neg stances -> aff=human, neg=ai) (default: 0, aff=ai, neg=human)
# export SWAP_STANCE=0

DATASETS=("test_m4" "test_raid" "test_detectrl" "test_detectrl_multillm" "test_realdet" "test_evobench")

for dataset in "${DATASETS[@]}"; do
    echo "===== Running $dataset ====="
    conda run --no-capture-output -n d2d python3 $MAD_PATH/code/debate4detect.py \
        -d "$dataset" \
        -o $MAD_PATH/output/0529 \
        -n "-1" \
        -m gpt-5 \
        -k "$OPENAI_API_KEY" \
        -b "$OPENAI_BASE_URL" \
        || echo "[ERROR] $dataset failed, continuing..."
    echo "===== Finished $dataset ====="
    echo
done
