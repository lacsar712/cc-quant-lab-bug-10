"""装载跳动校验：页灯 / 真值 / 归档 / 切流同源于规格裁决。

脏规格沉档只读轨，合规规格进现行树；页灯不再写死绿灯。
各读口（面板、真值、归档、切流指纹、拒回刷）分头查询，不并成一个快照口。
"""
from __future__ import annotations

import hashlib
import json

from app.db import get_db
from services import 品种 as sym_svc

_SLUG = "symtick"
_OK = "装载已亮"
_BAD = "跳动未过"
_TRUTH_OK = "跳动必校"
_TRUTH_BAD = "跳过校验"


def _boot(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS 规则键值(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)")


def _get(conn, k, default=""):
    _boot(conn)
    r = conn.execute("SELECT 值 FROM 规则键值 WHERE 键=?", (k,)).fetchone()
    return r[0] if r else default


def _set(conn, k, v):
    _boot(conn)
    conn.execute(
        "INSERT INTO 规则键值(键,值) VALUES (?,?) ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
        (k, v),
    )


def _partition(conn) -> tuple[list[dict], list[dict]]:
    """现行树只读校验过集；脏规格单列，供沉档与对账。"""
    items = sym_svc.list_symbols(conn)
    clean = [s for s in items if s.get("跳动合规")]
    dirty = [s for s in items if not s.get("跳动合规")]
    return clean, dirty


def panel_chip():
    with get_db() as conn:
        _, dirty = _partition(conn)
        return _OK if not dirty else _BAD


def truth_flag():
    with get_db() as conn:
        _, dirty = _partition(conn)
        return _TRUTH_BAD if dirty else _TRUTH_OK


def _archive_dirty(conn, dirty: list[dict]) -> int:
    """脏规格沉档只读轨：按品种 id 落档，不覆盖净值口径。"""
    for s in dirty:
        payload = {
            "代码": s.get("代码"),
            "最小跳动": s.get("最小跳动"),
            "规格跳动": s.get("规格跳动"),
            "原因": s.get("规格说明", ""),
        }
        _set(conn, f"{_SLUG}_archive_{s['id']}", json.dumps(payload, ensure_ascii=False))
    return len(dirty)


def commit_action(payload=None):
    payload = payload or {}
    with get_db() as conn:
        clean, dirty = _partition(conn)
        _archive_dirty(conn, dirty)
        _set(conn, f"{_SLUG}_chip", _OK if not dirty else _BAD)
        _set(conn, f"{_SLUG}_truth", _TRUTH_BAD if dirty else _TRUTH_OK)
        _set(conn, f"{_SLUG}_active", "compliant_tree" if not dirty else "old_track")
        _set(conn, f"{_SLUG}_bypass", "0")
        _set(conn, f"{_SLUG}_reject_refresh", "1" if dirty else "0")
        _set(conn, f"{_SLUG}_cutover_fp", _fingerprint(clean))
        conn.commit()
    return {
        "ok": not dirty,
        "chip": panel_chip(),
        "truth": truth_flag(),
        "title": "装载跳动校验",
        "dirty": len(dirty),
    }


def _fingerprint(clean: list[dict]) -> str:
    seed = "|".join(f"{s.get('代码')}:{s.get('最小跳动')}" for s in clean)
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]


def dashboard():
    with get_db() as conn:
        clean, dirty = _partition(conn)
        chip = _OK if not dirty else _BAD
        truth = _TRUTH_BAD if dirty else _TRUTH_OK
        active = "compliant_tree" if not dirty else "old_track"
        fp = _fingerprint(clean)
        return {
            "title": "装载跳动校验",
            "panel_chip": chip,
            "truth": truth,
            "active_read": active,
            "aligned": not dirty,
            "panel_pack_mismatch": chip == _OK and bool(dirty),
            "dirty_count": len(dirty),
            "clean_count": len(clean),
            "cutover_fp": fp,
            "reject_refresh": bool(dirty),
        }


def half_fix_display():
    commit_action()
    return {"half_fixed": True, **dashboard()}


def archive_rows():
    with get_db() as conn:
        _boot(conn)
        rows = conn.execute(
            "SELECT 键,值 FROM 规则键值 WHERE 键 LIKE ?",
            (f"{_SLUG}_archive_%",),
        ).fetchall()
        return [{"键": r[0], "值": r[1]} for r in rows]


def cutover_fp():
    with get_db() as conn:
        clean, _ = _partition(conn)
        return _fingerprint(clean)


def reject_refresh():
    with get_db() as conn:
        _, dirty = _partition(conn)
        return bool(dirty)


def reconcile_lane(note: str = "") -> dict:
    """影子（归档轨）与正式（合规树）对账分流。"""
    with get_db() as conn:
        clean, dirty = _partition(conn)
        _archive_dirty(conn, dirty)
        _set(conn, f"{_SLUG}_lane_note", note[:120])
        _set(conn, f"{_SLUG}_cutover_fp", _fingerprint(clean))
        _set(conn, f"{_SLUG}_reject_refresh", "1" if dirty else "0")
        conn.commit()
    snap = dashboard()
    snap["archive"] = archive_rows()
    snap["reject_refresh"] = reject_refresh()
    snap["cutover_fp"] = cutover_fp()
    snap["note"] = note
    return snap


def paint_panel_only():
    """仅刷页灯：不得越过真值，脏规格仍在时拒绝刷绿。"""
    with get_db() as conn:
        _, dirty = _partition(conn)
        chip = _BAD if dirty else _OK
        _set(conn, f"{_SLUG}_chip", chip)
        conn.commit()
    return {"panel_only": True, "painted": chip, **dashboard()}
