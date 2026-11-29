"""最小跳动规格校验：装载入口与品种树共读同一份合规结论。

规格真值以夹具 symbols.json 为准；库内规格必须与夹具一致且跳动为正，
才判合规。脏规格（非法跳动、与夹具对不上、缺夹具条目）一律不绿。
"""
from __future__ import annotations

import math

from app.config import Config
from services import 夹具 as fix_svc

_TICK_KEYS = ("最小跳动", "tick", "min_tick")


def _fixture_spec(code: str) -> dict | None:
    catalog = fix_svc.symbol_catalog_fixture()
    for item in catalog.get("items", []):
        if str(item.get("code") or "").strip() == code:
            return item
    return None


def _fixture_tick(item: dict | None) -> float | None:
    if not item:
        return None
    for key in _TICK_KEYS:
        if key in item:
            try:
                return float(item[key])
            except (TypeError, ValueError):
                return None
    return None


def is_valid_tick(tick) -> tuple[bool, str]:
    """最小跳动须为有限正数。"""
    try:
        value = float(tick)
    except (TypeError, ValueError):
        return False, "最小跳动不是数字"
    if not math.isfinite(value):
        return False, "最小跳动非有限值"
    if value <= 0:
        return False, f"最小跳动须为正（当前 {tick}）"
    return True, ""


def evaluate(sym: dict) -> tuple[bool, str, float | None]:
    """返回 (是否合规, 说明, 夹具规格跳动)。"""
    code = str(sym.get("代码") or "").strip()
    item = _fixture_spec(code)
    spec_tick = _fixture_tick(item)
    if item is None:
        return False, "夹具缺规格条目", None
    if spec_tick is None:
        return False, "夹具规格缺最小跳动", None
    ok, msg = is_valid_tick(spec_tick)
    if not ok:
        return False, f"夹具规格{msg}", spec_tick
    try:
        db_tick = float(sym.get("最小跳动"))
    except (TypeError, ValueError):
        return False, "库内最小跳动不是数字", spec_tick
    ok, msg = is_valid_tick(db_tick)
    if not ok:
        return False, f"库内{msg}", spec_tick
    if not math.isclose(db_tick, spec_tick, rel_tol=0, abs_tol=1e-12):
        return False, f"库内跳动 {db_tick} 与规格 {spec_tick} 不符", spec_tick
    return True, "", spec_tick


def annotate(sym: dict) -> dict:
    """给列表 / 详情 / 装载回执补上跳动合规裁决。"""
    ok, reason, spec_tick = evaluate(sym)
    out = dict(sym)
    out["跳动合规"] = ok
    out["规格说明"] = reason
    out["规格跳动"] = spec_tick
    return out
