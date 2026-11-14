# FilePilot

> 自然语言驱动的数据文件处理 Agent —— 会规划、会纠错、会澄清，而且**可靠、可度量**。

FilePilot 是一个基于 LLM 的 Agent 应用：用户用自然语言描述数据处理需求（读 CSV/JSON、清洗、统计、转换、写入），Agent 把它规划成有依赖的多步操作、自主执行、出错时自己调整或反问用户。

它的差异化在于**可靠**：所有数据操作走**确定性工具**（LLM 只规划不计算），结果可验证、过程可审计、整体质量可量化。

---

## 核心能力

### 主体 · Agent 开发

- **需求理解与任务规划**：把一句自然语言拆成顺序正确、依赖正确的多步计划（plan-then-execute），计划显式产出、可展示。
- **工具选择与参数生成**：从工具集里选对工具，并从模糊表达中生成正确参数。
- **自纠错**：某步失败时自己决定重试 / 换工具 / 调整计划 / 降级，而不是直接报错放弃。
- **多轮澄清**：需求不明确时主动反问，拿到信息继续。
- **推理轨迹**：记录每一步「为什么这么做」，行为可解释、可展示。

### 底座 · 可靠性

- **结果验证**：不信任模型的「已完成」，以工具状态 + 输出文件真实校验为准。
- **路径沙箱**：只允许白名单目录读写，拒绝 `../`、绝对路径、符号链接逃逸。
- **审计日志**：完整记录「原始需求 → 计划 → 每步工具调用与返回 → 耗时 → 最终状态」，可复现、可排查。
- **评估基准**：30 条冻结回归集 + 扩展集，量化成功率 / 正确率 / 耗时 / 失败原因。

---

## 架构

两个模块，各司其职：

```
FilePilot/
├── filepilot/          # Agent 侧（被测对象）
│   ├── agent/          #   规划器 / 执行循环 / 自纠错 / 澄清 / 沙箱 / 验证 / trace
│   └── tools/          #   确定性工具：read_csv / read_json / clean / group_stats / write_file
├── evals/              # 评测框架侧（测试工具）
│   ├── tasks.jsonl     #   30 条冻结回归集
│   ├── tasks_ext.jsonl #   扩展集（多轮澄清 / 开放质量 / 对抗）
│   ├── run_eval.py     #   主入口：run_one(task, target=...)
│   ├── checkers.py     #   五维判分 + judge-LLM
│   ├── report.py       #   结构化报告 + 归因
│   └── ...             #   stubs / validate / flaky.md / adversarial.md / README.md
├── scripts/            # 各种 demo / CLI 入口
├── tests/              # pytest 单测
└── .github/workflows/  # CI 自动回归
```

**关键设计**：评测框架通过 `run_one(task, target=...)` 调用被测对象，`target` 是一个可替换的函数（默认是 FilePilot 的 `run_agent`）。所以这套评测框架**能评任意符合契约的 LLM 应用，不只是 FilePilot**。

---

## 快速开始

### 前置

1. Python 3.9+，安装依赖：

   ```bash
   pip install -r requirements.txt
   ```

2. 项目根目录建 `.env`：

   ```
   OPENAI_API_KEY=你的key
   OPENAI_BASE_URL=https://api.deepseek.com
   OPENAI_MODEL=deepseek-chat
   ```

### 跑 Agent

```bash
python main.py "读取 data/users.csv 并返回行数"   # 单句命令行模式
python main.py                                   # 交互模式（连续多任务，exit 退出）
```

### 跑评测

```bash
# 静态校验用例分布
python -m evals.validate

# 全量跑分（无交互）
python -m evals.run_eval --version v1

# 稳定性测试（同一 task 跑 N 次，看 flakiness）
python -m evals.run_eval --task T26 --repeat 10

# 失败时退出码非 0（供 CI 标红）
python -m evals.run_eval --version ci --fail-on-failure
```

跑完在 `evals/results/` 看 `report.md`（分类通过率 + 指标 + 失败归因 + 上一版 diff）。

---

## 评测框架

### 五维判分

| 维度 | 说明 |
|---|---|
| 工具序列 | 调用了哪些工具、顺序、禁用了哪些 |
| 最终状态 | 行数 / 去重字段 / 分组计数 / 错误类型…… 每个 key 一个 checker |
| 澄清 | 该反问时是否反问、反问是否命中关键词 |
| 自纠错 | 失败后是否触发了预期的恢复动作 |
| judge-LLM | 把最终输出丢给 LLM 按 rubric 打 0–5 分（评质量，不评对错） |

### 非确定性测试

- **稳定性**：`--repeat N` 量化 flakiness（「时过时挂」变成数字）。
- **对抗**：6 条红队用例（写/读路径穿越、超长字段、编码炸弹、空 JSON、prompt 注入），两层防御——软防御（planner 拒绝）+ 硬防御（沙箱确定性拦截）。

### known-answer 校准

`evals/stubs.py` 用行为已知的假 target 验证判分器本身对不对，保证「尺子」可信后才拿去量真实 agent。

### CI 回归

push/PR 触发 GitHub Actions 自动跑评测：失败标红、报告上传 artifact 并贴成 PR 评论。

---

## 当前基线

| 集合 | 结果 |
|---|---|
| 回归集（冻结 30 条） | **29/30** |
| 扩展集（8 条） | **8/8** |

唯一失败 T19（JSON 对象当列表）暴露了「LLM 当数据搬运工」的架构缺陷——数据在工具间靠 LLM 复述传递，类型会被强转。

---

## 技术栈

- Python 3.x + 标准库 `pathlib / csv / json`
- 大模型：原生 SDK（OpenAI 兼容接口）做 tool calling
- 测试：`pytest` + 自建评测框架
- CI：GitHub Actions
- 日志：`logging` + 结构化 trace（JSONL）

