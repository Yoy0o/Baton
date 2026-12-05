"""HTTP / WebSocket 层：配置、工具目录、桥接注册白名单、工作台对话协议、会话 API、反馈、界面直连、MCP 调试端点。"""
from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from agent.server import create_app

CLIENT = "wb_conv01"


def _client(settings, transport) -> TestClient:
    return TestClient(create_app(settings, transport))


def _run_until_finished(wb, approve: bool | None = True, timeout: float = 20) -> list[dict]:
    seen, deadline = [], time.time() + timeout
    while time.time() < deadline:
        ev = wb.receive_json()
        seen.append(ev)
        if ev["type"] == "confirm_request" and approve is not None:
            wb.send_json({"type": "confirm_decision", "conversation_id": ev["conversation_id"],
                          "confirm_id": ev["confirm_id"], "approved": approve})
        if ev["type"] == "run_finished":
            return seen
    raise AssertionError("run did not finish")


def test_config_and_tools(settings, transport):
    with _client(settings, transport) as c:
        cfg = c.get("/api/config").json()
        assert cfg["mode"] == "rule" and cfg["load_errors"] == {}
        assert cfg["app"]["name"] == "Baton"
        fleet = next(s for s in cfg["systems"] if s["system"] == "fleet")
        assert fleet["embed_url"].endswith("/map") and fleet["color"] == "#2563EB"
        assert {"tool": "play_track", "title": "轨迹回放"} in fleet["ui_tools"]
        assert cfg["systems_meta"]["analytics"]["builtin"] is True
        # 字段显示名（R6.3）：系统清单声明的 + 平台自己产出的字段；带单位的原样给出
        assert fleet["fields"]["duration_min"] == {"label": "停留时长", "unit": "分钟"}
        assert cfg["field_labels"]["from_group"] == {"label": "原组"} and cfg["field_labels"]["group"] == {"label": "组号"}
        assert [p["id"] for p in cfg["presets"]] == ["regroup", "stops", "stops_board", "track", "locate"]
        assert cfg["presets"][0]["prompt"].startswith("把华东区明天早班") and cfg["presets"][0]["icon"] == "team"
        # 场景剧本调试：只识别，不执行
        intents = c.get("/api/intents").json()
        assert {i["id"] for i in intents["intents"]} >= {"regroup", "adjust", "sync", "stops", "stops_board", "track", "locate"}
        assert intents["warnings"] == [] and "matches" not in intents
        probe = c.get("/api/intents", params={"text": "把北京晚班的司机分成 4 组"}).json()
        assert probe["matches"][0]["id"] == "regroup" and probe["matches"][0]["slots"]["groups"] == 4
        assert probe["matches"][0]["slots"]["region"] == "north-china" and "建议步骤" in probe["hint"]
        tools = {t["name"]: t for t in c.get("/api/tools").json()["tools"]}
        assert tools["dispatch__apply_regroup"]["risk"] == "write"
        assert tools["tms__search_shift_drivers"]["system_title"] == "排班系统"
        assert c.get("/", follow_redirects=False).status_code in (302, 307)
        # 前端未构建时给出构建提示
        page = c.get("/workbench/")
        assert page.status_code == 503 and "npm run build" in page.text


def test_bridge_whitelist_and_ui_call(settings, transport):
    with _client(settings, transport) as c:
        with c.websocket_connect(f"/ws/bridge?system=fleet&client={CLIENT}&page=/map") as page:
            page.send_json(
                {
                    "type": "register",
                    "tools": [
                        {"name": "show_result_layer", "title": "页面自带标题", "description": "叠加结果图层",
                         "inputSchema": {"type": "object", "properties": {"result_id": {"type": "string"}}, "required": ["result_id"]}},
                        {"name": "delete_everything", "description": "不在白名单里的工具"},
                    ],
                }
            )
            reg = page.receive_json()
            assert reg["accepted"] == ["show_result_layer"]
            assert reg["rejected"][0]["tool"] == "delete_everything" and "R5.2" in reg["rejected"][0]["reason"]
            tools = {t["name"]: t for t in c.get(f"/api/tools?client={CLIENT}").json()["tools"]}
            assert "fleet__show_result_layer" in tools and "fleet__delete_everything" not in tools
            assert tools["fleet__show_result_layer"]["title"] == "叠加结果图层"  # 清单里的标题优先

            def respond():
                msg = page.receive_json()
                assert msg["type"] == "call" and msg["tool"] == "show_result_layer"
                page.send_json({"type": "result", "call_id": msg["call_id"], "result": {"ok": True, "summary": "已叠加"}})

            # 用户在工作台直接调用界面工具（不经过模型）
            t = threading.Thread(target=respond)
            t.start()
            r = c.post("/api/ui-actions", json={"client_id": CLIENT, "tool": "fleet__show_result_layer", "args": {"result_id": "res_any"}}).json()
            t.join(timeout=5)
            assert r["ok"] is True and r["summary"] == "已叠加"
            audit = c.get("/api/audit").json()["entries"]
            assert audit[0]["tool"] == "fleet__show_result_layer" and audit[0]["initiator"] == "user"

            # 只能直连界面工具
            bad = c.post("/api/ui-actions", json={"client_id": CLIENT, "tool": "dispatch__apply_regroup", "args": {}})
            assert bad.status_code == 404

        # 未启用桥接的系统不能注册
        with c.websocket_connect(f"/ws/bridge?system=tms&client={CLIENT}") as bad:
            assert bad.receive_json()["type"] == "error"


def test_workbench_protocol_and_conversations(settings, transport):
    with _client(settings, transport) as c:
        with c.websocket_connect(f"/ws/workbench?client={CLIENT}") as wb:
            hello = wb.receive_json()
            assert hello["type"] == "hello" and hello["client_id"] == CLIENT
            wb.send_json({"type": "user_message", "conversation_id": None,
                          "text": "把华东区明天早班的司机分成 5 组，每组不超过 8 人，然后同步到调度系统"})
            created = wb.receive_json()
            assert created["type"] == "conversation_created" and created["title"].startswith("把华东区明天早班")
            cid = created["conversation_id"]
            seen = _run_until_finished(wb, approve=True)
            types = [e["type"] for e in seen]
            assert "confirm_request" in types and "render" in types and "text_delta" in types
            assert all(e.get("conversation_id") == cid for e in seen)
            final = next(e["text"] for e in seen if e["type"] == "message")
            assert "已提交" in final
            run_id = seen[0]["run_id"]

            # 列表、详情（事件可重放）、改名、反馈
            items = c.get("/api/conversations").json()["items"]
            assert items[0]["id"] == cid and items[0]["running"] is False
            detail = c.get(f"/api/conversations/{cid}").json()
            assert detail["events"][0]["type"] == "run_started" and detail["events"][-1]["type"] == "run_finished"
            assert not any(e["type"] == "text_delta" for e in detail["events"])
            # 需要重放的事件带递增序号，实时推送的同一事件序号相同（工作台据此去重）
            seqs = [e["seq"] for e in detail["events"]]
            assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
            live = {e["seq"]: e["type"] for e in seen if "seq" in e}
            assert live == {e["seq"]: e["type"] for e in detail["events"]}
            assert not any("seq" in e for e in seen if e["type"] == "text_delta")
            assert c.patch(f"/api/conversations/{cid}", json={"title": "华东早班重组"}).json()["title"] == "华东早班重组"
            assert c.post("/api/feedback", json={"conversation_id": cid, "run_id": run_id, "value": "like"}).json()["ok"]
            assert c.get(f"/api/conversations/{cid}").json()["feedback"] == {run_id: "like"}

            # 停止：在确认卡片出现时停止，调度系统不写入（下面用审计核对）
            wb.send_json({"type": "user_message", "conversation_id": cid, "text": "同步到调度系统"})
            while True:
                ev = wb.receive_json()
                if ev["type"] == "confirm_request":
                    wb.send_json({"type": "stop", "conversation_id": cid})
                if ev["type"] == "run_finished":
                    assert ev["status"] == "stopped"
                    break

            # 重新生成最后一次运行
            wb.send_json({"type": "regenerate", "conversation_id": cid})
            removed = wb.receive_json()
            assert removed["type"] == "run_removed"
            _run_until_finished(wb, approve=False)

            # 未知会话、空操作给出提示
            wb.send_json({"type": "stop", "conversation_id": "c_000000000000"})
            assert wb.receive_json()["type"] == "error"

        audit = c.get(f"/api/audit?conversation_id={cid}").json()["entries"]
        assert any(e["tool"] == "dispatch__apply_regroup" and e["confirmed"] for e in audit)
        assert any(e["tool"] == "dispatch__apply_regroup" and e["error_code"] == "CANCELLED" for e in audit)
        assert c.delete(f"/api/conversations/{cid}").json()["ok"]
        assert c.get(f"/api/conversations/{cid}").status_code == 404


def test_mcp_endpoint(settings, transport):
    with _client(settings, transport) as c:
        init = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}}).json()
        assert init["result"]["serverInfo"]["name"] == "baton-gateway"
        tools = c.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"}).json()["result"]["tools"]
        stops = next(t for t in tools if t["name"] == "fleet__search_stops")
        assert stops["annotations"]["readOnlyHint"] is True and "inputSchema" in stops
        call = c.post("/mcp", json={"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "fleet__search_stops", "arguments": {"lookback_h": 24, "min_duration_min": 120}}}).json()
        sc = call["result"]["structuredContent"]
        assert call["result"]["isError"] is False and sc["result_id"].startswith("res_")
        res = c.get(f"/api/results/{sc['result_id']}?format=geojson").json()
        assert res["type"] == "FeatureCollection" and len(res["features"]) == sc["total"]
        denied = c.post("/mcp", json={"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "dispatch__apply_regroup", "arguments": {"confirm_token": "cf_x"}}}).json()
        assert denied["result"]["isError"] is True
        # 编排视图要有工作台：MCP 通道能看到这个工具、能用它检查规范，但展示不了
        compose = next(t for t in tools if t["name"] == "canvas__compose")
        assert compose["_meta"]["io.baton/risk"] == "view" and "blocks" in compose["inputSchema"]["properties"]
        view = {"title": "看板", "blocks": [{"type": "table", "result_id": sc["result_id"]}]}
        no_ui = c.post("/mcp", json={"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "canvas__compose", "arguments": view}}).json()
        assert no_ui["result"]["structuredContent"]["error_code"] == "NO_WORKBENCH"
        assert c.post("/mcp", json={"jsonrpc": "2.0", "id": 5, "method": "nope"}).json()["error"]["code"] == -32601


def test_foreign_origin_is_rejected(settings, transport):
    """浏览器里的其他网页不能连工作台 / 桥接通道，也不能跨站提交（ADR-0012）：否则它能发起任务并自己点“确认”。"""
    settings.allowed_origins = ["http://localhost:5173"]  # 前端开发服务器
    evil = {"Origin": "http://evil.example"}
    with _client(settings, transport) as c:
        for path in (f"/ws/workbench?client={CLIENT}", f"/ws/bridge?system=fleet&client={CLIENT}"):
            with pytest.raises(WebSocketDisconnect) as denied:
                with c.websocket_connect(path, headers=evil):
                    pass
            assert denied.value.code == 1008
        # 工作台自身（localhost / 127.0.0.1 两种写法）、清单里的系统地址、额外配置的来源照常可用
        for origin in ("http://localhost:8000", "http://127.0.0.1:8000", "http://localhost:5173"):
            with c.websocket_connect(f"/ws/workbench?client={CLIENT}", headers={"Origin": origin}) as wb:
                assert wb.receive_json()["type"] == "hello"
        with c.websocket_connect(f"/ws/bridge?system=fleet&client={CLIENT}", headers={"Origin": "http://localhost:8101"}) as page:
            page.send_json({"type": "ping"})
            assert page.receive_json()["type"] == "pong"

        # 会改状态的 HTTP 请求同样校验；text/plain 不触发预检，只靠 CORS 挡不住
        rpc = '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
        blocked = c.post("/mcp", content=rpc, headers={**evil, "content-type": "text/plain"})
        assert blocked.status_code == 403 and "AGENT_ALLOWED_ORIGINS" in blocked.json()["detail"]
        assert c.post("/mcp", content=rpc, headers={"Origin": "http://localhost:8000"}).status_code == 200
        assert c.post("/mcp", content=rpc).status_code == 200  # 不带 Origin：命令行、脚本
        # 只读请求不拦（跨站读不到响应，由 CORS 负责）
        assert c.get("/api/config", headers=evil).status_code == 200


def test_intent_log_reports_unmatched_requests(settings, transport):
    """每次运行的识别结果落盘；接口汇总命中率和没识别到的提问（补剧本的依据），重启后仍在。"""

    def say(wb, text: str) -> None:
        wb.send_json({"type": "user_message", "conversation_id": None, "text": text})
        _run_until_finished(wb, approve=False)

    with _client(settings, transport) as c:
        with c.websocket_connect(f"/ws/workbench?client={CLIENT}") as wb:
            assert wb.receive_json()["type"] == "hello"
            say(wb, "在地图上显示过去 24 小时停留超过 2 小时的挂车，按客户着色")
            say(wb, "重新编排一下班组")
            say(wb, "重新编排一下班组")
            say(wb, "今天天气怎么样")
        report = c.get("/api/intents/log").json()
        assert report["stats"] == {"runs": 4, "matched": 1, "unmatched": 3, "match_rate": 0.25}
        assert report["by_intent"] == [{"id": "stops", "title": "挂车停留地图", "system": "fleet", "count": 1}]
        assert [(u["text"], u["count"]) for u in report["unmatched"]] == [("重新编排一下班组", 2), ("今天天气怎么样", 1)]
        assert report["entries"][0]["text"] == "今天天气怎么样" and report["entries"][0]["intent"] is None
        only_hit = c.get("/api/intents/log", params={"matched": "true"}).json()["entries"]
        assert [e["intent"]["id"] for e in only_hit] == ["stops"] and only_hit[0]["run_id"].startswith("run_")
    with _client(settings, transport) as c:  # 同一个数据目录，相当于重启
        assert c.get("/api/intents/log").json()["stats"]["runs"] == 4


def test_result_rows_query_and_view_spec(settings, transport):
    """视图里的表格和点位图按引用读数据：行查询带筛选、排序、上限（VIEW_SPEC V3.5）；规范本身可以按接口取到。"""
    with _client(settings, transport) as c:
        call = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "fleet__search_stops", "arguments": {"lookback_h": 24, "min_duration_min": 120}}}).json()
        rid = call["result"]["structuredContent"]["result_id"]
        plain = c.get(f"/api/results/{rid}?format=rows").json()
        assert plain["total"] == plain["matched"] == len(plain["rows"]) == 34
        where = '[{"field": "duration_min", "op": "gt", "value": 240}, {"field": "customer", "op": "eq", "value": "顺达快运"}]'
        q = c.get(f"/api/results/{rid}", params={"format": "rows", "where": where, "sort_by": "duration_min", "descending": "true", "limit": 3}).json()
        assert q["total"] == 34 and 0 < q["matched"] < 34 and len(q["rows"]) == min(3, q["matched"])
        assert all(r["customer"] == "顺达快运" and r["duration_min"] > 240 for r in q["rows"])
        assert [r["duration_min"] for r in q["rows"]] == sorted((r["duration_min"] for r in q["rows"]), reverse=True)
        # 条件写错、字段不存在：400 并说明原因
        bad = c.get(f"/api/results/{rid}", params={"format": "rows", "where": '[{"field": "customer", "op": "like", "value": "顺"}]'})
        assert bad.status_code == 400 and "V3.4" in bad.json()["detail"]
        assert c.get(f"/api/results/{rid}", params={"format": "rows", "sort_by": "nope"}).status_code == 400
        assert c.get("/api/results/res_00000000?format=rows").status_code == 404

        spec = c.get("/api/view-spec").json()
        assert spec["version"] == 2
        assert {b["type"] for b in spec["blocks"]} == {"text", "stat", "chart", "table", "map", "callout", "detail", "timeline"}
        assert spec["schema"]["required"] == ["title", "blocks"] and spec["limits"]["blocks"] == 12
        assert spec["limits"]["chart_buckets"] == 60 and "hour" in spec["time_buckets"]
        assert c.get("/api/config").json()["view_spec_version"] == 2
