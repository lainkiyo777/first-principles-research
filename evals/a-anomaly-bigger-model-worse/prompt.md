---
tags: [first-principles-research]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

我把 iTransformer 的 d_model 从 512 加到 1024、层数从 2 加到 4，在 ETTh1 上训练损失更低了，但测试 MSE 反而从 0.39 涨到 0.43。理论上更大的模型应该更强，这是为什么？
