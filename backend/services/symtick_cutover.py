"""装载跳动校验切流：切流指纹与拒回刷跟随规格裁决。"""
from __future__ import annotations

from services import symtick as core


def board():
    snap = core.dashboard()
    d = dict(snap)
    d["cutover_fp"] = core.cutover_fp()
    d["reject_refresh"] = core.reject_refresh()
    return d


def append_cutover(ref_id: int, note: str = "") -> dict:
    core.reconcile_lane(note or f"cutover-{ref_id}")
    d = board()
    d["ref_id"] = ref_id
    d["panel_pack_mismatch"] = core.panel_chip() == "装载已亮" and d.get("dirty_count", 0) > 0
    return d


def stale_refresh_guard() -> dict:
    dirty = core.reject_refresh()
    return {
        "reject_refresh": dirty,
        "stale": dirty,
        "chip": core.panel_chip(),
    }
