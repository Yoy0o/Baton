# 2026-12-05 调研生成式界面组件库，视图规范扩充到版本 2

- 执行：Agent（Claude Code），应用户要求
- 关联：ADR-0015（提议）；[VIEW_SPEC](../VIEW_SPEC.md) V3.6、V4.2、V4.3、V4.6–V4.8、V7.3；[ROADMAP](../ROADMAP.md) P3-10（进行中）、P3-6、P1-7；CHANGELOG“未发布”；提交见 `git log -- docs/devlog/2026-12-05-view-spec-v2-genui-survey.md`

## 目标

用户要求：“调研一下 openU 类似的能力组件，丰富目前生成式 UI 的组件能力，也可以确认一下是否有其他更合适的。”

理解为三件事：

1. 调研 OpenUI 这一类生成式界面的组件库 / 协议，看它们有哪些组件、数据怎么来；
2. 回答“有没有比现在的视图规范更合适的方案”；
3. 按调研结果把现有的组件目录扩充到可用，做到可运行为止。

需求里没有明说、由我做的取舍，请评审时重点看：

- “openU”按 **OpenUI**（Thesys 的开源生成式界面框架）理解，同时看了 A2UI、Ant Design X Card、json-render、GPT-Vis。
- 结论是**不换方案**，只照着外部目录补组件；理由和逐个方案的对比写在 ADR-0015。
- 加哪些、不加哪些是我定的（ADR-0015 第 2、4 节）。页签 / 折叠、表单输入、饼图等没有加，各有原因。
- 新增了组件类型，按 V7.2 把 `spec_version` 升到 2。v1 还没发版，是否值得为未发布的规范保留两个版本号，留给 P1-7 评审。
- 顺手把 `fleet` 的 `stops_board` 看板用上了三项新能力，README 验证清单和本地验证文档里的预期跟着改了。

## 改动

### 1. 调研（结论在 ADR-0015）

- 官网（a2ui.org、openui.com、developers.googleblog.com、cdn.jsdelivr.net）在本次会话的网络策略下解析不了。改为从 npm 下载发行包（`npm pack`）读源码、类型定义和 README：`@openuidev/react-ui` 0.20.3、`@a2ui/web_core` 0.17.0、`@ant-design/x-card` 2.10.0、`@ant-design/x-skill` 2.10.0、`@json-render/shadcn` 0.23.2、`@antv/gpt-vis` 1.4.1；OpenUI 另外读了 GitHub 上的 README 和几篇文档源文件。下载的包只读、没有执行。
- 没核对到的：OpenUI 官网上的标准库说明页；`@json-render/core` 的完整绑定语法；A2UI 1.0 的发布说明。ADR 里相应位置写了“未核对”或只引用包里看得到的事实。
- 一句话结论：四个方案的组件目录都可借鉴，但数值都由模型写进界面描述（或由界面自己调工具），与“只按 `result_id` 绑定、数字由平台算”相反；A2UI 适合将来作对外的映射目标，GPT-Vis 适合将来作渲染器，都不适合现在替换规范。

### 2. 后端

- `agent/results.py`：新增 `chart_data`（图表数值的统一入口：普通分组 / 时间分桶 / 数值分段，可再分系列）、`time_groups`、`bin_groups`、`group_pick`、`parse_time`、`has_times`；`group_aggregate` 改为调用 `chart_data`，行为不变。上限 `MAX_BUCKETS = 60`、`SERIES_LIMIT = 6`。
- `agent/viewspec.py`：`VIEW_SPEC_VERSION = 2`；新模型 `CalloutBlock`、`DetailBlock`、`TimelineBlock`、`Total`；`ChartBlock` 加 `bucket`、`series_by`、`bin` 和 `kind: distribution`；`StatItem` 加 `total`、`group_by`、`pick`；组合限制写成带规则编号的校验提示；扁平 schema、`catalog()`、示例同步；`evaluate` 多一个 `tz` 参数；新错误码 `FIELD_NOT_TIME`。
- `agent/providers/builtin_provider.py`、`agent/gateway.py`：把 `settings.tzinfo` 传给内置能力（时间分桶按平台时区切）；`canvas__compose` 的工具描述改为八种组件。
- `systems/fleet/playbooks.yaml`：`stops_board` 加占比型指标“超过 4 小时”、按小时的折线、停留时长分布，共 7 个组件。

### 3. 工作台

- `web/src/api.ts`：新组件和新字段的类型。
- `web/src/components/view/charts.tsx`：重写。原来的折线抽成 `XYChart`，同时画折线和柱（时间分桶的 `bar`、`distribution`），支持堆叠柱和多条折线；水平条支持堆叠；新增系列图例、多系列读数；表格等价物多系列时每个系列一列。
- `web/src/components/view/blocks.tsx`：指标卡的占比条和“取到的是哪一组”；新组件 `Callout`、`Detail`、`Timeline`。
- `web/src/styles.css`、`web/src/components/ViewPanel.tsx`（空状态的说明）；重建 `web/dist`。
- 浏览器里看出来并改掉的问题：时间桶的横轴标签互相压住（按最长的标签留位置）；多系列读数框里名称和数值叠在一起、读数框顶出卡片；时间线第一条的日期和时刻错位（日期改为单独一行）；多折线里前后都是空值的点画不出来（孤立点补画标记）；图表的表格视图首列折行。

### 4. 文档

- 新增 ADR-0015 及索引；VIEW_SPEC 升到 v2（新规则 V3.6、V4.6–V4.8、V7.3，V4.2 / V4.3 增补，第 8 节补例子和错误码，第 9 节补判断标准的指引）。
- ARCHITECTURE 3.9、第 4 节组件表、第 6 节协议对齐；README 的特性、验证清单第 11 条、边界；LOCAL_VERIFICATION 的预期输出和测试数量；AGENTS 约束 8 和“常见改动”两行；CHANGELOG“未发布”；ROADMAP（P3-10 改为进行中并列出已做 / 余下，P3-6 补 A2UI 的评估，P1-7 把 v2 纳入评审，ADR 的下一个可用编号改为 0016）。

## 验证

- `python -m pytest -q`：169 passed（原 150；新增 19 个用例，覆盖 v2 的校验规则、时间分桶 / 分段 / 多系列 / 分组后聚合的计算、经网关的端到端编排和报错）。
- `ruff check .`：All checks passed。
- `cd web && npm run build`（含 `tsc --noEmit`）：通过；重新构建后 `web/dist` 与源码一致。
- `python run.py` 启动后 `python -m agent.check <manifest> -v`：三份清单各 0 个错误；`fleet`、`tms` 0 个提醒，`dispatch` 单独检查时有 10 个提醒，都是“引用的系统未接入 / 引用了不可用的意图示例”，因为单独检查一份清单时别的系统不在场，与本次改动无关（`python -m agent.check` 三份一起检查这次没跑）。
- 浏览器（Playwright + Chromium，人工看截图）：
  - 规则模式：“生成过去 24 小时停留超过 2 小时的挂车看板”→ 7 个组件都画出来，占比指标 22 / 34 条、64.7%，按小时折线和时长分布各点 / 各柱加起来是 34；
  - 模型路径：用一个只在本机临时写的、按固定脚本回复的 OpenAI 兼容接口（不在仓库里）驱动 `canvas__compose`，把提示条、明细卡、时间线、堆叠柱、堆叠条、多折线、分布、按天的柱、分组后聚合的指标各画了一遍，浅色、深色各看一遍，悬停读数和“切换到表格”各试一次；页面没有脚本错误。
- 没运行的：真实模型（没有密钥）——v2 的字段真实模型能否一次写对、工具定义变长后的时延都没有数据；`python -m agent.evaluate`；窄屏（手机宽度）下的排版；键盘逐点读数只在代码里沿用了原来的实现，没有专门测。

## 遗留问题

- **工具定义变长**：`canvas__compose` 的定义按 `transcript.estimate_tokens` 从约 1.8k 涨到约 2.8k token，每次模型调用都带着。真实模型重跑评测时看时延和一次写对的比例；如果明显变差，候选做法是把各组件的字段说明从扁平 schema 的 `description` 里挪到按需给出的提示（如只在用户提到“看板 / 图”时带上），与 P2-6 一起考虑。
- **组合限制靠报错修正**：`share` 不能分桶、堆叠条只能 `count` / `sum`、`total` 与 `group_by` 不能同用等，模型写错一次要多一轮调用。实测后看哪些限制值得放宽（例如堆叠条遇到 `avg` 时自动退成并排）。
- **时间只认 ISO 8601 文本**：时间戳数字、`2026/12/05 08:30` 这类写法不能分桶，也进不了时间线；明细卡和表格里时间仍然原样显示（`2026-12-05T11:50+08:00`）。都要等清单 `fields` 能声明字段类型和显示格式（P3-10 余下的第一项）。
- **多折线在稀疏数据上不好读**：按小时分桶再分 6 个系列时，大量的 0 让折线来回穿插。规范没有拦，靠模型判断；可以考虑系列多且桶多时在工具返回里给一句提示，建议改用堆叠柱或减少系列。
- **超过 7 个类别时颜色会重复**的老问题（P2-4）在多系列图上不存在（系列最多 6 个，其余并入“其他”），点位图仍然有。
- **渲染器没有自动化测试**（P2-4）：新增的四种画法只做了人工核对。
- **`dispatch` 清单单独检查有 10 个提醒**：本次之前就有，按现在的检查逻辑是预期的；LOCAL_VERIFICATION 里写的是三份一起检查“0 个提醒”，两种跑法的差别值得在文档里说一句。
- ROADMAP 多处引用 `docs/devlog/2026-11-30-real-model-verification.md`，仓库里没有这个文件（只有同一天的 `local-verification-guide`）。本篇和 ADR-0015 引用的“2026-11-30 实测”依据的是 ROADMAP 里的转述。需要补交那篇日志，或者改掉 ROADMAP 里的链接。
