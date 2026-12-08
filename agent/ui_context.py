"""界面上下文：模型每一步看到的“界面此刻是什么样”（ADR-0015）。

来源有两个，都由浏览器主动上报、存在桥接中心的内存里：
- 工作台视线：工作台经 /ws/workbench 的 workbench_state 上报——工作区是否展开、停在哪个页签、打开的是哪个结果 / 视图；
- 页面状态：系统页面经 /ws/bridge 的 view_state 上报——SDK 自动采集的页面概况（标题、路径、是否可见、
  接入方允许 Agent 操作的控件）加页面用 provideViewState 声明的状态（R5.4）。

这里把两者拼成一份，系统提示词（prompt.py）和调试接口（GET /api/ui-context）读的是同一份，
所以工作台里“Agent 看到的界面”显示的就是模型拿到的内容。
页面上更细的内容不在这里：模型按需调用界面工具 read_page 读取（R5.10）；操作控件用 operate_page（R5.12，ADR-0016），都走网关。
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from .manifest import Manifest
    from .providers.bridge_provider import BridgeHub

# 工作区里不属于某个系统的页签
TAB_TITLES = {"views": "视图", "results": "结果", "tools": "工具", "audit": "审计"}
_SYS_TAB = "sys:"


class WorkbenchState(BaseModel):
    """工作台上报的视线（workbench_state 消息的 state）。格式不对的整条丢弃；ID 是否真的属于当前对话在 build 里再核对。"""

    model_config = ConfigDict(extra="ignore")

    workspace_open: bool = False
    tab: str = Field("", pattern=r"^(sys:[a-z][a-z0-9]{1,19}|views|results|tools|audit)?$")
    conversation_id: str | None = Field(None, pattern=r"^c_[0-9a-f]{12}$")
    result_id: str | None = Field(None, pattern=r"^res_[0-9a-f]{8}$")
    view_id: str | None = Field(None, pattern=r"^view_[0-9a-f]{8}$")


def build(
    hub: BridgeHub,
    manifests: Mapping[str, Manifest],
    *,
    client_id: str,
    user: str,
    session_id: str = "",
    results: Iterable[str] = (),  # 本对话里现有结果的 ID
    views: Iterable[dict[str, Any]] = (),  # 本对话里现有的视图（view 事件）
) -> dict[str, Any]:
    """某个工作台窗口此刻的界面上下文。`prompt` 是写进系统提示词的两行原文。"""
    wb = hub.workbench.get(client_id)
    pages: dict[str, dict[str, Any]] = {}
    for system, p in hub.page_states(client_id, user).items():
        m = manifests.get(system)
        visible = p["page"].get("visible")
        if wb is not None and p["in_window"]:
            # 页面内嵌在本窗口：页面只知道自己有没有尺寸，被别的页签或收起的工作区挡住要看工作台怎么说
            shown = bool(wb["workspace_open"]) and wb["tab"] == _SYS_TAB + system
            visible = shown if visible is None else bool(visible) and shown
        pages[system] = {"title": (m.ui_bridge.title or m.title) if m else system, **p, "visible": visible}
    focus = _focus(wb, manifests, session_id, set(results), {str(v.get("view_id")): str(v.get("title") or "") for v in views})
    return {"focus": focus, "pages": pages, "prompt": {"focus": describe_focus(focus), "pages": describe_pages(pages)}}


def _focus(
    wb: dict[str, Any] | None,
    manifests: Mapping[str, Manifest],
    session_id: str,
    results: set[str],
    views: dict[str, str],
) -> dict[str, Any] | None:
    if wb is None:
        return None
    tab = wb["tab"]
    system = tab[len(_SYS_TAB) :] if tab.startswith(_SYS_TAB) else None
    m = manifests.get(system or "")
    if system and m is None:  # 工作台报了一个没接入的系统：当作没报页签
        tab, system = "", None
    # 结果和视图是“这个对话”的：窗口正在看别的对话时，它们与当前运行无关
    same = bool(session_id) and wb.get("conversation_id") == session_id
    result_id = wb.get("result_id") if same and wb.get("result_id") in results else None
    view_id = wb.get("view_id") if same and wb.get("view_id") in views else None
    return {
        "workspace_open": bool(wb["workspace_open"]),
        "tab": tab,
        "tab_title": (m.ui_bridge.title or m.title) if m else TAB_TITLES.get(tab, ""),
        "system": system,
        "result_id": result_id,
        "view_id": view_id,
        "view_title": views.get(view_id or "") or None,
        "updated_at": wb.get("updated_at"),
    }


def describe_focus(focus: dict[str, Any] | None) -> str:
    """“用户当前看到的”：一句话，给模型理解“这个结果”“这张图”“屏幕上的”。"""
    if focus is None:
        return "未知（工作台没有上报，不要假设用户正看着哪个页签）"
    if not focus["workspace_open"]:
        return "工作区已收起，用户只看着对话。系统页面在后台照常可用，但用户看不到上面的变化：操作界面后，在答复里说明去工作区的哪个页签看"
    tab, title = focus["tab"], focus["tab_title"]
    if focus["system"]:
        return f"工作区当前页签是“{title}”（{focus['system']} 的系统页面）"
    if tab == "results":
        opened = f"打开的结果是 {focus['result_id']}" if focus["result_id"] else "没有打开本对话的结果"
        return f"工作区当前页签是“结果”，{opened}"
    if tab == "views":
        if not focus["view_id"]:
            return "工作区当前页签是“视图”，没有打开本对话的视图"
        name = f"（{focus['view_title']}）" if focus["view_title"] else ""
        return f"工作区当前页签是“视图”，打开的视图是 {focus['view_id']}{name}"
    return f"工作区当前页签是“{title}”" if title else "工作区已展开"


def describe_pages(pages: dict[str, dict[str, Any]]) -> str:
    """“各系统界面的状态”：只留模型用得上的——是否可见、页面概况、可操作的控件、页面声明的状态；修订号和时间只给调试接口。"""
    brief: dict[str, dict[str, Any]] = {}
    for system, p in pages.items():
        item: dict[str, Any] = {}
        if p.get("visible") is not None:
            item["visible"] = p["visible"]
        page = {k: v for k, v in (p.get("page") or {}).items() if k in ("title", "path") and v}
        if page:
            item["page"] = page
        controls = (p.get("page") or {}).get("controls") or []
        if controls and "operate_page" in (p.get("tools") or []):
            # operate_page 只能操作这些控件（R5.12）；写成“名字（类型）”，模型照名字引用
            item["operable"] = [f"{c['name']}（{c['kind']}）" for c in controls]
        item["state"] = p.get("state") or {}
        brief[system] = item
    return json.dumps(brief, ensure_ascii=False) if brief else "无"
