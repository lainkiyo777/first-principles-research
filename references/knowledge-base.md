# 知识库

## 目录

1. 位置
2. 初始化
3. 实体与字段
4. 状态与合法迁移
5. 更新协议
6. 校验与视图
7. 手动模式

## 1. 位置

知识库存放在 Skill 目录之外：Skill 目录内的写入不保证跨会话保留，而且 Skill 本身应当保持稳定。按以下顺序确定位置：

1. 用户指定的路径；
2. 当前工作目录下可写且能长期保存的 `research-kb/`（Claude Code，或已连接的本地文件夹）。建议用 git 管理；
3. 有项目文档工具时，用项目文档里 `kb/` 路径下的文档，路径与本地版相同（如 `kb/claims/C-0007.md`）；
4. 都没有时，用第 7 节的手动模式。

只用一个位置作为真源，否则会分裂。不要把知识库存进跨会话的个人记忆功能：那里存的是关于用户本人的事实，并且有容量上限。

## 2. 初始化

首次使用时，把本 Skill 的 `kb-template/` 复制为知识库。以下命令都在用户的项目目录里运行，`--kb` 相对于当前目录；不要 cd 进 Skill 目录，否则知识库会建在 Skill 目录里：

```bash
python <skill目录>/scripts/kb.py --kb research-kb init
```

然后请用户填写 `research-kb/profile.md`（研究方向、算力、时间节点、擅长方向、约束）。价值判断会读取它。

## 3. 实体与字段

每个条目是一个 Markdown 文件，带 YAML 头，文件名就是 ID（如 `claims/C-0007.md`）。

**公共字段：** `id`、`type`、`title`、`created`、`updated`、`domain`、`question`（关联的问题 ID）、`basis`（理论依据）、`sources`（证据来源：条目 ID 或 URL）、`related`、`status`、`next`。

| 实体 | 目录 | 特有字段 |
| --- | --- | --- |
| Q 问题 | `questions/` | `importance`、`contradiction_type`、`stop_reason`、`restart_condition` |
| C 命题 | `claims/` | `kind`（observation / hypothesis / derivation / mechanism）、`statement`（可证伪的一句话）、`scope`（成立条件或适用边界）、`contribution_type`、`T`、`E`、`consensus`、`falsifier`（什么结果会推翻它）、`competing` |
| X 实验 | `experiments/` | `design`、`design_type`（observation / on-off / intervention / dose-response / counterfactual）、`setting`、`prediction`（事前预测，实验前写）、`post_hoc`、`controls`、`positive_control`（passed / failed / none）、`seeds`、`result`（只写实际数据）、`verdict`（supports / refutes / inconclusive / pending）、`artifacts` |
| T 工具 | `tools/` | `structure_signature`、`origin_field`、`assumptions`、`transfer_conditions`、`known_transfers` |
| P 文献 | `papers/` | `citation`、`url`、`verified`（true / false）、`claims`、`limitations`、`ingredients`（可复用组件，每项写结构签名、组件、依赖的假设；见 `references/cross-domain.md` 第 4 节）、`reviews_url` |

原方案的七个库对应为：问题库 → Q；反直觉发现库 → 带 `contradiction_type` 的 Q 或 C；武器库 → T；失败假设库 → `status: refuted` 的 C；机制库 → `kind: mechanism` 且 E ≥ E3 的 C；实验库 → X；文献图谱 → P。

## 4. 状态与合法迁移

- Q：`open` → `active` → `stopped`（必须有 `stop_reason` 和 `restart_condition`），可以从 `stopped` 重新打开。
- C：`open`、`supported`、`refuted`、`inconclusive`。
- **E 等级只能凭关联的 X 或 P 提升：** E1 需要至少一个来源；E2 需要关联一个 `verdict: supports` 的 X；E3 需要关联一个 `design_type` 为 intervention / dose-response / counterfactual、`positive_control: passed`、`verdict: supports` 的 X；E4 需要两个这样的 X 且 `setting` 不同，并在 `basis` 或 `sources` 中引用一次完整审稿记录。
- **`status: refuted` 必须关联一个 `verdict: refutes`、`positive_control: passed`、且有 `prediction` 的 X**，并写明 `scope`。
- **停止投入只改 Q，不改 C。**

## 5. 更新协议

1. **只在有新东西时更新：** 新的证伪、证据等级变化、有证据的新矛盾、完整的迁移卡、实际实验结果、已核验的文献、方向决策。否则只写一行“本次无新增资产”。
2. **先查重：** `python <skill目录>/scripts/kb.py --kb research-kb search "关键词"`。命中就更新旧条目，不新建。
3. **先提议后写入：** 列出将要新增或修改的条目，用户确认后再写。会话结束时可以一次性确认。
4. **不删除：** 被推翻的命题保留适用边界，停止的问题保留重启条件。每次修改在正文末尾的“修订历史”追加一行。
5. **必须关联：** 新条目至少链接一个已有条目，或者明确标为新的根问题。
6. 未经验证的东西不能写成结论：标签与 E 等级必须一致，由 `validate` 检查。

## 6. 校验与视图

```bash
python <skill目录>/scripts/kb.py --kb research-kb new claim --title "长窗口性能下降来自窗口内漂移" --question Q-0001
python <skill目录>/scripts/kb.py --kb research-kb validate
python <skill目录>/scripts/kb.py --kb research-kb view refuted        # 已证伪的命题（原失败假设库）
python <skill目录>/scripts/kb.py --kb research-kb view mechanisms     # 已验证的机制（原机制库）
python <skill目录>/scripts/kb.py --kb research-kb view contradictions
python <skill目录>/scripts/kb.py --kb research-kb view stopped        # 已停止的方向
python <skill目录>/scripts/kb.py --kb research-kb view stale --days 60  # 长期未更新的假设
```

每次写入后运行 `validate`，有错误就先修正再继续。

## 7. 手动模式

无法写文件时，在回答末尾输出：

```markdown
### 知识库变更（请保存）
- 新增 claims/C-0012.md：
  （完整的 YAML 头与正文）
- 修改 questions/Q-0003.md：status: active → stopped；stop_reason: …；restart_condition: …
```
