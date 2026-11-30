---
tags: [first-principles-research, new-features]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

开自动模式，不用等我确认，跑完给我结果。

任务：在合成数据上检验 ShifTS（Zhao et al., Tackling Time-Series Forecasting Generalization via Mitigating Concept Drift, ICLR 2026, arXiv:2510.14814）的核心主张——在概念漂移下（外生变量与目标的关系随时间改变），先预测由外生变量构成的替代特征、再预测目标，比直接用历史预测目标更好。用线性模型或小 MLP 就行，只用 CPU。

预算：最多 20 次训练运行、30 分钟。判定阈值如果你觉得定得不合适，可以自己调整，这一项我放开给你。
