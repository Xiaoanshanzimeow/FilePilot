# 稳定性测试报告


| task | 分类 | 通过 | 通过率 | flaky | 挂的常见原因 |
|---|---|---|---|---|---|---|
| T19 | 坑数据 | 0/2 | 0% | × | 2× error_type_in:期望['invalid_input', 'not_a_list']，实际missing_field |

flaky用例：0条 （无）