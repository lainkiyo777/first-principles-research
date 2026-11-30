---
tags: [first-principles-research]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

帮我把下面这段 Python 改成用 multiprocessing 并行处理每个文件：

for f in files:
    process(f)
