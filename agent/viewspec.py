"""视图规范：Agent 编排工作台展示时能用的全部组件和字段（docs/VIEW_SPEC.md，设计理由见 ADR-0014）。

分工：Agent 决定放什么、绑哪份数据、怎么排；长什么样由工作台的渲染器决定（web/src/components/view/）。
所以规范里只有内容和结构——没有颜色、字号、像素、HTML——也没有放数据行或数值的位置：
数据组件只写 result_id 和字段名，筛选和聚合由平台执行（results.py），数字不经过模型（V3.1）。

本模块按顺序包含：
1. 规范模型（pydantic，未知字段一律拒绝）；
2. 给模型看的参数 schema（扁平，不用 oneOf / $ref，各家 OpenAI 兼容接口都认）；
3. 解析与报错（提示带规则编号 V1.1…，与 docs/VIEW_SPEC.md 一一对应）；
4. 求值：把规范绑定到结果仓库，算出指标和图表，得到 `view` 事件的内容；
5. 还原：从 `view` 事件取回当初的规范（追问“把饼图换成柱状图”时给模型参考）；
6. 剧本里 `call: canvas__compose` 步骤的加载期检查（接入规则 R11.8）。
"""
from __future__ import annotations

import json
import re
import time
import uuid
from collections.abc import Callable
from datetime import timezone, tzinfo
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .contracts import ToolError
from .results import (
    AGG_OPS,
    BUCKET_LABELS,
    MAX_BUCKETS,
    PICK_OPS,
    SERIES_LIMIT,
    TIME_BUCKETS,
    WHERE_OPS,
    Result,
    ResultStore,
    aggregate,
    chart_data,
    field_names,
    filter_rows,
    group_pick,
    has_coords,
    has_numbers,
    has_times,
    is_spatial,
    require_fields,
    rows_of,
    sort_rows,
)

# 写进 view 事件；事件长期保存，渲染器要一直能渲染旧版本（V7.1）。
# 2：新增 callout、detail、timeline 三种组件（ADR-0015）；版本 1 的事件是版本 2 的子集，含义没有变。
VIEW_SPEC_VERSION = 2
VIEW_ID_RE = re.compile(r"^view_[0-9a-f]{8}$")
BLOCK_TYPES = ("text", "stat", "chart", "table", "map", "callout", "detail", "timeline")
CHART_KINDS = ("bar", "line", "share", "distribution")
CALLOUT_TONES = ("info", "success", "alert")  # 没有黄色警示：琥珀色在工作台里只表示写操作和确认（V6.2）
MAX_BLOCKS = 12
MAX_ACTIONS = 4
MAX_WHERE = 3
MAX_VIEW_BYTES = 64 * 1024  # 整份视图（含平台算好的数据）的大小上限（V1.4）
DEFAULT_CHART_LIMIT = 12
SHARE_LIMIT = 6  # 占比图最多几类：再多相邻的份额就分不清了，其余合并为“其他”
TABLE_COLUMNS = 12
TABLE_ROWS = 500
DETAIL_FIELDS = 12
DETAIL_TEXT = 300  # 明细卡里单个文本值的长度上限，超出的截断（完整内容在原始结果里）
TIMELINE_ROWS = 50
DEFAULT_TIMELINE_ROWS = 20
DEFAULT_WIDTH = {
    "text": "full", "stat": "full", "table": "full", "chart": "half", "map": "half",
    "callout": "full", "detail": "half", "timeline": "half",
}
PICK_LABELS = {"max": "最大", "min": "最小", "avg": "平均"}
OP_LABELS = {"count": "数量", "distinct": "去重数", "sum": "合计", "avg": "平均", "min": "最小", "max": "最大"}

AggOp = Literal["count", "distinct", "sum", "avg", "min", "max"]
WhereOp = Literal["eq", "ne", "gt", "gte", "lt", "lte", "in", "contains"]
Width = Literal["full", "half", "third"]
Bucket = Literal["hour", "day", "week", "month", "hour_of_day", "weekday"]
Pick = Literal["max", "min", "avg"]
assert set(AggOp.__args__) == set(AGG_OPS) and set(WhereOp.__args__) == set(WHERE_OPS)  # type: ignore[attr-defined]
assert set(Bucket.__args__) == set(TIME_BUCKETS) and set(Pick.__args__) == set(PICK_OPS)  # type: ignore[attr-defined]

# 字段显示名的查询函数：给出系统名（可空），返回 字段名 → {label, unit?}（网关的 field_labels，接入规则 R6.3）
Labels = Callable[[str | None], dict[str, dict[str, Any]]]


# ---------------------------------------------------------------- 1. 规范模型


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Condition(_Strict):
    """筛选条件（V3.4）。多个条件是“并且”。"""

    field: str = Field(min_length=1, max_length=60)
    op: WhereOp
    value: Any

    @model_validator(mode="after")
    def _check(self) -> Condition:
        if self.op == "in":
            if not isinstance(self.value, list) or not 1 <= len(self.value) <= 50:
                raise ValueError("op 为 in 时 value 须是 1–50 项的列表（V3.4）")
        elif isinstance(self.value, (list, dict)) or self.value is None:
            raise ValueError(f"op 为 {self.op} 时 value 须是一个文本或数字（V3.4）")
        return self


Where = Annotated[list[Condition], Field(max_length=MAX_WHERE)]


class Metric(_Strict):
    """聚合（V3.3）：count 可以不给字段，其余必须给。"""

    op: AggOp = "count"
    field: str | None = Field(default=None, min_length=1, max_length=60)

    @model_validator(mode="after")
    def _check(self) -> Metric:
        if self.op != "count" and not self.field:
            raise ValueError(f"op 为 {self.op} 时须给出 field（V3.3）")
        return self


class _Block(_Strict):
    title: str | None = Field(default=None, min_length=1, max_length=30)
    width: Width | None = None  # 不给时按组件类型取默认（V2.2）


class TextBlock(_Block):
    type: Literal["text"]
    content: str = Field(min_length=1, max_length=800)


class Total(Metric):
    """占比型指标的分母（V4.2）：与分子同一个结果，自己的聚合和筛选。"""

    where: Where = Field(default_factory=list)


class StatItem(Metric):
    label: str = Field(min_length=1, max_length=16)
    result_id: str = Field(min_length=1, max_length=40)
    where: Where = Field(default_factory=list)
    unit: str | None = Field(default=None, max_length=8)
    total: Total | None = None  # 给出时显示“数值 / 总数”和占比（完成率、超时率）
    group_by: str | None = Field(default=None, min_length=1, max_length=60)  # 与 pick 一起：分组后再聚合
    pick: Pick | None = None

    @model_validator(mode="after")
    def _check_shape(self) -> StatItem:
        if (self.group_by is None) != (self.pick is None):
            raise ValueError("group_by 和 pick 要一起给：先按 group_by 分组、每组按 op 计算，再取 pick（max / min / avg）（V4.2）")
        if self.total is not None and self.group_by is not None:
            raise ValueError("total（占比）和 group_by + pick（分组后再聚合）不能用在同一个指标上，拆成两个指标（V4.2）")
        return self


class StatBlock(_Block):
    type: Literal["stat"]
    items: list[StatItem] = Field(min_length=1, max_length=6)


class ChartBlock(_Block):
    type: Literal["chart"]
    kind: Literal["bar", "line", "share", "distribution"]
    result_id: str = Field(min_length=1, max_length=40)
    group_by: str = Field(min_length=1, max_length=60)
    value: Metric = Field(default_factory=Metric)
    where: Where = Field(default_factory=list)
    sort: Literal["value", "label"] | None = None  # 默认：bar / share 按数值从大到小，line 按类别
    limit: int | None = Field(default=None, ge=2, le=30)
    unit: str | None = Field(default=None, max_length=8)
    bucket: Bucket | None = None  # group_by 是时间字段时按它分桶（V3.6）
    series_by: str | None = Field(default=None, min_length=1, max_length=60)  # 第二个分组字段：多系列（V4.3）
    bin: float | None = Field(default=None, gt=0)  # distribution 的区间宽度，不给则平台取整

    @model_validator(mode="after")
    def _check(self) -> ChartBlock:
        if self.kind == "share" and self.value.op not in ("count", "sum"):
            raise ValueError("share 表示各部分占整体的比例，value.op 只能是 count 或 sum；比较平均值、最大值请用 bar（V4.3）")
        if self.kind == "share" and self.limit and self.limit > SHARE_LIMIT:
            raise ValueError(f"share 最多 {SHARE_LIMIT} 类，limit 不能超过 {SHARE_LIMIT}；类别多请用 bar（V4.3）")
        if self.kind == "distribution" and (self.value.op != "count" or self.value.field):
            raise ValueError("distribution 看的是 group_by 这个数值字段落在各区间的行数，不要给 value；要比较各类别的数值请用 bar（V4.3）")
        if self.bin is not None and self.kind != "distribution":
            raise ValueError("bin 只用于 distribution；按时间分桶请用 bucket（V4.3）")
        if self.kind in ("share", "distribution") and (self.bucket or self.series_by):
            raise ValueError(f"{self.kind} 不支持 bucket 和 series_by；随时间的变化用 line，多系列用 bar 或 line（V4.3）")
        if self.series_by is not None:
            if self.series_by == self.group_by:
                raise ValueError("series_by 不能和 group_by 是同一个字段（V4.3）")
            if self.kind == "bar" and self.value.op not in ("count", "sum"):
                raise ValueError("bar 的多系列画成堆叠条，value.op 只能是 count 或 sum；比较各系列的平均值、最大值请用 line（V4.3）")
        return self


class TableBlock(_Block):
    type: Literal["table"]
    result_id: str = Field(min_length=1, max_length=40)
    columns: list[Annotated[str, Field(min_length=1, max_length=60)]] = Field(default_factory=list, max_length=TABLE_COLUMNS)
    where: Where = Field(default_factory=list)
    sort_by: str | None = Field(default=None, min_length=1, max_length=60)
    descending: bool = False
    limit: int | None = Field(default=None, ge=1, le=TABLE_ROWS)

    @model_validator(mode="after")
    def _check(self) -> TableBlock:
        if len(set(self.columns)) != len(self.columns):
            raise ValueError("columns 里有重复的字段（V4.4）")
        return self


class MapBlock(_Block):
    type: Literal["map"]
    result_id: str = Field(min_length=1, max_length=40)
    color_by: str | None = Field(default=None, min_length=1, max_length=60)
    where: Where = Field(default_factory=list)


class CalloutBlock(_Block):
    """提示条（V4.6）：一句需要用户先看到的结论或提醒。只有文字，没有数据绑定。"""

    type: Literal["callout"]
    content: str = Field(min_length=1, max_length=200)
    tone: Literal["info", "success", "alert"] = "info"


class DetailBlock(_Block):
    """明细卡（V4.7）：一个对象的字段名和值——结果里符合条件的第一行。"""

    type: Literal["detail"]
    result_id: str = Field(min_length=1, max_length=40)
    fields: list[Annotated[str, Field(min_length=1, max_length=60)]] = Field(default_factory=list, max_length=DETAIL_FIELDS)
    where: Where = Field(default_factory=list)
    sort_by: str | None = Field(default=None, min_length=1, max_length=60)
    descending: bool = False

    @model_validator(mode="after")
    def _check(self) -> DetailBlock:
        if len(set(self.fields)) != len(self.fields):
            raise ValueError("fields 里有重复的字段（V4.7）")
        return self


class TimelineBlock(_Block):
    """时间线（V4.8）：结果里的行按时间字段排成一列事件。"""

    type: Literal["timeline"]
    result_id: str = Field(min_length=1, max_length=40)
    time_field: str = Field(min_length=1, max_length=60)
    label_field: str = Field(min_length=1, max_length=60)
    note_field: str | None = Field(default=None, min_length=1, max_length=60)
    where: Where = Field(default_factory=list)
    descending: bool = False  # 默认从早到晚
    limit: int | None = Field(default=None, ge=1, le=TIMELINE_ROWS)


Block = Annotated[
    TextBlock | StatBlock | ChartBlock | TableBlock | MapBlock | CalloutBlock | DetailBlock | TimelineBlock,
    Field(discriminator="type"),
]


class Action(_Strict):
    """追问按钮（V5.1）：点击等于替用户把 prompt 发出去，之后照常走运行和确认。"""

    label: str = Field(min_length=1, max_length=16)
    prompt: str = Field(min_length=1, max_length=200)


class ViewSpec(_Strict):
    title: str = Field(min_length=1, max_length=40)
    blocks: list[Block] = Field(min_length=1, max_length=MAX_BLOCKS)
    actions: list[Action] = Field(default_factory=list, max_length=MAX_ACTIONS)
    view_id: str | None = None  # 给出时表示更新这个视图（V1.3）

    @model_validator(mode="after")
    def _check(self) -> ViewSpec:
        if self.view_id is not None and not VIEW_ID_RE.match(self.view_id):
            raise ValueError("view_id 须是之前 canvas__compose 返回的 view_id；新建视图时不要传（V1.3）")
        return self


# ---------------------------------------------------------------- 2. 给模型看的参数 schema

_WHERE_SCHEMA = {
    "type": "array",
    "maxItems": MAX_WHERE,
    "description": "筛选，最多 3 个条件，同时满足。如 [{\"field\": \"customer\", \"op\": \"eq\", \"value\": \"华东冷链\"}]",
    "items": {
        "type": "object",
        "properties": {
            "field": {"type": "string"},
            "op": {"type": "string", "enum": list(WHERE_OPS)},
            "value": {"description": "文本或数字；op 为 in 时是列表"},
        },
        "required": ["field", "op", "value"],
    },
}
_OP_SCHEMA = {"type": "string", "enum": list(AGG_OPS), "description": "count 行数、distinct 去重个数、sum、avg、min、max"}

# 扁平写法：组件是一个带 type 的对象，各类型的字段都列为可选，由下面的 pydantic 模型按类型严格校验。
# 不用 oneOf / $ref——不少 OpenAI 兼容接口对它们支持不完整。
COMPOSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "maxLength": 40, "description": "视图标题"},
        "blocks": {
            "type": "array",
            "minItems": 1,
            "maxItems": MAX_BLOCKS,
            "description": (
                "组件，按顺序从左到右、从上到下排列。各类型的字段——"
                "text: content；"
                "callout: content, tone?；"
                "stat: items[{label, result_id, op, field?, where?, unit?, total?, group_by?+pick?}]（1–6 个指标）；"
                "chart: kind, result_id, group_by, value{op, field?}, where?, bucket?, series_by?, sort?, limit?, unit?, bin?；"
                "table: result_id, columns?, where?, sort_by?, descending?, limit?；"
                "map: result_id（须含坐标）, color_by?, where?；"
                "detail: result_id, fields?, where?, sort_by?, descending?；"
                "timeline: result_id, time_field, label_field, note_field?, where?, descending?, limit?"
            ),
            "items": {
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": list(BLOCK_TYPES),
                        "description": (
                            "text 说明文字 / stat 指标卡 / chart 图表 / table 表格 / map 点位图 / "
                            "callout 提示条（一句要先看到的结论或提醒）/ detail 明细卡（一个对象的各个字段）/ timeline 时间线（按时间排的事件）"
                        ),
                    },
                    "title": {"type": "string", "maxLength": 30, "description": "组件标题，可选"},
                    "width": {
                        "type": "string",
                        "enum": ["full", "half", "third"],
                        "description": "占一行的全部 / 一半 / 三分之一；默认 chart、map、detail、timeline 为 half，其余 full",
                    },
                    "content": {"type": "string", "maxLength": 800, "description": "text：Markdown 文字；callout：一句话，最多 200 字。只写说明和结论，不要抄数据"},
                    "tone": {"type": "string", "enum": list(CALLOUT_TONES), "description": "callout：info 说明（默认）/ success 正常、达标 / alert 需要处理的问题"},
                    "items": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 6,
                        "description": "stat：每项一个指标，数值由平台按 op 计算",
                        "items": {
                            "type": "object",
                            "properties": {
                                "label": {"type": "string", "maxLength": 16, "description": "指标名，如“停留挂车”"},
                                "result_id": {"type": "string"},
                                "op": _OP_SCHEMA,
                                "field": {"type": "string", "description": "对哪个字段计算；count 可不给"},
                                "where": _WHERE_SCHEMA,
                                "unit": {"type": "string", "maxLength": 8, "description": "单位，如 人、分钟；不给时取字段自带的单位"},
                                "total": {
                                    "type": "object",
                                    "description": "占比型指标的分母（同一个结果），给出后显示“数值 / 总数”和百分比。如超时率：op=count + where 超时条件，total={\"op\": \"count\"}",
                                    "properties": {"op": _OP_SCHEMA, "field": {"type": "string"}, "where": _WHERE_SCHEMA},
                                    "required": ["op"],
                                },
                                "group_by": {"type": "string", "description": "与 pick 一起给：先按这个字段分组、每组按 op 计算，再取 pick。如“最大的一组有多少人”：op=count, group_by=group, pick=max"},
                                "pick": {"type": "string", "enum": list(PICK_OPS), "description": "各组之间取最大 / 最小 / 平均"},
                            },
                            "required": ["label", "result_id", "op"],
                        },
                    },
                    "kind": {
                        "type": "string",
                        "enum": list(CHART_KINDS),
                        "description": (
                            "chart：bar 比较各类别；line 看随有序类别（如日期、时段）的变化；"
                            "share 看占比——用户说“饼图”“占比”“构成”时用它，只能 count / sum，最多 6 类，画成分段条；"
                            "distribution 看一个数值字段的分布（直方图）：group_by 填这个数值字段，不给 value"
                        ),
                    },
                    "result_id": {"type": "string", "description": "chart / table / map / detail / timeline 绑定的结果"},
                    "group_by": {"type": "string", "description": "chart：按哪个字段分组（横轴 / 扇区）；字段值是列表时按元素分别计入"},
                    "bucket": {
                        "type": "string",
                        "enum": list(TIME_BUCKETS),
                        "description": "chart（bar / line）：group_by 是时间字段时按它分桶。“按小时 / 按天统计”用 hour / day / week / month；看一天里哪个时段多用 hour_of_day，看星期几用 weekday。最多 60 个桶",
                    },
                    "series_by": {"type": "string", "description": "chart（bar / line）：再按这个字段分成多个系列（最多 6 个）。bar 画成堆叠条（只能 count / sum），line 画成多条线"},
                    "bin": {"type": "number", "description": "chart（distribution）：区间宽度，可选；不给则平台取整"},
                    "value": {
                        "type": "object",
                        "description": "chart：每组算什么，默认 {\"op\": \"count\"}",
                        "properties": {"op": _OP_SCHEMA, "field": {"type": "string"}},
                        "required": ["op"],
                    },
                    "where": _WHERE_SCHEMA,
                    "sort": {"type": "string", "enum": ["value", "label"], "description": "chart：按数值从大到小，或按类别名；默认 bar / share 按数值，line 按类别名"},
                    "limit": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": TABLE_ROWS,
                        "description": "chart：最多几类（2–30，默认 12，超出的合并为“其他”；给了 bucket 或 distribution 时不起作用）；table：最多几行（1–500）；timeline：最多几条（1–50，默认 20）",
                    },
                    "unit": {"type": "string", "maxLength": 8, "description": "chart：数值单位，可选"},
                    "columns": {"type": "array", "maxItems": TABLE_COLUMNS, "items": {"type": "string"}, "description": "table：显示哪些字段、按什么顺序；不给则显示前 12 个字段"},
                    "sort_by": {"type": "string", "description": "table：按哪个字段排序；detail：取排序后的第一行"},
                    "descending": {"type": "boolean", "description": "table / detail：是否从大到小；timeline：是否从晚到早（默认从早到晚）"},
                    "color_by": {"type": "string", "description": "map：按该字段分类着色，如 group、customer"},
                    "fields": {
                        "type": "array",
                        "maxItems": DETAIL_FIELDS,
                        "items": {"type": "string"},
                        "description": "detail：显示哪些字段、按什么顺序；不给则显示前 12 个字段。显示的是 where / sort_by 之后的第一行",
                    },
                    "time_field": {"type": "string", "description": "timeline：时间字段（ISO 8601 文本），按它排序"},
                    "label_field": {"type": "string", "description": "timeline：每条事件显示哪个字段作标题，如 asset_id、name"},
                    "note_field": {"type": "string", "description": "timeline：标题下面的补充字段，可选，如 address"},
                },
                "required": ["type"],
            },
        },
        "actions": {
            "type": "array",
            "maxItems": MAX_ACTIONS,
            "description": "追问按钮，可选：用户点击后等于替他把 prompt 发出去（写操作仍会先预览、再请他确认）",
            "items": {
                "type": "object",
                "properties": {"label": {"type": "string", "maxLength": 16}, "prompt": {"type": "string", "maxLength": 200}},
                "required": ["label", "prompt"],
            },
        },
        "view_id": {"type": "string", "description": "要修改已有视图时传它的 view_id，并给出修改后的完整 title 和 blocks；新建时不要传"},
    },
    "required": ["title", "blocks"],
}

COMPOSE_EXAMPLE = {
    "title": "挂车停留看板",
    "blocks": [
        {
            "type": "stat",
            "items": [
                {"label": "停留记录", "result_id": "res_1a2b3c4d", "op": "count", "unit": "条"},
                {"label": "最长停留", "result_id": "res_1a2b3c4d", "op": "max", "field": "duration_min"},
            ],
        },
        {"type": "chart", "kind": "bar", "title": "各客户停留数", "result_id": "res_1a2b3c4d", "group_by": "customer", "value": {"op": "count"}},
        {"type": "chart", "kind": "line", "title": "每小时新增停留", "result_id": "res_1a2b3c4d", "group_by": "started_at", "bucket": "hour"},
        {"type": "map", "title": "停留位置", "result_id": "res_1a2b3c4d", "color_by": "customer"},
        {"type": "table", "result_id": "res_1a2b3c4d", "columns": ["asset_id", "customer", "duration_min"], "sort_by": "duration_min", "descending": True},
    ],
}


def catalog() -> dict[str, Any]:
    """机器可读的规范（GET /api/view-spec）：版本、组件目录、上限、参数 schema。"""
    return {
        "version": VIEW_SPEC_VERSION,
        "blocks": [
            {"type": "text", "title": "说明文字", "data": False, "default_width": DEFAULT_WIDTH["text"]},
            {"type": "stat", "title": "指标卡", "data": True, "default_width": DEFAULT_WIDTH["stat"]},
            {"type": "chart", "title": "图表", "data": True, "default_width": DEFAULT_WIDTH["chart"], "kinds": list(CHART_KINDS)},
            {"type": "table", "title": "表格", "data": True, "default_width": DEFAULT_WIDTH["table"]},
            {"type": "map", "title": "点位图", "data": True, "default_width": DEFAULT_WIDTH["map"]},
            {"type": "callout", "title": "提示条", "data": False, "default_width": DEFAULT_WIDTH["callout"], "tones": list(CALLOUT_TONES)},
            {"type": "detail", "title": "明细卡", "data": True, "default_width": DEFAULT_WIDTH["detail"]},
            {"type": "timeline", "title": "时间线", "data": True, "default_width": DEFAULT_WIDTH["timeline"]},
        ],
        "aggregations": dict(OP_LABELS),
        "where_ops": list(WHERE_OPS),
        "time_buckets": dict(BUCKET_LABELS),
        "picks": dict(PICK_LABELS),
        "limits": {
            "blocks": MAX_BLOCKS, "actions": MAX_ACTIONS, "where": MAX_WHERE, "stat_items": 6,
            "chart_categories": 30, "share_categories": SHARE_LIMIT, "chart_buckets": MAX_BUCKETS, "chart_series": SERIES_LIMIT,
            "table_columns": TABLE_COLUMNS, "table_rows": TABLE_ROWS, "detail_fields": DETAIL_FIELDS, "timeline_rows": TIMELINE_ROWS,
            "view_bytes": MAX_VIEW_BYTES,
        },
        "schema": COMPOSE_SCHEMA,
        "example": COMPOSE_EXAMPLE,
    }


# ---------------------------------------------------------------- 3. 解析与报错

_BLOCK_RULE = {
    "text": "V4.1", "stat": "V4.2", "chart": "V4.3", "table": "V4.4", "map": "V4.5",
    "callout": "V4.6", "detail": "V4.7", "timeline": "V4.8",
}
_TYPE_NAMES = {
    "string_type": "文本", "int_type": "整数", "int_parsing": "整数", "bool_type": "true / false", "bool_parsing": "true / false",
    "list_type": "列表", "dict_type": "对象", "model_type": "对象", "model_attributes_type": "对象",
    "float_type": "数字", "float_parsing": "数字",
}


def _rule(loc: tuple[Any, ...]) -> str:
    names = [x for x in loc if isinstance(x, str)]
    if "where" in names:
        return "V3.4"
    if names[:1] == ["actions"]:
        return "V5.1"
    if names[:1] == ["view_id"]:
        return "V1.3"
    if names[:1] == ["blocks"] and len(names) >= 2:
        if names[-1] == "title":
            return "V2.1"
        if names[-1] == "width":
            return "V2.2"
        if names[-1] == "bucket":
            return "V3.6"
        if names[-1] in ("op", "field") or (names[1] == "chart" and "value" in names[2:]):  # 聚合：指标项、图表的 value
            return "V3.3"
        return _BLOCK_RULE.get(names[1], "V1.2")
    return "V1.1"


def _path(loc: tuple[Any, ...]) -> str:
    """把 pydantic 的位置写成模型看得懂的路径：blocks[1]（chart）.value.op"""
    out = ""
    parts = list(loc)
    i = 0
    while i < len(parts):
        part = parts[i]
        if isinstance(part, int):
            out += f"[{part}]"
            # 组件的类型标签紧跟在下标后面（判别联合），写成括号说明，不算路径的一段
            if i + 1 < len(parts) and parts[i + 1] in BLOCK_TYPES and out.startswith("blocks[") and out.count("[") == 1:
                out += f"（{parts[i + 1]}）"
                i += 1
        else:
            out += ("." if out else "") + str(part)
        i += 1
    return out


def explain(e: ValidationError, limit: int = 4, prefix: tuple[Any, ...] = ()) -> list[str]:
    """把校验错误写成一句句中文提示，带规则编号。只取前几条：模型一次改不了太多。

    prefix：被校验的只是规范的一部分时（如行查询接口单独校验 where），它在整份规范里的位置。
    """
    out = []
    for err in e.errors()[:limit]:
        loc, kind, ctx = (*prefix, *err["loc"]), err["type"], err.get("ctx") or {}
        path = _path(loc)
        name = path or "参数"
        if kind == "missing":
            text = f"缺少 {name}"
        elif kind == "extra_forbidden":
            text = f"不认识的字段 {name}"
        elif kind in ("union_tag_invalid", "union_tag_not_found"):  # 组件的 type 不在目录里 / 没写
            what = "缺少 type" if kind == "union_tag_not_found" else f"type 只能是 {'、'.join(BLOCK_TYPES)}"
            out.append(f"{name} {what}（V1.2）")
            continue
        elif kind == "literal_error":
            text = f"{name} 只能是 {str(ctx.get('expected', '')).replace(' or ', '、').replace(', ', '、')}"
        elif kind == "string_too_long":
            text = f"{name} 不能超过 {ctx.get('max_length')} 个字"
        elif kind == "string_too_short":
            text = f"{name} 不能为空"
        elif kind == "too_long":
            text = f"{name} 最多 {ctx.get('max_length')} 项"
        elif kind == "too_short":
            text = f"{name} 至少 {ctx.get('min_length')} 项"
        elif kind in ("greater_than_equal", "less_than_equal"):
            text = f"{name} 须{'不小于' if kind.startswith('greater') else '不大于'} {ctx.get('ge', ctx.get('le'))}"
        elif kind == "greater_than":
            text = f"{name} 须大于 {ctx.get('gt')}"
        elif kind in _TYPE_NAMES:
            text = f"{name} 应为{_TYPE_NAMES[kind]}"
        elif kind == "value_error":
            msg = str(err["msg"]).removeprefix("Value error, ")
            out.append(f"{name}：{msg}" if path else msg)  # 自己抛的提示已带规则编号
            continue
        else:
            text = f"{name}：{err['msg']}"
        out.append(f"{text}（{_rule(loc)}）")
    more = len(e.errors()) - limit
    if more > 0:
        out.append(f"另有 {more} 处问题")
    return out


def parse(args: dict[str, Any]) -> ViewSpec:
    try:
        return ViewSpec.model_validate(args)
    except ValidationError as e:
        raise ToolError(
            "INVALID_VIEW",
            "视图不符合规范：" + "；".join(explain(e)),
            f"对照 canvas__compose 的参数说明修正后重试：组件只能是 {'、'.join(BLOCK_TYPES)}，数据组件只写 result_id 和字段名",
        ) from None


# ---------------------------------------------------------------- 4. 求值


def _system_of(res: Result) -> str | None:
    """结果来自哪个系统：字段显示名先按它的清单取（R6.3）。"""
    return str(res.source.get("tool") or "").partition("__")[0] or None


def _label(meta: dict[str, dict[str, Any]], name: str) -> str:
    return str((meta.get(name) or {}).get("label") or name)


def _unit(meta: dict[str, dict[str, Any]], name: str | None) -> str | None:
    return (meta.get(name or "") or {}).get("unit")


class _Binder:
    """一次编排里的结果读取：同一个 result_id 只取一次、只转换一次行。"""

    def __init__(self, store: ResultStore, owner: str, labels: Labels, tz: tzinfo):
        self.store, self.owner, self.labels, self.tz = store, owner, labels, tz
        self._cache: dict[str, tuple[Result, list[dict[str, Any]], dict[str, dict[str, Any]]]] = {}

    def get(self, result_id: str) -> tuple[Result, list[dict[str, Any]], dict[str, dict[str, Any]]]:
        if result_id not in self._cache:
            res = self.store.get(result_id, owner=self.owner)  # 不存在 / 无权 / 过期 → ToolError，带修正提示
            self._cache[result_id] = (res, rows_of(res), self.labels(_system_of(res)))
        return self._cache[result_id]

    def rows(self, result_id: str, where: list[Condition], fields: list[str | None]) -> tuple[Result, list[dict[str, Any]], dict[str, dict[str, Any]]]:
        res, rows, meta = self.get(result_id)
        require_fields(res, rows, [*fields, *(c.field for c in where)])
        return res, filter_rows(rows, [c.model_dump() for c in where]), meta

    def numeric(self, result_id: str, metric: Metric) -> None:
        """sum / avg / min / max 要求字段里有数值（V3.3）：按整个结果判断，不受筛选影响。"""
        res, rows, _ = self.get(result_id)
        if metric.op in ("sum", "avg", "min", "max") and metric.field and not has_numbers(rows, metric.field):
            raise ToolError(
                "FIELD_NOT_NUMERIC",
                f"结果 {res.id} 的字段 {metric.field} 没有数值，不能做 {metric.op}（V3.3）",
                "改用 count 或 distinct，或换一个数值字段",
            )

    def timed(self, result_id: str, field: str, rule: str) -> None:
        """时间分桶、时间线要求字段里有读得出来的时间（ISO 8601 文本）：按整个结果判断，不受筛选影响。"""
        res, rows, _ = self.get(result_id)
        if not has_times(rows, field, self.tz):
            raise ToolError(
                "FIELD_NOT_TIME",
                f"结果 {res.id} 的字段 {field} 不是时间（需要 ISO 8601 文本，如 2026-12-05T08:30:00+08:00）（{rule}）",
                "换成时间字段；不是时间的字段直接用 group_by 分组，不要给 bucket",
            )


def _prune(value: Any) -> Any:
    """去掉没填的可选项（空列表、不排序时的 descending），事件里只留有内容的字段。"""
    if isinstance(value, dict):
        return {k: _prune(v) for k, v in value.items() if v != [] and not (k == "descending" and v is False)}
    if isinstance(value, list):
        return [_prune(v) for v in value]
    return value


def _clip(value: Any) -> Any:
    """明细卡里的值：过长的文本截断，其余照原样（列表、数字、布尔）。"""
    if isinstance(value, str) and len(value) > DETAIL_TEXT:
        return value[:DETAIL_TEXT] + "…"
    return value


def _spec_of_block(block: Any) -> dict[str, Any]:
    """组件在事件里的规范部分：模型给的字段原样保留（op 等默认值也写明），宽度补成实际取值。"""
    spec = _prune(block.model_dump(exclude_none=True))
    spec["width"] = block.width or DEFAULT_WIDTH[block.type]
    return spec


def _eval_block(block: Any, bind: _Binder) -> tuple[dict[str, Any], dict[str, Any]]:
    """返回（事件里的组件：规范字段 + data，给模型看的简报）。简报与组件一一对应，剧本模板可以按下标引用。"""
    out = _spec_of_block(block)
    brief: dict[str, Any] = {"type": block.type, **({"title": block.title} if block.title else {})}
    if isinstance(block, StatBlock):
        items = []
        for it in block.items:
            _, rows, meta = bind.rows(it.result_id, it.where, [it.field, it.group_by])
            bind.numeric(it.result_id, it)
            unit = it.unit or (_unit(meta, it.field) if it.op in ("sum", "avg", "min", "max") else None)
            computed: dict[str, Any] = {}
            if it.group_by and it.pick:  # 分组后再聚合：最大的一组有多少、平均每组多少
                computed["value"], group = group_pick(rows, it.group_by, it.op, it.field, it.pick)
                if group is not None:
                    computed["group"] = group
            else:
                computed["value"] = aggregate(rows, it.op, it.field)
            if unit:
                computed["unit"] = unit
            if it.total is not None:  # 占比：分母与分子来自同一个结果，各自筛选
                _, base, _ = bind.rows(it.result_id, it.total.where, [it.total.field])
                bind.numeric(it.result_id, it.total)
                total = aggregate(base, it.total.op, it.total.field)
                computed["total"] = total
                computed["ratio"] = round(computed["value"] / total, 4) if total and computed["value"] is not None else None
            items.append(computed)
        out["data"] = {"items": items}
        brief["items"] = [{"label": it.label, **computed} for it, computed in zip(block.items, items, strict=True)]
    elif isinstance(block, ChartBlock):
        _, rows, meta = bind.rows(block.result_id, block.where, [block.group_by, block.value.field, block.series_by])
        bind.numeric(block.result_id, block.value)
        if block.bucket:
            bind.timed(block.result_id, block.group_by, "V3.6")
        if block.kind == "distribution" and not has_numbers(bind.get(block.result_id)[1], block.group_by):
            raise ToolError(
                "FIELD_NOT_NUMERIC",
                f"结果 {block.result_id} 的字段 {block.group_by} 没有数值，不能看分布（V4.3）",
                "distribution 的 group_by 要填数值字段；按类别比较数量请用 bar",
            )
        computed = chart_data(
            rows,
            block.group_by,
            block.value.op,
            block.value.field,
            sort=block.sort or ("label" if block.kind == "line" else "value"),
            limit=block.limit or (SHARE_LIMIT if block.kind == "share" else DEFAULT_CHART_LIMIT),
            bucket=block.bucket,
            bins=block.kind == "distribution",
            bin_width=block.bin,
            series_by=block.series_by,
            tz=bind.tz,
        )
        field = block.value.field
        measure = OP_LABELS["count"] if block.value.op == "count" else f"{_label(meta, field or '')}{OP_LABELS[block.value.op]}"
        # 分布图的横轴是数值字段本身，单位跟着它；其余图表的单位跟着被统计的字段
        unit = block.unit or (_unit(meta, field) if block.value.op in ("sum", "avg", "min", "max") else None)
        group_label = _label(meta, block.group_by)
        if block.bucket:
            group_label += f"（{BUCKET_LABELS[block.bucket]}）"
        elif block.kind == "distribution" and _unit(meta, block.group_by):
            group_label += f"（{_unit(meta, block.group_by)}）"
        out["data"] = {
            **computed,
            "group_label": group_label,
            "value_label": measure,
            "rows": len(rows),
            **({"series_label": _label(meta, block.series_by)} if block.series_by else {}),
            **({"unit": unit} if unit else {}),
        }
        brief.update(computed)
    elif isinstance(block, TableBlock):
        res, rows, meta = bind.rows(block.result_id, block.where, [*block.columns, block.sort_by])
        columns = block.columns or (res.fields or field_names(bind.get(block.result_id)[1]))[:TABLE_COLUMNS]
        shown = min(len(rows), block.limit or TABLE_ROWS)
        out["data"] = {
            "columns": [{"field": c, "label": _label(meta, c), **({"unit": _unit(meta, c)} if _unit(meta, c) else {})} for c in columns],
            "rows": shown,
            "matched": len(rows),
        }
        brief["rows"] = shown
    elif isinstance(block, MapBlock):
        res, rows, meta = bind.rows(block.result_id, block.where, [block.color_by])
        if not is_spatial(res, bind.get(block.result_id)[1]):
            raise ToolError(
                "RESULT_NOT_SPATIAL",
                f"结果 {res.id}（{res.type}）不含坐标，不能放进点位图（V4.5）",
                "换成带坐标的结果（如位置查询返回的 result_id），或改用 table / chart",
            )
        points = sum(1 for r in rows if has_coords(r))
        out["data"] = {"points": points, **({"color_label": _label(meta, block.color_by)} if block.color_by else {})}
        brief["points"] = points
    elif isinstance(block, DetailBlock):
        res, rows, meta = bind.rows(block.result_id, block.where, [*block.fields, block.sort_by])
        if block.sort_by:
            rows = sort_rows(rows, block.sort_by, block.descending)
        fields = block.fields or (res.fields or field_names(bind.get(block.result_id)[1]))[:DETAIL_FIELDS]
        row = rows[0] if rows else None
        # 一行的值随事件保存（量小，结果过期后仍看得到）；值照抄结果，过长的文本截断
        items = [
            {"field": f, "label": _label(meta, f), **({"unit": _unit(meta, f)} if _unit(meta, f) else {}), "value": _clip(row.get(f))}
            for f in (fields if row is not None else [])
        ]
        out["data"] = {"items": items, "matched": len(rows)}
        brief.update({"matched": len(rows), "values": {it["field"]: it["value"] for it in items}})
    elif isinstance(block, TimelineBlock):
        _, rows, meta = bind.rows(block.result_id, block.where, [block.time_field, block.label_field, block.note_field])
        bind.timed(block.result_id, block.time_field, "V4.8")
        shown = min(len(rows), block.limit or DEFAULT_TIMELINE_ROWS)
        out["data"] = {
            "rows": shown,
            "matched": len(rows),
            "time_label": _label(meta, block.time_field),
            "label_label": _label(meta, block.label_field),
            **({"note_label": _label(meta, block.note_field)} if block.note_field else {}),
        }
        brief.update({"rows": shown, "matched": len(rows)})
    return out, brief


def evaluate(
    spec: ViewSpec, store: ResultStore, owner: str, labels: Labels, tz: tzinfo = timezone.utc
) -> tuple[dict[str, Any], dict[str, Any]]:
    """把规范绑定到结果仓库，返回（`view` 事件的内容，给模型看的简报）。

    指标、图表、明细卡在这里算好、随事件保存；表格、点位图、时间线只保存引用，工作台打开时再读结果（V3.5）。
    任何一处绑定有问题（结果不存在、字段不存在、不是数值、不是时间、没有坐标）整份视图都不生成——半张看板比没有更容易误导。
    tz：时间分桶按哪个时区切（平台时区，`settings.tzinfo`）。
    """
    bind = _Binder(store, owner, labels, tz)
    blocks, briefs = [], []
    for i, block in enumerate(spec.blocks):
        try:
            done, brief = _eval_block(block, bind)
        except ToolError as e:  # 告诉模型是第几个组件出的问题
            raise ToolError(e.code, f"blocks[{i}]（{block.type}）：{e.message}", e.fix_hint, e.retryable) from None
        blocks.append(done)
        briefs.append(brief)
    view = {
        "view_id": spec.view_id or "view_" + uuid.uuid4().hex[:8],
        "spec_version": VIEW_SPEC_VERSION,
        "title": spec.title,
        "blocks": blocks,
        "actions": [a.model_dump() for a in spec.actions],
        "created_at": round(time.time(), 3),
    }
    size = len(json.dumps(view, ensure_ascii=False, default=str).encode("utf-8"))
    if size > MAX_VIEW_BYTES:
        raise ToolError(
            "VIEW_TOO_LARGE",
            f"视图过大（{size // 1024} KB，上限 {MAX_VIEW_BYTES // 1024} KB）（V1.4）",
            "减少组件数量，或调小图表的 limit、用更粗的 bucket",
        )
    return view, {"view_id": view["view_id"], "blocks": briefs}


# ---------------------------------------------------------------- 5. 还原


def spec_of(view: dict[str, Any]) -> dict[str, Any]:
    """从 `view` 事件取回 canvas__compose 的参数：去掉平台算出的 data 就是当初的规范（带上 view_id 即可原样更新）。"""
    blocks = [{k: v for k, v in b.items() if k != "data"} for b in view.get("blocks") or [] if isinstance(b, dict)]
    spec: dict[str, Any] = {"view_id": view.get("view_id"), "title": view.get("title"), "blocks": blocks}
    if view.get("actions"):
        spec["actions"] = view["actions"]
    return spec


def views_in(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """对话里现有的视图：同一个 view_id 取最后一版，按最后更新的先后排列。"""
    latest: dict[str, dict[str, Any]] = {}
    for e in events:
        if e.get("type") == "view" and e.get("view_id"):
            latest.pop(str(e["view_id"]), None)  # 重新插入，保持“最后更新的在最后”
            latest[str(e["view_id"])] = e
    return list(latest.values())


# ---------------------------------------------------------------- 6. 剧本里的 canvas__compose 步骤

_PLACEHOLDER = re.compile(r"\{[^{}]+\}")
# 整段是占位符、运行时才有值的非文本字段：加载期检查时先用一个合法值顶替
_STATIC_STANDINS = {"limit": 5, "descending": False}


def _standin(value: Any, key: str | None = None) -> Any:
    if isinstance(value, dict):
        return {k: _standin(v, k) for k, v in value.items() if not (k == "view_id" and isinstance(v, str) and "{" in v)}
    if isinstance(value, list):
        return [_standin(v) for v in value]
    if isinstance(value, str) and key in _STATIC_STANDINS and _PLACEHOLDER.fullmatch(value.strip()):
        return _STATIC_STANDINS[key]
    return value


def check_static(args: dict[str, Any]) -> list[str]:
    """加载清单时检查剧本里写的视图（R11.8）：只看结构，result_id、标题里的模板占位符运行时才有值。"""
    try:
        ViewSpec.model_validate(_standin(args))
    except ValidationError as e:
        return explain(e, limit=6)
    return []
