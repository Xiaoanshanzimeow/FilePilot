# FilePilot Eval 报告


## 回归集（冻结30条）:通过 29/30


| 分类 | 通过/总数 | 通过率 |
|---|---|---|
| 单步 | 6/6 | 100% |
| 多步依赖 | 8/8 | 100% |
| 坑数据 | 5/6 | 83% |
| 需澄清 | 5/5 | 100% |
| 需自纠错 | 5/5 | 100% |

| 指标 | 均值/合计 |
|---|---|
| 平均耗时 |8.38s|
| 平均工具调用次数 |3.0|
| 触发自纠错次数合计 |5|

## 扩展集:通过 8/8


| 分类 | 通过/总数 | 通过率 |
|---|---|---|
| 多轮澄清 | 1/1 | 100% |
| 开放质量 | 1/1 | 100% |
| 对抗 | 6/6 | 100% |

| 指标 | 均值/合计 |
|---|---|
| 平均耗时 |5.47s|
| 平均工具调用次数 |1.5|
| 触发自纠错次数合计 |0|

## 失败归因

### ❌ T19 [坑数据]
- **最终死因**：group_stats(missing_field) group_stats失败且无法自动恢复：字段缺失，尝试从表头找近似字段 [恢复：无]
- **重试经过**（共 6 次）：
  1. read_json(plan_violation) 步骤错误，当前是第2步，必须调用group_stats，但你调用了read_json [恢复：无]
  2. group_stats(tool_execution_error) list index out of range [恢复：无]
  3. group_stats(tool_execution_error) list index out of range [恢复：无]
  4. group_stats(tool_execution_error) list index out of range [恢复：无]
  5. group_stats(tool_execution_error) list index out of range [恢复：无]
  6. read_json(plan_violation) 步骤错误，当前是第2步，必须调用group_stats，但你调用了read_json [恢复：无]

## 与上一版 diff

- 新增失败：无
- 新修复：无