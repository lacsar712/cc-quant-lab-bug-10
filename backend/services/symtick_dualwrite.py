"""装载跳动校验双写：正式合规树与影子归档轨分流对账。"""
from __future__ import annotations

from services import symtick as core


def dual_board():
    snap = core.dashboard()
    snap["dual_chip"] = core.panel_chip()
    snap["archive_count"] = len(core.archive_rows())
    return snap


def apply_dualwrite(note: str = "") -> dict:
    core.reconcile_lane(note or "dualwrite")
    out = dual_board()
    out["truth"] = core.truth_flag()
    out["archive"] = core.archive_rows()
    return out


def mirror_live_flag(live: str = "") -> dict:
    """镜像轨读数与正式轨分开取，禁止并成一个快照口。"""
    dash = core.dashboard()
    return {
        "live_flag": live or "",
        "dual_chip": core.panel_chip(),
        "official_truth": dash.get("truth"),
        "mismatch": core.panel_chip() == "装载已亮" and dash.get("dirty_count", 0) > 0,
    }
