# 视图规范 v2

Agent 编排工作台展示时遵守的固定规范：能用哪些组件、每个组件有哪些字段、数据怎么绑定、工作台怎么画。设计理由见 [ADR-0014](adr/0014-agent-composed-views.md)；版本 2 扩充的组件、以及为什么不直接采用外部的生成式界面组件库，见 [ADR-0015](adr/0015-view-spec-v2-component-catalog.md)。

一句话：**Agent 决定放什么、绑哪份数据、怎么排；长什么样由工作台决定。** 规范里没有颜色、字号、像素、HTML，也没有放数据行或数值的位置。

- 机器可读的定义在 `agent/viewspec.py`（`GET /api/view-spec` 返回版本、组件目录、上限和参数 schema）；渲染器在 `web/src/components/view/`。
- 规则编号（V1.1 等）与校验提示一一对应，别改号，新规则追加新编号。标注 **[校验]** 的由 `viewspec.py` 或网关自动检查，违反时这次编排整份不生成，模型拿到带修正提示的错误信封。
- 谁会用到它：模型（通过工具 `canvas__compose`）、场景剧本（`call: canvas__compose` 步骤，接入规则 R11.8）、接入方（字段显示名，接入规则 R6.3）、工作台渲染器。

---

## 0. 三种展示，什么时候用哪种

| 用户要的 | 用什么 | 显示在哪 |
| --- | --- | --- |
| 看某一个结果，对应系统的页面已经打开 | 该系统的界面工具（如 `fleet__show_result_layer`） | 系统自己的页面：功能最完整 |
| 看某一个结果，没有可用的系统页面 | `canvas__show` | 工作区“结果”页签：按结果类型固定的版式（点位、表格） |
| 看板、汇总、对比、图表、按时间统计、某个对象的明细，或把几块内容放在一起看 | `canvas__compose`（本规范） | 工作区“视图”页签 |

这三档写在系统提示词的工作规则里；场景剧本里对应 `show` 步骤（前两种）和 `call: canvas__compose` 步骤（第三种）。

## 1. 视图

- **V1.1 [校验]** 一个视图 = `title`（1–40 字）+ `blocks`（1–12 个组件，按顺序从左到右、从上到下排）+ 可选的 `actions`（追问按钮，V5.1）。不认识的字段一律拒绝。
- **V1.2 [校验]** 组件的 `type` 只能来自目录：`text`、`stat`、`chart`、`table`、`map`、`callout`、`detail`、`timeline`（后三种是版本 2 新增的）。目录之外的展示（甘特图、流程图、页签 / 折叠、自由排版）做不了；要加组件先改本规范。
- **V1.3 [校验]** `view_id` 可选，形如 `view_` 加 8 位十六进制（格式不对会被拒绝），应当是之前 `canvas__compose` 返回的值：传了表示**更新**这个视图（给出修改后的完整 `title` 和 `blocks`，整份替换），不传表示新建。平台不另存视图，视图就是对话里的 `view` 事件：同一个 `view_id` 以最后一份为准，“重新生成”撤掉事件后回到上一版；所以平台也不核对这个 ID 以前是否出现过，没出现过时等同于用它新建一个视图。
- **V1.4 [校验]** 整份视图（含平台算好的数据）序列化后不超过 64 KB。

## 2. 组件的公共字段与布局

- **V2.1 [校验]** `title` 可选，1–30 字，显示在组件左上角；不给时数据组件显示类型名（指标 / 图表 / 数据 / 点位 / 明细 / 时间线），`text` 和 `callout` 不显示标题。
- **V2.2 [校验]** `width` 可选：`full`（整行）、`half`（半行）、`third`（三分之一行）。默认 `chart`、`map`、`detail`、`timeline` 为 `half`，其余 `full`。工作台按 6 列栅格排，一行放不下就换行；工作区变窄时 `third` 先并成半行，再窄全部占满一行。Agent 不能指定像素、位置、高度。

## 3. 数据绑定

- **V3.1 [校验]** 数据组件（`stat`、`chart`、`table`、`map`、`detail`、`timeline`）通过 `result_id` 绑定结果仓库里的结果（接入规则第 4 节），只写 `result_id` 和字段名。结果须属于当前用户、未过期。**规范里没有写数据行或数值的位置**：视图上的每个数字都由平台从结果算出，能追到一个 `result_id`。
- **V3.2 [校验]** 引用的字段必须在该结果里（工具返回值的 `fields`）。不在时报 `FIELD_NOT_FOUND`，并列出可用字段。
- **V3.3 [校验]** 聚合 `op`：

  | `op` | 含义 | `field` |
  | --- | --- | --- |
  | `count` | 行数；给了 `field` 时为该字段非空的行数 | 可选 |
  | `distinct` | 去重后的个数；字段值是列表时按元素去重 | 必填 |
  | `sum` / `avg` / `min` / `max` | 对数值求和 / 平均 / 最小 / 最大，忽略非数值 | 必填，且该字段在结果里须有数值（否则 `FIELD_NOT_NUMERIC`） |

  筛选之后没有可算的值时结果为空，界面显示“—”，不当作 0。小数保留两位。
- **V3.4 [校验]** 筛选 `where`：最多 3 个条件，同时满足。每个条件 `{field, op, value}`，`op` 取值：

  | `op` | 含义 |
  | --- | --- |
  | `eq` / `ne` | 等于 / 不等于。两边都是数字按数值比，否则按文本比；字段值是列表时 `eq` 表示“含有”；空值算“不等于” |
  | `gt` / `gte` / `lt` / `lte` | 大小比较，规则同上（带时区的 ISO 时间按文本比较即按先后）；空值不参与 |
  | `in` | 等于列表中的任意一个，`value` 为 1–50 项的列表 |
  | `contains` | 文本包含；字段值是列表时表示含有这个元素 |

- **V3.5** 指标、图表的数值和明细卡的那一行在编排时由平台算好（取好），随 `view` 事件保存；表格、点位图、时间线只保存引用，工作台打开时按同样的筛选条件读取结果（`GET /api/results/{id}?format=rows&where=…&sort_by=…&descending=…&limit=…`）。筛选和聚合只在服务端实现一份（`agent/results.py`）。结果过期（默认 24 小时，`AGENT_RESULT_TTL_S`）后，表格、点位图、时间线显示“数据读不到了”，指标、图表、明细卡不受影响。
- **V3.6 [校验]** 时间分桶 `bucket`（图表的 `group_by` 是时间字段时用，版本 2 新增）：

  | `bucket` | 含义 | 桶名 |
  | --- | --- | --- |
  | `hour` / `day` / `week` / `month` | 沿时间看变化：按小时 / 天 / 周（周一开始）/ 月切 | `12-04 22:00`、`12-04`、`12-01`（那一周的周一）、`2026-12`；数据跨年时前三种带年份 |
  | `hour_of_day` | 看一天里哪个时段多：0–23 时，固定 24 个桶 | `08 时` |
  | `weekday` | 看星期几多：周一到周日，固定 7 个桶 | `周一` |

  - 时间字段须是 ISO 8601 文本（`2026-12-05T08:30:00+08:00`、`…Z`、只有日期也可以）。按**平台时区**（`AGENT_TZ`）切桶；不带时区的时间按平台时区理解。整个结果里一个时间都读不出来报 `FIELD_NOT_TIME`；个别行读不出来不计入，并在图下注明有几行。
  - 桶按先后排，从最早到最晚**连续**排出，中间没有数据的桶也保留：`count` / `sum` 记 0，其余聚合为空（折线在这里断开，不连过去）。不合并“其他”，`sort`、`limit` 不起作用。
  - 最多 60 个桶，超出报 `TOO_MANY_BUCKETS`，提示换更粗的粒度或用 `where` 缩小时间范围。

## 4. 组件目录

### V4.1 `text` 说明文字

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `content` | 是 | Markdown，1–800 字。写口径、结论、提醒；不渲染原始 HTML，不要把数据抄进来 |

### V4.2 `stat` 指标卡

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `items` | 是 | 1–6 个指标，每个 `{label, result_id, op, field?, where?, unit?, total?, group_by?, pick?}` |
| `items[].label` | 是 | 指标名，1–16 字 |
| `items[].unit` | 否 | 单位，不超过 8 字；不给时，`sum` / `avg` / `min` / `max` 取字段自带的单位（接入规则 R6.3） |
| `items[].total` | 否 | **占比型指标**（版本 2）：分母 `{op, field?, where?}`，与分子同一个结果、各自筛选。给出后显示“数值 / 总数”、一条占比细条和百分比。如超时率：`op: count` + `where` 超时条件，`total: {op: count}`。分母为 0 或为空时占比显示“—” |
| `items[].group_by`、`items[].pick` | 否 | **分组后再聚合**（版本 2），两个要一起给：先按 `group_by` 分组、每组按 `op` 计算，再在各组之间取 `pick`（`max` / `min` / `avg`）。如“最大的一组有多少人”：`op: count, group_by: group, pick: max`。取最大 / 最小时界面注明取到的是哪一组。不能和 `total` 用在同一个指标上 |

同一组指标可以绑定不同的结果（如“排班司机”来自排班系统，“停留记录”来自车队系统）。

### V4.3 `chart` 图表

规范按**用途**区分图表，画成什么形状由工作台决定：

| `kind` | 用途 | 工作台的画法 |
| --- | --- | --- |
| `bar` | 比较各类别 | 水平排序条，数值写在条的末端；给了 `bucket` 时改画成按先后排列的柱 |
| `line` | 随有序类别（日期、时段、档位）的变化 | 折线，悬停或用方向键逐点读数 |
| `share` | 占比（部分与整体）。用户说“饼图”“占比”“构成”时用它 | 分段条：各部分在同一条基线上，份额相近也比得出来；每段写占比，图例写名称和数值 |
| `distribution` | 一个数值字段的分布（版本 2）。用户说“分布”“直方图”“集中在哪个区间”时用它 | 按区间从小到大排列的柱，悬停或用方向键逐个读数 |

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `kind` | 是 | 见上表 |
| `result_id`、`group_by` | 是 | 按哪个字段分组。字段值是列表时按元素分别计入，为空的归为“（空）”。`distribution` 时填要看分布的数值字段 |
| `value` | 否 | `{op, field?}`，每组算什么，默认 `{op: count}`。`share` 只能是 `count` 或 `sum`；`distribution` 数的是行数，不给 `value` |
| `where` | 否 | 见 V3.4 |
| `bucket` | 否 | 时间分桶，见 V3.6。只用于 `bar`、`line` |
| `series_by` | 否 | **多系列**（版本 2）：再按这个字段把每一组分成几个系列，只用于 `bar`、`line`，不能与 `group_by` 相同。`bar` 画成堆叠（所以只能 `count` / `sum`），`line` 画成多条线。最多 6 个系列：`count` / `sum` 把排在后面的合并为“其他”，其余聚合只留行数最多的 6 个并注明省略了几个。系列用数据分类色板区分，带图例（V6.2） |
| `sort` | 否 | `value`（按数值从大到小）或 `label`（按类别名，类别都是数字时按数值）。默认 `bar`、`share` 为 `value`，`line` 为 `label`。给了 `bucket` 或 `distribution` 时不起作用（按先后 / 从小到大） |
| `limit` | 否 | 最多几类：2–30，默认 12；`share` 最多 6，默认 6。超出的类别，`count` / `sum` 合并为“其他”，其余聚合省略并注明省略了几类。给了 `bucket` 或 `distribution` 时不起作用 |
| `bin` | 否 | 只用于 `distribution`：区间宽度（大于 0 的数）。不给时平台取一个整的宽度（1、2、5 乘以 10 的幂），分成 8 段左右 |
| `unit` | 否 | 数值单位，默认取字段自带的单位 |

`distribution` 的区间含下限、不含上限，最后一段含上限；中间没有数据的区间也保留；没有数值的行不计入并注明；最多 60 段（`TOO_MANY_BUCKETS`）。字段里没有数值报 `FIELD_NOT_NUMERIC`。

### V4.4 `table` 表格

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `result_id` | 是 | |
| `columns` | 否 | 显示哪些字段、按什么顺序，最多 12 个，不重复；不给则显示结果的前 12 个字段 |
| `where` | 否 | 见 V3.4 |
| `sort_by`、`descending` | 否 | 排序字段、是否从大到小；空值始终排在最后 |
| `limit` | 否 | 最多显示几行，1–500，默认 500 |

### V4.5 `map` 点位图

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `result_id` | 是 | 结果须含坐标（`feature_collection`、`group_plan`，或行里有 `lng` / `lat`），否则报 `RESULT_NOT_SPATIAL` |
| `color_by` | 否 | 按该字段分类着色，带图例 |
| `where` | 否 | 见 V3.4 |

点位图是不含底图的示意图；要在真实地图上看，用对应系统的界面工具（第 0 节）。

### V4.6 `callout` 提示条（版本 2）

一句需要用户先看到的结论或提醒。和 `text` 一样没有数据绑定：只写判断，不要把数字抄进来（数字放在指标卡里）。

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `content` | 是 | 纯文本，1–200 字（不渲染 Markdown） |
| `tone` | 否 | `info` 说明（默认）/ `success` 正常、达标 / `alert` 需要处理的问题。没有黄色的“警告”：琥珀色在工作台里只表示写操作和确认（V6.2） |

`title` 给了就显示为加粗的第一行。

### V4.7 `detail` 明细卡（版本 2）

一个对象的字段名和值：结果里符合条件的**第一行**。用于“停留最久的那一辆”“这位司机的情况”。

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `result_id` | 是 | |
| `fields` | 否 | 显示哪些字段、按什么顺序，最多 12 个，不重复；不给则显示结果的前 12 个字段 |
| `where` | 否 | 见 V3.4。先筛选 |
| `sort_by`、`descending` | 否 | 再排序，取第一行；不给则取结果里原来的第一行 |

这一行的值在编排时由平台从结果里取出、随事件保存（超过 300 字的文本截断），并回给模型。符合条件的不止一行时界面注明共有几行；一行都没有时显示“没有符合条件的数据”。**规范里没有手写字段值的位置。**

### V4.8 `timeline` 时间线（版本 2）

结果里的行按时间排成一列事件。用于“最近发生了什么”“这辆车今天的经过”。

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `result_id` | 是 | |
| `time_field` | 是 | 时间字段（ISO 8601 文本，要求同 V3.6，否则 `FIELD_NOT_TIME`），按它排序 |
| `label_field` | 是 | 每条事件的标题取哪个字段 |
| `note_field` | 否 | 标题下面的补充说明取哪个字段 |
| `where` | 否 | 见 V3.4 |
| `descending` | 否 | 默认从早到晚；`true` 为从晚到早 |
| `limit` | 否 | 最多几条，1–50，默认 20 |

时间线和表格一样只保存引用（V3.5）。时间照结果里的写法显示“月-日”和“时:分”，不换算时区，日期只在换天时写一次。

## 5. 交互

- **V5.1 [校验]** `actions`：最多 4 个追问按钮，每个 `{label（1–16 字）, prompt（1–200 字）}`。点击等于替用户把 `prompt` 发出去，之后照常走识别、执行；涉及写操作时仍是预览 → 确认卡片 → 提交（ADR-0003）。**视图里没有直接写业务系统的入口，也不能调用工具。**
- **V5.2** 每个数据组件的右上角列出它绑定的 `result_id`，点击在“结果”页签打开原始数据。图表可以切换到表格查看全部数值（多系列时每个系列一列）。

## 6. 工作台的渲染约定

Agent 管不到、但接入方和用户会看到的固定画法（`web/src/components/view/`、`web/src/theme.ts`）：

- **V6.1 字段显示名**：表头、图例、图表说明里的字段名按清单 `fields` 换成显示名和单位（接入规则 R6.3），先取产生该结果的系统声明的。显示名在编排时写进事件，之后清单改了不影响已有的视图。
- **V6.2 颜色**：只有一个系列的图（`bar`、`line`、`distribution`）全部用主色，不按数值深浅变色。需要区分类别的地方（`share` 的各部分、`series_by` 的各系列、`map` 的 `color_by`）用数据分类色板 `DATA_PALETTE`：七个色相、固定顺序，类别名排序后依次取用（同一组类别在点位图、占比图、多系列图里颜色相同，也与车队地图台页面一致）；“其他”用中性灰。色板的顺序经过色觉障碍可分辨性校验，且不含琥珀色（琥珀色只表示写操作和确认）。类别不能只靠颜色区分：用到色板的组件都带图例或文字。文字一律用文字色。堆叠的段之间留 2px 底色，不描边。提示条的语气用图标加文字表达：`info` 主色、`success` 绿、`alert` 红，没有黄色。
- **V6.3 数值**：千分位，最多两位小数；指标卡里十万以上写成“12.3万”，完整数值在悬停提示里；没有值显示“—”。占比保留一位小数，不到 1% 写“<1%”。
- **V6.4 状态**：筛选后没有数据显示“没有符合条件的数据”；数据读不到显示原因和重试；不认识的组件类型（旧版工作台打开新版规范的事件）显示占位说明；单个组件出错不影响其他组件。
- **V6.5 页签**：收到 `view` 事件时工作区切到“视图”页签并选中这个视图；这一轮已经操作了系统页面时不切换，只在“视图”页签上亮提示点。窄屏下不自动弹出工作区。对话里显示视图卡片，点击打开。

## 7. 版本与兼容

- **V7.1** `view` 事件带 `spec_version`（当前为 2）。事件长期保存在对话里，渲染器必须一直能渲染旧版本的事件。
- **V7.3** 版本记录：**1**（2026-11-27）五种组件 `text`、`stat`、`chart`（`bar` / `line` / `share`）、`table`、`map`。**2**（2026-12-05，ADR-0015）新增组件 `callout`、`detail`、`timeline`；`chart` 新增 `kind: distribution` 和可选字段 `bucket`、`series_by`、`bin`；`stat` 的指标新增可选字段 `total`、`group_by` + `pick`。版本 1 的规范和事件在版本 2 里含义不变。
- **V7.2** 新增可选字段、放宽上限不升版本；新增组件类型、改变已有字段的含义或删除字段时版本加 1，并在本文件和 CHANGELOG 里写明。新增规则追加新编号。

## 8. 例子

```json
{
  "title": "挂车停留看板",
  "blocks": [
    {"type": "stat", "items": [
      {"label": "停留记录", "result_id": "res_1a2b3c4d", "op": "count", "unit": "条"},
      {"label": "涉及客户", "result_id": "res_1a2b3c4d", "op": "distinct", "field": "customer", "unit": "家"},
      {"label": "超过 4 小时", "result_id": "res_1a2b3c4d", "op": "count",
       "where": [{"field": "duration_min", "op": "gt", "value": 240}]}
    ]},
    {"type": "chart", "kind": "share", "title": "各客户停留时长构成", "width": "full",
     "result_id": "res_1a2b3c4d", "group_by": "customer", "value": {"op": "sum", "field": "duration_min"}},
    {"type": "chart", "kind": "bar", "title": "各客户停留数", "result_id": "res_1a2b3c4d", "group_by": "customer"},
    {"type": "map", "title": "停留位置", "result_id": "res_1a2b3c4d", "color_by": "customer"},
    {"type": "table", "title": "停留明细", "result_id": "res_1a2b3c4d",
     "columns": ["asset_id", "customer", "duration_min", "address"], "sort_by": "duration_min", "descending": true}
  ],
  "actions": [{"label": "叠加到车队地图", "prompt": "在地图上显示过去 24 小时停留超过 2 小时的挂车，按客户着色"}]
}
```

`canvas__compose` 成功后返回：

```json
{"ok": true, "summary": "已在工作台编排视图“挂车停留看板”（5 个组件）", "view_id": "view_b7fa0ec8",
 "data": {"view_id": "view_b7fa0ec8", "blocks": [
   {"type": "stat", "items": [{"label": "停留记录", "value": 34, "unit": "条"}, {"label": "涉及客户", "value": 6, "unit": "家"}, {"label": "超过 4 小时", "value": 22}]},
   {"type": "chart", "title": "各客户停留时长构成", "series": [{"label": "顺达快运", "value": 3070}, {"label": "华东冷链", "value": 2320}]},
   {"type": "chart", "title": "各客户停留数", "series": [{"label": "顺达快运", "value": 10}]},
   {"type": "map", "title": "停留位置", "points": 34},
   {"type": "table", "title": "停留明细", "rows": 34}]},
 "next_hints": ["答复里引用数字时以这里返回的为准", "要修改这个视图：带上 view_id=\"view_b7fa0ec8\" 和修改后的完整 blocks 重新调用 canvas__compose"]}
```

`data.blocks` 与规范里的 `blocks` 一一对应，是平台算出的数值：模型在答复里引用数字时以它为准，剧本模板可以按下标引用（如 `{board.data.blocks.0.items.1.value}`）。

版本 2 的组件和字段写法举例（接在上面的 `blocks` 里即可）：

```json
[
  {"type": "callout", "tone": "alert", "content": "有挂车停留超过 4 小时，先看右边停留最久的一辆。"},
  {"type": "stat", "items": [
    {"label": "超过 4 小时", "result_id": "res_1a2b3c4d", "op": "count",
     "where": [{"field": "duration_min", "op": "gt", "value": 240}], "total": {"op": "count"}},
    {"label": "停留最多的客户", "result_id": "res_1a2b3c4d", "op": "count", "group_by": "customer", "pick": "max", "unit": "条"}
  ]},
  {"type": "chart", "kind": "line", "title": "每小时新增停留", "result_id": "res_1a2b3c4d", "group_by": "started_at", "bucket": "hour"},
  {"type": "chart", "kind": "bar", "title": "各时段各客户", "result_id": "res_1a2b3c4d", "group_by": "started_at", "bucket": "hour_of_day", "series_by": "customer"},
  {"type": "chart", "kind": "distribution", "title": "停留时长分布", "result_id": "res_1a2b3c4d", "group_by": "duration_min", "bin": 60},
  {"type": "detail", "title": "停留最久的一辆", "result_id": "res_1a2b3c4d",
   "fields": ["asset_id", "customer", "duration_min", "address"], "sort_by": "duration_min", "descending": true},
  {"type": "timeline", "title": "最近开始的停留", "result_id": "res_1a2b3c4d",
   "time_field": "started_at", "label_field": "asset_id", "note_field": "address", "descending": true, "limit": 8}
]
```

对应的 `data.blocks`：占比指标带 `total` 和 `ratio`（0–1），分组后取最大 / 最小的指标带 `group`（取到的是哪一组）；多系列图表的每个点带 `parts`，与 `series_names` 一一对应；明细卡是 `{matched, values: {字段: 值}}`；时间线是 `{rows, matched}`。

写错时的错误信封（模型据此修正后重试）：

```json
{"ok": false, "error_code": "FIELD_NOT_FOUND",
 "message": "blocks[4]（table）：结果 res_1a2b3c4d 没有字段 trailer_no（V3.2）",
 "fix_hint": "可用字段：asset_id, customer, started_at, duration_min, address, lng, lat", "retryable": false}
```

| 错误码 | 含义 |
| --- | --- |
| `INVALID_VIEW` | 结构不符合规范（提示里带规则编号） |
| `FIELD_NOT_FOUND` / `FIELD_NOT_NUMERIC` | 字段不在结果里 / 没有数值可做 `sum` 等、不能看分布（V3.2、V3.3、V4.3） |
| `FIELD_NOT_TIME` | 时间分桶、时间线用的字段读不出时间（V3.6、V4.8） |
| `TOO_MANY_BUCKETS` | 时间桶或分布的区间超过 60 个（V3.6、V4.3） |
| `RESULT_NOT_FOUND` / `RESULT_FORBIDDEN` / `RESULT_EXPIRED` | 结果不存在 / 不属于当前用户 / 已过期（V3.1） |
| `RESULT_NOT_SPATIAL` | 点位图绑定的结果不含坐标（V4.5） |
| `VIEW_TOO_LARGE` | 超过 64 KB（V1.4） |
| `NO_WORKBENCH` | 当前通道没有工作台（如 `/mcp`）：规范和绑定都检查通过，但无处展示 |

## 9. 新增一种组件要改哪里

1. 本文件：第 4 节加一小节（新编号），必要时升 `spec_version`（V7.2）；
2. `agent/viewspec.py`：规范模型、给模型看的扁平 schema、`_eval_block` 里的求值、`catalog()`；涉及筛选、分组、分桶的计算放在 `agent/results.py`（只此一份）；
3. `web/src/api.ts` 的类型、`web/src/components/view/blocks.tsx`（图表在 `charts.tsx`）的渲染、`web/src/styles.css` 的样式；
4. `tests/test_viewspec.py`；重建 `web/dist`；CHANGELOG；V7.3 的版本记录。

先想清楚要不要加：每多一种组件，`canvas__compose` 的工具定义就长一截（每轮模型调用都带着），渲染器也多一份要长期兼容的画法。判断标准和已经评估过、暂不加入的组件见 ADR-0015。
