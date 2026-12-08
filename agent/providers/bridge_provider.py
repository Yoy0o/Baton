"""前端桥接中心：系统页面通过 agent-bridge.js 连上来，把界面上的已有操作注册成工具。

协议（JSON over WebSocket，/ws/bridge?system=&client=&page=）：
  页面 → 中心  {"type":"register","tools":[{name,title?,description,inputSchema}]}
                {"type":"view_state","state":{...},"page":{title,path,visible,controls?}}
                {"type":"result","call_id":"...","result":{ok,summary,data?,error?},"state":{...},"page":{...}}
  中心 → 页面  {"type":"registered","accepted":[...],"rejected":[{tool,reason}]}
                {"type":"call","call_id":"...","tool":"show_result_layer","args":{...}}

client 是工作台窗口 ID：页面被哪个工作台窗口内嵌，就优先为那个窗口的对话服务。

界面感知（ADR-0015）：这里同时保存“界面此刻是什么样”的两个来源——各页面上报的状态（state 是页面声明的，
page 是 SDK 自动采集的页面概况），和各工作台窗口上报的视线（用户在看哪个页签、哪个结果）。
界面工具的 result 带回执行后的状态，先更新状态再放行调用结果：模型的下一步看到的一定是操作之后的界面。
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from ..contracts import LOCAL_TOOL_RE, ToolError, ToolSpec, ok_envelope
from ..manifest import Manifest, full_name
from ..ui_context import WorkbenchState

log = logging.getLogger("agent.bridge")

VIEW_STATE_LIMIT = 2048  # 界面状态上限（R5.4）
UI_DATA_LIMIT = 8192  # 界面工具返回的 data 上限（R5.11）：页面内容不能无限制地进模型上下文
_PAGE_TEXT_LIMITS = {"title": 80, "path": 200}  # 页面概况里文字字段的长度上限（R5.9）
PAGE_CONTROLS_LIMIT = 20  # 页面概况里最多记几个可操作控件（R5.12）
_CONTROL_KINDS = {"input", "textarea", "select", "checkbox", "radio", "button", "link", "tab"}
_DEFAULT_SCHEMA = {"type": "object", "properties": {}}


@dataclass
class BridgeConn:
    id: str
    system: str
    client_id: str
    user: str
    page: str
    ws: Any
    tools: dict[str, dict[str, Any]] = field(default_factory=dict)
    view_state: dict[str, Any] = field(default_factory=dict)  # 页面用 provideViewState 声明的状态（R5.4）
    page_info: dict[str, Any] = field(default_factory=dict)  # SDK 自动采集的页面概况：title / path / visible（R5.9）、controls（R5.12）
    state_rev: int = 0  # 状态变过几次；由中心计数，页面不提供
    state_at: float = 0.0  # 状态最近一次变化的时间
    connected_at: float = field(default_factory=time.time)
    pending: dict[str, asyncio.Future] = field(default_factory=dict)


class BridgeHub:
    def __init__(self, manifests: dict[str, Manifest], on_change: Callable[[], Awaitable[None]] | None = None):
        self.manifests = manifests
        self.conns: dict[str, BridgeConn] = {}
        self.on_change = on_change
        # 各工作台窗口上报的视线（窗口 ID → WorkbenchState 的字段 + updated_at），窗口断开即清除
        self.workbench: dict[str, dict[str, Any]] = {}

    async def _changed(self) -> None:
        if self.on_change:
            try:
                await self.on_change()
            except Exception:  # 通知失败不影响桥接
                log.exception("bridge on_change failed")

    # ------------------------------------------------------------------ 连接
    async def serve(self, ws: WebSocket, system: str, client_id: str, user: str, page: str) -> None:
        await ws.accept()
        manifest = self.manifests.get(system)
        if manifest is None or not manifest.ui_bridge.enabled:
            await ws.send_json({"type": "error", "message": f"系统 {system} 未在接入清单中启用前端桥接（R5.2）"})
            await ws.close()
            return
        conn = BridgeConn(id=uuid.uuid4().hex[:8], system=system, client_id=client_id, user=user, page=page, ws=ws)
        self.conns[conn.id] = conn
        log.info("bridge connected: %s client=%s page=%s", system, client_id, page)
        try:
            while True:
                msg = await ws.receive_json()
                kind = msg.get("type")
                if kind == "register":
                    await self._register(conn, manifest, msg.get("tools") or [])
                elif kind == "view_state":
                    self._apply_state(conn, {"state": None, **msg})  # 旧版 SDK 不带 state 键时按空状态处理
                elif kind == "result":
                    self._apply_state(conn, msg)  # 先更新状态，再放行调用结果
                    fut = conn.pending.pop(msg.get("call_id", ""), None)
                    if fut and not fut.done():
                        fut.set_result(msg.get("result") or {})
                elif kind == "ping":
                    await ws.send_json({"type": "pong"})
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            self.conns.pop(conn.id, None)
            for fut in conn.pending.values():
                if not fut.done():
                    fut.set_exception(ToolError("UI_DISCONNECTED", f"{manifest.title} 页面已断开", "请重新打开该系统页面", True))
            log.info("bridge disconnected: %s client=%s", system, client_id)
            await self._changed()

    async def _register(self, conn: BridgeConn, manifest: Manifest, tools: list[dict[str, Any]]) -> None:
        accepted, rejected = [], []
        conn.tools = {}
        for t in tools:
            name = str(t.get("name", ""))
            decl = manifest.ui_tool(name)
            if not LOCAL_TOOL_RE.match(name):
                rejected.append({"tool": name, "reason": "工具名须为小写 snake_case（R1.2）"})
            elif decl is None:
                rejected.append({"tool": name, "reason": "未在接入清单 ui_bridge.tools 白名单中声明（R5.2）"})
            elif not str(t.get("description", "")).strip():
                rejected.append({"tool": name, "reason": "缺少 description（R6.1）"})
            else:
                conn.tools[name] = {
                    "title": decl.title or str(t.get("title") or "").strip()[:40] or name,
                    "description": str(t["description"]).strip()[:400],
                    "inputSchema": t.get("inputSchema") or _DEFAULT_SCHEMA,
                }
                accepted.append(name)
        await conn.ws.send_json({"type": "registered", "accepted": accepted, "rejected": rejected})
        if rejected:
            log.warning("bridge %s rejected tools: %s", manifest.system, rejected)
        await self._changed()

    # ------------------------------------------------------------------ 界面感知（ADR-0015）
    @staticmethod
    def _apply_state(conn: BridgeConn, msg: dict[str, Any]) -> None:
        """记下页面上报的状态。view_state 消息和界面工具的 result 消息都可以带 state / page；没带的那一项不动。"""
        changed = False
        if "state" in msg:
            state = msg["state"] if isinstance(msg["state"], dict) else {}
            if len(json.dumps(state, ensure_ascii=False, default=str)) > VIEW_STATE_LIMIT:
                state = {"warning": "界面状态超过 2KB，已忽略（R5.4）"}
            if state != conn.view_state:
                conn.view_state, changed = state, True
        if isinstance(msg.get("page"), dict):
            page: dict[str, Any] = {}
            for key, limit in _PAGE_TEXT_LIMITS.items():
                if isinstance(msg["page"].get(key), str):
                    page[key] = msg["page"][key][:limit]
            if isinstance(msg["page"].get("visible"), bool):
                page["visible"] = msg["page"]["visible"]
            if isinstance(msg["page"].get("controls"), list):
                # 可操作控件（R5.12）：只留名字和类型，名字是页面上的文字，限长后当数据用
                page["controls"] = [
                    {"name": c["name"].strip()[:40], "kind": c["kind"]}
                    for c in msg["page"]["controls"]
                    if isinstance(c, dict) and isinstance(c.get("name"), str) and c["name"].strip() and c.get("kind") in _CONTROL_KINDS
                ][:PAGE_CONTROLS_LIMIT]
            if page != conn.page_info:
                conn.page_info, changed = page, True
        if changed:
            conn.state_rev += 1
            conn.state_at = time.time()

    def set_workbench_state(self, client_id: str, raw: Any) -> bool:
        """记下某个工作台窗口上报的视线；格式不对的整条丢弃（保留上一次的）。"""
        try:
            state = WorkbenchState.model_validate(raw)
        except ValueError:
            log.debug("ignore malformed workbench_state from %s", client_id)
            return False
        self.workbench[client_id] = {**state.model_dump(), "updated_at": time.time()}
        return True

    def drop_workbench(self, client_id: str) -> None:
        self.workbench.pop(client_id, None)

    def page_states(self, client_id: str, user: str) -> dict[str, dict[str, Any]]:
        """各系统当前为这个窗口服务的页面及其状态（选页面的规则同 pick）。"""
        out = {}
        for system in self.manifests:
            conn = self.pick(system, client_id, user)
            if conn:
                out[system] = {
                    "in_window": bool(client_id) and conn.client_id == client_id,
                    "page": dict(conn.page_info),
                    "state": conn.view_state,
                    "rev": conn.state_rev,
                    "updated_at": conn.state_at or conn.connected_at,
                    "tools": sorted(conn.tools),
                }
        return out

    # ------------------------------------------------------------------ 选择与调用
    def pick(self, system: str, client_id: str, user: str) -> BridgeConn | None:
        """优先选内嵌在当前工作台窗口里的页面；没有则选同一用户最近连接的页面。"""
        candidates = [c for c in self.conns.values() if c.system == system and c.tools]
        same_client = [c for c in candidates if client_id and c.client_id == client_id]
        if same_client:
            return max(same_client, key=lambda c: c.connected_at)
        same_user = [c for c in candidates if c.user == user]
        return max(same_user, key=lambda c: c.connected_at) if same_user else None

    def specs_for(self, client_id: str, user: str) -> list[ToolSpec]:
        specs = []
        for system, manifest in self.manifests.items():
            conn = self.pick(system, client_id, user)
            if not conn:
                continue
            for local, info in conn.tools.items():
                decl = manifest.ui_tool(local)
                specs.append(
                    ToolSpec(
                        name=full_name(system, local),
                        system=system,
                        kind="ui",
                        title=info["title"],
                        description=info["description"],
                        input_schema=info["inputSchema"],
                        risk=decl.risk if decl else "view",
                    )
                )
        return specs

    def status(self) -> dict[str, list[dict[str, Any]]]:
        out: dict[str, list[dict[str, Any]]] = {s: [] for s, m in self.manifests.items() if m.ui_bridge.enabled}
        for c in self.conns.values():
            out.setdefault(c.system, []).append(
                {
                    "client_id": c.client_id,
                    "page": c.page,
                    "tools": sorted(c.tools),
                    "titles": {k: v["title"] for k, v in c.tools.items()},
                    "connected_at": c.connected_at,
                }
            )
        return out

    async def call(self, name: str, args: dict[str, Any], client_id: str, user: str, timeout_s: float) -> dict[str, Any]:
        system, _, local = name.partition("__")
        manifest = self.manifests.get(system)
        title = (manifest.ui_bridge.title or manifest.title) if manifest else system
        conn = self.pick(system, client_id, user)
        if conn is None or local not in conn.tools:
            raise ToolError(
                "UI_NOT_CONNECTED",
                f"{title} 界面当前未打开，无法执行 {name}",
                "请用户先在工作台打开该系统页面；或改用 canvas__show 在工作台画布展示",
            )
        call_id = uuid.uuid4().hex[:10]
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        conn.pending[call_id] = fut
        try:
            await conn.ws.send_json({"type": "call", "call_id": call_id, "tool": local, "args": args})
            result = await asyncio.wait_for(fut, timeout=timeout_s)
        except asyncio.TimeoutError:
            raise ToolError("UI_TIMEOUT", f"{title} 界面 {timeout_s:.0f} 秒内未完成 {local}", "稍后重试；耗时操作应改为后台任务（R5.3）", True) from None
        finally:
            conn.pending.pop(call_id, None)
        if not isinstance(result, dict):
            result = {"ok": True, "summary": str(result)}
        if result.get("ok") is False:
            err = result.get("error") or {}
            raise ToolError(
                str(err.get("code") or "UI_ERROR"),
                str(err.get("message") or result.get("summary") or "界面操作失败"),
                err.get("fix_hint"),
            )
        data = result.get("data")
        if data is not None and len(json.dumps(data, ensure_ascii=False, default=str)) > UI_DATA_LIMIT:
            raise ToolError(
                "UI_RESULT_TOO_LARGE",
                f"{title} 界面返回的数据超过 {UI_DATA_LIMIT // 1024}KB，没有交给模型（R5.11）",
                "缩小读取范围（只读某个区块、减少行数）；成批的数据改用该系统的查询接口工具，经 result_id 传递",
            )
        return ok_envelope(str(result.get("summary") or "界面操作已完成"), data=data)
