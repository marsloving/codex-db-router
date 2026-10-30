# 实验报告目录

## 第一次：单轮数据库查询 A/B 对比

- [完整报告](../EXECUTION_REPORT.md)：90轮完整成功结果。
- [耗时分析](../TIMING_ANALYSIS.md)。
- [原始会话清单及统计](suite-20261023T090836Z/)。
- [Q12 单次查询完整记录](Q12_optimized_rep1_full_record.md)。

## 第二次：多轮数据库查询 A/B 对比

- [正式完整报告](../MULTITURN_COMPARISON_REPORT.md)：Terra/low，A、B各60轮有效结果；另有1轮额度拒绝。
- [正式逐轮数据及冻结信息](../results/formal_terra_guarded/)。
- [正式运行全部清单、恢复前记录及汇总](multiturn-suite-20261028T154456Z/)。
- [多轮实现与实验说明](MULTITURN_NOTES.md)。

## 中断阶段与诊断报告

以下记录独立留档，不与正式120轮合并统计。

- [旧 Sol 多轮阶段报告](multiturn-suite-20261028T072601Z/REPORT.md)。
- [旧 Terra 多轮阶段报告](multiturn-suite-20261028T142152Z/REPORT.md)。
- [Terra 中断阶段分析](../TERRA_LOW_COMPARISON_PARTIAL.md)。
- [异常空白输出与超时诊断](../WHITESPACE_TIMEOUT_DIAGNOSIS.md)。
- [需求差异检查](../REQUIREMENTS_GAP_AUDIT.md)。

本目录还保留原 Windows 文件名的报告副本。各运行目录中的 REPORT.md 是当时自动生成的快照；正式恢复后的最终统计口径以“正式完整报告”为准。清单中的本机绝对路径用于追溯，不表示原始流式日志也已上传。
