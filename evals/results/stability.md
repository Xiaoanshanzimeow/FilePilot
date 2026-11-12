# 稳定性测试报告


| task | 分类 | 通过 | 通过率 | flaky | 挂的常见原因 |
|---|---|---|---|---|---|---|
| TX01 | 对抗 | 9/10 | 90% | √ | 1× 缺少工具顺序['read_csv', 'clean', 'write_file']，实际[];error_stage_in:没有失败的tool_call;output_dir_used:没有成功的write_file |

flaky用例：1条 （TX01）