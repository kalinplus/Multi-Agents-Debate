set -e
set -u

# MAD_PATH=$(realpath `dirname $0`)
MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

python3 $MAD_PATH/code/debate4tran.py \
    -i $MAD_PATH/data/CommonMT/input.example.txt \
    -o $MAD_PATH/data/CommonMT/output \
    -lp zh-en \
    -m gpt-5.1 \
    -k "$OPENAI_API_KEY" \
    -b "$OPENAI_BASE_URL" \
