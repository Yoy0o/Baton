"""结果仓库：工具产出的列表数据都存成带类型的结果对象，模型只拿 result_id 句柄。

结果类型：
- table               行列数据            data = {"rows": [...]}
- feature_collection  GeoJSON 要素集合     data = FeatureCollection
- group_plan          分组方案            data = FeatureCollection + groups + params
- object              单个对象            data = {...}
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .contracts import PREVIEW_ROWS, ToolError

log = logging.getLogger("agent.results")

RESULT_TYPES = ("table", "feature_collection", "group_plan", "object")
_SWEEP_INTERVAL_S = 600  # 写入新结果时顺带清理过期结果，最多每 10 分钟一次
MAX_ROWS = 5000  # 单个结果的行数上限（接入规则 R2.4）

_LNG_KEYS = ("lng", "lon", "longitude")
_LAT_KEYS = ("lat", "latitude")
_LIST_KEYS = ("items", "data", "results", "rows", "records", "list")


@dataclass
class Result:
    id: str
    type: str
    owner: str
    session_id: str
    summary: str
    data: Any
    total: int | None = None
    fields: list[str] = field(default_factory=list)
    source: dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    expires_at: float = 0.0

    def meta(self) -> dict[str, Any]:
        return {
            "result_id": self.id,
            "result_type": self.type,
            "summary": self.summary,
            "total": self.total,
            "fields": self.fields,
            "source": self.source,
            "created_at": self.created_at,
        }


class ResultStore:
    def __init__(self, data_dir: Path, ttl_s: int = 24 * 3600):
        self.dir = Path(data_dir) / "results"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.ttl_s = ttl_s
        self._mem: dict[str, Result] = {}
        self._last_sweep = 0.0
        self._load_all()

    def _load_all(self) -> None:
        """启动时读回未过期的结果（重启后“本会话已有结果”和结果引用照常可用），顺带删掉过期的文件。"""
        now = time.time()
        for path in self.dir.glob("res_*.json"):
            try:
                res = Result(**json.loads(path.read_text(encoding="utf-8")))
            except Exception as e:  # 单个文件损坏不影响其他结果
                log.warning("skip broken result file %s: %s", path.name, e)
                continue
            if res.expires_at and res.expires_at < now:
                self._unlink(res.id)
            else:
                self._mem[res.id] = res
        self._last_sweep = now

    def _unlink(self, result_id: str) -> None:
        try:
            (self.dir / f"{result_id}.json").unlink(missing_ok=True)
        except OSError:
            pass

    def sweep(self, now: float | None = None) -> int:
        """清理过期结果（内存和磁盘），返回清理的个数。过期的结果本来就读不到（RESULT_EXPIRED），留着只占空间。"""
        now = time.time() if now is None else now
        expired = [r.id for r in self._mem.values() if r.expires_at and r.expires_at < now]
        for rid in expired:
            self._mem.pop(rid, None)
            self._unlink(rid)
        self._last_sweep = now
        return len(expired)

    def put(
        self,
        type_: str,
        data: Any,
        *,
        owner: str,
        session_id: str,
        summary: str,
        source: dict[str, Any] | None = None,
        total: int | None = None,
        fields: list[str] | None = None,
    ) -> Result:
        if type_ not in RESULT_TYPES:
            raise ValueError(f"unknown result type {type_}")
        res = Result(
            id="res_" + uuid.uuid4().hex[:8],
            type=type_,
            owner=owner,
            session_id=session_id,
            summary=summary,
            data=data,
            total=total,
            fields=fields or [],
            source=source or {},
        )
        res.expires_at = res.created_at + self.ttl_s
        if res.created_at - self._last_sweep > _SWEEP_INTERVAL_S:
            self.sweep(res.created_at)
        self._mem[res.id] = res
        try:
            (self.dir / f"{res.id}.json").write_text(json.dumps(asdict(res), ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass  # 持久化失败不影响本次会话
        return res

    def get(self, result_id: str, owner: str | None = None) -> Result:
        res = self._mem.get(result_id)
        if res is None:
            path = self.dir / f"{result_id}.json"
            if path.exists() and path.parent == self.dir:
                res = Result(**json.loads(path.read_text(encoding="utf-8")))
                self._mem[res.id] = res
        if res is None:
            raise ToolError(
                "RESULT_NOT_FOUND",
                f"结果 {result_id} 不存在",
                "使用本会话工具返回的 result_id，不要自行编造或改写 ID",
            )
        if owner is not None and res.owner != owner:
            raise ToolError("RESULT_FORBIDDEN", f"无权访问结果 {result_id}")
        if res.expires_at and res.expires_at < time.time():
            raise ToolError("RESULT_EXPIRED", f"结果 {result_id} 已过期", "重新调用产生该结果的工具")
        return res

    def list_for_session(self, session_id: str) -> list[Result]:
        return [r for r in self._mem.values() if r.session_id == session_id]


# ---------------------------------------------------------------- 格式转换


def is_result_id(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("res_") and len(value) <= 40


def _coord_keys(row: dict[str, Any]) -> tuple[str, str] | None:
    for lk in _LNG_KEYS:
        for ak in _LAT_KEYS:
            if isinstance(row.get(lk), (int, float)) and isinstance(row.get(ak), (int, float)):
                return lk, ak
    return None


def rows_to_features(rows: list[dict[str, Any]], lng_key: str, lat_key: str) -> list[dict[str, Any]]:
    feats = []
    for row in rows:
        lng, lat = row.get(lng_key), row.get(lat_key)
        if not isinstance(lng, (int, float)) or not isinstance(lat, (int, float)):
            continue
        props = {k: v for k, v in row.items() if k not in (lng_key, lat_key)}
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lng, lat]}, "properties": props})
    return feats


def feature_rows(features: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for f in features:
        row = dict(f.get("properties") or {})
        geom = f.get("geometry") or {}
        if geom.get("type") == "Point":
            lng, lat = geom["coordinates"][:2]
            row["lng"], row["lat"] = round(lng, 6), round(lat, 6)
        elif geom:
            row["geometry_type"] = geom.get("type")
        rows.append(row)
    return rows


def rows_of(res: Result) -> list[dict[str, Any]]:
    if res.type == "table":
        return list(res.data.get("rows", []))
    if res.type in ("feature_collection", "group_plan"):
        return feature_rows(res.data.get("features", []))
    if res.type == "object":
        return [res.data] if isinstance(res.data, dict) else []
    return []


def geojson_of(res: Result) -> dict[str, Any]:
    if res.type in ("feature_collection", "group_plan"):
        return {"type": "FeatureCollection", "features": res.data.get("features", [])}
    rows = rows_of(res)
    keys = _coord_keys(rows[0]) if rows else None
    if not keys:
        raise ToolError(
            "RESULT_NOT_SPATIAL",
            f"结果 {res.id}（{res.type}）不含坐标，无法作为空间数据使用",
            "改用带坐标的结果，如位置查询返回的 result_id",
        )
    return {"type": "FeatureCollection", "features": rows_to_features(rows, *keys)}


def ids_of(res: Result, field_name: str) -> list[Any]:
    rows = rows_of(res)
    ids = [r[field_name] for r in rows if field_name in r and r[field_name] is not None]
    if not ids:
        available = sorted({k for r in rows[:20] for k in r})
        raise ToolError(
            "RESULT_FIELD_MISSING",
            f"结果 {res.id} 中没有字段 {field_name}",
            f"可用字段：{', '.join(available) or '无'}；请换用包含 {field_name} 的结果",
        )
    return ids


def group_plan_of(res: Result) -> list[dict[str, Any]]:
    if res.type != "group_plan":
        raise ToolError(
            "RESULT_TYPE_MISMATCH",
            f"需要分组方案（group_plan），但 {res.id} 是 {res.type}",
            "先调用 analytics__run_grouping 生成分组方案",
        )
    return [{"group_no": g["group_no"], "member_ids": list(g["member_ids"])} for g in res.data.get("groups", [])]


def convert(res: Result, as_: str, field_name: str | None = None) -> Any:
    """把结果对象转换成某个参数需要的形态（接入规则 R4.2）。"""
    if as_ == "ids":
        return ids_of(res, field_name or "id")
    if as_ == "rows":
        return rows_of(res)
    if as_ == "geojson":
        return geojson_of(res)
    if as_ == "group_plan":
        return group_plan_of(res)
    raise ToolError("BAD_RESULT_CONVERSION", f"不支持的结果转换方式 {as_}")


# ---------------------------------------------------------------- API 返回值归类


def _dig(payload: Any, path: str) -> Any:
    cur = payload
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def classify_payload(payload: Any, list_path: str | None = None, forced: str = "auto") -> tuple[str, Any]:
    """把系统接口的返回值归类为结果类型。返回 (type, data)。"""
    if forced == "object":
        return "object", payload
    if isinstance(payload, dict) and payload.get("type") == "FeatureCollection" and forced in ("auto", "feature_collection"):
        return "feature_collection", {"type": "FeatureCollection", "features": payload.get("features", [])}

    items: Any = None
    if list_path:
        items = _dig(payload, list_path)
    elif isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        for key in _LIST_KEYS:
            if isinstance(payload.get(key), list):
                items = payload[key]
                break
    if not isinstance(items, list):
        return "object", payload

    items = items[:MAX_ROWS]
    dict_rows = [r for r in items if isinstance(r, dict)]
    if not dict_rows:
        return "table", {"rows": [{"value": v} for v in items]}
    keys = _coord_keys(dict_rows[0])
    if keys and forced in ("auto", "feature_collection"):
        return "feature_collection", {"type": "FeatureCollection", "features": rows_to_features(dict_rows, *keys)}
    return "table", {"rows": dict_rows}


def field_names(rows: list[dict[str, Any]]) -> list[str]:
    seen: dict[str, None] = {}
    for row in rows[:50]:
        for k in row:
            seen.setdefault(k, None)
    return list(seen)


def preview_rows(rows: list[dict[str, Any]], n: int = PREVIEW_ROWS) -> list[dict[str, Any]]:
    out = []
    for row in rows[:n]:
        out.append({k: (round(v, 5) if isinstance(v, float) else v) for k, v in row.items()})
    return out


# ---------------------------------------------------------------- 行查询与聚合
# 视图规范（docs/VIEW_SPEC.md 第 3 节）的筛选和聚合只在这里实现一份：编排视图时平台用它算指标和图表，
# 工作台读表格、点位图的数据时（GET /api/results/{id}?format=rows&where=…）也用它，两边不会不一致。

WHERE_OPS = ("eq", "ne", "gt", "gte", "lt", "lte", "in", "contains")
AGG_OPS = ("count", "distinct", "sum", "avg", "min", "max")
EMPTY_LABEL = "（空）"  # 分组字段为空时的类别名
OTHER_LABEL = "其他"  # 超出上限的类别合并成的一类


def _number(v: Any) -> float | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _compare(a: Any, b: Any) -> int | None:
    """比较两个值：都是数字按数值，否则按文本（带时区的 ISO 时间按文本比较就是按时间先后）。有一边为空时无法比较。"""
    if a is None or b is None:
        return None
    x, y = _number(a), _number(b)
    if x is None or y is None:
        x, y = str(a), str(b)  # type: ignore[assignment]
    return (x > y) - (x < y)  # type: ignore[operator]


def _test(value: Any, op: str, target: Any) -> bool:
    if op == "in":
        return any(_compare(value, t) == 0 for t in (target if isinstance(target, list) else [target]))
    if op == "contains":
        if isinstance(value, list):  # 多值字段（如技能列表）：包含这个元素
            return any(_compare(v, target) == 0 for v in value)
        return value is not None and str(target) in str(value)
    if isinstance(value, list) and op in ("eq", "ne"):  # 多值字段的 eq 按“含有”理解，ne 取反
        hit = any(_compare(v, target) == 0 for v in value)
        return hit if op == "eq" else not hit
    c = _compare(value, target)
    if c is None:
        return op == "ne" and value is None and target is not None
    return {"eq": c == 0, "ne": c != 0, "gt": c > 0, "gte": c >= 0, "lt": c < 0, "lte": c <= 0}[op]


def filter_rows(rows: list[dict[str, Any]], where: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """按条件筛选行；多个条件是“并且”。条件形如 {"field": "customer", "op": "eq", "value": "华东冷链"}。"""
    if not where:
        return rows
    return [r for r in rows if all(_test(r.get(c["field"]), c["op"], c.get("value")) for c in where)]


def sort_rows(rows: list[dict[str, Any]], field_name: str, descending: bool = False) -> list[dict[str, Any]]:
    """按一个字段排序：数字在前按数值、其余按文本，空值始终排在最后。"""

    def key(r: dict[str, Any]) -> tuple[int, Any]:
        n = _number(r.get(field_name))
        return (0, n) if n is not None else (1, str(r.get(field_name)))

    present = sorted((r for r in rows if r.get(field_name) is not None), key=key, reverse=descending)
    return present + [r for r in rows if r.get(field_name) is None]


def has_coords(row: dict[str, Any]) -> bool:
    return _coord_keys(row) is not None


def is_spatial(res: Result, rows: list[dict[str, Any]]) -> bool:
    """结果能不能当点位用：本身是要素集合 / 分组方案（哪怕暂时一个点都没有），或者行里带经纬度。"""
    return res.type in ("feature_collection", "group_plan") or any(has_coords(r) for r in rows[:50])


def require_fields(res: Result, rows: list[dict[str, Any]], names: Iterable[str | None]) -> None:
    """引用的字段必须在结果里（视图规范 V3.2）；不在时告诉模型有哪些字段可用。"""
    available = res.fields or field_names(rows)
    missing = [n for n in dict.fromkeys(names) if n and n not in available]
    if missing:
        raise ToolError(
            "FIELD_NOT_FOUND",
            f"结果 {res.id} 没有字段 {'、'.join(missing)}（V3.2）",
            f"可用字段：{', '.join(available) or '无'}",
        )


def aggregate(rows: list[dict[str, Any]], op: str, field_name: str | None = None) -> int | float | None:
    """对一组行求一个数（V3.3）。没有可算的值时返回 None（界面显示为“—”），不当作 0。"""
    if op == "count":
        return len(rows) if not field_name else sum(1 for r in rows if r.get(field_name) is not None)
    values = [r.get(field_name) for r in rows if r.get(field_name) is not None]
    if op == "distinct":
        flat = [x for v in values for x in (v if isinstance(v, list) else [v])]
        return len({json.dumps(x, ensure_ascii=False, sort_keys=True, default=str) for x in flat})
    nums = [n for n in map(_number, values) if n is not None]
    if not nums:
        return None
    value = {"sum": sum(nums), "avg": sum(nums) / len(nums), "min": min(nums), "max": max(nums)}[op]
    return int(value) if float(value).is_integer() else round(value, 2)


def has_numbers(rows: list[dict[str, Any]], field_name: str) -> bool:
    return any(_number(r.get(field_name)) is not None for r in rows)


def group_aggregate(
    rows: list[dict[str, Any]], group_by: str, op: str, field_name: str | None = None, *, sort: str = "value", limit: int = 12
) -> tuple[list[dict[str, Any]], int]:
    """按一个字段分组后对每组求一个数，返回（[{label, value}]，被省略的类别数）。

    - 分组字段的值是列表（如技能）时按元素分别计入；为空的归到“（空）”。
    - sort="value" 按数值从大到小，"label" 按类别名（都是数字时按数值）。
    - 类别多于 limit：count / sum 把超出的合并成“其他”（总量不变）；其余聚合没法合并，直接省略并在返回值里说明省略了几类。
    """
    buckets: dict[str, list[dict[str, Any]]] = {}
    keys: dict[str, Any] = {}
    for r in rows:
        raw = r.get(group_by)
        for v in raw if isinstance(raw, list) and raw else [raw]:
            label = EMPTY_LABEL if v is None or v == "" or v == [] else str(v)
            buckets.setdefault(label, []).append(r)
            keys.setdefault(label, v)
    series = [{"label": label, "value": aggregate(members, op, field_name)} for label, members in buckets.items()]
    if sort == "label":
        numeric = all(_number(keys[s["label"]]) is not None for s in series)
        series.sort(key=lambda s: keys[s["label"]] if numeric else s["label"])
    else:
        series.sort(key=lambda s: (s["value"] is None, -(s["value"] or 0)))
    if len(series) <= limit:
        return series, 0
    if op in ("count", "sum"):
        head, tail = series[: limit - 1], series[limit - 1 :]  # 排在后面的类别合并成一类，放在最后
        head.append({"label": OTHER_LABEL, "value": aggregate([{"v": s["value"]} for s in tail], "sum", "v")})
        return head, 0
    return series[:limit], len(series) - limit
