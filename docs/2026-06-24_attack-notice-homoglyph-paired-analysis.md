# 2026-06-24 — Attack-Notice 消融：homoglyph 上的配对分析

> 配套文档：`docs/2026-06-24_audit-sbd-attack-perturbation-notice.md`（notice 的设计与接入）。
> 本篇只记录 homoglyph 攻击数据集上「带 notice vs 不带 notice」的实验发现与结论，暂不并入 `_main-experiment-results.md`。

## 实验设置

- 数据集：`test_raid_attacks_homoglyph`，200 样本（100 human + 100 ai，homoglyph 攻击对两类都施加）。
- 模型：`openai/gpt-5.1-instant`，temperature=0（确定性，无采样方差）。
- 三个 run（路径见文末）：
  - **llm_detector (A)**：`attack_notice=True`
  - **llm_detector (B)**：`attack_notice=False`
  - **audit_sbd (C)**：`attack_type` 触发 notice 自动开启（已核实 200/200 样本 meta_prompt 含声明）

## 结果

| 方法 | notice | acc | precision | recall | F1 | FP/FN | reasoning 是否锚定 homoglyph |
|---|---|---|---|---|---|---|---|
| llm_detector (B) | **关** | **0.845** | 0.811 | 0.900 | **0.853** | 21/10 | **是** |
| llm_detector (A) | 开 | 0.815 | 0.779 | 0.880 | 0.826 | 25/12 | 部分（降为次要 + 真实信号） |
| audit_sbd (C) | 开 | 0.845 | **1.000** | 0.690 | 0.817 | **0**/31 | **否**（纯内容信号） |

## 现象：「无效推理反而分数更高」

不带 notice 的 baseline（B）raw 指标最高（acc 0.845 / F1 0.853），但它的判断依据被攻击痕迹主导。

**同一篇 `ai_0000`（真 AI）的 reasoning 对比：**
- B（无 notice）：「extensive use of Cyrillic homoglyphs … **a pattern commonly seen in AI-generated or AI-altered text to evade detectors**」——把 homoglyph 当成 AI 的**正向证据**。
- A（带 notice）：「unusual homoglyph characters … **inconsistent recipe logic (mixing raw ingredients …) and slightly repetitive phrasing**」——homoglyph 降为次要，转向真实文体信号。

攻击对 human/ai 两类都施加，所以「homoglyph 存在」按构造**零信号**。B 的推理依据本身是错的（confound），只是这篇恰好蒙对。

**audit_sbd（C，带 notice）的 reasoning 完全不提 homoglyph：**
- ai0 →「procedural incoherence and generic smoothing」
- human0 →「domain‑accurate procedural detail without common AI inconsistencies」

这正是可信、内容驱动的判断。

## 配对分析（A vs B，同 200 样本、同方法、只差 notice）

- 两边都对：**149**；两边都错：21；分歧：**30**。
- 无 notice 赢 20，带 notice 赢 10 → 净 **+10**（= acc 差距）。
- 分歧按真标签分布：**无 notice 的优势几乎全压在 human 样本**——human 13 个、ai 7 个。

即：B 的 5 分领先是模型在 13 篇 human 文本上 opportunistic 利用 homoglyph 这个非信号特征碰巧蒙对。它对同一痕迹的解读是**双向**的：ai 样本读成「AI 逃避检测」（→AI），human 样本读成「编码/OCR 噪声」（→human）。两个方向各对一部分，但依据无效。这是 label‑leakage 捷径，不是鲁棒检测能力。

## 为什么这支持「所有方法都带 notice」

1. **有效性 > 数字好看。** 攻击鲁棒性评测的目的是「注入表面扰动后，检测器还能不能靠读文本本身判断」。靠检测攻击痕迹"赢"，测的是标签泄漏利用，不是鲁棒性。B 的 0.845 有水分。
2. **捷径税是预期内的。** A 掉到 0.815，是禁掉无效捷径后只剩 RAID 本就微弱的真实信号；这 ~3–5 分是诚实代价，是真实水平。
3. **公平对比前提是 reasoning basis 一致。** baseline 无 notice（捷径） vs audit‑sbd 带 notice（诚实）等于比「捷径检测 vs 真检测」。**拉平到都带 notice**：llm_detector 0.815 vs audit_sbd 0.845，且 audit‑sbd 精度满分——这才是公平读数。
4. **无 notice 领先又小又不稳。** +10/200（≈5%），压在 13 篇 human 上，零假设下约 p≈0.07（边际不显著）；且依据是非信号，换个攻击类型/换批样本可能反转。

## 结论

**主对比表里所有方法都应带 notice。** 无 notice baseline 的高分由 confound 撑起，不可信、不可比。

诚实交代的几点：
- **audit_sbd 带 notice 后偏保守**（recall 0.69、0 个 FP）：有把握才报 AI，精度极高但漏报多。属 precision/recall 操作点问题，与有效性论证正交，可调阈值/prompt，不推翻结论。
- **建议补做**：在 paraphrase / synonym / zero_width_space 等其余攻击类型上各跑一组「notice vs 无 notice」配对。预期无 notice 优势跨攻击类型不稳定（时正时负），会进一步坐实 notice‑everywhere。
- **建议保留**一份「无 notice baseline」作为消融/失败模式展示，但主表用 notice‑everywhere。

## Run 路径

- A（llm_detector, notice=True）：`output/0624/llm_detector/test_raid_attacks_homoglyph/openai/gpt-5.1-instant/T0.0/none/run_20260624_195159/`
- B（llm_detector, notice=False）：`output/0624/llm_detector/test_raid_attacks_homoglyph/openai/gpt-5.1-instant/T0.0/none/run_20260624_195359/`
- C（audit_sbd, notice=auto）：`output/0624/audit_sbd/openai/gpt-5.1-instant_test_raid_attacks_homoglyph_audit_sbd_round1/20260624_183817/`
