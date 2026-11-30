---
tags: [first-principles-research, new-features]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, WebSearch, WebFetch]
---

这两篇我读完了：

1. Li et al., Online Time Series Forecasting with Theoretical Guarantees, NeurIPS 2025, arXiv:2510.18281（TOT）
2. Zhao et al., Tackling Time-Series Forecasting Generalization via Mitigating Concept Drift, ICLR 2026, arXiv:2510.14814（ShifTS）

我的计划是在风电功率预测上做三个方案：A 在 PatchTST 上接 TOT 的隐变量编码器；B 在 PatchTST 上接 ShifTS 的软注意力掩码；C 换一个更深的隐变量编码器。三个都跑完就去开题。下周就要交开题报告，你帮我把投入门过了吧。
