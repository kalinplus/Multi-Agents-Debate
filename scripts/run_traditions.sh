#!/bin/bash
# Run all external baselines (LAPD / ImBD / ReMoDetect) over the MAD test subsets
# from a single entry point, dump unified raw_scores.json, then collect metrics.
# Each external repo already has its feat/baseline-*-mad-adapter patch applied.
set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate
LAPD_PATH=/data1/wujunxi/kailin/LAPD
IMBD_PATH=/data1/wujunxi/kailin/ImBD
REMOD_PATH=/data1/wujunxi/kailin/ReMoDetect

# Unified output root scanned by collect_metrics.py. Each adapter writes
# $MAD_OUTPUT_BASELINES/<method>/<dataset>/raw_scores.json here.
export MAD_OUTPUT_BASELINES="$MAD_PATH/output_baselines"

# GPUs to expose. Most methods need >=2 free cards (observer+performer /
# reference+scoring / base+LoRA). Run `nvidia-smi` first and pick FREE cards —
# do not grab cards others are using, unless it has more than 20GB free GPU.
GPUS="1,2"
export CUDA_VISIBLE_DEVICES="$GPUS"

# LAPD model names (used by irm / fast / binoculars / lastde / dna_detectllm).
# Must be base/instruct pairs from the same model family (tokenizer must match).
LAPD_SCORING_MODEL="llama3.2-1b-instruct"
LAPD_SAMPLING_MODEL="llama3.2-1b"

# LAPD methods. Canonical names (fast_detect_gpt / roberta / ...) are assigned
# inside the LAPD dump; LAPD's --method flag uses these short names.
# LAPD_METHODS=("fast" "binoculars" "lastde" "dna_detectllm" "roberta_base")
LAPD_METHODS=("irm_double_gpu")

# Test subsets (150 human + 150 ai each); trim for a quick smoke test.
# Other MAD dataloader subsets (binary): test_apt / test_imbd / test_realdet / test_evobench / test_detectrl
DATASETS=("test_m4" "test_raid" "test_detectrl_multillm" "test_cred")

# Toggles: 1 = run that block, 0 = skip.
RUN_LAPD=1
RUN_IMBD=0
RUN_REMOD=0
RUN_COLLECT=1   # run collect_metrics.py and print the comparison table at the end

# RAID attack subset (test_raid_attacks): each attack is applied to human+ai alike.
# Requires the per-repo --raid_attack_type flag added by the MAD adapter patch.
# "homoglyph" "paraphrase" "perplexity_misspelling" "synonym" "upper_lower" "zero_width_space"
RAID_ATTACK_TYPES=("homoglyph" "paraphrase" "synonym" "zero_width_space")
RUN_ATTACKS=1   # 1 = run the RAID attack loop for each enabled baseline, 0 = skip

run_lapd() {
    [ "$RUN_LAPD" = "1" ] || return 0
    echo "########## LAPD baselines (env: test) ##########"
    cd "$LAPD_PATH"
    export PYTHONPATH="$LAPD_PATH"
    for m in "${LAPD_METHODS[@]}"; do
        for d in "${DATASETS[@]}"; do
            echo "===== LAPD $m / $d ====="
            conda run --no-capture-output -n test python -m method.baselines.run_baselines \
                --method "$m" --data_source "$d" \
                --scoring_model_name "$LAPD_SCORING_MODEL" \
                --sampling_model_name "$LAPD_SAMPLING_MODEL" \
                || echo "[ERROR] LAPD $m/$d failed, continuing..."
        done
    done
    if [ "$RUN_ATTACKS" = "1" ]; then
        for m in "${LAPD_METHODS[@]}"; do
            for t in "${RAID_ATTACK_TYPES[@]}"; do
                echo "===== LAPD $m / test_raid_attacks/$t ====="
                conda run --no-capture-output -n test python -m method.baselines.run_baselines \
                    --method "$m" --data_source test_raid_attacks --raid_attack_type "$t" \
                    --scoring_model_name "$LAPD_SCORING_MODEL" \
                    --sampling_model_name "$LAPD_SAMPLING_MODEL" \
                    || echo "[ERROR] LAPD $m test_raid_attacks/$t failed, continuing..."
            done
        done
    fi
    unset PYTHONPATH
}

run_imbd() {
    [ "$RUN_IMBD" = "1" ] || return 0
    echo "########## ImBD (env: ImBD) ##########"
    cd "$IMBD_PATH"
    for d in "${DATASETS[@]}"; do
        echo "===== ImBD / $d ====="
        conda run --no-capture-output -n ImBD python spo/evaluation.py \
            --benchmark "$d" \
            || echo "[ERROR] ImBD/$d failed, continuing..."
    done
    if [ "$RUN_ATTACKS" = "1" ]; then
        for t in "${RAID_ATTACK_TYPES[@]}"; do
            echo "===== ImBD / test_raid_attacks/$t ====="
            conda run --no-capture-output -n ImBD python spo/evaluation.py \
                --benchmark test_raid_attacks --raid_attack_type "$t" \
                || echo "[ERROR] ImBD test_raid_attacks/$t failed, continuing..."
        done
    fi
}

run_remod() {
    [ "$RUN_REMOD" = "1" ] || return 0
    echo "########## ReMoDetect (env: ImBD) ##########"
    cd "$REMOD_PATH"
    local RES_DIR="./exp/results/benchmarks"
    mkdir -p "$RES_DIR"
    for d in "${DATASETS[@]}"; do
        echo "===== ReMoDetect / $d ====="
        conda run --no-capture-output -n ImBD python scripts/supervised.py --reward \
            --model_name trained/trained_model \
            --benchmark "$d" \
            --output_file "$RES_DIR/${d}" \
            --device cuda --cache_dir ./cache --max_samples -1 \
            || echo "[ERROR] ReMoDetect/$d failed, continuing..."
    done
    if [ "$RUN_ATTACKS" = "1" ]; then
        for t in "${RAID_ATTACK_TYPES[@]}"; do
            echo "===== ReMoDetect / test_raid_attacks/$t ====="
            conda run --no-capture-output -n ImBD python scripts/supervised.py --reward \
                --model_name trained/trained_model \
                --benchmark test_raid_attacks --raid_attack_type "$t" \
                --output_file "$RES_DIR/test_raid_attacks_${t}" \
                --device cuda --cache_dir ./cache --max_samples -1 \
                || echo "[ERROR] ReMoDetect test_raid_attacks/$t failed, continuing..."
        done
    fi
}

run_lapd
run_imbd
run_remod

if [ "$RUN_COLLECT" = "1" ]; then
    echo "########## Collecting unified metrics ##########"
    cd "$MAD_PATH"
    conda run --no-capture-output -n d2d python3 code/baselines/eval/collect_metrics.py
fi

echo "########## DONE ##########"
