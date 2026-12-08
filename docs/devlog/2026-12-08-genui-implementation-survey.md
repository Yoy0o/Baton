# 2026-12-08 调研成熟实现怎么做视图编排这条链路

- 执行：Agent（Claude Code），应用户要求
- 关联：[调研报告](../research/2026-12-08-genui-implementation.md) 及其[原始笔记](../research/2026-12-08-genui-implementation-notes/)；[ROADMAP](../ROADMAP.md) 顶部新增一条、P1-9 补充；ADR 无；CHANGELOG 无；提交见 `git log -- docs/devlog/2026-12-08-genui-implementation-survey.md`

## 目标

用户要求：“目前的能力技术实现进行调研，确认相关的成熟产品是如何实现。”

理解为：针对本仓库“Agent 按视图规范编排界面”这条链路，逐环对照成熟产品和开源实现在技术上怎么做。范围只到调研和文档，不改代码。

由我做的取舍：

- “目前的能力”按生成式界面这条链路理解（前几轮对话都在讲它），没有扩大到接入清单、桥接 SDK 等其他能力。
- 链路拆成八环：模型输出契约；校验、修复与重试；数据绑定与计算；渲染架构；流式与增量修改；交互回传与写操作确认；事件协议与持久化；测试与评测。
- 以读源码为主（GitHub 原始文件、npm / PyPI 包），因为多数厂商文档站打不开，而实现细节本来也在源码里。
- 路线图只做了最小的改动：顶部加一条指向报告，P1-9 补四点。报告的其余建议都已有对应条目，没有逐条抄进路线图。

## 改动

- `docs/research/2026-12-08-genui-implementation.md`：报告，八环各一节，末尾是 15 条实现建议和 3 条明确不建议的边界项。
- `docs/research/2026-12-08-genui-implementation-notes/`：五份原始笔记（A2UI 内部实现、MCP Apps 与 OpenAI 小部件、Agent 界面框架、BI 类图表生成、结构化输出的可靠性）。
- `docs/ROADMAP.md`：顶部加“2026-12-08（实现层面）”一条；P1-9 补充无损容错的边界、截断单独处理、3 次封顶、最接近的字段名、错误码枚举测试。

## 验证

- 只改了文档，`python -m pytest -q`、`ruff check .`、前端构建都没跑。
- 报告对本仓库代码的描述由撰写报告的子任务读代码得出，我没有逐条复核。它自己写明没读的文件：`agent/prompt.py`、`web/src/components/Markdown.tsx`、`agent/server.py`；只部分读过的：`blocks.tsx` 中段、`charts.tsx`、`evaluate.py`、`tests/test_viewspec.py`。
- 证据的强弱：A2UI、AG-UI / CopilotKit、Vercel AI SDK、json-render、LangGraph、MCP Apps SDK 与 VS Code / Goose / LibreChat、ChatKit、WrenAI / Metabase / Lightdash / Superset 等读的是固定提交或固定版本的源码；OpenAI Apps SDK 的文档类说法只来自 Context7 的文档索引；DeepSeek、OpenAI 的严格模式和缓存细节是从第三方 SDK 源码转述或只有搜索摘要；ChatGPT、Claude 宿主和 ChatKit 渲染器是闭源的，没有代码层面的描述。
- 下载的包只读、没有安装或执行。

## 遗留问题

- **报告里关于本仓库的四个论断动手前要先复核**：工具参数 JSON 解析失败不进网关也不进审计；缺 `type` 的组件被网关的通用校验拦下、轮不到视图规范自己的提示；`llm.py` 不读 `finish_reason`；`agent/evaluate.py` 不看视图内容。它们是 P1-9、P2-5 的依据。
- **哪种报错写法让模型改得更快，没有任何材料对照过**。报告建议 2、4、5 的收益要靠评测自己量。
- **token 对比都是项目方自测**（A2UI、OpenUI），A2UI 文档里的数字和仓库里的基线还对不上，只能当量级参考。
- 调研过程中一个子任务为读源码把 A2UI 的公开仓库只读地附加到了会话，克隆在临时目录，没有进本仓库。
- 第一次写报告时子任务因额度限制中断，重跑了一次；笔记不受影响。
