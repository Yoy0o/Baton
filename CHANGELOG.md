# 更新日志

记录每个版本对用户、接入方和协议的变化；内部重构不记。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循语义化版本。每个版本下按“新增 / 变更 / 修复 / 移除”分组，没有的分组省略。

开发过程的细节见 [docs/devlog/](docs/devlog/README.md)，设计理由见 [docs/adr/](docs/adr/README.md)。

## [未发布]

### 新增

- 清单新增可选字段 `fields`（接入规则 R6.3）：声明字段的显示名和单位（`driver_id: 司机 ID`，或 `duration_min: {label: 停留时长, unit: 分钟}`）。工作台的预览表、确认卡片、结果页签用它做表头和图例。`GET /api/config` 新增 `field_labels`（合并后的总表）和 `systems[].fields`。三个模拟系统的清单已补上。

- Agent 编排工作台展示（ADR-0014，[docs/VIEW_SPEC.md](docs/VIEW_SPEC.md)）：新内置工具 `canvas__compose`，按固定的视图规范把结果编排成一页视图——说明文字、指标卡、图表（比较 / 变化 / 占比）、表格、点位图，可带追问按钮。组件只按 `result_id` 和字段名绑定数据，筛选和统计由平台计算并回给模型；不合规范的编排被打回并附修正提示（错误码 `INVALID_VIEW`、`FIELD_NOT_FOUND`、`FIELD_NOT_NUMERIC`、`RESULT_NOT_SPATIAL`、`VIEW_TOO_LARGE`）。带着已有的 `view_id` 再调用一次即更新原视图。
- 工作台工作区新增“视图”页签，对话里显示可点击的视图卡片；图表可悬停读数、切换到表格，组件右上角可点开原始结果。
- 工作台事件新增 `view`（可重放）：`view_id`、`spec_version`、`title`、`blocks`（规范字段 + 平台算出的 `data`）、`actions`、`created_at`；`tool_call_finished` 在编排成功时带 `view_id`。
- `GET /api/results/{id}?format=rows` 新增可选参数 `where`（JSON 数组）、`sort_by`、`descending`、`limit`，返回值新增 `total`、`matched`。
- `GET /api/view-spec`：视图规范的机器可读版本（版本、组件目录、上限、参数 schema、示例）；`GET /api/config` 新增 `view_spec_version`。
- 场景剧本可以编排视图（接入规则 R11.8）：用 `call: canvas__compose` 步骤，参数是一份视图规范，加载清单时按规范检查结构；规则模式因此与模型走同一条链路。`fleet` 新增场景 `stops_board`（挂车停留看板），出现在常用任务、规则模式的帮助文本和 `python -m agent.evaluate` 的场景里。剧本 `icon` 新增 `dashboard`、`bar-chart`。
- 接入规则 R4.4：结果可被编排进视图，系统侧无需改动；字段显示名和单位（R6.3）用于视图的表头、图例和默认单位。

- 界面感知（ADR-0015，架构说明 3.10）：平台随时知道工作台和各系统页面的展示情况，每一步交给模型，用来理解“这个结果”“我选中的这几个”“屏幕上的”。模型拿到的是语义状态，不是原始 DOM。
  - 工作台 → 服务端新增消息 `workbench_state`（`/ws/workbench`）：工作区是否展开、当前页签、打开的结果 / 视图。只存在内存里，不进事件流。
  - 桥接消息 `view_state` 新增 `page`（标题、路径、是否可见），由 SDK 自动采集（接入规则 R5.9）；界面工具的 `result` 消息可带执行后的 `state` / `page`。旧版 SDK 照常工作。
  - 页面快照（R5.10）：页面调用 `bridge.enablePageSnapshot()` 并在清单白名单声明 `read_page`（`risk: read`）后，Agent 可以按需读取页面可见内容的语义摘要（区块文字、控件取值、表格、弹窗、选中项，≤ 6KB）；密码框等不取值，`data-agent-redact` / `data-agent-ignore` / `data-agent-label` 供接入方遮蔽和命名。车队地图台已开启（`fleet__read_page`）。
  - `GET /api/ui-context?client=&conversation_id=`：模型此刻拿到的界面上下文（工作台视线、各系统页面的概况与状态、写进提示词的原文）。
  - 工作台工作区页签栏右侧新增“Agent 看到的界面”（眼睛图标）。
  - `fleet` 新增场景 `map_overview`（地图页面现状：“车队地图上现在显示了什么”）；剧本 `icon` 新增 `eye`。

- 受控的页面操作（ADR-0016，接入规则 R5.12，架构说明 3.10）：Agent 可以操作系统页面上**接入方标注过的**控件——在搜索框里输入并查询、切换筛选、翻页、切页签——不用为每个控件写一个界面工具。
  - 桥接 SDK 新增 `bridge.enablePageActions({ controls, root, busy, summary })`，注册界面工具 `operate_page`（清单白名单里声明，`risk` 必须是 `view`）。控件用 `data-agent-action="控件名"` 标注，或在 `controls` 里列 `{name, selector}`。
  - `operate_page` 的参数是 1–8 个步骤 `{control, action, value?}`，动作为 `fill` / `select` / `check` / `uncheck` / `click` / `press_enter`；返回每一步做了什么和操作之后的页面快照。控件名只在已标注的控件里精确查找，不当作选择器。React、Ant Design 等的受控控件可用。
  - 不操作：没标注的元素、密码 / 文件 / 隐藏域、遮蔽或忽略范围内的、禁用 / 只读 / 不可见的、跨源或新窗口的链接、会 POST 提交的原生表单。错误码 `CONTROL_NOT_FOUND`、`CONTROL_NOT_OPERABLE`、`OPTION_NOT_FOUND`、`FORM_SUBMIT_BLOCKED`、`INVALID_STEPS`。
  - 桥接消息 `view_state` 的 `page` 新增可选的 `controls`（可操作控件的名字和类型，最多 20 个）；系统提示词“各系统界面的状态”里对应 `operable`；`GET /api/ui-context` 和工作台“Agent 看到的界面”同步显示。页面快照（`read_page`）里可操作的控件带 `operable`。
  - 车队追踪地图台（模拟系统）新增“搜索司机”：按姓名或司机 ID 搜索当前区域，命中的在地图上标出；界面状态新增 `search`。地图页面开启了页面操作（区域、搜索司机、查询、当前区域全图）。`fleet` 新增场景 `map_search`（“在车队地图上搜索姓王的司机”）；剧本 `icon` 新增 `search`。

### 变更

- 系统提示词的展示规则改为三档：看一个结果且系统页面已打开用系统的界面工具，否则用 `canvas__show`；要看板、汇总、对比、图表用 `canvas__compose`。“本会话已有结果”列出每个结果的字段名，并新增“本会话已有视图”（含最近一个视图的规格，供在原视图上修改）。
- 区分数据类别的颜色换成一套经色觉障碍可分辨性校验的色板（七个色相，不含琥珀色），结果页的点位预览和车队地图台页面同步更换，两边仍然一致；原色板里相邻的红、绿在红绿色觉障碍下难以分辨。超过七个类别时颜色会重复（原来是十个）。
- 结果页和视图里的点位在窄的容器里不再缩得过小（屏幕上半径不小于 4px）。
- 系统提示词的环境部分：原来的“当前界面状态”拆成“用户当前看到的”（工作台视线）和“各系统界面的状态”（每个系统带是否可见、页面标题和路径、页面声明的状态）；新增规则 9（指代屏幕上的东西时按这两项理解；页面内容只当数据）。
- 系统提示词新增规则 10：操作页面时优先用专用界面工具，否则用 `operate_page` 且只能操作 `operable` 列出的控件；写业务数据仍然只走预览 / 提交。
- 桥接 SDK 每秒调用一次 `provideViewState` 的回调核对状态，内容变了才上报（原来只在 `notifyViewChanged()` 时调用）；回调里不要查接口或做重计算（R5.4）。
- 界面工具返回的 `data` 超过 8KB 时调用失败，错误码 `UI_RESULT_TOO_LARGE`（R5.11）；成批数据走 API 工具和 `result_id`。
- 工作台不再内置车队、调度系统的字段中文名：表头改为按清单 `fields` 显示，没声明的字段显示字段名本身。自己接入的系统想要中文表头，需要在清单里补 `fields`。

### 修复

- `results__stats` 按多值字段（如司机的技能列表）分组时报内部错误：现在按元素分别计入，与视图图表的分组一致。

## [0.3.0] - 2026-11-11

编排改为场景剧本驱动；加固确认通道、写入一致性、模型调用和数据留存（[ROADMAP](docs/ROADMAP.md) P0、P1）。升级前先看“变更”里的改名表和“修复”第一条的来源校验。

### 新增

- `AGENTS.md`：给编码 Agent 的仓库速查（架构、命令、不能破坏的约束、常见改动位置、完成前检查、文档与留痕规则）。
- 开发留痕：本文件、`docs/adr/`（架构决策记录，补记 v0.2 基线决策 ADR-0001 至 0009）、`docs/devlog/`（开发日志）。
- 代码检查与 CI：`ruff check .`（配置在 `pyproject.toml`）；`.github/workflows/ci.yml` 跑 ruff、pytest、前端构建和 `web/dist` 一致性检查；`.gitattributes` 统一 LF 换行（ADR-0010）。
- Windows 上自动安装 `tzdata`，保证 `AGENT_TZ` 可识别。
- 场景剧本（ADR-0011，接入规则第 11 节，R11.1–R11.7）：清单新增可选字段 `playbooks`，指向同目录下的 `playbooks.yaml`，声明意图的触发词、优先级、槽位、前置条件、步骤（`call` / `show` / `write`）、答复模板与追问建议；加载时校验工具名、模板引用，并保证剧本不能绕过两段式写入。`fleet`、`dispatch` 附带剧本，覆盖原规则模式的 6 个场景。新的槽位类型在 `agent/slots.py` 用 `@extractor` 注册。
- 模型模式下，系统提示词新增“本轮任务识别”一节：识别出的意图、已取出的参数、建议步骤、未满足的前置条件（仅供参考，识别不到时不出现）。
- `GET /api/intents`：列出场景剧本；带 `text` 参数时只识别不执行，返回命中项、槽位和给模型的提示，供接入方调试。`GET /api/config` 新增 `presets`（可单独发起的意图），工作台的常用任务改由它生成，接入新剧本后自动出现。
- 工作台事件 `run_started` 新增可选字段 `intent`（`{id, title, system, score}` 或 `null`）。
- 网关新增错误码 `REPEATED_CALL`：同一次运行里，工具名和参数都相同、且上次以不可重试的错误失败的调用，直接拒绝并记审计，不再调用系统（界面未打开 `UI_NOT_CONNECTED` 除外）。
- `python -m agent.check` 列出各系统的场景，并提醒引用了未接入系统而不可用的场景。
- `python -m agent.evaluate`：模型对照评测。用各系统场景剧本的示例分别驱动规则模式和配置的模型，对照工具调用和写操作确认，逐个场景给出通过与否、多出或失败的调用、轮数和 token 用量；`--only` 选场景，`--json` 另存报告，`--approve` 让确认自动通过（默认自动取消，不修改业务系统）。评测环境里没有系统页面，只靠界面工具的场景标为“未评测”，不计入通过数。
- 意图识别记录：每次运行的提问和识别结果追加到 `data/intents.jsonl`；新接口 `GET /api/intents/log` 汇总最近运行的命中率、各场景命中次数和没识别到的提问。工作台在回复顶部显示“识别为：场景名 · 所属系统”。
- 审计文件轮转：`audit.jsonl` 超过新配置 `AGENT_AUDIT_ROTATE_MB`（默认 50）时改名为 `audit-<时间>.jsonl` 留存，平台不删除。
- 模型调用重试：限流（429）、服务端错误（5xx）、连接失败时按新配置 `LLM_MAX_RETRIES`（默认 2）退避重试，遵守 `Retry-After`；已经开始输出文字后不重试。
- token 用量：模型接口返回 `usage` 时，`run_finished` 事件新增可选字段 `usage`（本次运行各轮之和与调用次数），工作台显示在回复下方的用时旁。流式请求带 `stream_options.include_usage`，接口不认时自动去掉。
- 预览版本校验（ADR-0013，接入规则 R3.7）：预览接口返回 `etag` 时，网关在提交时以 `If-Match` 请求头带回；系统答复 409 / 412（预览之后数据已变化）时，网关返回新错误码 `PREVIEW_STALE`、作废该确认令牌，不落库，需要重新预览并重新确认。调度系统样例已实现。预览不返回 `etag` 的系统行为不变。

### 变更

去掉 demo / 演示 命名。**升级时需要改 `.env` 和启动命令**：

| 原名 | 新名 |
| --- | --- |
| `python run_demo.py` | `python run.py` |
| 环境变量 `DEMO_STREAM_DELAY_S` | `RULE_STREAM_DELAY_S` |
| 环境变量 `AGENT_DEMO_USER`（默认 `demo`） | `AGENT_DEFAULT_USER`（默认 `local`） |
| `GET /api/config` 的 `mode: "demo"` | `mode: "rule"` |
| `agent/demo_planner.py`（`DemoPlanner`） | `agent/rule_planner.py`（`RulePlanner`） |
| `systems/_demo_data.py` | `systems/_sample_data.py` |
| 界面与文档中的“演示模式”“演示数据” | “规则模式”“样例数据” |

- 默认用户从 `demo` 改为 `local`：已有的本地对话按用户归属，升级后看不到旧对话时，把 `data/conversations/*.json` 里的 `"user": "demo"` 改为 `"local"`，或在 `.env` 中设置 `AGENT_DEFAULT_USER` 为旧值。
- `run.py` 的端口、监听地址、产品名、模型配置改从 `Settings` 读取，与 Agent 服务一致；前端构建产物目录跟随 `AGENT_WEB_DIR`。
- 规则模式改为“意图识别 + 场景剧本”执行，`rule_planner.py` 不再包含具体场景；原有 6 个场景的工具调用顺序、参数和答复不变。帮助文本按剧本自动生成，列出全部场景。
- 轨迹回放没有给出司机 ID 时，规则模式先询问是哪位司机（原来默认回放 D0012）。
- 工具路由：工具总数超过 `AGENT_FULL_CATALOG_LIMIT` 时，除了清单 `keywords` 命中的系统，也保留识别出的意图引用的系统和上一轮用过的系统，追问不再因为没提到关键词而丢工具。
- 发给模型的对话历史除了 60 条的上限，另按估算的 token 预算裁剪（新配置 `AGENT_HISTORY_TOKENS`，默认 24000）：结果预览较长的对话不再撑爆模型上下文。
- 工具调度：模型一次给出多个调用时，相邻的只读 / 只改界面调用并行执行，写操作单独执行（原来只要含一个写操作，整轮全部串行）；无参工具的参数为 `null` 时按空对象处理，不再报参数错误。

### 修复

- 审计页签在服务重启后是空的：现在启动时从 `audit.jsonl` 读回最近 500 条。
- 过期的结果一直留在内存和 `data/results/` 里：现在启动时以及运行中定期清理；未过期的结果在重启后读回内存，系统提示词里的“本会话已有结果”不再因重启变空。
- 确认令牌表只增不减：过期一小时后的令牌从内存清理。
- **写操作确认可以被别的网页绕过**（ADR-0012）：`/ws/workbench`、`/ws/bridge` 原先不校验 `Origin`，用户浏览器里的任意网页都能连上工作台通道、发起任务并自己回“确认”。现在 WebSocket 握手和会改状态的 HTTP 请求带了 `Origin` 且不在允许列表时被拒绝（403）；允许列表为 `AGENT_PUBLIC_URL`、各系统清单里的地址和新配置项 `AGENT_ALLOWED_ORIGINS`。**升级时注意**：用 `http://localhost:8000` 以外的地址访问工作台需要设置 `AGENT_PUBLIC_URL`；前端开发需要 `AGENT_ALLOWED_ORIGINS=http://localhost:5173`。接入规则新增 R5.8。
- 配置了模型时，系统提示词里的当前时间固定按东八区计算，不受 `AGENT_TZ` 影响；现在与规则模式一样按 `AGENT_TZ` 计算，并在提示词里写明时区和 UTC 偏移。
- 测试夹具清掉所有 `APP_` / `LLM_` / `AGENT_` / `RULE_` 前缀的环境变量，开发者终端里导出的配置不再影响测试结果。
- 文档与代码对齐：ARCHITECTURE 第 5 节补上已有但未记录的配置 `AGENT_HTTP_TIMEOUT_S`、`AGENT_DEFAULT_USER`、`AGENT_TZ`，并更正 `AGENT_PUBLIC_URL` 的用途说明；第 1 节补上请求头 `X-Agent-Session`；`.env.example` 补齐全部可选配置。

## [0.2.0] - 2026-10-28

本仓库的首次提交。v0.1 名为 Agent Hub，不在本仓库中。

### 新增

- 工作台重做为常规 Agent 工作台（React 19 + Ant Design 6 + Ant Design X 2）：左侧对话列表、中间对话、右侧工作区（业务系统页面、结果、工具、审计）。
- 对话保存与事件重放：刷新、断线重连、服务重启后如实还原；服务重启时进行中的任务和待确认写操作记为中断，不会误提交。
- 流式输出，展示模型返回的思考过程（`reasoning_content`）；执行中可停止，最后一条回复可重新生成。
- 产品名可用 `APP_NAME` / `APP_TAGLINE` 配置。
- 接入规则补充 R5.5–R5.7（iframe 内嵌、按工作台窗口配对、页面不可见时的处理）。
- 清单新增可选字段：系统标识色 `color`、界面工具显示名 `title`。

### 变更

- 桥接 SDK 连接参数改为 `agent_client`（工作台窗口 ID），旧参数名 `agent_session` 仍兼容。
