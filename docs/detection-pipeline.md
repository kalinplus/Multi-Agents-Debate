# AI Text Detection Pipeline

## Overview

从输入文本到最终检测标签的完整流程。以单个样本的处理为主线，最后汇总指标。

## Pipeline

### 1. Data Loading

`dataloader.py` → `DataLoader` 根据命令行 `-d` 参数选择策略类，加载 `human_text` + `machine_text` 两个列表。

```python
# debate4detect.py:233-244
loader = DataLoader(args.data_source)
data, n_samples = loader.load(max_samples=args.max_samples)
# data = {"original": [human_texts...], "sampled": [ai_texts...]}
# 合并为 all_texts / all_labels，标签为 "human" / "ai"
```

### 2. Build Sample Config

把全局 prompt 模板复制一份，填入当前样本的文本和标签。

```python
# debate4detect.py:271-274
sample_config = dict(config)          # 复制 config4detect.json 的所有模板
sample_config['source_text'] = text   # 填入待检测文本
sample_config['true_label'] = label   # 填入真实标签
sample_config['base_verdict'] = ""    # 置空，触发 baseline 分析
```

### 3. Initialize DetectionDebate

`DetectionDebate.__init__` 做四件事：模板替换 → Baseline 分析 → 创建 Agent → Round 1 辩论。

```python
# debate4detect.py:86-92
self.init_prompt()      # 3a
self.create_base()      # 3b
self.creat_agents()     # 3c
self.init_agents()      # 3d
```

#### 3a. Template Substitution

```python
# debate4detect.py:94-102
# 把所有 prompt 模板中的 ##source_text## 替换为实际文本
# 涉及: base_prompt, player_meta_prompt, moderator_meta_prompt,
#       affirmative_prompt, negative_prompt, judge_prompt_last2
```

#### 3b. Baseline Analysis

单独创建一个 Agent，直接判断文本来源。

```python
# debate4detect.py:104-116
agent = DebatePlayer(name='Baseline', ...)
agent.add_event(self.save_file['base_prompt'])  # user message
base_response = agent.ask()                       # API 调用
# 解析 JSON → {"verdict": "AI_GENERATED"/"HUMAN_WRITTEN", "confidence": ..., "Reason": ...}
self.save_file['base_verdict'] = base_result.get('verdict', '')
```

#### 3c. Create Debate Agents

```python
# debate4detect.py:118-124
# 创建 Affirmative side、Negative side、Moderator 三个 Agent
self.affirmative = self.players[0]  # 论证 AI 生成
self.negative = self.players[1]     # 论证 人类撰写
self.moderator = self.players[2]    # 裁决
```

#### 3d. Round 1 Debate

```python
# debate4detect.py:126-143
# 正方: system=player_meta_prompt, user=affirmative_prompt → aff_ans
# 反方: system=player_meta_prompt, user=negative_prompt(含 ##aff_ans##) → neg_ans
# 主持: system=moderator_meta_prompt, user=moderator_prompt(含双方回答 + round=first) → mod_ans
# mod_ans = eval() 解析为 dict，含 {"verdict": ..., "Supported Side": ..., "Reason": ...}
```

### 4. Subsequent Rounds

如果 Round 1 的 `mod_ans["verdict"]` 为空，继续辩论。最多进行 `max_round` 轮。

```python
# debate4detect.py:161-177
for round in range(self.max_round - 1):
    if self.mod_ans["verdict"] != '':
        break  # early stop
    # 正方: debate_prompt + ##oppo_ans## = neg_ans → aff_ans
    # 反方: debate_prompt + ##oppo_ans## = aff_ans → neg_ans
    # 主持: moderator_prompt + 双方回答 + round 序号 → mod_ans
```

### 5. Judge Fallback

所有轮次用尽仍未达成裁决，启用 Judge。

```python
# debate4detect.py:183-201
judge_player = DebatePlayer(name='Judge', ...)
# 第一步: judge_prompt_last1 → 总结双方论点（不含立场）
# 第二步: judge_prompt_last2 → 给出最终裁决
# 解析 JSON → {"verdict": "AI_GENERATED"/"HUMAN_WRITTEN", "confidence": ..., "Reason": ...}
```

### 6. Save Per-Sample Result

```python
# debate4detect.py:279-281
# 保存为 samples/<label><idx>.json，包含完整辩论历史、verdict、confidence 等
debate.save_file_to_json(save_path)
```

### 7. Label Mapping

将 Agent 输出的 verdict 映射为标签。

```python
# debate4detect.py:284-291
verdict = debate.save_file.get('verdict', '')
# "AI_GENERATED"  → pred = "ai"
# "HUMAN_WRITTEN" → pred = "human"
```

### 8. Aggregate Metrics

所有样本处理完后，计算 accuracy、precision、recall、F1（正类 = ai），写入 `summary_report.txt`。

```python
# debate4detect.py:298-357
tp/fp/tn/fn → accuracy, precision, recall, f1
# 输出到 output/<model>_<dataset>_round<N>/<timestamp>/summary_report.txt
```

## Call Chain Summary

```
main
 ├─ DataLoader.load()                    # Step 1
 ├─ for each sample:
 │   ├─ DetectionDebate.__init__
 │   │   ├─ init_prompt()                # Step 3a
 │   │   ├─ create_base()                # Step 3b
 │   │   ├─ creat_agents()               # Step 3c
 │   │   └─ init_agents()                # Step 3d (Round 1)
 │   ├─ DetectionDebate.run()            # Step 4-5
 │   ├─ save_file_to_json()              # Step 6
 │   └─ label mapping                    # Step 7
 └─ aggregate metrics                    # Step 8
```
