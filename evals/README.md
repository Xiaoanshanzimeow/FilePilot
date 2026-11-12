# FilePilot 评测框架

> 一套与具体 agent 解耦的 LLM 应用评测框架：给一句需求 → 跑一个可替换的 `target` → 五维判分 → 出结构化报告。
> 被测对象默认是 FilePilot agent，但**任何符合契约的 target 都能被评**——这是它从「项目脚本」变成「方法论」的关键。

---

## 一、目录结构

```
evals/
├── tasks.jsonl         # 回归集（冻结 30 条，分布不可改，保证收敛曲线可比）
├── tasks_ext.jsonl     # 扩展集（新增能力用例，独立报告，不污染回归曲线）
├── validate.py         # 静态校验：必填字段 + 分类分布
├── setup.py            # 每条任务的沙箱准备（复制主数据、清理 output、mock 钩子）
├── run_eval.py         # 主入口：load_tasks → run_one → 出报告
├── checkers.py         # 判分器：五类断言 + judge-LLM
├── report.py           # 报告生成器：render_report / diff_with_previous / write_report
├── stubs.py            # known-answer 假对象，用来验证判分器本身对不对
└── results/
    ├── <version>.json  # 每次完整跑分的原始结果（可重跑复现，不进 git）
    └── report.md       # 每次跑分自动生成的报告（进 git，作为工程痕迹）
```

被测对象（Agent 侧）在 `../filepilot/`，入口是 `filepilot/agent/loop.py` 的 `run_agent`。

---

## 二、快速开始（3 步跑通）

**前置**：项目根目录 `D:\AgentPro\FilePilot` 下有 `.env`，含三个变量：

```
OPENAI_API_KEY=...
OPENAI_BASE_URL=...
OPENAI_MODEL=deepseek-chat
```

**第 1 步 · 静态校验**（确认用例分布、必填字段没写错）：

```bash
cd D:\AgentPro\FilePilot
python -m evals.validate
```

**第 2 步 · 跑完整评测**：

```bash
python -m evals.run_eval
```

程序会逐条打印 `PASS/FAIL`，跑完后**交互式问你保存为哪个版本**（直接回车默认 `v1`）。

**第 3 步 · 看报告**：

- `evals/results/<version>.json` —— 原始结构化结果
- `evals/results/report.md` —— 人类可读报告（分类通过率 + 指标 + 失败 Top N + 上一版 diff）

---

## 三、它评什么（target 契约）

评测框架通过 `run_one(task, target=...)` 调用被测对象。`target` 只需满足一个契约：

```python
target(user_input, user_answer=None, sandbox_context=None) -> dict
```

返回的 dict 必须含以下字段（澄清时多一个 `question`）：

```python
{
  "status": "done",              # done / need_clarification / failed / max_step_exceeded / exception
  "result": "大模型最终的自然语言输出（判分和 judge 都读这个）",
  "executed_tools": ["read_csv", "clean"],   # 可选
  "outputs": ["output/xxx.csv"],             # 可选
  "trace": "logs/run_xxx.jsonl",             # 关键：判分器靠它回溯每一步
  # 澄清时：
  "question": "请问按哪个字段去重？"
}
```

判分器不关心 `target` 是谁，只认「结果 dict + trace schema」。

---

## 四、判分维度（五类断言）

判分入口是 `checkers.py` 的 `check_task(task, res, context)`，按 `expected` 里出现的 key 触发对应断言：

| # | 维度 | 触发 key | 说明 |
|---|---|---|---|
| 1 | 工具序列 | `tools_required` / `tools_any_order` / `tools_forbidden` | 断言调用了哪些工具、顺序、禁用了哪些 |
| 2 | 最终状态 | `final_state` | 每个 key 对应一个 checker（`row_count`、`dedupe_by`、`counts`、`error_type_in`…） |
| 3 | 澄清 | `needs_clarification` + `question_keywords` | 断言第一轮反问、命中 ≥2 个关键词、没调工具 |
| 4 | 自纠错 | `recovery`（`expected_error` + `recovery_any_of`） | 断言失败后触发了预期恢复动作 |
| 5 | judge-LLM | `judge`（`rubric` + `min_score`） | 把最终输出丢给 LLM 按 rubric 打 0–5 分 |

前 4 类确定性、快、可复现；第 5 类给「没有确定标准答案、要评质量」的用例。

---

## 五、怎么加一条用例

**第 1 步**：往 `tasks.jsonl`（回归集）或 `tasks_ext.jsonl`（扩展集）加一行 JSON。

字段（`validate.py` 的 `REQUIRED_TOP`）：

```json
{"id": "Txx", "category": "...", "difficulty": 2,
 "setup": {"files": ["data/users.csv"]},
 "input": "你的需求",
 "expected": {...},
 "tags": ["..."]}
```

**第 2 步**：分类相关的硬性约束（`validate.py` 会拦）：

| 分类 | 必填 key |
|---|---|
| `需澄清` | `expected.needs_clarification` + `expected.question_keywords` |
| `需自纠错` | `expected.recovery`（含 `expected_error` + `recovery_any_of`） |
| `多轮澄清`（扩展集） | 顶层 `followup_answer` + `clarify_first` |
| `开放质量`（扩展集） | `expected.judge` |

**第 3 步**：跑 `python -m evals.validate` 过静态校验。

> ⚠️ **回归集分布冻结**：`{单步:6, 多步依赖:8, 坑数据:6, 需澄清:5, 需自纠错:5}`。加用例会破坏收敛曲线可比性——除非你要刻意扩回归集（同时改 `validate.py` 的 `EXPECTED_DIST`）。**新能力一律加扩展集**，并同步改 `VALID_CATEGORIES_EXT` / `EXPECTED_DIST_EXT`。

---

## 六、怎么换 target

框架默认评 FilePilot（`run_eval.py` 里的 `filepilot_target`，本质是包装 `run_agent`）。要评别的对象，传 `target` 参数即可：

```python
from evals.run_eval import run_one, load_tasks

task = load_tasks()[0]          # T01
r = run_one(task, target=你的target函数)
```

`main()` 里两处 `run_one(task, filepilot_target)` 换成你的 target，就能整批评别的系统。

---

## 七、怎么读报告（`evals/results/report.md`）

- **分类通过率表**：按分类看 pass 率，定位短板在哪类。
- **指标表**：平均耗时、平均工具调用次数、触发自纠错次数合计（多维指标来自 `collect_metrics`）。
- **失败原因 Top N**：失败 task 的 `reason` 聚合，一眼看到最常见的挂法。
- **与上一版 diff**：自动找 `results/*.json` 里 mtime 最新的那版对比，报「新增失败 / 新修复」。

---

## 八、怎么验证判分器本身对不对（known-answer）

`stubs.py` 里三个**行为已知**的假 target，用来做 known-answer / golden master 测试——不调大模型，直接返回铁定正确/错误的答案，看判分器判得对不对：

```bash
python -m evals.stubs
```

| stub | 已知答案 | 判分器必须给出 |
|---|---|---|
| `stub_ok`（伪造正确 trace） | 该 pass | `passed == True` |
| `stub_fail` | 该 fail | `passed == False` |
| `stub_timeout` | 该报异常 | `status == "exception"` 且不崩 |

判分器本身被校准过，后面拿它去评真实 agent 得到的数字才可信。

---

## 九、当前基线（2026-11-11）

| 集合 | 结果 |
|---|---|
| 回归集（冻结 30 条） | **27/30** |
| 扩展集（2 条） | **2/2** |

回归集分类明细：

| 分类 | 通过 |
|---|---|
| 单步 | 6/6 |
| 多步依赖 | 8/8 |
| 坑数据 | 4/6 |
| 需澄清 | 5/5 |
| 需自纠错 | 4/5 |

**3 个已知失败**（Phase D 收口目标）：

| Task | 失败原因 |
|---|---|
| T15（empty.csv） | `error_type` 期望 `empty_file/csv_empty`，实际 `unrecoverable` |
| T19（object.json） | `error_type` 期望 `invalid_input/not_a_list`，实际 `unrecoverable` |
| T26（nonexistent.csv） | 没有工具调用 / 没有恢复动作（自纠错未触发） |

---

## 十、方法论（我怎么测一个输出不确定的系统）

1. **确定性断言锁「对不对」**——工具序列、最终状态、落盘文件内容，不信任模型自报的「完成了」；
2. **judge-LLM 评「质量好不好」**——自然度 / 遗漏 / 踩坑，按 rubric 打 0–5 分；
3. **`--repeat N` 量化「稳不稳」**——通过率 + flaky 标志，把「时过时挂」变成可复述的数字；
4. **对抗用例验「安全边界」**——路径穿越 / 注入 / 畸形数据，软防御（planner）+ 硬防御（沙箱）两层，该拦的拦住；
5. **全维度进结构化报告 + 失败归因**——分类通过率、多维指标、失败 Top N、上一版 diff。

> 一句话版：**确定性断言判对错，judge 判质量，repeat 判稳定，对抗判安全，报告汇总。**
