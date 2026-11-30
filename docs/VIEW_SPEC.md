# 视图规范 v1

Agent 编排工作台展示时遵守的固定规范：能用哪些组件、每个组件有哪些字段、数据怎么绑定、工作台怎么画。设计理由见 [ADR-0014](adr/0014-agent-composed-views.md)。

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
| 看板、汇总、对比、图表，或把几块内容放在一起看 | `canvas__compose`（本规范） | 工作区“视图”页签 |

这三档写在系统提示词的工作规则里；场景剧本里对应 `show` 步骤（前两种）和 `call: canvas__compose` 步骤（第三种）。

## 1. 视图

- **V1.1 [校验]** 一个视图 = `title`（1–40 字）+ `blocks`（1–12 个组件，按顺序从左到右、从上到下排）+ 可选的 `actions`（追问按钮，V5.1）。不认识的字段一律拒绝。
- **V1.2 [校验]** 组件的 `type` 只能来自目录：`text`、`stat`、`chart`、`table`、`map`。目录之外的展示（甘特图、流程图、自由排版）做不了；要加组件先改本规范。
- **V1.3 [校验]** `view_id` 可选，形如 `view_` 加 8 位十六进制（格式不对会被拒绝），应当是之前 `canvas__compose` 返回的值：传了表示**更新**这个视图（给出修改后的完整 `title` 和 `blocks`，整份替换），不传表示新建。平台不另存视图，视图就是对话里的 `view` 事件：同一个 `view_id` 以最后一份为准，“重新生成”撤掉事件后回到上一版；所以平台也不核对这个 ID 以前是否出现过，没出现过时等同于用它新建一个视图。
- **V1.4 [校验]** 整份视图（含平台算好的数据）序列化后不超过 64 KB。

## 2. 组件的公共字段与布局

- **V2.1 [校验]** `title` 可选，1–30 字，显示在组件左上角；不给时数据组件显示类型名（指标 / 图表 / 数据 / 点位）。
- **V2.2 [校验]** `width` 可选：`full`（整行）、`half`（半行）、`third`（三分之一行）。默认 `chart`、`map` 为 `half`，其余 `full`。工作台按 6 列栅格排，一行放不下就换行；工作区变窄时 `third` 先并成半行，再窄全部占满一行。Agent 不能指定像素、位置、高度。

## 3. 数据绑定

- **V3.1 [校验]** 数据组件（`stat`、`chart`、`table`、`map`）通过 `result_id` 绑定结果仓库里的结果（接入规则第 4 节），只写 `result_id` 和字段名。结果须属于当前用户、未过期。**规范里没有写数据行或数值的位置**：视图上的每个数字都由平台从结果算出，能追到一个 `result_id`。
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

- **V3.5** 指标和图表的数值在编排时由平台算好，随 `view` 事件保存；表格和点位图只保存引用，工作台打开时按同样的筛选条件读取结果（`GET /api/results/{id}?format=rows&where=…&sort_by=…&descending=…&limit=…`）。筛选和聚合只在服务端实现一份（`agent/results.py`）。结果过期（默认 24 小时，`AGENT_RESULT_TTL_S`）后，表格和点位图显示“数据读不到了”，指标和图表不受影响。

## 4. 组件目录

### V4.1 `text` 说明文字

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `content` | 是 | Markdown，1–800 字。写口径、结论、提醒；不渲染原始 HTML，不要把数据抄进来 |

### V4.2 `stat` 指标卡

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `items` | 是 | 1–6 个指标，每个 `{label, result_id, op, field?, where?, unit?}` |
| `items[].label` | 是 | 指标名，1–16 字 |
| `items[].unit` | 否 | 单位，不超过 8 字；不给时，`sum` / `avg` / `min` / `max` 取字段自带的单位（接入规则 R6.3） |

同一组指标可以绑定不同的结果（如“排班司机”来自排班系统，“停留记录”来自车队系统）。

### V4.3 `chart` 图表

规范按**用途**区分图表，画成什么形状由工作台决定：

| `kind` | 用途 | 工作台的画法 |
| --- | --- | --- |
| `bar` | 比较各类别 | 水平排序条，数值写在条的末端 |
| `line` | 随有序类别（日期、时段、档位）的变化 | 折线，悬停或用方向键逐点读数 |
| `share` | 占比（部分与整体）。用户说“饼图”“占比”“构成”时用它 | 分段条：各部分在同一条基线上，份额相近也比得出来；每段写占比，图例写名称和数值 |

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `kind` | 是 | 见上表 |
| `result_id`、`group_by` | 是 | 按哪个字段分组。字段值是列表时按元素分别计入，为空的归为“（空）” |
| `value` | 否 | `{op, field?}`，每组算什么，默认 `{op: count}`。`share` 只能是 `count` 或 `sum` |
| `where` | 否 | 见 V3.4 |
| `sort` | 否 | `value`（按数值从大到小）或 `label`（按类别名，类别都是数字时按数值）。默认 `bar`、`share` 为 `value`，`line` 为 `label` |
| `limit` | 否 | 最多几类：2–30，默认 12；`share` 最多 6，默认 6。超出的类别，`count` / `sum` 合并为“其他”，其余聚合省略并注明省略了几类 |
| `unit` | 否 | 数值单位，默认取字段自带的单位 |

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

## 5. 交互

- **V5.1 [校验]** `actions`：最多 4 个追问按钮，每个 `{label（1–16 字）, prompt（1–200 字）}`。点击等于替用户把 `prompt` 发出去，之后照常走识别、执行；涉及写操作时仍是预览 → 确认卡片 → 提交（ADR-0003）。**视图里没有直接写业务系统的入口，也不能调用工具。**
- **V5.2** 每个数据组件的右上角列出它绑定的 `result_id`，点击在“结果”页签打开原始数据。图表可以切换到表格查看全部数值。

## 6. 工作台的渲染约定

Agent 管不到、但接入方和用户会看到的固定画法（`web/src/components/view/`、`web/src/theme.ts`）：

- **V6.1 字段显示名**：表头、图例、图表说明里的字段名按清单 `fields` 换成显示名和单位（接入规则 R6.3），先取产生该结果的系统声明的。显示名在编排时写进事件，之后清单改了不影响已有的视图。
- **V6.2 颜色**：只有一个系列的图（`bar`、`line`）全部用主色，不按数值深浅变色。需要区分类别的地方（`share` 的各部分、`map` 的 `color_by`）用数据分类色板 `DATA_PALETTE`：七个色相、固定顺序，类别名排序后依次取用（同一组类别在点位图和占比图里颜色相同，也与车队地图台页面一致）；“其他”用中性灰。色板的顺序经过色觉障碍可分辨性校验，且不含琥珀色（琥珀色只表示写操作和确认）。类别不能只靠颜色区分：用到色板的组件都带图例或文字。文字一律用文字色。
- **V6.3 数值**：千分位，最多两位小数；指标卡里十万以上写成“12.3万”，完整数值在悬停提示里；没有值显示“—”。
- **V6.4 状态**：筛选后没有数据显示“没有符合条件的数据”；数据读不到显示原因和重试；不认识的组件类型（旧版工作台打开新版规范的事件）显示占位说明；单个组件出错不影响其他组件。
- **V6.5 页签**：收到 `view` 事件时工作区切到“视图”页签并选中这个视图；这一轮已经操作了系统页面时不切换，只在“视图”页签上亮提示点。窄屏下不自动弹出工作区。对话里显示视图卡片，点击打开。

## 7. 版本与兼容

- **V7.1** `view` 事件带 `spec_version`（当前为 1）。事件长期保存在对话里，渲染器必须一直能渲染旧版本的事件。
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

写错时的错误信封（模型据此修正后重试）：

```json
{"ok": false, "error_code": "FIELD_NOT_FOUND",
 "message": "blocks[4]（table）：结果 res_1a2b3c4d 没有字段 trailer_no（V3.2）",
 "fix_hint": "可用字段：asset_id, customer, started_at, duration_min, address, lng, lat", "retryable": false}
```

| 错误码 | 含义 |
| --- | --- |
| `INVALID_VIEW` | 结构不符合规范（提示里带规则编号） |
| `FIELD_NOT_FOUND` / `FIELD_NOT_NUMERIC` | 字段不在结果里 / 没有数值可做 `sum` 等（V3.2、V3.3） |
| `RESULT_NOT_FOUND` / `RESULT_FORBIDDEN` / `RESULT_EXPIRED` | 结果不存在 / 不属于当前用户 / 已过期（V3.1） |
| `RESULT_NOT_SPATIAL` | 点位图绑定的结果不含坐标（V4.5） |
| `VIEW_TOO_LARGE` | 超过 64 KB（V1.4） |
| `NO_WORKBENCH` | 当前通道没有工作台（如 `/mcp`）：规范和绑定都检查通过，但无处展示 |

## 9. 新增一种组件要改哪里

1. 本文件：第 4 节加一小节（新编号），必要时升 `spec_version`（V7.2）；
2. `agent/viewspec.py`：规范模型、给模型看的扁平 schema、`_eval_block` 里的求值、`catalog()`；
3. `web/src/api.ts` 的类型、`web/src/components/view/blocks.tsx` 的渲染、`web/src/styles.css` 的样式；
4. `tests/test_viewspec.py`；重建 `web/dist`；CHANGELOG。
