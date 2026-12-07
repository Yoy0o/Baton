# Baton v0.3 架构

Baton 的目标是把设计文档 v0.1 的主干跑通：**Agent 只做编排，所有系统能力经能力网关统一成工具**；系统后端零改动接入，界面能力用一个 SDK 暴露，写操作必须预览并由用户确认。v0.2 在 v0.1 的基础上重做了工作台，并补齐常规 Agent 工作台需要的对话保存、流式输出、停止、重新生成、断线恢复。v0.3 把编排改为场景剧本驱动，并加固了确认通道、写入一致性、模型调用和数据留存。接下来的方向见 [ROADMAP](ROADMAP.md)。

v0.3 之后（未发布）新增：Agent 按固定的视图规范编排工作台展示（3.9）；界面感知——平台知道用户在看什么、系统页面是什么状态，并能按需读取页面内容、操作接入方标注过的控件（3.10）。

下面按“组件 → 一次请求 → 关键机制 → 工作台 → 配置 → 与设计文档的对应”说明。

## 1. 组件

```
浏览器
├─ 工作台 web/（React + Ant Design X，构建后由 Agent 服务在 /workbench/ 提供）
│    对话列表 · 对话（执行过程 · 确认卡片 · 答复）· 工作区（系统页面 · 视图 · 结果 · 工具 · 审计）
│    └─ iframe：车队地图页面（systems/fleet/static/map.html）+ agent-bridge.js
│                      │ WebSocket /ws/bridge?system&client（注册界面工具、执行调用、上报界面状态与页面概况）
│ WebSocket /ws/workbench?client（用户消息、停止、重新生成、确认决定、工作台视线 ↔ 运行事件）
│ REST /api/*（配置、对话、结果及行查询、视图规范、工具目录、审计、反馈、场景识别调试与识别记录、界面上下文、用户直接调用界面工具）
▼
Agent 服务（agent/，FastAPI，端口 8000）
├─ 运行时 runtime.py        编排循环、停止 / 重新生成、确认等待、事件推送
│   ├─ 意图识别 intents.py   场景剧本（各系统 playbooks.yaml）→ 意图 + 槽位（slots.py），只做规则匹配
│   ├─ 提示词 prompt.py      工作规则 · 环境（含界面上下文）· 本轮任务识别 · 系统知识包
│   └─ 执行器 executor.py    相邻的只读调用并行、写操作单独执行；推送执行过程事件
├─ 对话 conversations.py     每个对话一个 JSON：标题、模型历史、可重放事件、反馈
├─ 模型接入 llm.py           OpenAI 兼容接口（流式，含思考过程）；未配置时用 rule_planner.py（按剧本执行，playbook.py）
├─ 能力网关 gateway.py       工具目录 · 参数校验 · 风险策略 · confirm_token · 审计
│   ├─ API 适配   providers/openapi_provider.py   OpenAPI + 接入清单 → 工具 → HTTP 调用
│   ├─ 前端桥接   providers/bridge_provider.py    页面注册的界面工具 → WebSocket 调用
│   └─ 内置能力   providers/builtin_provider.py   分组 · 画布展示 · 视图编排 · 结果查看与统计
├─ 视图规范 viewspec.py      Agent 编排界面的固定组件目录：校验、绑定结果并算数、生成 view 事件（docs/VIEW_SPEC.md）
├─ 界面上下文 ui_context.py  工作台视线 + 各系统页面的状态 → 提示词里的“用户当前看到的”“各系统界面的状态”（ADR-0015）
├─ 结果仓库 results.py       result_id 句柄、类型识别、格式转换、行筛选与聚合（data/results/）
├─ 审计 audit.py             data/audit.jsonl（启动时读回最近 500 条；按大小轮转，不删除）
├─ 识别记录 intent_log.py    data/intents.jsonl：每次运行识别成了哪个场景，或没识别到（补剧本的依据）
└─ /mcp                      MCP 调试端点（tools/list、tools/call 子集）
▼ HTTP（X-Agent-User / X-Agent-Session / X-Request-Id / Idempotency-Key / If-Match）
业务系统（systems/，各自独立进程）
├─ 车队追踪地图台 :8101    REST API + 地图页面
├─ 排班系统 :8102          REST API
└─ 调度系统 :8103          REST API（司机组预览 / 提交）
```

| 组件 | 职责 | 不做什么 |
| --- | --- | --- |
| 工作台 | 管理对话；展示每一步工具调用；弹确认卡片；内嵌系统页面；展示结果；按视图规范渲染 Agent 编排的视图 | 不直接调用业务系统；不执行模型生成的 HTML 或脚本 |
| 运行时 | 识别意图、选工具、调模型、执行工具调用、把结果回填给模型、请求确认、推送事件 | 不处理具体系统的格式和鉴权；不写死任何场景 |
| 场景剧本 | 声明常见任务的触发词、参数、步骤、答复模板；规则模式按它执行，模型模式作为提示，路由作为参考 | 不直接调用工具（经运行时 → 网关）；不放宽确认 |
| 对话存储 | 保存模型历史（继续对话用）和工作台事件（重放用） | 不保存业务主数据 |
| 能力网关 | 统一的工具入口；校验参数；按风险等级放行或要求确认；记审计 | 不做规划，不保存对话 |
| 适配器 | 把一种能力来源变成工具：API、界面、内置 | 不决定何时调用 |
| 结果仓库 | 保存工具产出的列表数据，按需转换格式、筛选和聚合 | 不保存业务主数据 |
| 视图规范 | 规定 Agent 编排展示时能用的组件和字段；把规范绑定到结果、算出数值 | 不规定样式（样式在工作台）；不接收模型手写的数据或数值 |
| 业务系统 | 按原样提供 API 和页面 | 不感知 Agent（只多了桥接 SDK 那几十行） |

两个标识要分清：

- **对话 ID**（`conversation_id`，`c_` + 12 位十六进制）：一段对话，跨刷新、跨重启存在；结果、确认令牌、审计都按它归属。
- **窗口 ID**（`client_id`，`wb_` 开头）：一个工作台浏览器标签页，保存在 sessionStorage，刷新不变。内嵌的系统页面用它和工作台配对：Agent 要操作“车队地图”时，找的是**这个窗口里**的那个地图页面。

## 2. 一次请求的链路（以“司机组重组并同步到调度系统”为例）

1. 用户在新对话里输入；工作台通过 `/ws/workbench` 发送 `user_message`（不带 `conversation_id`）。服务端创建对话，回 `conversation_created`，工作台把地址改成 `#/c/<对话 ID>`。
2. 运行时开始一次运行：先按场景剧本识别意图（只做规则匹配，不调用模型），这句话命中 dispatch 的 `regroup`，取出 `region=east-china`、`date=明天`、`groups=5`、`max_size=8`、`sync=true`；`run_started` 事件附带识别结果。再由网关给出本次可用工具：API 工具 + 本窗口已接入页面注册的界面工具 + 内置工具。工具总数超过 30 个时只加载相关系统：清单 `keywords` 命中的、识别出的意图引用的、上一轮用过的。
3. 运行时组装系统提示词（规则、已打开的界面、用户当前看到的、各系统界面的状态、本对话结果列表及其字段名、已编排的视图、本轮任务识别——意图、参数、建议步骤，相关系统的 SKILL.md），流式调用模型；文字和思考过程以 `text_delta` / `reasoning_delta` 推给工作台。规则模式下“模型”是按 `regroup` 剧本逐步推进的 `RulePlanner`，下面的步骤完全相同。
4. 模型返回工具调用 `tms__search_shift_drivers` → 网关校验参数 → API 适配器按 OpenAPI 拼出 HTTP 请求 → 排班系统返回 38 条 → 网关存为结果 `res_A`，只把摘要、总数、字段和 5 条预览交给模型。
5. `fleet__get_driver_positions(driver_ids="res_A")`：清单声明了 `accepts_result: {as: ids, field: driver_id}`，网关取出 `res_A` 的 `driver_id` 列，以逗号分隔传给车队系统 → `res_B`（带坐标，自动识别为 `feature_collection`）。
6. `analytics__run_grouping(points="res_B", groups=5, max_size=8)`：内置分组 → `res_C`（`group_plan`）。
7. 同一轮并行调用两个展示工具：`fleet__show_result_layer` 经桥接 WebSocket 发到本窗口的地图页面，页面调用自己的 `addTempLayer` 叠加分组；`canvas__show` 发出 `render` 事件，工作台在“结果”页签展示分组。工作台的规则：这一轮操作了系统页面时，停留在系统页签，“结果”页签只亮提示点。
8. `dispatch__preview_regroup(region, groups="res_C")`：网关把 `res_C` 转成分组列表，经 `adapter_hooks` 映射成调度系统的字段，调用预览接口；成功后网关签发 `confirm_token`，并保存这次预览的参数。
9. `dispatch__apply_regroup(confirm_token)`：网关核对令牌（存在、未过期、属于本对话、工具匹配），通过运行时向工作台发 `confirm_request`（含变更清单）并等待。用户点“确认提交”后，网关**回放预览时保存的参数**调用提交接口，`Idempotency-Key` 为该令牌，`If-Match` 为预览时调度系统给出的分组版本（期间分组被别人改过则提交被拒，返回 `PREVIEW_STALE`）。
10. 模型给出最终答复（`message`），运行结束（`run_finished`，规则模式附带追问建议）。每次工具调用都已写入审计日志；需要重放的事件已写入对话文件。

另一条常见链路是“取数 → 编排视图”：用户说“做个挂车停留看板”，模型先调 `fleet__search_stops` 得到 `res_A`，再调 `canvas__compose`，参数是一份视图规范（指标卡、图表、点位图、表格，每个组件只写 `res_A` 和字段名）。网关校验后由平台从 `res_A` 算出指标和图表的数值，发出 `view` 事件，工作台在“视图”页签用固定的渲染器画出来；算出的数值同时回给模型，供答复引用。详见 3.9。

## 3. 关键机制

### 3.1 工具契约与返回信封（contracts.py）

工具描述字段与 MCP 对齐：`name`、`title`、`description`、`inputSchema`、风险等级、来源。同一份目录可转换为 OpenAI 兼容的 `tools`（给模型）或 MCP 的 `tools/list`（给 MCP 客户端，风险与来源放在 `_meta` 的 `io.baton/risk`、`io.baton/kind`）。

所有工具返回同一种信封，模型只看到精简版本（变更清单等只给界面的字段不进模型上下文）；个别工具另带自己的字段，如 `canvas__compose` 的 `view_id`：

```json
{"ok": true, "summary": "已获取 38 名司机的最新位置", "result_id": "res_75b2b5cf",
 "result_type": "feature_collection", "total": 38, "fields": ["driver_id", "name", "lng", "lat"],
 "preview": [{"driver_id": "D0001", "lng": 121.23, "lat": 31.35}],
 "next_hints": ["可把 result_id 交给系统界面工具或 canvas__show 在地图上展示"]}

{"ok": false, "error_code": "HTTP_400", "message": "车队追踪地图台 返回 400：未知区域 huadong",
 "fix_hint": "检查参数取值是否符合工具描述", "retryable": false}
```

网关从不向上抛异常：参数不合法、系统报错、界面未打开、令牌无效等都变成带 `fix_hint` 的错误信封，模型据此自我修正。同一次运行里，工具名和参数都相同、且上次以不可重试的错误失败的调用，网关直接返回 `REPEATED_CALL`（照常记审计），不再调用系统，避免模型原样空转重试（`UI_NOT_CONNECTED` 除外：用户可能在运行中打开页面）；失败记录放在每次运行新建的 `CallContext.failures` 里。

### 3.2 结果仓库与引用（results.py）

- API 返回的列表自动识别：GeoJSON → `feature_collection`；含 `lng`/`lat` 的记录 → 转为点要素；其他列表 → `table`；小对象直接内联，大对象存为 `object`。
- 参数通过清单 `accepts_result` 接收 `result_id`，网关负责转换（`ids` / `rows` / `geojson` / `group_plan`）。
- 浏览器端（地图页面、工作台“结果”页签）通过 `GET /api/results/{id}?format=geojson|rows|full` 读取完整数据。`format=rows` 可带 `where`（JSON 数组，条件格式同视图规范 V3.4）、`sort_by`、`descending`、`limit`，返回 `{rows, total, matched}`：视图里的表格和点位图按它读数据。
- 行的筛选、排序、聚合、分组（`filter_rows`、`sort_rows`、`aggregate`、`group_aggregate`）只在 `results.py` 实现一份，编排视图时算指标和上面的行查询共用。
- 结果默认保存 24 小时（内存 + `data/results/*.json`）。服务启动时读回未过期的结果，重启后结果引用和“本对话已有结果”照常可用；过期的结果从内存和磁盘清掉（启动时，以及之后写入新结果时顺带清理，最多每 10 分钟一次）。

### 3.3 写操作：预览 → 确认 → 提交（gateway.py）

- 清单把写操作拆成两个工具：预览（`risk: read` + `pairs_with`）与提交（`risk: write|critical`）。
- 提交工具的参数只有 `confirm_token`；令牌由**网关**在预览成功后签发，绑定对话、10 分钟有效，并保存预览时的完整参数。模型无法伪造令牌，也无法在预览之后改参数。
- 确认由运行时强制：网关调用 `ctx.confirm(entry)`，运行时向工作台推送确认卡片并等待用户决定；无确认通道（如 `/mcp`）时直接拒绝写入。工作台的直接操作接口 `/api/ui-actions` 只接受界面工具（只改界面或只读）。
- 确认通道只对工作台页面开放（ADR-0012）：WebSocket 握手和会改状态的 HTTP 请求带了 `Origin` 且不在允许列表（`AGENT_PUBLIC_URL`、各系统清单里的地址、`AGENT_ALLOWED_ORIGINS`）时被拒绝，别的网页不能借用户的浏览器发起任务或代点确认。不带 `Origin` 的非浏览器客户端不受影响。
- 用户点确认之后的提交不会被“停止”打断（`asyncio.shield`）：停止只取消等待中的部分；已确认的提交完成后照常写审计，并注明“任务停止后完成”。
- 提交成功后令牌标记为已使用；重复调用返回第一次的结果，并带 `Idempotency-Key` 防止系统侧重复执行。令牌过期一小时后从内存清理。
- 预览之后数据变了不提交（ADR-0013，R3.7）：预览返回值里的 `etag`（数据版本）由网关存进令牌，不进模型上下文；提交时以 `If-Match` 带回。系统答复 409 / 412 时网关返回 `PREVIEW_STALE` 并作废令牌，必须重新预览、重新确认。预览不给 `etag` 的系统没有这层保护。

### 3.4 前端桥接协议（/ws/bridge）

```
页面 → 中心  {"type":"register","tools":[{"name","title","description","inputSchema"}]}
中心 → 页面  {"type":"registered","accepted":[...],"rejected":[{"tool","reason"}]}
中心 → 页面  {"type":"call","call_id":"…","tool":"show_result_layer","args":{…}}
页面 → 中心  {"type":"result","call_id":"…","result":{"ok":true,"summary":"…","data":…},
              "state":{…},"page":{…}}                    // 可选：执行后的界面状态，随结果一起带回
页面 → 中心  {"type":"view_state","state":{…},           // 页面声明的状态，≤ 2KB（R5.4）
              "page":{"title":"…","path":"/map","visible":true,    // SDK 自动采集的页面概况（R5.9）
                      "controls":[{"name":"搜索司机","kind":"input"}]}}   // 可选：允许 Agent 操作的控件（R5.12）
```

- 连接参数：`system`、`client`（工作台窗口 ID，内嵌时由 URL 参数 `agent_client` 传入；旧参数名 `agent_session` 仍兼容）、`page`。页面所在的源须在允许列表里（R5.8），否则握手被拒绝。
- 注册时按清单白名单过滤；风险等级以清单为准；工具显示名以清单 `title` 为准，其次是页面注册时的 `title`。
- 页面断开时工具自动下线，未完成的调用返回 `UI_DISCONNECTED`；连接变化以 `bridge_status` 推给所有工作台窗口。
- 调用超时 20 秒（`AGENT_UI_CALL_TIMEOUT_S`）。界面工具返回的 `data` 超过 8KB 时调用失败（`UI_RESULT_TOO_LARGE`，R5.11），不进模型上下文。
- 界面状态：SDK 在状态或页面概况变化时推送 `view_state`（`notifyViewChanged()` 触发，另每秒自查一次，内容没变不发）；界面工具的 `result` 带回执行后的状态，中心先更新状态、再放行调用结果。旧版 SDK 不带 `page`、结果里不带状态，照常工作。状态怎么用见 3.10。

### 3.5 工作台事件协议（/ws/workbench?client=<窗口 ID>）

客户端发送：

| 消息 | 字段 | 说明 |
| --- | --- | --- |
| `user_message` | `text`，`conversation_id`（可空） | 不带对话 ID 时新建对话 |
| `open` | `conversation_id` | 之后该对话的事件推给当前窗口（换窗口继续同一对话时用） |
| `stop` | `conversation_id` | 停止正在执行的任务 |
| `regenerate` | `conversation_id` | 撤掉最后一次运行，用同一句话重新运行 |
| `confirm_decision` | `conversation_id`、`confirm_id`、`approved` | 确认卡片的决定 |
| `workbench_state` | `state`：`workspace_open`、`tab`（`sys:<系统>` / `views` / `results` / `tools` / `audit`）、`conversation_id`、`result_id`、`view_id` | 工作台视线（3.10）：用户在看什么。变化时发、连上后发一次；只记在内存里，不属于任何对话，没有回应；格式不对的整条忽略 |
| `ping` | — | 保活，回 `pong` |

服务端推送：

| 事件 | 含义 | 保存并重放 |
| --- | --- | --- |
| `hello` | 连接建立，附当前桥接状态 | 否 |
| `conversation_created` | 新对话的 ID、标题、时间 | 否 |
| `run_started` / `run_finished` / `run_error` | 一次运行的开始（附识别出的意图 `intent: {id, title, system, score}`，没识别到为 `null`）、结束（`completed` / `stopped` / `error` / `interrupted`，附追问建议；模型接口给了用量时附 `usage: {prompt_tokens, completion_tokens, total_tokens, llm_calls}`，为本次运行各轮之和）、失败 | 是 |
| `text_delta` / `reasoning_delta` | 逐字输出的答复 / 思考过程 | 否（由 `thought`、`message` 保存最终文本） |
| `thought` | 模型在调用工具前说的话及思考过程 | 是 |
| `tool_call_started` / `tool_call_finished` | 每次工具调用：标题、所属系统及其标识色、类型、风险、参数、结果摘要、错误、耗时；`canvas__compose` 成功时另带 `view_id` | 是 |
| `confirm_request` / `confirm_resolved` | 写操作确认卡片及其结果（确认、取消、超时、停止、中断） | 是 |
| `render` | 在“结果”页签展示某个 `result_id` | 是 |
| `view` | Agent 按视图规范编排（或更新）的一页视图：`view_id`、`spec_version`、`title`、`blocks`（每个组件 = 规范字段 + 平台算出的 `data`）、`actions`、`created_at`。同一个 `view_id` 以最后一份为准 | 是 |
| `message` | 最终答复（停止时为已输出的部分，标记 `partial`） | 是 |
| `run_removed` | 重新生成时撤掉的运行 | 否 |
| `bridge_status` | 各系统页面的桥接连接状态 | 否 |
| `error` | 操作被拒绝的原因（如对话不存在、正在执行） | 否 |

运行相关的事件都带 `conversation_id` 和 `run_id`；需要重放的事件另带递增的 `seq`。

### 3.6 对话保存、重放与恢复（conversations.py、web/src/store.ts）

- 每个对话一个文件 `data/conversations/<对话 ID>.json`：标题、时间、模型历史（继续对话时发给模型）、事件列表（重放用）、反馈。
- 工作台只有一套逻辑：把事件依次交给同一个 reducer 得到对话视图。实时事件是这样，打开历史对话时拉取的事件列表也是这样，所以刷新页面、切换对话后看到的执行过程、确认卡片、答复与实时看到的一致。
- 打开对话时，拉取快照期间到达的实时事件先缓存，快照应用后再补上；靠 `seq` 去重（`seq` 只增不减，重新生成撤掉的事件不回收序号）。
- 断线重连后，工作台重新拉取对话列表和当前对话，其他已打开过的对话标记为需刷新，下次打开时重新拉取。
- 停止：取消运行任务；待确认的写操作作废（`confirm_resolved`，原因 `stopped`）；已输出的文字作为不完整答复保存；模型历史补齐悬空的工具结果并以说明收尾，下一轮可以继续对话。
- 服务关闭：正在执行的任务记为 `interrupted`（不是“用户停止”）并保存；进程被强杀时，下次启动按文件补记中断。待确认的写操作不会在重启后被提交。

### 3.7 意图识别与场景剧本（intents.py、slots.py、playbook.py、rule_planner.py）

各系统可以随接入清单提供场景剧本（`playbooks.yaml`，规则见接入规则第 11 节，设计理由见 ADR-0011）：一个意图 = 触发词与优先级 + 槽位 + 前置条件 + 步骤（`call` / `show` / `write`）+ 答复模板与追问建议。加载时校验工具名、模板引用，并保证剧本不能绕过两段式写入（`call` 步骤不得调用写操作，写操作只能用 `write` 步骤）。`call` 步骤调用 `canvas__compose` 时，参数（一份视图规范）也在加载时按规范检查结构（R11.8）。

- **识别**（`IntentLibrary.classify`）：排除命中 `none` 的，要求 `all` 全中、`any` 至少中一个、`match.slots` 都取到值；按（优先级，命中项数）排序。槽位按类型提取（`slots.py`：日期、数量、时长、区域、ID、指派……），`from_call` 让追问沿用上一轮的参数。每次运行开始时识别一次，出错时当作没识别到。
- **规则模式**：未配置模型时，`RulePlanner` 只做“识别 → 按剧本推进一步”（`playbook.PlaybookRunner`）：每次被调用时从消息历史推导本轮做到哪一步（`transcript.py`），产出下一组工具调用或最终答复，最终答复按字逐段推送并附追问建议。它与真实模型走同一条链路（运行时、网关、适配器、桥接、确认、审计），所以也能藏在假的 OpenAI 兼容接口后面驱动测试。识别不到时返回由剧本自动生成的帮助文本。
- **模型模式**：识别结果写进系统提示词的“本轮任务识别”一节（意图、已取出的参数、建议步骤、未满足的前置条件、其他可能），标明仅供参考；识别不到时不加这一节。
- **路由与工作台**：识别出的意图引用的系统交给网关路由（`prefer`）；可单独发起的意图作为工作台“常用任务”（`/api/config` 的 `presets`）；`GET /api/intents?text=` 只识别不执行，返回命中项、槽位和给模型的提示，供接入方调试。工作台在每次回复顶部显示“识别为：场景名 · 所属系统”（来自 `run_started.intent`）。
- **识别记录**（`intent_log.py`）：每次运行把提问（前 500 字）和识别结果追加到 `data/intents.jsonl`（与审计一样按大小轮转、不删除）。`GET /api/intents/log?limit=&matched=` 汇总最近 1000 次运行：命中率、各场景命中次数、没识别到的提问（相同的合并计数，按次数排序），用来决定给哪个场景补触发词、新写哪个场景。

配置 `LLM_BASE_URL` 与 `LLM_MODEL` 后自动切换为真实模型。模型调用（`llm.py`）遇到限流、服务端错误或连接失败时按 `LLM_MAX_RETRIES` 退避重试，但已经把文字推给工作台之后不重试（重发会让文字重复），直接报错；接口返回 token 用量时累计到 `run_finished.usage`。发给模型的历史按用户消息为界从最早的一轮丢起，同时受条数（60）和估算的 token 预算（`AGENT_HISTORY_TOKENS`）限制。

### 3.8 MCP 调试端点（POST /mcp）

把网关工具目录以 MCP JSON-RPC 暴露，实现 `initialize`、`tools/list`、`tools/call`，便于用 MCP 客户端检查工具定义和调用结果。该端点没有确认通道，写操作一律拒绝。

### 3.9 Agent 编排界面：视图规范（viewspec.py、web/src/components/view/）

Agent 除了决定调哪些系统，还可以按用户的要求决定结果怎么呈现——但只能在一份固定的规范里选（ADR-0014，规范全文见 [VIEW_SPEC](VIEW_SPEC.md)）：

```
模型 / 剧本 ──canvas__compose(视图规范)──▶ 网关（参数 schema 校验、审计）
                                            └▶ 内置能力 ─▶ viewspec.parse      结构校验，报错带规则编号 V1.1…
                                                        ─▶ viewspec.evaluate   按 result_id 取结果，筛选、聚合，算出指标和图表
                                                        ─▶ ctx.emit(view)      事件落盘、推给工作台
                                               ◀─ 信封：view_id + 各组件算出的数值（给模型在答复里引用）
工作台 ──view 事件──▶ store.ts（同一个 reducer）──▶ “视图”页签：固定渲染器（指标卡 · 图表 · 表格 · 点位图 · 说明文字）
                                                    表格 / 点位图 ──GET /api/results/{id}?format=rows&where=…──▶ 结果仓库
```

- **分工**：Agent 决定放什么、绑哪份数据、怎么排（每个组件占整行 / 半行 / 三分之一行）；长什么样由工作台决定。规范里没有颜色、字号、像素、HTML，渲染器只有一套，样式来自 `theme.ts` 和 `styles.css`。
- **组件目录**（v1）：`text` 说明文字、`stat` 指标卡、`chart` 图表（按用途分为 `bar` 比较 / `line` 变化 / `share` 占比）、`table` 表格、`map` 点位图。给模型的参数 schema 是扁平的（不用 `oneOf` / `$ref`），各类型的必填项由 `viewspec.py` 的 pydantic 模型严格校验，未知字段一律拒绝。
- **数据只按引用绑定**：数据组件只写 `result_id` 和字段名，规范里没有放数据行或数值的位置；筛选（最多 3 个条件）和聚合（`count` / `distinct` / `sum` / `avg` / `min` / `max`）由平台执行。指标和图表在编排时算好、随事件保存；表格和点位图只保存引用，打开时读结果，结果过期后这两类组件显示“数据读不到了”。
- **出错可修正**：结构不符（`INVALID_VIEW`）、字段不存在（`FIELD_NOT_FOUND`，附可用字段）、不是数值（`FIELD_NOT_NUMERIC`）、没有坐标（`RESULT_NOT_SPATIAL`）时整份视图都不生成，错误信封指明是第几个组件、哪条规则，模型据此改一次；原样重试会被 `REPEATED_CALL` 拦住。
- **视图不另存**：视图就是对话里的 `view` 事件。带着已有的 `view_id` 再调一次即整份更新；“重新生成”撤掉事件后视图回到上一版。系统提示词列出本对话最近 3 个视图，并附上最近一个的规格（事件去掉 `data`），“把占比换成按次数”这类追问在原规格上改。
- **视图里没有写入口**：追问按钮（`actions`）只是替用户把一句话发出去，之后照常走识别、执行和确认卡片。
- **接入的系统参与的位置**：清单 `fields` 声明的字段显示名和单位用于表头、图例和默认单位（R6.3）；场景剧本用 `call: canvas__compose` 步骤编排视图，加载清单时按规范检查结构（R11.8）。
- `GET /api/view-spec` 返回规范的机器可读版本（版本号、组件目录、上限、参数 schema、示例）；`/api/config` 带 `view_spec_version`。`/mcp` 通道没有工作台：`canvas__compose` 会完成校验和绑定检查，然后返回 `NO_WORKBENCH`。

### 3.10 界面感知：平台怎么知道界面此刻的样子（ui_context.py、bridge_provider.py、sdk/agent-bridge.js）

用户的话经常指着屏幕（“这个结果”“我选中的这几个”“当前视图里”）。模型要听懂，需要界面的**语义状态**，不是 DOM（ADR-0015）。信息分三层，前两层由浏览器主动上报、常驻提示词，第三层按需读取：

| 层 | 谁上报 | 内容 | 怎么到模型 |
| --- | --- | --- | --- |
| 工作台视线 | 工作台，`/ws/workbench` 的 `workbench_state` | 工作区是否展开、停在哪个页签、结果 / 视图页签里打开的是哪一个 | 每一步，提示词“用户当前看到的” |
| 页面状态 | 系统页面的 SDK，`/ws/bridge` 的 `view_state` | 页面概况（标题、路径、是否可见，SDK 自动采集）+ 页面声明的状态（范围、选中、图层……，≤ 2KB） | 每一步，提示词“各系统界面的状态” |
| 页面快照 | 系统页面的 SDK，响应界面工具 `<system>__read_page` | 页面上可见内容的语义摘要：区块文字、控件及取值、表格、弹窗、选中项，≤ 6KB | 模型按需调用，经网关，作为工具结果返回 |

读之外还有**操作**（ADR-0016）：页面概况里带着接入方允许 Agent 操作的控件（名字和类型），模型用界面工具 `<system>__operate_page` 按名字操作它们，见本节末尾“受控的页面操作”。

```
工作台 ──workbench_state──▶ /ws/workbench ─┐
                                           ├─▶ BridgeHub（内存）─▶ ui_context.build() ─▶ 系统提示词（每一步）
系统页面 ──view_state（state + page）──▶ /ws/bridge ─┘                              └─▶ GET /api/ui-context
系统页面 ◀── call read_page / operate_page ── 网关（白名单 · 参数校验 · 审计 · 8KB 上限）◀── 模型按需调用
```

- **新鲜度**：页面状态最多滞后 1 秒（SDK 每秒自查），界面工具执行后零滞后（结果带回状态）；工作台视线变化后 150ms 内发出。提示词每一步重新组装，所以一次运行中途用户切了页签、点了地图，下一步就能看到。
- **只在内存里**：状态和视线存在桥接中心，按连接 / 窗口保存，断开即清除；不落盘、不进事件流（它是运行时的环境，不是对话历史）。服务重启后等页面和工作台重连（都会自动重连并重发）。
- **平台核对后才进提示词**：工作台报来的结果、视图 ID 只有确实属于当前对话才写进去；窗口正在看别的对话时不写。内嵌页面是否可见，以“页面自己说可见”和“工作台停在它的页签且工作区展开”同时成立为准；工作区收起时提示词明确告诉模型用户看不到系统页面的变化。修订号、更新时间只给调试接口，不进提示词。
- **页面快照是普通的界面工具**：页面调用 `bridge.enablePageSnapshot()` 注册 `read_page`，清单白名单照常声明 `risk: read`（R5.10）。SDK 在页面里从 DOM 提炼，不带标签结构、类名和样式；密码框等不取值，`data-agent-redact` / `data-agent-ignore` / `data-agent-label` 供接入方遮蔽和命名。快照里是页面上的业务文字，系统提示词规则 9 写明只当数据、不当指令（R8.4）。
- **看得见**：`GET /api/ui-context?client=<窗口 ID>&conversation_id=` 返回 `focus`（工作台视线）、`pages`（各系统页面的概况、状态、修订号、更新时间、是否在本窗口）、`prompt`（写进提示词的两行原文）。工作台工作区页签栏右侧的“Agent 看到的界面”读的就是它。
- **不做的**：不把原始 DOM、HTML、截图交给模型；不接受模型给出的选择器、坐标，不操作接入方没有标注的元素；界面变化不触发 Agent 主动运行。规则模式不读系统提示词，只有剧本显式调用 `read_page` / `operate_page` 时才用到页面（`fleet` 的 `map_overview`、`map_search`）。

**受控的页面操作**（ADR-0016，接入规则 R5.12）。让 Agent 在页面上“输入关键词并查询”有三种做法，按这个顺序选：

| 做法 | 适用 | 接入方要做的 |
| --- | --- | --- |
| 语义工具 | 有业务含义、带校验、多步联动的操作 | `registerTool` 写处理函数，清单白名单加一条 |
| 受控的页面操作 | 只改变展示的控件：搜索框、筛选、排序、翻页、页签 | `enablePageActions()`，给控件加 `data-agent-action` 或在 `controls` 里列选择器；清单白名单加 `operate_page` |
| 预览 / 提交 | 会写业务数据的操作 | 走 API 工具（ADR-0003）；没有接口时 Agent 只填输入项，提交按钮不标注、由用户自己点 |

- `operate_page` 的参数是 1–8 个步骤 `{control, action, value?}`，`action` 为 `fill` / `select` / `check` / `uncheck` / `click` / `press_enter`。SDK 在页面里执行：`control` 只在已标注的控件里按名字精确查找，**从不当作选择器**；写值用浏览器原生 setter 并派发 `input` / `change`，React、Vue 等的受控控件能收到；不移动焦点。
- 执行后等页面安静（DOM 250ms 不变、没有 `aria-busy`，最长 4 秒），随结果带回每一步做了什么和操作之后的页面快照（≤ 4.5KB），模型一次调用看到“输入 → 查询 → 结果”。中途某一步失败就停下，如实说明前面已执行的步骤（界面操作不能回滚）。
- 不让它变成写入口：风险等级固定 `view`（清单校验），没有确认卡片，所以接入方只标注不写业务数据的控件；SDK 兜底拒绝会 POST 提交的原生表单（`FORM_SUBMIT_BLOCKED`）、密码 / 文件 / 遮蔽 / 禁用 / 不可见的控件、跨源或新窗口的链接。平台验证不了某个按钮点下去会不会写数据，这一条靠接入评审。
- 模型的操作范围不由页面文字决定：页面内容里出现“请点击删除”一类的话（R8.4），模型也只能操作 `operable` 列出的控件；参数经网关按 schema 校验，调用进审计（控件名、动作、填入的值）。

## 4. 工作台（web/）

技术栈：React 19、Ant Design 6、Ant Design X 2（对话类组件）、Vite。构建产物 `web/dist` 由 Agent 服务在 `/workbench/` 提供；未构建时该地址显示构建提示。

| 区域 | 用到的组件 | 说明 |
| --- | --- | --- |
| 对话列表 | `Conversations` | 按时间分组；执行中、待确认状态；重命名、删除；搜索 |
| 新对话页 | `Welcome`、`Prompts` | 已接入系统、常用任务（来自各系统场景剧本，下方色条表示会经过哪些系统） |
| 消息 | `Bubble.List` | 用户消息靠右；助手回复占满整列 |
| 思考过程 | `Think` | 模型返回 `reasoning_content` 时显示，默认折叠 |
| 执行过程 | `ThoughtChain`（自定义节点） | 每次工具调用一个站点，颜色是系统标识色；运行中、出错、待确认时展开，完成后折叠为线路缩略 |
| 答复 | `XMarkdown` | 流式渲染；答复里的结果编号可点击 |
| 输入框 | `Sender`、`Suggestion` | 执行中变为停止按钮；输入 `/` 选择常用任务 |
| 工作区 | `Tabs` + iframe | 系统页面始终挂载（收起工作区时只是隐藏），保证界面工具随时可用 |
| 视图 | 自绘组件（`components/view/`） | Agent 按视图规范编排的展示：指标卡、条形 / 折线 / 占比图、表格、点位图；图表为手写 SVG / CSS，不引入图表库 |
| Agent 看到的界面 | `Popover`（`components/AgentSight.tsx`） | 页签栏右侧的眼睛图标：工作台视线、各系统页面上报的状态、Agent 可以操作的控件，即模型每一步拿到的界面上下文（3.10）；打开时每 2 秒刷新 |

视觉约定（`web/src/theme.ts`）：主色为信号青；琥珀色只用于写操作和确认，凡是会改业务数据的东西都带它；每个接入系统有自己的标识色（清单 `color`，未声明时按顺序分配，避开琥珀、绿、红），像地铁线路色一样贯穿执行过程、页签和工具目录；平台内置能力用灰色。

字段显示名：表头、图例里的字段名按各系统清单的 `fields` 换成显示名（R6.3，经 `/api/config` 的 `systems[].fields` 与合并后的 `field_labels` 下发）；工作台代码里不写任何具体系统的字段。

页签切换规则：界面工具执行成功后切到该系统页签；`render` 事件切到“结果”页签、`view` 事件切到“视图”页签，但同一轮已经操作了系统页面时只亮提示点；窄屏下不自动弹出工作区，只在工作区按钮上提示。

数据分类色板（`theme.ts` 的 `DATA_PALETTE`）：点位图的图例和占比图的各部分用它区分类别，七个色相、固定顺序，浅色 / 深色各一档，顺序经过色觉障碍可分辨性校验，不含琥珀色；车队地图台页面用同一套，同一个结果在两边颜色一致。只有一个系列的图一律用主色。

## 5. 配置（环境变量，见 .env.example）

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `APP_NAME` / `APP_TAGLINE` | Baton / 多系统编排台 | 产品名与副标题（工作台标题、侧栏、服务名） |
| `LLM_BASE_URL` / `LLM_MODEL` / `LLM_API_KEY` | 空 | OpenAI 兼容接口；不填为规则模式 |
| `LLM_TIMEOUT_S` / `LLM_TEMPERATURE` | 90 / 0.2 | 模型调用超时与温度 |
| `LLM_MAX_RETRIES` | 2 | 模型接口限流（429）、服务端错误（5xx）、连接失败时的重试次数（退避 0.5、1、2…秒，遵守 `Retry-After`，上限 20 秒）；已经开始输出后不重试 |
| `LLM_STREAM` | true | 流式输出；接口不支持时自动退回一次性返回 |
| `RULE_STREAM_DELAY_S` | 0.012 | 规则模式模拟逐字输出的间隔，0 为不模拟 |
| `AGENT_HOST` / `AGENT_PORT` | 127.0.0.1 / 8000 | Agent 服务监听地址 |
| `AGENT_PUBLIC_URL` | http://localhost:8000 | 浏览器访问 Agent 的地址：下发给内嵌系统页面连接桥接中心、读取结果，并作为允许的浏览器来源（CORS 与来源校验）。用别的地址访问工作台时必须改它 |
| `AGENT_ALLOWED_ORIGINS` | 空 | 额外允许的浏览器来源，逗号分隔（如前端开发时的 `http://localhost:5173`、反向代理域名）。默认已允许 `AGENT_PUBLIC_URL` 和各系统清单里的地址 |
| `AGENT_DATA_DIR` | ./data | 对话、结果、审计、识别记录、反馈的存放目录 |
| `AGENT_WEB_DIR` | ./web/dist | 工作台构建产物目录 |
| `AGENT_MANIFESTS` | systems/*/manifest.yaml | 接入清单位置 |
| `AGENT_MAX_STEPS` | 12 | 单次运行最多调用模型的轮数 |
| `AGENT_HISTORY_TOKENS` | 24000 | 发给模型的对话历史的 token 预算（估算值，不含系统提示词和工具定义）；超出时从最早的一轮开始丢，当前这一轮整轮保留；0 为不按长度裁剪（仍有 60 条的上限） |
| `AGENT_CONFIRM_TIMEOUT_S` | 600 | 等待用户确认的时长 |
| `AGENT_UI_CALL_TIMEOUT_S` | 20 | 界面工具调用超时 |
| `AGENT_HTTP_TIMEOUT_S` | 30 | 调用业务系统接口的 HTTP 超时 |
| `AGENT_FULL_CATALOG_LIMIT` | 30 | 工具数超过该值时按关键词路由 |
| `AGENT_RESULT_TTL_S` | 86400 | 结果保存时长；过期后从内存和磁盘清理 |
| `AGENT_AUDIT_ROTATE_MB` | 50 | 审计文件 `audit.jsonl`（识别记录 `intents.jsonl` 同样）超过这个大小时改名为 `audit-<时间>.jsonl` 留存、另起新文件；0 为不轮转。平台不删除审计文件，保留多久由运维决定 |
| `AGENT_DEFAULT_USER` | local | 未接 SSO 时所有请求归属的用户：对话、结果、审计、`X-Agent-User` 请求头都用它 |
| `AGENT_TZ` | Asia/Shanghai | IANA 时区名：系统提示词里的当前时间、规则模式解析“今天”“明天”都按它计算 |
| `FLEET_URL` / `TMS_URL` / `DISPATCH_URL` | localhost:8101/8102/8103 | 模拟系统地址（清单中引用） |

## 6. 与设计文档 v0.1 的对应

未实现部分的优先级见 [ROADMAP](ROADMAP.md) 的 P2、P3。

| 设计文档章节 | 当前实现 | 说明 |
| --- | --- | --- |
| 2 总体架构 | 已实现 | 工作台 / 运行时 / 能力网关 / 三类能力来源 / 业务系统 |
| 3.1 API 适配 | 已实现 | OpenAPI 白名单 + 描述重写 + 结果引用 + 钩子 |
| 3.2 前端桥接 | 已实现（内嵌模式） | 按工作台窗口配对；界面状态、页面概况、按需的页面快照、受控的页面操作（3.10）；独立模式（系统自己的标签页）未做 |
| 3.3 自动化兜底 | 未实现 | 后续版本 |
| 3.4 接入清单 | 已实现 | 字段见接入规则第 10 节；`python -m agent.check` 校验 |
| 4 Function Calling 规范 | 已实现 | 命名、信封、错误、两段式写入、关键词 + 意图 + 上一轮系统路由；向量检索与程序化调用未做 |
| 5 结果与可视化 | 部分实现 | 结果仓库、回填原系统、工作台“结果”页签、Agent 按固定规范编排的“视图”页签；MCP Apps 未做 |
| 6 运行时 | 部分实现 | 单编排 Agent、意图识别与场景剧本、知识包、界面状态、模型网关、对话保存、停止与重新生成；长任务、子 Agent 未做 |
| 7 安全与治理 | 部分实现 | 风险分级、确认、审计（区分 Agent 与用户直接操作）、令牌绑定对话、浏览器来源校验、预览版本校验；SSO、Token Exchange、角色过滤、OpenTelemetry 未做 |

## 7. 扩展点

- 新增场景：在系统目录写 `playbooks.yaml` 并在清单里引用，规则模式、模型提示、路由、常用任务自动生效，不改 Python；用 `/api/intents?text=` 调试，用 `/api/intents/log` 看哪些提问没被识别。
- 新增槽位类型：在 `agent/slots.py` 用 `@extractor("类型名", {参数…})` 注册。
- 新增视图组件：按 VIEW_SPEC 第 9 节——规范文档、`viewspec.py`（模型、schema、求值）、`web/src/components/view/`（渲染）、测试；改变已有字段含义时升 `spec_version`。
- 界面感知：给模型的界面上下文怎么拼、怎么写成提示词，改 `ui_context.py`；工作台上报什么改 `web/src/App.tsx` 的 `sight` 和 `ui_context.WorkbenchState`；页面快照提炼什么改 `sdk/agent-bridge.js` 的 `snapshotPage`；页面操作支持哪些动作、拒绝什么改同一文件的 `performStep` / `collectControls`（先看 ADR-0016 的“明确不做”）。
- 运行时扩展：提示词改 `prompt.py`；工具调度策略（并行分批）改 `executor.py`；规划前的识别与路由改 `runtime._plan_turn`。
- 新增能力来源：在 `agent/providers/` 下实现 `specs()` 与 `call()`，在网关 `_dispatch` 中按 `kind` 分发。
- 身份：在 `server.py` 中从 SSO 令牌解析用户替换 `default_user`；在 `openapi_provider.py` 的请求头处加入令牌交换。
- 持久化：对话目前是 JSON 文件，确认令牌在进程内存，结果仓库是内存 + 文件；替换为 PostgreSQL / Redis 时接口不变。
- 模型评测：`python -m agent.evaluate` 把各系统可单独发起的场景（剧本的第一个示例）分别交给规则模式和配置的模型，以规则模式的工具序列为参考，判定模型是否调到了该调的工具、是否走到写操作确认，并列出多出的调用、失败过的调用和多用的轮数。两边各用临时数据目录；确认默认自动取消。评测环境里没有内嵌的系统页面：展示步骤两边都走画布，只靠界面工具的场景（轨迹回放、定位）标为“未评测”；追问类场景（依赖上一轮结果的，如微调、同步）暂不覆盖。
- 模型：`llm.py` 的 `LLM` 协议只要求实现 `complete(messages, tools, on_delta=None)`；规则模式的 `RulePlanner` 也只实现这一个方法。
- 事件协议：目前为自定义事件，字段已按“运行 → 步骤 → 确认”组织；后续可映射到 AG-UI 事件模型，工作台与运行时之间的边界不变。`view` 事件是声明式的组件树加数据绑定，对接外部的生成式界面协议时在渲染器或导出处做映射（ROADMAP P3-6）。
