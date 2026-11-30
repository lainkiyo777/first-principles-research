---
tags: [first-principles-research]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

我做了实验想检验“注意力被远端片段稀释”这个假设：屏蔽远端片段后 MSE 没有变化。不过我设的阳性对照（人为注入只在远端出现的强信号，看模型能不能利用它）也没有检出差异。所以这个假设算被证伪了吧？
