#!/bin/bash
set -e
set -u

export CUDA_VISIBLE_DEVICES='1,2'

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MAX_SAMPLES: -1 for all, or a positive number
MAX_SAMPLES=-1

# SCORING_MODEL / SAMPLING_MODEL
SCORING_MODEL=falcon-7b-instruct
SAMPLING_MODEL=falcon-7b

# DATASETS=("test_m4" "test_raid" "test_detectrl" "test_detectrl_multillm" "test_realdet" "test_evobench" "test_cred" "test_apt" "test_imbd")
DATASETS=("test_m4" "test_raid" "test_detectrl" "test_detectrl_multillm" "test_realdet" "test_evobench" "test_cred")

# RAID attacks: one type per entry
RAID_ATTACK_TYPES=("homoglyph" "paraphrase" "perplexity_misspelling" "synonym" "upper_lower" "zero_width_space")

# RAID attacks
for attack_type in "${RAID_ATTACK_TYPES[@]}"; do
    echo "===== Running fast on test_raid_attacks/$attack_type ====="
    conda run --no-capture-output -n test python3 $MAD_PATH/code/baselines/fast/detector.py \
        --data-source test_raid_attacks \
        -o $MAD_PATH/output/$(date +%m%d) \
        --max-samples "$MAX_SAMPLES" \
        --scoring-model-name "$SCORING_MODEL" \
        --sampling-model-name "$SAMPLING_MODEL" \
        --attack-type "$attack_type" \
        || echo "[ERROR] fast test_raid_attacks/$attack_type failed, continuing..."
    echo "===== Finished fast on test_raid_attacks/$attack_type ====="
    echo
done

# Datasets
for dataset in "${DATASETS[@]}"; do
    echo "===== Running fast on $dataset ====="
    conda run --no-capture-output -n test python3 $MAD_PATH/code/baselines/fast/detector.py \
        --data-source "$dataset" \
        -o $MAD_PATH/output/$(date +%m%d) \
        --max-samples "$MAX_SAMPLES" \
        --scoring-model-name "$SCORING_MODEL" \
        --sampling-model-name "$SAMPLING_MODEL" \
        || echo "[ERROR] fast $dataset failed, continuing..."
    echo "===== Finished fast on $dataset ====="
    echo
done

