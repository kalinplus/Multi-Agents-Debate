# LLM-Judge and CoT Baseline Results (2026-06-10)

## llm-judge (gpt-5.1-instant, no CoT) vs CoT (gpt-5.1-thinking)

| 方法 | 数据集 | Acc | F1 | Precision | Recall |
|------|--------|-----|-----|-----------|--------|
| llm-judge | M4 | 80.67 | 78.52 | 88.33 | 70.67 |
<!-- | CoT | M4 | 83.00 | 80.31 | 95.41 | 69.33 | -->
| llm-judge | RAID | 78.67 | 78.14 | 84.50 | 72.67 |
<!-- | CoT | RAID | 81.67 | 78.60 | 94.39 | 67.33 | -->
| llm-judge | DetectRL | 87.33 | 86.43 | 93.08 | 80.67 |
<!-- | CoT | DetectRL | 89.00 | 88.00 | 96.80 | 80.67 | -->

## 数据来源

路径前缀: `output/0609/llm_detector/`

| 方法 | 数据集 | summary_report 路径 |
|------|--------|---------------------|
| llm-judge | M4 | test_m4/openai/gpt-5.1-instant/T0.0/none/run_20260609_121003/summary_report.txt |
| CoT | M4 | test_m4/openai/gpt-5.1-thinking/T0.0/none/run_20260609_195126/summary_report.txt |
| llm-judge | RAID | test_raid/openai/gpt-5.1-instant/T0.0/none/run_20260609_122656/summary_report.txt |
| CoT | RAID | test_raid/openai/gpt-5.1-thinking/T0.0/none/run_20260609_201429/summary_report.txt |
| llm-judge | DetectRL | test_detectrl_multillm/openai/gpt-5.1-instant/T0.0/none/run_20260609_124318/summary_report.txt |
| CoT | DetectRL | test_detectrl_multillm/openai/gpt-5.1-thinking/T0.0/none/run_20260609_203857/summary_report.txt |
