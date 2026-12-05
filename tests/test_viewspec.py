"""视图规范（docs/VIEW_SPEC.md）：Agent 编排界面的固定组件目录——规范校验、筛选与聚合、canvas__compose 的求值和报错。"""
from __future__ import annotations

import asyncio
import json
from datetime import timedelta, timezone

import pytest

from agent import viewspec
from agent.contracts import ToolError
from agent.prompt import describe_views
from agent.providers import CallContext
from agent.results import aggregate, chart_data, filter_rows, group_aggregate, group_pick, sort_rows
from agent.server import Platform

RID = "res_1a2b3c4d"


def _view(*blocks: dict, **extra) -> dict:
    return {"title": "看板", "blocks": list(blocks), **extra}


# ---------------------------------------------------------------- 规范校验


@pytest.mark.parametrize(
    "spec, rule",
    [
        ({"title": "看板", "blocks": []}, "V1.1"),
        ({"title": "长" * 41, "blocks": [{"type": "text", "content": "x"}]}, "V1.1"),
        (_view({"type": "gauge", "result_id": RID}), "V1.2"),  # 组件只能来自目录
        (_view({"content": "没写 type"}), "V1.2"),
        (_view({"type": "text", "content": "x"}, view_id="上一个看板"), "V1.3"),
        (_view({"type": "text", "content": "x", "title": "长" * 31}), "V2.1"),
        (_view({"type": "map", "result_id": RID, "width": "600px"}), "V2.2"),  # 不能指定像素
        (_view({"type": "stat", "items": [{"label": "合计", "result_id": RID, "op": "sum"}]}), "V3.3"),
        (_view({"type": "chart", "kind": "bar", "result_id": RID, "group_by": "c", "value": {"op": "median", "field": "n"}}), "V3.3"),
        (_view({"type": "table", "result_id": RID, "where": [{"field": "c", "op": "like", "value": "a"}]}), "V3.4"),
        (_view({"type": "table", "result_id": RID, "where": [{"field": "c", "op": "in", "value": "a"}]}), "V3.4"),
        (_view({"type": "table", "result_id": RID, "where": [{"field": "c", "op": "eq", "value": i} for i in range(4)]}), "V3.4"),
        (_view({"type": "text", "content": "x", "html": "<script>alert(1)</script>"}), "V4.1"),  # 没有放 HTML 的位置
        (_view({"type": "stat", "items": [{"label": "总数", "result_id": RID, "op": "count", "value": 38}]}), "V4.2"),  # 不能手写数值
        (_view({"type": "chart", "kind": "bar", "result_id": RID}), "V4.3"),
        (_view({"type": "chart", "kind": "share", "result_id": RID, "group_by": "c", "value": {"op": "avg", "field": "n"}}), "V4.3"),
        (_view({"type": "chart", "kind": "share", "result_id": RID, "group_by": "c", "limit": 12}), "V4.3"),
        (_view({"type": "table", "result_id": RID, "rows": [{"a": 1}]}), "V4.4"),  # 不能手写数据行
        (_view({"type": "table", "result_id": RID, "columns": ["a", "a"]}), "V4.4"),
        (_view({"type": "map", "result_id": RID, "color": "#ff0000"}), "V4.5"),  # 不能指定颜色
        (_view({"type": "text", "content": "x"}, actions=[{"label": "提交", "tool": "dispatch__apply_regroup"}]), "V5.1"),
        # 版本 2 新增的字段和组件（ADR-0015）
        (_view({"type": "chart", "kind": "line", "result_id": RID, "group_by": "t", "bucket": "minute"}), "V3.6"),
        (_view({"type": "chart", "kind": "share", "result_id": RID, "group_by": "t", "bucket": "day"}), "V4.3"),
        (_view({"type": "chart", "kind": "bar", "result_id": RID, "group_by": "c", "series_by": "c"}), "V4.3"),
        (_view({"type": "chart", "kind": "bar", "result_id": RID, "group_by": "c", "series_by": "s", "value": {"op": "avg", "field": "n"}}), "V4.3"),
        (_view({"type": "chart", "kind": "distribution", "result_id": RID, "group_by": "n", "value": {"op": "sum", "field": "n"}}), "V4.3"),
        (_view({"type": "chart", "kind": "bar", "result_id": RID, "group_by": "n", "bin": 10}), "V4.3"),
        (_view({"type": "chart", "kind": "distribution", "result_id": RID, "group_by": "n", "bin": 0}), "V4.3"),
        (_view({"type": "stat", "items": [{"label": "最大组", "result_id": RID, "op": "count", "group_by": "g"}]}), "V4.2"),  # 少了 pick
        (_view({"type": "stat", "items": [{"label": "x", "result_id": RID, "op": "count", "group_by": "g", "pick": "max", "total": {"op": "count"}}]}), "V4.2"),
        (_view({"type": "stat", "items": [{"label": "完成率", "result_id": RID, "op": "count", "total": {"op": "count", "value": 50}}]}), "V4.2"),  # 分母也不能手写
        (_view({"type": "callout", "content": "x", "tone": "warning"}), "V4.6"),  # 没有黄色警示
        (_view({"type": "callout", "content": "长" * 201}), "V4.6"),
        (_view({"type": "detail", "result_id": RID, "fields": ["a", "a"]}), "V4.7"),
        (_view({"type": "detail", "result_id": RID, "values": {"a": 1}}), "V4.7"),  # 不能手写字段值
        (_view({"type": "timeline", "result_id": RID, "label_field": "a"}), "V4.8"),
        (_view({"type": "timeline", "result_id": RID, "time_field": "t", "label_field": "a", "limit": 51}), "V4.8"),
    ],
)
def test_spec_violations_name_the_rule(spec, rule):
    with pytest.raises(ToolError) as e:
        viewspec.parse(spec)
    assert e.value.code == "INVALID_VIEW" and rule in e.value.message and e.value.fix_hint


def test_spec_ok_and_schema_stays_flat():
    spec = viewspec.parse(viewspec.COMPOSE_EXAMPLE)
    assert [b.type for b in spec.blocks] == ["stat", "chart", "chart", "map", "table"] and spec.view_id is None
    # 给模型的 schema 不用 oneOf / $ref（不少 OpenAI 兼容接口支持不完整），目录里的类型都列在枚举里
    text = json.dumps(viewspec.COMPOSE_SCHEMA)
    assert "oneOf" not in text and "$ref" not in text and "anyOf" not in text
    assert viewspec.COMPOSE_SCHEMA["properties"]["blocks"]["items"]["properties"]["type"]["enum"] == list(viewspec.BLOCK_TYPES)
    cat = viewspec.catalog()
    assert cat["version"] == 2 and [b["type"] for b in cat["blocks"]] == list(viewspec.BLOCK_TYPES)
    # 给模型的枚举与校验用的模型是同一份目录
    props = viewspec.COMPOSE_SCHEMA["properties"]["blocks"]["items"]["properties"]
    assert props["kind"]["enum"] == list(viewspec.CHART_KINDS) and props["tone"]["enum"] == list(viewspec.CALLOUT_TONES)
    # 版本 1 的规范在版本 2 里含义不变：原样通过
    v1 = _view(
        {"type": "stat", "items": [{"label": "数量", "result_id": RID, "op": "count"}]},
        {"type": "chart", "kind": "share", "result_id": RID, "group_by": "c", "limit": 4},
        {"type": "table", "result_id": RID, "columns": ["a"], "limit": 10},
        {"type": "map", "result_id": RID, "color_by": "c"},
        {"type": "text", "content": "说明"},
    )
    assert len(viewspec.parse(v1).blocks) == 5


def test_playbook_static_check_tolerates_placeholders():
    """剧本里的视图在加载清单时检查结构（R11.8）；result_id、标题、行数上限可以是运行时才有值的模板。"""
    ok = {"title": "近 {lookback_h} 小时", "view_id": "{board.view_id}", "blocks": [{"type": "table", "result_id": "{stops.result_id}", "limit": "{n}"}]}
    assert viewspec.check_static(ok) == []
    problems = viewspec.check_static({"title": "x", "blocks": [{"type": "chart", "kind": "bar", "result_id": "{stops.result_id}"}]})
    assert len(problems) == 1 and "group_by" in problems[0] and "V4.3" in problems[0]


# ---------------------------------------------------------------- 筛选与聚合

ROWS = [
    {"id": "a", "customer": "甲", "min": 120, "skills": ["冷链", "城配"], "at": "2026-11-27T08:00+08:00"},
    {"id": "b", "customer": "乙", "min": 300.5, "skills": ["城配"], "at": "2026-11-27T09:30+08:00"},
    {"id": "c", "customer": "甲", "min": None, "skills": [], "at": "2026-11-26T22:00+08:00"},
    {"id": "d", "customer": None, "min": 60, "at": None},
]


@pytest.mark.parametrize(
    "where, ids",
    [
        ([{"field": "customer", "op": "eq", "value": "甲"}], "ac"),
        ([{"field": "customer", "op": "ne", "value": "甲"}], "bd"),  # 空值不等于任何给定的值
        ([{"field": "min", "op": "gte", "value": 120}], "ab"),  # 空值不参与大小比较
        ([{"field": "min", "op": "lt", "value": 121}, {"field": "customer", "op": "eq", "value": "甲"}], "a"),  # 多个条件是“并且”
        ([{"field": "id", "op": "in", "value": ["a", "d", "z"]}], "ad"),
        ([{"field": "skills", "op": "contains", "value": "冷链"}], "a"),  # 多值字段：含有这个元素
        ([{"field": "skills", "op": "eq", "value": "城配"}], "ab"),
        ([{"field": "at", "op": "gt", "value": "2026-11-27T00:00+08:00"}], "ab"),  # ISO 时间按文本比较即按先后
        ([{"field": "min", "op": "eq", "value": "120"}], "a"),  # 一边是数字一边是文本时按文本比较
    ],
)
def test_filter_rows(where, ids):
    assert "".join(r["id"] for r in filter_rows(ROWS, where)) == ids


def test_aggregate_and_group():
    assert aggregate(ROWS, "count") == 4 and aggregate(ROWS, "count", "min") == 3
    assert aggregate(ROWS, "distinct", "customer") == 2 and aggregate(ROWS, "distinct", "skills") == 2  # 列表按元素去重
    assert aggregate(ROWS, "sum", "min") == 480.5 and aggregate(ROWS, "avg", "min") == 160.17
    assert aggregate(ROWS, "max", "min") == 300.5 and aggregate(ROWS, "min", "min") == 60
    assert aggregate([], "avg", "min") is None  # 没有可算的值：显示为“—”，不当作 0
    # 分组：空值归“（空）”，列表按元素分别计入，默认按数值从大到小
    assert group_aggregate(ROWS, "customer", "count") == ([{"label": "甲", "value": 2}, {"label": "乙", "value": 1}, {"label": "（空）", "value": 1}], 0)
    assert group_aggregate(ROWS, "skills", "count")[0][0] == {"label": "城配", "value": 2}
    # 类别多于上限：count / sum 把排在后面的合并成“其他”，总量不变；其余聚合直接省略并报告省略了几类
    merged, omitted = group_aggregate(ROWS, "customer", "count", limit=2)
    assert merged == [{"label": "甲", "value": 2}, {"label": "其他", "value": 2}] and omitted == 0
    top, omitted = group_aggregate(ROWS, "customer", "max", "min", limit=2)
    assert [s["label"] for s in top] == ["乙", "甲"] and omitted == 1
    # 按类别名排序：类别都是数字时按数值
    by_label, _ = group_aggregate([{"g": 10}, {"g": 2}, {"g": 2}], "g", "count", sort="label")
    assert [s["label"] for s in by_label] == ["2", "10"]
    assert [r["id"] for r in sort_rows(ROWS, "min", descending=True)] == ["b", "a", "d", "c"]  # 空值始终在最后


TZ8 = timezone(timedelta(hours=8))
EVENTS = [
    {"id": "a", "t": "2026-12-04T22:10+08:00", "c": "甲", "n": 10},
    {"id": "b", "t": "2026-12-05T01:30:00Z", "c": "乙", "n": 30},  # 东八区 09:30
    {"id": "c", "t": "2026-12-05T00:05:00+08:00", "c": "甲", "n": 250},
    {"id": "d", "t": None, "c": "乙", "n": None},
]


def test_time_buckets_follow_platform_timezone():
    """时间分桶（V3.6）：按平台时区切，桶连续不断档，空桶的数量 / 合计记 0，读不出时间的行不计入并说明。"""
    hourly = chart_data(EVENTS, "t", "count", bucket="hour", tz=TZ8)
    labels = [s["label"] for s in hourly["series"]]
    assert labels[0] == "12-04 22:00" and labels[-1] == "12-05 09:00" and len(labels) == 12 and hourly["skipped"] == 1
    assert [s["value"] for s in hourly["series"]] == [1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1]
    # 同一批数据换个时区，日期的切法跟着变
    assert [s["value"] for s in chart_data(EVENTS, "t", "count", bucket="day", tz=TZ8)["series"]] == [1, 2]
    assert [s["value"] for s in chart_data(EVENTS, "t", "count", bucket="day", tz=timezone.utc)["series"]] == [2, 1]
    # 空桶：合计记 0，平均没有值（折线在这里断开，不当作 0）
    assert chart_data(EVENTS, "t", "sum", "n", bucket="hour", tz=TZ8)["series"][1]["value"] == 0
    assert chart_data(EVENTS, "t", "avg", "n", bucket="hour", tz=TZ8)["series"][1]["value"] is None
    # 周期规律：固定 24 / 7 个桶；周从周一开始，跨年时桶名带年份
    by_hour = chart_data(EVENTS, "t", "count", bucket="hour_of_day", tz=TZ8)["series"]
    assert len(by_hour) == 24 and by_hour[22] == {"label": "22 时", "value": 1} and by_hour[0]["value"] == 1
    weekdays = chart_data(EVENTS, "t", "count", bucket="weekday", tz=TZ8)["series"]
    assert [s["label"] for s in weekdays][::6] == ["周一", "周日"] and weekdays[4]["value"] == 1 and weekdays[5]["value"] == 2
    weekly = chart_data([{"t": "2026-12-28"}, {"t": "2027-01-06"}], "t", "count", bucket="week", tz=TZ8)["series"]
    assert [s["label"] for s in weekly] == ["2026-12-28", "2027-01-04"]
    monthly = chart_data([{"t": "2026-11-30T23:00+08:00"}, {"t": "2027-01-01"}], "t", "count", bucket="month", tz=TZ8)["series"]
    assert [(s["label"], s["value"]) for s in monthly] == [("2026-11", 1), ("2026-12", 0), ("2027-01", 1)]
    # 桶太多：不画一张看不清的图，让调用方换粒度
    with pytest.raises(ToolError) as e:
        chart_data([{"t": "2026-01-01"}, {"t": "2026-12-01"}], "t", "count", bucket="hour", tz=TZ8)
    assert e.value.code == "TOO_MANY_BUCKETS" and "V3.6" in e.value.message and "day" in e.value.fix_hint


def test_bins_series_and_group_pick():
    # 数值分段（V4.3 distribution）：宽度取整，含下限不含上限，最后一段含上限，空段保留
    auto = chart_data(EVENTS, "n", "count", bins=True)
    assert [(s["label"], s["value"]) for s in auto["series"]] == [("0–50", 2), ("50–100", 0), ("100–150", 0), ("150–200", 0), ("200–250", 1)]
    assert auto["skipped"] == 1
    assert [s["label"] for s in chart_data(EVENTS, "n", "count", bins=True, bin_width=100)["series"]] == ["0–100", "100–200", "200–300"]
    assert chart_data([{"n": 7}, {"n": 7}], "n", "count", bins=True)["series"] == [{"label": "7", "value": 2}]
    with pytest.raises(ToolError) as e:
        chart_data([{"n": 0}, {"n": 1000}], "n", "count", bins=True, bin_width=1)
    assert e.value.code == "TOO_MANY_BUCKETS"
    # 多系列（V4.3 series_by）：parts 与 series_names 一一对应，系列按总量从大到小
    multi = chart_data(EVENTS, "t", "sum", "n", bucket="day", series_by="c", tz=TZ8)
    assert multi["series_names"] == ["甲", "乙"]
    assert multi["series"] == [{"label": "12-04", "value": 10, "parts": [10, 0]}, {"label": "12-05", "value": 280, "parts": [250, 30]}]
    # 系列多于 6 个：数量 / 合计把排在后面的并成“其他”，总量不变；平均只留行数最多的 6 个并说明
    many = [{"g": "A" if i % 2 else "B", "s": f"s{i % 8}", "n": i} for i in range(40)]
    stacked = chart_data(many, "g", "count", series_by="s")
    assert len(stacked["series_names"]) == 6 and stacked["series_names"][-1] == "其他" and "series_omitted" not in stacked
    assert all(sum(s["parts"]) == s["value"] for s in stacked["series"]) and sum(s["value"] for s in stacked["series"]) == 40
    lines = chart_data(many, "g", "avg", "n", series_by="s", sort="label")
    assert len(lines["series_names"]) == 6 and lines["series_omitted"] == 2
    # 普通分组里合并“其他”时，各系列也跟着合并
    merged = chart_data([{"g": f"g{i}", "s": "x" if i % 2 else "y"} for i in range(5)], "g", "count", series_by="s", limit=3)
    assert merged["series"][-1] == {"label": "其他", "value": 3, "parts": [2, 1]} and merged["series_names"] == ["y", "x"]
    # 分组后再聚合（V4.2）：最大的一组、最小的一组、平均每组
    rows = [{"g": 1}, {"g": 1}, {"g": 1}, {"g": 2}, {"g": 3}, {"g": 3}]
    assert group_pick(rows, "g", "count", None, "max") == (3, "1")
    assert group_pick(rows, "g", "count", None, "min") == (1, "2")
    assert group_pick(rows, "g", "count", None, "avg") == (2, None)
    assert group_pick([], "g", "count", None, "max") == (None, None)


# ---------------------------------------------------------------- canvas__compose


async def _stops(settings, transport):
    p = Platform(settings, transport)
    await p.gateway.ensure_loaded(force=True)
    events: list[dict] = []

    async def emit(event: dict) -> None:
        events.append(event)

    ctx = CallContext(user="local", session_id="c_test", emit=emit)
    stops = await p.gateway.call(ctx, "fleet__search_stops", {"lookback_h": 24, "min_duration_min": 120})
    assert stops["ok"] and stops["total"] == 34
    return p, ctx, events, stops["result_id"]


def test_compose_binds_results_and_computes_numbers(settings, transport):
    async def body():
        p, ctx, events, rid = await _stops(settings, transport)
        spec = _view(
            {"type": "stat", "items": [
                {"label": "停留记录", "result_id": rid, "op": "count", "unit": "条"},
                {"label": "涉及客户", "result_id": rid, "op": "distinct", "field": "customer"},
                {"label": "最长停留", "result_id": rid, "op": "max", "field": "duration_min"},
                {"label": "超过 4 小时", "result_id": rid, "op": "count", "where": [{"field": "duration_min", "op": "gt", "value": 240}]},
            ]},
            {"type": "chart", "kind": "bar", "title": "各客户停留数", "result_id": rid, "group_by": "customer"},
            {"type": "chart", "kind": "share", "result_id": rid, "group_by": "customer", "value": {"op": "sum", "field": "duration_min"}, "limit": 4},
            {"type": "map", "result_id": rid, "color_by": "customer"},
            {"type": "table", "result_id": rid, "columns": ["asset_id", "duration_min"], "sort_by": "duration_min", "descending": True, "limit": 10},
            {"type": "text", "content": "数据来自车队追踪地图台。"},
            title="挂车停留看板",
            actions=[{"label": "叠加到车队地图", "prompt": "在地图上显示过去 24 小时停留超过 2 小时的挂车"}],
        )
        env = await p.gateway.call(ctx, "canvas__compose", spec)
        assert env["ok"] and env["view_id"].startswith("view_") and "6 个组件" in env["summary"]
        # 给模型的简报：与组件一一对应，数字由平台算出（答复里引用时以它为准）
        brief = env["data"]["blocks"]
        assert [b["type"] for b in brief] == ["stat", "chart", "chart", "map", "table", "text"]
        assert brief[0]["items"][0] == {"label": "停留记录", "value": 34, "unit": "条"}
        assert brief[0]["items"][1]["value"] == 6
        assert brief[0]["items"][2] == {"label": "最长停留", "value": 600, "unit": "分钟"}  # 单位取自清单 fields（R6.3）
        assert sum(s["value"] for s in brief[1]["series"]) == 34 and len(brief[1]["series"]) == 6
        assert brief[2]["series"][-1]["label"] == "其他" and len(brief[2]["series"]) == 4
        assert brief[3]["points"] == 34 and brief[4]["rows"] == 10

        # view 事件：组件 = 规范字段 + 平台算出的 data；表格和点位图只带引用，不带数据行
        view = events[-1]
        assert view["type"] == "view" and view["view_id"] == env["view_id"] and view["spec_version"] == 2
        stat, bar, share, map_, table, text = view["blocks"]
        assert [i["value"] for i in stat["data"]["items"]] == [34, 6, 600, brief[0]["items"][3]["value"]]
        assert bar["width"] == "half" and stat["width"] == "full"  # 默认宽度按组件类型（V2.2）
        assert bar["data"]["group_label"] == "客户" and bar["data"]["value_label"] == "数量"
        assert share["data"]["value_label"] == "停留时长合计" and share["data"]["unit"] == "分钟"
        assert map_["data"] == {"points": 34, "color_label": "客户"}
        assert table["data"]["columns"][1] == {"field": "duration_min", "label": "停留时长", "unit": "分钟"}
        assert table["data"]["matched"] == 34 and "rows" not in {k for k in table if k != "data"}
        assert len(json.dumps(view, ensure_ascii=False)) < 4000 and "T-2" not in json.dumps(view)  # 没有把结果的数据抄进事件
        assert view["actions"][0]["label"] == "叠加到车队地图"
        audit = p.audit.tail(1)[0]
        assert audit["tool"] == "canvas__compose" and audit["risk"] == "view" and audit["ok"]

        # 更新：事件去掉 data 就是当初的规范，带着 view_id 原样交回即可（V1.3）
        again = viewspec.spec_of(view)
        again["blocks"] = again["blocks"][:2]
        env2 = await p.gateway.call(ctx, "canvas__compose", again)
        assert env2["ok"] and env2["view_id"] == env["view_id"] and "已更新视图" in env2["summary"]
        assert [v["view_id"] for v in viewspec.views_in(events)] == [env["view_id"]] and len(viewspec.views_in(events)[0]["blocks"]) == 2
        # 系统提示词里列出已有视图，并附上最近一个的规格
        hint = describe_views(viewspec.views_in(events))
        assert env["view_id"] in hint and '"group_by": "customer"' in hint and '"data"' not in hint
        await p.http.aclose()

    asyncio.run(body())


def test_compose_errors_are_correctable(settings, transport):
    """绑定出错时整份视图都不生成，错误说明是第几个组件、哪条规则，并给出可用字段。"""

    async def body():
        p, ctx, events, rid = await _stops(settings, transport)
        before = len(events)

        async def compose(*blocks, context=None):
            # 每次用新的上下文：同一次运行里原样重复的失败调用会被网关直接拒绝，这里各测各的
            c = context or CallContext(user="local", session_id="c_test", emit=ctx.emit)
            return await p.gateway.call(c, "canvas__compose", _view(*blocks))

        bad = await compose({"type": "text", "content": "ok"}, {"type": "table", "result_id": rid, "columns": ["driver_id"]})
        assert bad["error_code"] == "FIELD_NOT_FOUND" and "blocks[1]（table）" in bad["message"] and "V3.2" in bad["message"]
        assert "duration_min" in bad["fix_hint"]
        bad = await compose({"type": "chart", "kind": "bar", "result_id": rid, "group_by": "customer", "value": {"op": "avg", "field": "address"}})
        assert bad["error_code"] == "FIELD_NOT_NUMERIC" and "V3.3" in bad["message"]
        bad = await compose({"type": "stat", "items": [{"label": "x", "result_id": "res_deadbeef", "op": "count"}]})
        assert bad["error_code"] == "RESULT_NOT_FOUND"
        bad = await compose({"type": "map", "result_id": rid, "where": [{"field": "nope", "op": "eq", "value": 1}]})
        assert bad["error_code"] == "FIELD_NOT_FOUND"
        bad = await compose({"type": "chart", "kind": "pie", "result_id": rid, "group_by": "customer"})
        assert bad["error_code"] == "INVALID_ARGS"  # 网关先按参数 schema 拦住
        bad = await compose({"type": "chart", "kind": "bar", "result_id": rid})
        assert bad["error_code"] == "INVALID_VIEW" and "group_by" in bad["message"]
        # 不含坐标的结果不能放进点位图
        roster = await p.gateway.call(ctx, "tms__search_shift_drivers", {"region": "east-china", "date": "2026-11-28", "shift": "early"})
        bad = await compose({"type": "map", "result_id": roster["result_id"]})
        assert bad["error_code"] == "RESULT_NOT_SPATIAL" and "V4.5" in bad["message"]
        # 别人的结果不能绑定
        other = CallContext(user="someone-else", session_id="c_other", emit=ctx.emit)
        bad = await compose({"type": "table", "result_id": rid}, context=other)
        assert bad["error_code"] == "RESULT_FORBIDDEN"
        # 没有工作台的通道（如 /mcp）：规范和绑定都没问题时才报“没有工作台”
        no_ui = CallContext(user="local", session_id="c_test")
        assert (await compose({"type": "table", "result_id": rid}, context=no_ui))["error_code"] == "NO_WORKBENCH"
        assert (await compose({"type": "table", "result_id": rid, "columns": ["x"]}, context=no_ui))["error_code"] == "FIELD_NOT_FOUND"
        assert len(events) == before  # 出错的编排一个事件都没发
        # 筛选之后没有数据不是错误：指标显示为空，图表没有类别
        empty = await compose(
            {"type": "stat", "items": [{"label": "超过一周", "result_id": rid, "op": "avg", "field": "duration_min",
                                        "where": [{"field": "duration_min", "op": "gt", "value": 10080}]}]},
            {"type": "chart", "kind": "bar", "result_id": rid, "group_by": "customer", "where": [{"field": "customer", "op": "eq", "value": "不存在"}]},
        )
        assert empty["ok"] and empty["data"]["blocks"][0]["items"][0]["value"] is None and empty["data"]["blocks"][1]["series"] == []
        await p.http.aclose()

    asyncio.run(body())


def test_group_plan_can_be_composed(settings, transport):
    """跨系统的结果（排班名单 → 位置 → 分组方案）同样按字段绑定：每组人数、按组着色的点位、某一组的名单。"""

    async def body():
        p = Platform(settings, transport)
        await p.gateway.ensure_loaded(force=True)
        events: list[dict] = []

        async def emit(event: dict) -> None:
            events.append(event)

        ctx = CallContext(user="local", session_id="c_test", emit=emit)
        roster = await p.gateway.call(ctx, "tms__search_shift_drivers", {"region": "east-china", "date": "2026-11-28", "shift": "early"})
        pos = await p.gateway.call(ctx, "fleet__get_driver_positions", {"driver_ids": roster["result_id"]})
        plan = await p.gateway.call(ctx, "analytics__run_grouping", {"points": pos["result_id"], "groups": 5, "max_size": 8})
        env = await p.gateway.call(ctx, "canvas__compose", _view(
            {"type": "stat", "items": [{"label": "排班司机", "result_id": roster["result_id"], "op": "count", "unit": "人"},
                                       {"label": "分组数", "result_id": plan["result_id"], "op": "distinct", "field": "group"}]},
            {"type": "chart", "kind": "bar", "title": "每组人数", "result_id": plan["result_id"], "group_by": "group", "sort": "label"},
            {"type": "chart", "kind": "bar", "title": "技能分布", "result_id": roster["result_id"], "group_by": "skills"},
            {"type": "map", "result_id": plan["result_id"], "color_by": "group"},
            {"type": "table", "title": "第 1 组", "result_id": plan["result_id"], "where": [{"field": "group", "op": "eq", "value": 1}]},
        ))
        assert env["ok"], env
        stat, sizes, skills, map_, table = env["data"]["blocks"]
        assert [i["value"] for i in stat["items"]] == [38, 5]
        assert [s["label"] for s in sizes["series"]] == ["1", "2", "3", "4", "5"] and sum(s["value"] for s in sizes["series"]) == 38
        assert sum(s["value"] for s in skills["series"]) > 38  # 一位司机有多项技能时各计一次
        assert map_["points"] == 38 and table["rows"] == sizes["series"][0]["value"]
        view = events[-1]
        assert view["blocks"][1]["data"]["group_label"] == "组号"  # 平台自己产出的字段自带显示名
        assert view["blocks"][4]["data"]["columns"][0] == {"field": "driver_id", "label": "司机 ID"}
        await p.http.aclose()

    asyncio.run(body())


def test_compose_v2_components(settings, transport):
    """版本 2 的组件和字段（ADR-0015）：占比指标、分组后再聚合、时间分桶、多系列、分布、提示条、明细卡、时间线。"""

    async def body():
        p, ctx, events, rid = await _stops(settings, transport)
        spec = _view(
            {"type": "callout", "tone": "alert", "content": "有挂车停留超过 4 小时，先看下面的明细。"},
            {"type": "stat", "items": [
                {"label": "超 4 小时占比", "result_id": rid, "op": "count", "where": [{"field": "duration_min", "op": "gt", "value": 240}], "total": {"op": "count"}},
                {"label": "停留最多的客户", "result_id": rid, "op": "count", "group_by": "customer", "pick": "max", "unit": "条"},
                {"label": "客户平均停留", "result_id": rid, "op": "sum", "field": "duration_min", "group_by": "customer", "pick": "avg"},
            ]},
            {"type": "chart", "kind": "line", "title": "每小时新增停留", "result_id": rid, "group_by": "started_at", "bucket": "hour"},
            {"type": "chart", "kind": "bar", "title": "各时段各客户", "result_id": rid, "group_by": "started_at", "bucket": "hour_of_day", "series_by": "customer"},
            {"type": "chart", "kind": "distribution", "title": "停留时长分布", "result_id": rid, "group_by": "duration_min", "bin": 120},
            {"type": "detail", "title": "停留最久的一辆", "result_id": rid, "fields": ["asset_id", "customer", "duration_min"], "sort_by": "duration_min", "descending": True},
            {"type": "timeline", "result_id": rid, "time_field": "started_at", "label_field": "asset_id", "note_field": "address", "limit": 8},
        )
        env = await p.gateway.call(ctx, "canvas__compose", spec)
        assert env["ok"], env
        callout, stat, hourly, stacked, dist, detail, timeline = env["data"]["blocks"]
        assert callout == {"type": "callout"}
        over, top, mean = stat["items"]
        assert over["total"] == 34 and 0 < over["value"] < 34 and over["ratio"] == round(over["value"] / 34, 4)
        assert top["value"] == max(s["value"] for s in chart_data(rows_of_stops(p, rid), "customer", "count")["series"]) and top["group"] and top["unit"] == "条"
        assert mean["unit"] == "分钟" and "group" not in mean  # 平均没有对应的组；单位取自清单 fields
        assert sum(s["value"] for s in hourly["series"]) == 34 and len(hourly["series"]) <= 60
        assert len(stacked["series"]) == 24 and len(stacked["series_names"]) == 6
        assert all(sum(s["parts"]) == s["value"] for s in stacked["series"])
        assert sum(s["value"] for s in dist["series"]) == 34 and dist["series"][0]["label"] == "120–240"
        assert detail["matched"] == 34 and detail["values"]["duration_min"] == 600 and list(detail["values"]) == ["asset_id", "customer", "duration_min"]
        assert timeline == {"type": "timeline", "rows": 8, "matched": 34}

        view = events[-1]
        assert view["spec_version"] == 2 and [b["width"] for b in view["blocks"]] == ["full", "full", "half", "half", "half", "half", "half"]
        v_callout, v_stat, v_hourly, v_stacked, v_dist, v_detail, v_timeline = view["blocks"]
        assert v_callout["tone"] == "alert" and "data" not in v_callout
        assert v_hourly["data"]["group_label"] == "开始停留（按小时）" and v_hourly["data"]["value_label"] == "数量"
        assert v_stacked["data"]["series_label"] == "客户" and v_stacked["data"]["group_label"] == "开始停留（按一天中的时段）"
        assert v_dist["data"]["group_label"] == "停留时长（分钟）"
        assert v_detail["data"]["items"][2] == {"field": "duration_min", "label": "停留时长", "unit": "分钟", "value": 600}
        assert v_timeline["data"] == {"rows": 8, "matched": 34, "time_label": "开始停留", "label_label": "资产", "note_label": "地址"}
        # 时间线只带引用：工作台按时间排序读前 8 行
        assert "T-" not in json.dumps(v_timeline) and v_timeline["time_field"] == "started_at"
        # 事件去掉 data 仍是一份合法的规范（追问时在原规格上改）
        assert len(viewspec.parse(viewspec.spec_of(view)).blocks) == 7

        async def compose(*blocks):
            return await p.gateway.call(CallContext(user="local", session_id="c_test", emit=ctx.emit), "canvas__compose", _view(*blocks))

        bad = await compose({"type": "chart", "kind": "line", "result_id": rid, "group_by": "customer", "bucket": "day"})
        assert bad["error_code"] == "FIELD_NOT_TIME" and "V3.6" in bad["message"] and "blocks[0]（chart）" in bad["message"]
        bad = await compose({"type": "timeline", "result_id": rid, "time_field": "address", "label_field": "asset_id"})
        assert bad["error_code"] == "FIELD_NOT_TIME" and "V4.8" in bad["message"]
        bad = await compose({"type": "chart", "kind": "distribution", "result_id": rid, "group_by": "customer"})
        assert bad["error_code"] == "FIELD_NOT_NUMERIC" and "bar" in bad["fix_hint"]
        bad = await compose({"type": "chart", "kind": "distribution", "result_id": rid, "group_by": "duration_min", "bin": 1})
        assert bad["error_code"] == "TOO_MANY_BUCKETS"
        bad = await compose({"type": "detail", "result_id": rid, "fields": ["driver_id"]})
        assert bad["error_code"] == "FIELD_NOT_FOUND" and "V3.2" in bad["message"]
        bad = await compose({"type": "chart", "kind": "radar", "result_id": rid, "group_by": "customer"})
        assert bad["error_code"] == "INVALID_ARGS"  # 目录之外的图表在网关就被拦住
        # 筛选之后一行都没有：明细卡为空，占比的分母照算
        empty = await compose(
            {"type": "detail", "result_id": rid, "where": [{"field": "customer", "op": "eq", "value": "不存在"}]},
            {"type": "stat", "items": [{"label": "占比", "result_id": rid, "op": "count", "where": [{"field": "customer", "op": "eq", "value": "不存在"}], "total": {"op": "count"}}]},
        )
        assert empty["ok"] and empty["data"]["blocks"][0] == {"type": "detail", "matched": 0, "values": {}}
        assert empty["data"]["blocks"][1]["items"][0] == {"label": "占比", "value": 0, "total": 34, "ratio": 0.0}
        await p.http.aclose()

    asyncio.run(body())


def rows_of_stops(p: Platform, rid: str) -> list[dict]:
    from agent.results import rows_of

    return rows_of(p.store.get(rid, owner="local"))
