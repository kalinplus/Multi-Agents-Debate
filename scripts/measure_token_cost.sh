#!/bin/bash
set -e
set -u

# Measure real inference token cost (response['usage']) of the LLM-based methods
# on a fixed small set, then print a cost table vs the LLM-judge baseline.
# Requires the usage logging now in agent.py (each sample carries a `usage` field).

MAD_PATH=/data1/wujunxi/kailin/Multi-Agents-Debate
set -a; . "$MAD_PATH/.env"; set +a

# ---- config (edit here) ----
MODEL="openai/gpt-5.1-instant"        # LLM-judge / Self-Refine / AHA backbone
COT_MODEL="openai/gpt-5.1-thinking"   # CoT backbone (main-table CoT uses thinking)
COT_EFFORT="low"                       # reasoning effort for CoT
DATASETS=("test_m4")
N=10                                   # samples per class
OUT="$MAD_PATH/output/$(date +%m%d)_cost"
# ----------------------------

m2d() { echo "${1//\//_}"; }  # model -> dir segment (openai/x -> openai_x)

for ds in "${DATASETS[@]}"; do
    echo "===== dataset: $ds  (N=$N/class) ====="

    echo "--- LLM-judge ($MODEL) ---"
    conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/baselines/llm_detector/detector.py" \
        --data-source "$ds" -o "$OUT" -m "$MODEL" --theory none --max-samples "$N" \
        || echo "[ERROR] LLM-judge failed"

    echo "--- CoT ($COT_MODEL, effort=$COT_EFFORT) ---"
    conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/baselines/llm_detector/detector.py" \
        --data-source "$ds" -o "$OUT" -m "$COT_MODEL" --theory none \
        --reasoning-effort "$COT_EFFORT" --max-samples "$N" \
        || echo "[ERROR] CoT failed"

    echo "--- Self-Refine ($MODEL) ---"
    # NOTE: self_refine/detector.py has a pre-existing circular import when run
    # directly; preloading baselines.llm_detector loads debate4detect fully first.
    PYTHONPATH="$MAD_PATH/code" conda run --no-capture-output -n d2d python3 -c "
import sys
sys.argv = ['detector.py', '--data-source', '$ds', '-o', '$OUT', '-m', '$MODEL', '--theory', 'none', '--rounds', '1', '--max-samples', '$N']
import baselines.llm_detector.prompts
from baselines.self_refine.detector import main
main()
" || echo "[ERROR] Self-Refine failed"

    echo "--- AHA ($MODEL) ---"
    conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/debate4detect.py" \
        -d "$ds" -o "$OUT" -n "$N" -m "$MODEL" --audit-sbd --sample-label both \
        || echo "[ERROR] AHA failed"

    # ---- locate latest run dirs ----
    MD=$(m2d "$MODEL"); CD=$(m2d "$COT_MODEL")
    LLM=$(ls -td "$OUT"/llm_detector/"$ds"/"$MD"/T0.0/none/run_*/ 2>/dev/null | head -1)
    COT=$(ls -td "$OUT"/llm_detector/"$ds"/"$CD"/T0.0/none/run_*/ 2>/dev/null | head -1)
    SR=$(ls -td "$OUT"/self_refine/"$ds"/"$MD"/T0.0_r1/none/run_*/ 2>/dev/null | head -1)
    AHA=$(ls -td "$OUT"/audit_sbd/"${MD}_${ds}_audit_sbd_round1"*/2026*/ 2>/dev/null | head -1)

    echo
    echo "===== cost table: $ds ====="
    conda run --no-capture-output -n d2d python3 "$MAD_PATH/code/estimate_token_cost.py" \
        --from-usage --baseline "$LLM" --runs "$COT" "$SR" "$AHA" \
        --csv "$OUT/cost_table_${ds}.csv" || echo "[ERROR] table failed"
    echo
done
