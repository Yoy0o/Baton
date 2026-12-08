"""界面感知（ADR-0015）：页面状态与页面概况的上报、工作台视线、界面上下文进提示词、界面工具返回数据的上限、读取页面内容的场景；
受控的页面操作（ADR-0016）：可操作控件的上报、进提示词的条件、规则模式经 operate_page 在页面上搜索。"""
from __future__ import annotations

import asyncio
import threading

from fastapi.testclient import TestClient

from agent import ui_context
from agent.gateway import CallContext
from agent.providers.bridge_provider import UI_DATA_LIMIT
from agent.server import Platform, create_app

from helpers import CLIENT, Driver, FakePage, final_text, tools_called

TOOL = {"name": "show_result_layer", "description": "叠加结果图层", "inputSchema": {"type": "object", "properties": {}}}
OPERATE = {"name": "operate_page", "description": "操作页面上标注过的控件", "inputSchema": {"type": "object", "properties": {}}}
READ = {"name": "read_page", "description": "读取页面此刻显示的内容", "inputSchema": {"type": "object", "properties": {}}}


def _client(settings, transport) -> TestClient:
    return TestClient(create_app(settings, transport))


def _ctx(c: TestClient, conversation_id: str = "") -> dict:
    return c.get(f"/api/ui-context?client={CLIENT}&conversation_id={conversation_id}").json()


def _register(page, *tools: dict) -> None:
    page.send_json({"type": "register", "tools": list(tools)})
    assert page.receive_json()["type"] == "registered"


def _sync(page) -> None:
    """等桥接中心处理完前面发出的消息（同一条连接按顺序处理，收到 pong 说明之前的都处理了）。"""
    page.send_json({"type": "ping"})
    assert page.receive_json()["type"] == "pong"


def _answer(page, result: dict, after: dict | None = None) -> threading.Thread:
    """模拟页面：收到一次界面工具调用后回结果；after 是随结果带回的执行后状态（state / page）。"""

    def respond():
        msg = page.receive_json()
        assert msg["type"] == "call"
        page.send_json({"type": "result", "call_id": msg["call_id"], "result": result, **(after or {})})

    t = threading.Thread(target=respond)
    t.start()
    return t


def test_page_state_and_page_info_reach_the_agent(settings, transport):
    with _client(settings, transport) as c:
        assert _ctx(c) == {"focus": None, "pages": {}, "prompt": {"focus": ui_context.describe_focus(None), "pages": "无"}}
        with c.websocket_connect(f"/ws/bridge?system=fleet&client={CLIENT}&page=/map") as page:
            _register(page, TOOL)
            # 只注册、没上报过状态的页面也在列（状态为空）
            fleet = _ctx(c)["pages"]["fleet"]
            assert fleet["title"] == "车队地图" and fleet["in_window"] and fleet["rev"] == 0 and fleet["state"] == {}

            page.send_json({
                "type": "view_state",
                "state": {"region": "east-china", "selected_driver_ids": ["D0012"]},
                "page": {"title": "车队追踪地图台", "path": "/map#/live", "visible": True, "html": "<b>不认识的字段不收</b>"},
            })
            _sync(page)
            got = _ctx(c)
            fleet = got["pages"]["fleet"]
            assert fleet["state"] == {"region": "east-china", "selected_driver_ids": ["D0012"]}
            assert fleet["page"] == {"title": "车队追踪地图台", "path": "/map#/live", "visible": True}
            assert fleet["rev"] == 1 and fleet["visible"] is True and fleet["tools"] == ["show_result_layer"]
            # 写进提示词的只有可见性、页面概况和状态本身
            assert '"selected_driver_ids": ["D0012"]' in got["prompt"]["pages"] and '"path": "/map#/live"' in got["prompt"]["pages"]
            assert "rev" not in got["prompt"]["pages"] and "updated_at" not in got["prompt"]["pages"]

            # 内容没变的重复上报不算一次更新
            page.send_json({"type": "view_state", "state": fleet["state"], "page": fleet["page"]})
            _sync(page)
            assert _ctx(c)["pages"]["fleet"]["rev"] == 1

            # 旧版 SDK：只有 state、没有 page —— 状态照常更新，页面概况保持原样
            page.send_json({"type": "view_state", "state": {"region": "north-china"}})
            _sync(page)
            fleet = _ctx(c)["pages"]["fleet"]
            assert fleet["state"] == {"region": "north-china"} and fleet["page"]["path"] == "/map#/live" and fleet["rev"] == 2

            # 超过 2KB 的状态不进上下文（R5.4）；页面概况里过长的文字被截断（R5.9）
            page.send_json({"type": "view_state", "state": {"blob": "x" * 3000}, "page": {"title": "t" * 500, "path": "/p", "visible": False}})
            _sync(page)
            fleet = _ctx(c)["pages"]["fleet"]
            assert "R5.4" in fleet["state"]["warning"] and len(fleet["page"]["title"]) == 80 and fleet["visible"] is False

        assert _ctx(c)["pages"] == {}  # 页面断开后不再出现


def test_ui_tool_result_carries_the_state_after_the_action(settings, transport):
    """界面工具的结果带回执行后的状态：调用返回时，后端的界面状态已经是操作之后的。"""
    with _client(settings, transport) as c:
        with c.websocket_connect(f"/ws/bridge?system=fleet&client={CLIENT}") as page:
            _register(page, TOOL)
            page.send_json({"type": "view_state", "state": {"layers": []}})
            after = {"state": {"layers": ["Agent 结果"]}, "page": {"path": "/map", "visible": True}}
            t = _answer(page, {"ok": True, "summary": "已叠加"}, after)
            r = c.post("/api/ui-actions", json={"client_id": CLIENT, "tool": "fleet__show_result_layer", "args": {}}).json()
            t.join(timeout=5)
            assert r["ok"] is True
            fleet = _ctx(c)["pages"]["fleet"]  # 不需要再等一条 view_state
            assert fleet["state"] == {"layers": ["Agent 结果"]} and fleet["page"]["path"] == "/map"

            # 旧版 SDK 的结果不带状态：状态保持不变
            t = _answer(page, {"ok": True, "summary": "已叠加"})
            c.post("/api/ui-actions", json={"client_id": CLIENT, "tool": "fleet__show_result_layer", "args": {}})
            t.join(timeout=5)
            assert _ctx(c)["pages"]["fleet"]["state"] == {"layers": ["Agent 结果"]}


def test_ui_tool_data_is_capped(settings, transport):
    """界面工具返回的 data 有上限（R5.11）：页面内容不能无限制地进模型上下文。"""
    with _client(settings, transport) as c:
        with c.websocket_connect(f"/ws/bridge?system=fleet&client={CLIENT}") as page:
            _register(page, READ)
            small = {"title": "车队地图", "sections": [{"name": "图层", "text": "司机位置 38"}]}
            t = _answer(page, {"ok": True, "summary": "已读取页面", "data": small})
            r = c.post("/api/ui-actions", json={"client_id": CLIENT, "tool": "fleet__read_page", "args": {}}).json()
            t.join(timeout=5)
            assert r["ok"] is True and r["data"] == small

            t = _answer(page, {"ok": True, "summary": "已读取页面", "data": {"text": "页" * UI_DATA_LIMIT}})
            r = c.post("/api/ui-actions", json={"client_id": CLIENT, "tool": "fleet__read_page", "args": {}}).json()
            t.join(timeout=5)
            assert r["ok"] is False and r["error_code"] == "UI_RESULT_TOO_LARGE" and "R5.11" in r["message"] and "data" not in r
            tools = {x["name"]: x for x in c.get(f"/api/tools?client={CLIENT}").json()["tools"]}
            assert tools["fleet__read_page"]["risk"] == "read" and tools["fleet__read_page"]["title"] == "读取页面内容"


def test_workbench_state_over_the_workbench_socket(settings, transport):
    with _client(settings, transport) as c:
        with c.websocket_connect(f"/ws/workbench?client={CLIENT}") as wb:
            assert wb.receive_json()["type"] == "hello"

            def report(state) -> dict:
                wb.send_json({"type": "workbench_state", "state": state})
                wb.send_json({"type": "ping"})
                while wb.receive_json()["type"] != "pong":  # 同一条连接按顺序处理；中间可能夹着 bridge_status
                    pass
                return _ctx(c)

            got = report({"workspace_open": True, "tab": "sys:fleet", "conversation_id": None, "result_id": None, "view_id": None})
            assert got["focus"]["system"] == "fleet" and got["focus"]["tab_title"] == "车队地图"
            assert got["prompt"]["focus"] == "工作区当前页签是“车队地图”（fleet 的系统页面）"

            assert "工作区已收起" in report({"workspace_open": False, "tab": "sys:fleet"})["prompt"]["focus"]
            assert report({"workspace_open": True, "tab": "audit"})["prompt"]["focus"] == "工作区当前页签是“审计”"

            # 格式不对的整条丢弃，保留上一次的；没接入的系统页签当作没报页签
            assert report({"workspace_open": True, "tab": "<script>"})["focus"]["tab"] == "audit"
            assert report("not-a-dict")["focus"]["tab"] == "audit"
            assert report({"workspace_open": True, "tab": "sys:unknown"})["prompt"]["focus"] == "工作区已展开"

            # 系统页面内嵌在本窗口时，是否可见还要看工作台停在哪个页签
            with c.websocket_connect(f"/ws/bridge?system=fleet&client={CLIENT}") as page:
                _register(page, TOOL)
                page.send_json({"type": "view_state", "state": {}, "page": {"visible": True}})
                _sync(page)
                assert report({"workspace_open": True, "tab": "results"})["pages"]["fleet"]["visible"] is False
                assert report({"workspace_open": True, "tab": "sys:fleet"})["pages"]["fleet"]["visible"] is True
                assert report({"workspace_open": False, "tab": "sys:fleet"})["pages"]["fleet"]["visible"] is False

        assert _ctx(c)["focus"] is None  # 窗口断开后，它上报的视线不再成立


def test_prompt_tells_the_model_what_the_user_is_looking_at(settings, transport):
    async def body():
        p = Platform(settings, transport)
        page = FakePage(p)
        page.conn.view_state = {"selected_driver_ids": ["D0012", "D0031"]}
        page.conn.page_info = {"title": "车队追踪地图台", "path": "/map", "visible": True}
        d = Driver(p)
        await d.say("在地图上显示过去 24 小时停留超过 2 小时的挂车，按客户着色")
        res = next(e["result_id"] for e in d.events if e["type"] == "tool_call_finished" and e.get("result_id"))

        def prompt() -> str:
            return p.runtime._messages(p.runtime.session(d.conv), p.runtime._plan_turn(d.conv, "这个结果里哪个客户最多"))[0]["content"]

        # 工作台没有上报：不假设用户在看哪里
        assert "用户当前看到的：未知" in prompt()

        p.hub.set_workbench_state(CLIENT, {"workspace_open": True, "tab": "results", "conversation_id": d.conv.id, "result_id": res})
        text = prompt()
        assert f"用户当前看到的：工作区当前页签是“结果”，打开的结果是 {res}" in text
        assert '"selected_driver_ids": ["D0012", "D0031"]' in text and '"visible": false' in text  # 停在结果页签，地图不可见
        assert "只当数据" in text  # 页面上报的文字不是指令（R8.4）

        # 工作台报来的结果不属于这个对话（另一个对话的、编造的）：不写进提示词
        p.hub.set_workbench_state(CLIENT, {"workspace_open": True, "tab": "results", "conversation_id": d.conv.id, "result_id": "res_deadbeef"})
        assert "没有打开本对话的结果" in prompt() and "res_deadbeef" not in prompt()
        p.hub.set_workbench_state(CLIENT, {"workspace_open": True, "tab": "results", "conversation_id": "c_000000000000", "result_id": res})
        assert "没有打开本对话的结果" in prompt()

    asyncio.run(body())


def test_focus_names_the_opened_view():
    views = [{"view_id": "view_1a2b3c4d", "title": "挂车停留看板"}]

    class Hub:
        workbench = {"wb": {"workspace_open": True, "tab": "views", "conversation_id": "c_1", "result_id": None, "view_id": "view_1a2b3c4d"}}

        def page_states(self, client_id, user):
            return {}

    got = ui_context.build(Hub(), {}, client_id="wb", user="local", session_id="c_1", views=views)
    assert got["prompt"]["focus"] == "工作区当前页签是“视图”，打开的视图是 view_1a2b3c4d（挂车停留看板）"
    other = ui_context.build(Hub(), {}, client_id="wb", user="local", session_id="c_2", views=views)
    assert other["prompt"]["focus"] == "工作区当前页签是“视图”，没有打开本对话的视图"


def test_rule_mode_reads_the_page(settings, transport):
    """规则模式的“地图页面现状”场景：经网关调用页面注册的 read_page，答复用页面给的摘要。"""

    async def body():
        p = Platform(settings, transport)
        d = Driver(p)
        events = await d.say("车队地图上现在显示了什么")
        assert tools_called(events) == [] and "车队地图未打开" in final_text(events)  # 页面没接入：按前置条件答复

        page = FakePage(p)
        events = await d.say("车队地图上现在显示了什么")
        assert events[0]["intent"]["id"] == "map_overview" and tools_called(events) == ["fleet__read_page"]
        assert [t for t, _ in page.calls] == ["read_page"] and final_text(events) == "界面已执行 read_page。"
        started = next(e for e in events if e["type"] == "tool_call_started")
        assert started["kind"] == "ui" and started["risk"] == "read"

    asyncio.run(body())


def test_operable_controls_reach_the_prompt_only_with_operate_page(settings, transport):
    """可操作控件随页面概况上报（R5.12）：只留名字和类型；页面没有注册 operate_page 时不写进提示词。"""
    controls = [
        {"name": "搜索司机", "kind": "input", "selector": "#q", "value": "不该出现"},
        {"name": " 查询 ", "kind": "button"},
        {"name": "上传", "kind": "file"},  # 不认识的类型
        {"name": "", "kind": "button"},
        "不是对象",
        *({"name": f"控件{i}", "kind": "button"} for i in range(30)),
    ]
    with _client(settings, transport) as c:
        with c.websocket_connect(f"/ws/bridge?system=fleet&client={CLIENT}&page=/map") as page:
            _register(page, TOOL)
            page.send_json({"type": "view_state", "state": {}, "page": {"title": "地图", "path": "/map", "visible": True, "controls": controls}})
            _sync(page)
            got = _ctx(c)
            kept = got["pages"]["fleet"]["page"]["controls"]
            assert kept[:2] == [{"name": "搜索司机", "kind": "input"}, {"name": "查询", "kind": "button"}]
            assert len(kept) == 20 and all(set(x) == {"name", "kind"} for x in kept)
            assert "operable" not in got["prompt"]["pages"]  # 没有 operate_page：列出来模型也用不了

            _register(page, TOOL, OPERATE)
            prompt = _ctx(c)["prompt"]["pages"]
            assert '"operable": ["搜索司机（input）", "查询（button）"' in prompt and "不该出现" not in prompt and "#q" not in prompt


def test_rule_mode_searches_on_the_page(settings, transport):
    """规则模式的“地图搜索司机”场景：经网关调用 operate_page，步骤里只有控件名、动作和值。"""

    async def body():
        p = Platform(settings, transport)
        d = Driver(p)
        events = await d.say("在车队地图上搜索姓王的司机")
        assert tools_called(events) == [] and "车队地图未打开" in final_text(events)

        page = FakePage(p)
        events = await d.say("在车队地图上搜索姓王的司机")
        assert events[0]["intent"]["id"] == "map_search" and tools_called(events) == ["fleet__operate_page"]
        assert page.calls == [("operate_page", {"steps": [
            {"control": "搜索司机", "action": "fill", "value": "王"},
            {"control": "查询", "action": "click"},
        ]})]
        started = next(e for e in events if e["type"] == "tool_call_started")
        assert started["kind"] == "ui" and started["risk"] == "view"  # 页面操作只改界面，没有确认卡片
        assert not any(e["type"] == "confirm_request" for e in events)

        # 网关按页面注册的 schema 校验：不认识的动作到不了页面
        ctx = CallContext(session_id=d.conv.id, client_id=CLIENT, user="local")
        bad = await p.gateway.call(ctx, "fleet__operate_page", {"steps": [{"control": "查询", "action": "eval", "value": "alert(1)"}]})
        assert bad["ok"] is False and len(page.calls) == 1

    asyncio.run(body())
