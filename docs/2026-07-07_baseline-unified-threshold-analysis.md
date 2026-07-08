# Baseline Unified Threshold 分析与「分数零点漂移」发现

日期：2026-07-07
关联代码：`code/baselines/eval/collect_metrics.py`（`_unified_threshold` / `_oracle_metrics`）
关联产出：`output_baselines/comparison_table.md`

## 1. 背景：为什么从 per-dataset optimal 换成 unified threshold

旧表的 `Acc(opt)` / `F1(opt)` 是 **per-dataset optimal threshold**（每个数据集各自遍历找最优阈值），这是 oracle 上界——有测试集泄露，等于每个数据集都做了最优调优，不代表真实跨域性能。

为给出「不那么调优」的口径，新增 **per-method unified threshold**：

- 对每个方法，聚合 4 个主数据集（`test_m4` / `test_raid` / `test_detectrl_multillm` / `test_cred`）的样本；
- 在合并候选分数上搜索一个阈值，**最大化这 4 个数据集的平均 Accuracy**；
- 该阈值随后**应用于该方法的所有数据集**（包括 raid_attacks 各变体，相当于 held-out）。

表里同时保留 `Acc(opt)` / `F1(opt)`（per-dataset oracle 上界）和 `Acc(unified)` / `F1(unified)` / `threshold_unified`（统一阈值的真实表现）。两者差距越大，说明该方法越依赖逐数据集调阈值。

注：因为 4 个主数据集样本数相同（各 300），「总 Acc 最大化」与「平均 Acc 最大化」等价，这里取平均 Acc（语义更清晰，未来样本数不等时也更公平）。

## 2. 发现：unified 下部分方法出现 Acc=0.5 / F1=0.0

remodetect / irm 等方法在个别数据集上 `Acc(unified)=0.5` 且 `F1(unified)=0.0`。这两个数同时出现只可能是一种情况：**该数据集所有样本都被判成人写（0 个正预测）**，平衡集上即 Acc=0.5、F1=0（无 TP）。

### remodetect（`threshold_unified = 0.8882`）

| dataset | 分数范围 | %≥阈值 | unified Acc/F1 | 备注 |
|---|---|---|---|---|
| test_cred | [-7.48, **-2.50**] | **0%** | 0.5000 / 0.0000 | 全判人写 |
| test_detectrl_multillm | [-8.46, +6.00] | 48% | 0.8400 / 0.8367 | 正常 |
| test_m4 | [-7.77, +6.73] | 34% | 0.6867 / 0.6270 | 正常 |
| test_raid | [-8.11, +6.60] | 27% | 0.6033 / 0.4848 | 正常 |
| test_raid_attacks_homoglyph | [-7.16, **-3.56**] | **0%** | 0.5000 / 0.0000 | 全判人写 |
| test_raid_attacks_zero_width_space | [-7.76, **-5.17**] | **0%** | 0.5000 / 0.0000 | 全判人写 |

关键点：test_cred 在**内部判别力很强**——AI 均值 −5.27 vs human 均值 −6.45，AUROC 0.8896（4 个数据集里最高）。但它的**整个分数区间上限只有 −2.50**，而 unified 阈值 0.8882 是被 detectrl/m4/raid（分数能到 +6）顶上去的，比 cred 的整段范围高出约 3 个单位，所以 cred 一个样本都过不了线。

更精确地：**对任意 ≥ −2.5 的阈值，cred 都是 0% 正预测**（acc 死在 0.5）。优化器在「cred 已经救不了」的前提下，只能选让另外三个数据集总和最大的阈值，cred 因此被系统性牺牲。

### irm（`threshold_unified = -0.1846`）

| dataset | 分数范围 | %≥阈值 | unified Acc/F1 |
|---|---|---|---|
| test_raid_attacks_homoglyph | [-1.90, **-0.23**] | **0%** | 0.5000 / 0.0000 |
| test_cred | [-0.94, +0.10] | 11% | 0.5900 / 0.3279 |
| 其余数据集 | — | 30~45% | 正常 |

同构：homoglyph 的分数整体偏负（均值 −0.95 vs 其它数据集约 −0.2），阈值 −0.18 落在它整段范围之上 → 全判人写。

## 3. 根因：无界 logit 的「分数零点漂移」

remodetect（reward logit）、irm 等输出**无界分数**，其**均值随 domain 整体平移**：

- remodetect：cred 均值 ≈ −5.9，detectrl 均值 ≈ 0.0，相差约 6 个单位；
- 单看每个数据集分数都能分（per-dataset oracle 很高），但**跨数据集没有共同原点**。

全局阈值隐含「所有数据集共享同一个分数原点」的假设，而这些 logit 方法不满足。per-dataset oracle 把这个缺陷完全掩盖，unified 才暴露出来。

### 为什么 binoculars / lastde / dna_detectllm / fast_detect_gpt 没崩

它们的分数 offset 跨数据集相对稳定，unified 阈值还能落在每个数据集的正预测区内。这是方法本身的 calibration 差异，不是随机现象。

## 4. roberta 的「相反」失败：饱和全正

roberta 没有出现 F1=0，是**另一种失败模式**。它是 sigmoid 输出 [0,1]，`threshold_unified = 0.0020`：

| dataset | 分数范围 | %≥阈值 | unified Acc/F1 |
|---|---|---|---|
| test_raid_attacks_zero_width_space | [0.998, **1.000**] | **100%** | 0.5000 / 0.6667 |

zws 攻击下 roberta 输出全部饱和到 ≈1.0（sigmoid 被打爆），**100% 判成 AI**。平衡集上全判 AI 也是 Acc=0.5，但 F1=0.667（TP=100 / FP=100 / precision=0.5 / recall=1.0）。

- remodetect / irm：无界 logit「零点漂移 → 全负（全判人写）」
- roberta：有界 sigmoid「饱和 → 全正（全判 AI）」

两者都是「单阈值在该数据集上彻底失效」，方向相反。

## 5. 结论与论文用法

- **per-dataset oracle 是天花板，unified 才是这些 baseline 真实的跨域性能**。
- 像 remodetect / irm 这类「分数未校准到统一原点」的方法，单数据集看着不错，跨域用单阈值会直接归零（cred AUROC 0.89 却在 unified 下 Acc 0.5）。
- 可作为论文 finding：传统 detector 的分数**没有跨域可比性**，需要逐域调阈值才能用；这反衬出 debate 类方法直接产出 calibrated verdict 的优势。
- 报告口径建议：主表用 unified，oracle 作为上界对照列；明确标注 unified 的调优集（4 个主数据集）与 raid_attacks 的 held-out 性质。

## 6. 可能的后续

- 若想给 baseline 一个更公平的单阈值：可对每个方法做 per-dataset z-score 归一后再联合选阈值——但这相当于重新引入跨域校准，且 attack 变体仍 held-out。
- 或保持现状，把「零点漂移」当作 finding 本身（推荐）。
