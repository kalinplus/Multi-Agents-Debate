set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

python3 $MAD_PATH/code/debate4detect.py \
    -d test_raid \
    -o $MAD_PATH/output \
    -n -1 \
    -m gpt-5.1 \
    -k "$OPENAI_API_KEY" \
    -b "$OPENAI_BASE_URL" \
