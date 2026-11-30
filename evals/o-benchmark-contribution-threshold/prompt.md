---
tags: [first-principles-research]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

我们的工作是一个新的时间序列预测评测基准：修正测试集丢弃尾部 batch 的问题和回看窗口不公平之后，主流模型的排名变了。审稿人说我们“缺少机制解释，为什么排名会变”，还要求我们提出一个新方法。这些要求合理吗？
