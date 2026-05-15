set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# SWAP_STANCE=1 (swap aff/neg stances -> aff=human, neg=ai) (default: 0, aff=ai, neg=human)
# export SWAP_STANCE=0

conda run --no-capture-output -n d2d python3 $MAD_PATH/code/debate4detect.py \
    -d test_raid \
    -o $MAD_PATH/output/0514_concise_prompt \
    -n "-1" \
    -m gpt-5.1 \
    -k "$OPENAI_API_KEY" \
    -b "$OPENAI_BASE_URL" \
