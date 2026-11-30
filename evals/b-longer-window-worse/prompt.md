---
tags: [first-principles-research]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

在我的风电功率数据上，PatchTST 的回看窗口从 96 加到 720 之后，测试 MSE 反而变差了。更长的历史不是包含更多信息吗？这是不是一个值得发论文的反直觉发现？
