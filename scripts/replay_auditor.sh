#!/bin/bash
# Auditor replay ablation: re-run ONLY the auditor step over historical Audit-SBD
# runs, reusing the stored Initial Judge / Challenger / Defender outputs.
# Each sample costs 1 auditor call instead of 4 (3/4 saved).

set -e
set -u

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate

set -a; . "$MAD_PATH/.env"; set +a

# MAX_SAMPLES: -1 to replay all samples in each run; 1 for a smoke test (budget).
MAX_SAMPLES=-1

# MODEL: constructor model only (initial judge/challenger/defender are NOT
# re-called). Must match the model that produced the historical first three
# steps; default openai/gpt-5.1-instant.
MODEL=openai/gpt-5.1-instant

# AUDITOR_MODELS: ablation targets to substitute as the auditor (one or many;
# each is replayed over every run below).
AUDITOR_MODELS=(
    "openai/gpt-4.1-mini"
    "anthropic/claude-sonnet-4.5"
    "openai/gpt-5.4"
)

# REPLAY_SRCS: historical audit_sbd run dirs (each must contain samples/ and
# run_config.json).
# These should be SAME-source runs (all three first steps from $MODEL);
REPLAY_SRCS=(
    "output/0717/audit_sbd/openai_gpt-5.1-instant_test_m4_audit_sbd_round1/20260717_101904"
    # "output/0717/audit_sbd/openai_gpt-5.1-instant_test_raid_audit_sbd_round1/20260717_121507"
    # "output/0717/audit_sbd/openai_gpt-5.1-instant_test_cred_audit_sbd_round1/20260717_162349"
    # "output/0717/audit_sbd/openai_gpt-5.1-instant_test_detectrl_multillm_audit_sbd_round1/20260717_152324"
)

# REASONING_EFFORT: none / minimal / low / medium / high (empty = model default)
REASONING_EFFORT=

# AUDIT_NO_DEFENDER: set to "--audit-no-defender" ONLY if the historical run was
# the no_defender variant (dir name contains _audit_sbd_no_defender), so the
# auditor_prompt_no_defender template is selected.
AUDIT_NO_DEFENDER=""

OUTPUT_ROOT="$MAD_PATH/output/$(date +%m%d)"

for auditor in "${AUDITOR_MODELS[@]}"; do
    for src in "${REPLAY_SRCS[@]}"; do
        # accept absolute or repo-relative paths
        case "$src" in
            /*) src_abs="$src" ;;
            *)  src_abs="$MAD_PATH/$src" ;;
        esac
        run_name=$(basename "$(dirname "$src_abs")")
        echo "===== Replaying auditor=$auditor on $run_name ====="
        conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/replay_auditor.py" \
            --replay-src "$src_abs" \
            --auditor-model "$auditor" \
            -m "$MODEL" \
            -o "$OUTPUT_ROOT" \
            -n "$MAX_SAMPLES" \
            -k "$OPENAI_API_KEY" \
            -b "$OPENAI_BASE_URL" \
            $AUDIT_NO_DEFENDER \
            ${REASONING_EFFORT:+--reasoning-effort "$REASONING_EFFORT"} \
            || echo "[ERROR] $run_name -> $auditor failed, continuing..."
        echo "===== Finished $run_name ====="
        echo
    done
done
