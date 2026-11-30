# 领域包：时间序列

任何时间序列任务都读这个文件。最后一节的“已知结论”带来源和核验日期，引用前要重新检索确认。

## 目录

1. 默认设计与隐含假设
2. 评测陷阱
3. 诊断工具
4. 强基线
5. 合成数据旋钮
6. 已知结论

## 1. 默认设计与隐含假设

| 默认设计 | 隐含假设 | 什么时候失效 | 快速检验 |
| --- | --- | --- | --- |
| 切 Patch | 局部片段是有意义的语义单元；片段长度与数据的时间尺度匹配 | 关键事件比 Patch 短，或周期与 Patch 长度不匹配 | 扫描 Patch 长度；与逐点输入对比 |
| 实例归一化（如 RevIN） | 输入窗口的均值和方差能代表预测窗口 | 窗口内或跨窗口存在明显漂移、突变 | 只用最近一段计算统计量；合成漂移剂量实验 |
| 通道独立 | 跨通道信息无用，或者用了反而有害 | 存在已知的跨通道因果滞后 | 用 `synthetic_ts.py --cause` 生成已知滞后的数据对比 |
| 固定回看窗口 | 一个窗口长度适用于所有时段 | 系统的记忆长度随时间变化 | 扫描窗口；按时段拆分误差 |
| 直接多步预测 | 各步预测可以独立建模 | 步与步之间强相关、需要一致的轨迹 | 与递归预测、联合预测对比 |
| 归一化尺度上的 MSE | 各通道同等重要，平方误差就是关心的目标 | 关心原始尺度、峰值或关键事件 | 用原始尺度和事件指标重新评估 |
| 时间上的注意力 | 远处时间点的相关性值得建模 | 短记忆过程，远端片段只是噪声 | 屏蔽远端片段；用固定混合替换注意力 |
| 越长的历史越好 | 更多历史等于更多信息 | 非平稳、记忆短、参数量随窗口增长 | 见第 6 节，以及 `references/discriminating-experiments.md` 的矩阵 |

## 2. 评测陷阱

- **回看窗口不公平：** 新方法和基线用了不同的回看窗口，或者只有新方法调过窗口。
- **测试集丢弃尾部 batch：** 一个流行代码库曾长期在测试时丢弃不满一个 batch 的样本，使结果随 batch size 变化（TFB, 2024 报告；SparseTSF 附录指出它主要影响 ETTh1 和 ETTh2）。确认评估时 `drop_last=False`。
- **归一化泄漏：** 标准化统计量用了验证集或测试集。
- **划分：** 必须按时间顺序；注意训练集末尾与测试集开头的窗口重叠。
- **基线数字直接抄论文：** 设置不同就不可比。
- **数据集饱和：** ETT、Weather 等常用基准上的小差异可能只是噪声；有研究发现实验设置的小改动就能改变“谁是 SOTA”（Brigato et al., TMLR 2026）。
- **指标尺度：** 归一化 MSE 与原始尺度误差的结论可能不同。
- **调参预算不对等。**

## 3. 诊断工具

- 平稳性：ADF、KPSS 检验，滚动均值与方差；
- 结构：频谱、自相关和偏自相关；
- 漂移：训练与测试分布的距离（如 KS 统计量），误差随时间的变化；
- 可预测性：朴素基线的误差、线性模型在不同回看长度下的可预测性、与理想解的差距（合成数据）。

## 4. 强基线

每个实验至少包含其中一个：上一时刻值（Repeat）；季节性朴素；线性模型（如 DLinear、NLinear）；小 MLP。能源类任务加物理先验基线，例如“数值天气预报风速 + 功率曲线”。

## 5. 合成数据旋钮

`scripts/synthetic_ts.py` 支持：AR 系数（`--ar`）、通道数（`--channels`）、已知因果滞后（`--cause 源:目标:滞后:系数`）、趋势（`--trend`）、周期（`--season-period`、`--season-amp`）、均值漂移（`--drift-mean`）、方差漂移（`--drift-var`）、状态切换（`--regime-every`、`--regime-shift`）、噪声标准差（`--noise`）、噪声类型（`--noise-type gaussian|student`，t 分布自由度用 `--noise-df`），以及理想预测（`--oracle-horizon`）。

## 6. 已知结论（核验日期 2026-11-18，引用前重新检索）

| 结论 | 来源 |
| --- | --- |
| 回看窗口变长时，Transformer 类模型的性能不变或变差，而线性模型能从中受益 | Zeng et al., “Are Transformers Effective for Time Series Forecasting?”, AAAI 2023, https://arxiv.org/abs/2205.13504 |
| 在合成线性预测任务上，Transformer 无法收敛到理想解；锐度感知最小化配合通道注意力可以改善泛化 | Ilbert et al., SAMformer, ICML 2024, https://arxiv.org/abs/2402.10198 |
| 测试时丢弃尾部 batch 的问题会扭曲结果 | Qiu et al., TFB, PVLDB 2024, https://arxiv.org/abs/2403.20150 ；SparseTSF 附录, https://arxiv.org/abs/2405.00946 |
| 实验设置的小改动就能改变 SOTA 排名 | Brigato et al., “There Are No Champions in Supervised Long-Term Time Series Forecasting”, TMLR 2026, https://mlanthology.org/tmlr/2026/brigato2026tmlr-there/ |
| 学习查询相关的局部距离度量，可以提高对噪声和异常的稳健性 | Kim et al., Local Geometry Attention, ICLR 2026, https://iclr.cc/virtual/2026/poster/10009883 |
