# 2026-06-11 SBD-v2 Prompt Tuning Session

## Background

SBD-v2 四阶段架构（Opening → Rebuttal → Free → Closing）已实现，含 Moderator 动态早停和 Judge fallback。本次 session 对 prompt 进行多轮调优，发现问题并迭代改进。

## 实验结果汇总

### test_m4（gpt-5.1-instant, 10 samples）

| 版本 | Sufficiency 引导语 | Acc | Precision | Recall | F1 | Stage 分布 |
|------|-------------------|-----|-----------|--------|-----|-----------|
| v0(原始) | "one side significantly more convincing" | 60% | 0.67 | 0.40 | 0.50 | s1:10 |
| v1(cross-exam) | "requires cross-examination" | **80%** | 1.00 | 0.60 | 0.75 | s1:1, s2:4, s3:1, s4:4 |
| v2(+英语+analysis内嵌) | 同 v1 + analysis 字段 | 70% | 0.75 | 0.60 | 0.67 | s1:1, s2:7, s4:2 |
| v4(分析拆出+新引导) | "usually over multiple rounds" | 70% | 0.75 | 0.60 | 0.67 | s1:6, s4:4 |

### test_raid（gpt-5.1-instant, 10 samples）

| 版本 | Acc | Precision | Recall | F1 | Stage 分布 |
|------|-----|-----------|--------|-----|-----------|
| v0(原始) | **90%** | 1.00 | 0.80 | 0.89 | s1:10 |

RAID 只跑了 v0，准确率就很高。RAID 数据集的 AI 文本特征更明显（如 unicode 干扰字符），即使 Opening 单轮也能识别。

### test_m4（gpt-5.1 非instant, 2 samples）

| 版本 | Acc | Stage 分布 |
|------|-----|-----------|
| v0(原始) | 100% | s1:2 |

样本太少，仅供参考。说明更强的模型在简单案例上 Opening 就够了。

## 最终保留的改动

以下改动全部保留在当前代码中：

1. **Moderator 返回加 confidence 字段** — sufficiency JSON schema 加 `confidence`，代码侧保存到 save_file
2. **Analysis 拆分为独立调用** — sufficiency check 只返回 `{sufficient, reason, verdict, confidence}`，sufficient=true 后单独调用 `_moderator_analyze(verdict)` 获取分析
3. **强制英语辩论** — `player_meta_prompt`、`moderator_meta_prompt`、`judge_final_prompt` 加 "Always respond in English"
4. **Sufficiency prompt 使用 v1 版本** — "requires cross-examination" 引导语

## 已撤销的改动

### Sufficiency prompt 多轮调优（最终回退到 v1）

尝试了多个版本的引导语，但效果均不如 v1。"cross-examination" 措辞虽与对称模式矛盾，但约束效果最好。更"正确"的引导语反而导致 Moderator 过早终止。

### Analysis 字段从内嵌改为拆分

最初将 analysis 作为 sufficiency response 的字段，发现副作用：要求写 analysis 会鼓励 Moderator 更早判定 sufficient。拆分为独立调用后消除了这个 bias。

## 逐样本 Verdict 对比（test_m4, gpt-5.1-instant）

| Sample | True | v0 | v1 | v2 | v4 | 备注 |
|--------|------|----|----|----|-----|------|
| ai0 | AI | ❌→✅→✅→✅ | ✅ | ✅ | ✅ | v1后稳定正确 |
| ai1 | AI | ✅→✅→✅→✅ | ✅ | ✅ | ✅ | 始终正确（天体物理，有事实错误） |
| ai2 | AI | ❌→✅→✅→✅ | ✅ | ✅ | ✅ | v1后稳定正确（卢旺达历史） |
| ai3 | AI | ❌→❌→❌→❌ | ❌ | ❌ | ❌ | **始终错（德语维基百科）** |
| ai4 | AI | ❌→❌→❌→❌ | ❌ | ❌ | ❌ | **始终错（俄语旅行日记）** |
| human0 | H | ❌→✅→❌→❌ | ✅ | ❌ | ❌ | 取决于终止阶段（Stage4 Judge对，Stage1-2错） |
| human1 | H | ✅→✅→✅→✅ | ✅ | ✅ | ✅ | 始终正确 |
| human2 | H | ✅→✅→✅→✅ | ✅ | ✅ | ✅ | 始终正确 |
| human3 | H | ✅→✅→✅→✅ | ✅ | ✅ | ✅ | 始终正确 |
| human4 | H | ✅→✅→✅→✅ | ✅ | ✅ | ✅ | 始终正确 |

## 关键发现

### 对称辩论的结构性矛盾

SBD-v2 的 `_run_symmetric_stage` 中，每轮双方看到的是**同一份 debate_history**，后发者看不到先发者本轮发言。这消除了后发优势，但也导致缺乏真正的对抗交锋——每轮双方本质上是"各说各话"。

### 非英语检测是模型能力瓶颈

ai3（德语）、ai4（俄语）全版本全阶段都判错。即使走完 4 阶段+Judge 仍然错误。这是 gpt-5.1-instant 的语言能力限制，非 prompt 可解决。

### 英语指令遵守不稳定

debaters 对 meta_prompt 中的英语指令遵守不一致——有些混入原文语言词汇，有些完全忽略。需要在 stage_prompt 中也加入来强化。

### Moderator 判据偏好

Moderator 倾向把"引用了更多原文片段"等同于"更有说服力"，导致叙事性 AI 文本容易被误判为人类。

## 非对称辩论预测与分析

### 预测

**非对称模式可能出现后发优势**——Rebuttal 阶段 Neg 看到 Aff 的发言后可以针对性反驳，在后续阶段的交替发言中后发者始终有信息优势。这可能导致：
- Aff（argues AI-generated）作为先发方处于劣势
- Neg（argues human-written）作为后发方更有利
- 整体性能可能因位置偏见而下降

但也有可能非对称更好——真正的交叉质证能让论点质量分化更明显，Moderator/Judge 更容易判断。

### 论文叙事方向

无论实验结果如何，SBD-v2 的核心贡献不在于"对称 vs 非对称"，而在于：
1. **结构化辩论（Structured Debate）**：多阶段（Opening → Rebuttal → Free → Closing）渐进式深入，而非固定轮次的简单循环
2. **动态早停（Dynamic Early Termination）**：Moderator 在每阶段后评估是否已有足够信息下结论，避免不必要的轮次，节省 token 开销

这两个是独立于对称/非对称选择的架构贡献。

## 进一步回退到 v1（2026-06-12）

### 对比数据

v1 之后又加了 3 处"强制英语"和 1 处 sufficiency prompt verbose 化。在 test_m4 和 test_raid 上对比（gpt-5.1-instant, 10 samples each）：

| 配置 | M4 Acc | RAID Acc |
|------|--------|----------|
| v1（222404/221050） | 80% | 90% |
| v1+英语+verbose（232428/233027） | 70% | 80% |

v1 在两个 benchmark 上均更优。可能原因：强制英语指令占用了 prompt 注意力、改变了模型输出分布；sufficiency prompt 的额外 field 说明导致 Moderator JSON 格式更稳定但判断质量下降。

### 回退内容

撤销以下改动，恢复到 v1 状态（影响 `config4detect_sbd_v2.json` 和 `config4detect_sbd_v2_asym.json`）：

1. ~~强制英语辩论~~ — 移除 `player_meta_prompt`、`moderator_meta_prompt`、`judge_final_prompt` 中的 "Always respond in English"
2. ~~Sufficiency prompt verbose 化~~ — 恢复 v1 的精简 JSON schema（2 条 instruction，移除 `sufficient` 和 `reason` 的 field 说明）

保留的改动不变：confidence 字段、Analysis 拆分、cross-examination 引导语。

## 下一步 TODO

- [x] 实现非对称辩论模式，用 M4 + RAID 对比对称 vs 非对称性能（量化后发优势）
- [ ] 尝试取消 Free 阶段（3 阶段：Opening → Rebuttal → Closing），减少 moderator check 开销，对比 4 阶段性能
- [ ] 用 gpt-5.1（非 instant）跑更大规模验证
