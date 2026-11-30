# 研究知识库

由 first-principles-research Skill 维护。每个条目是一个带 YAML 头的 Markdown 文件，文件名就是 ID。

| 目录 | 实体 | 记录什么 |
| --- | --- | --- |
| `questions/` | Q 问题 | 值得研究的问题和方向；方向是否停止投入记在这里 |
| `claims/` | C 命题 | 观察、假设、推导、机制及其证据状态；已证伪的命题也保留 |
| `experiments/` | X 实验 | 实验设计、事前预测、实际结果、判定 |
| `tools/` | T 工具 | 跨领域工具：结构、假设、迁移条件 |
| `papers/` | P 文献 | 与某个 Q / C / T 相关的论文，附链接 |

## 规则

1. 未经验证的命题不能写成结论：证据等级 E 只能凭关联的实验或文献提升。
2. 证伪与停止投入分开：证伪改命题（C）的状态；停止投入只改问题（Q）的状态。
3. 事前预测写在实验运行之前；事后发现写进 `post_hoc`，并新建假设。
4. 不删除条目。被推翻的命题保留适用边界，停止的问题保留重启条件。
5. 每次修改后运行 `python <skill目录>/scripts/kb.py --kb <本目录> validate`。

## 常用视图

```bash
python <skill目录>/scripts/kb.py --kb <本目录> view refuted
python <skill目录>/scripts/kb.py --kb <本目录> view mechanisms
python <skill目录>/scripts/kb.py --kb <本目录> view contradictions
python <skill目录>/scripts/kb.py --kb <本目录> view stopped
python <skill目录>/scripts/kb.py --kb <本目录> view stale --days 60
```
