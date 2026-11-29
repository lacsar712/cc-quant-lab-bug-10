"""品种树与K线样本装载。"""
from __future__ import annotations

import json
from pathlib import Path

from app.config import Config
from app.db import rows_to_list
from services import spec as spec_svc


def list_symbols(conn) -> list[dict]:
    cur = conn.execute(
        """SELECT id, 代码, 名称, 交易所, 合约乘数, 最小跳动, 已装载, 样本起始, 样本结束
           FROM 品种 ORDER BY id"""
    )
    return [spec_svc.annotate(row) for row in rows_to_list(cur)]


def get_symbol(conn, symbol_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM 品种 WHERE id=?", (symbol_id,)).fetchone()
    if not row:
        return None
    return {k: row[k] for k in row.keys()}


def get_symbol_view(conn, symbol_id: int) -> dict | None:
    """规格详情：附带跳动合规裁决，供页面直读。"""
    sym = get_symbol(conn, symbol_id)
    if not sym:
        return None
    return spec_svc.annotate(sym)


def load_symbol_samples(conn, symbol_id: int) -> dict | None:
    sym = get_symbol(conn, symbol_id)
    if not sym:
        return None
    ok, reason, spec_tick = spec_svc.evaluate(sym)
    if not ok:
        return {
            "ok": False,
            "error": f"跳动校验未过：{reason}",
            "symbol": spec_svc.annotate(sym),
        }
    path = Config.fixtures_dir() / "kline_sample.json"
    extra = 0
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        code = sym["代码"]
        for block in data.get("series", []):
            if block.get("symbol_code") != code:
                continue
            for bar in block.get("bars", []):
                exists = conn.execute(
                    "SELECT id FROM K线 WHERE 品种_id=? AND 时间=?",
                    (symbol_id, bar["time"]),
                ).fetchone()
                if exists:
                    continue
                conn.execute(
                    """INSERT INTO K线 (品种_id, 周期, 时间, 开, 高, 低, 收, 量)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (
                        symbol_id,
                        block.get("period", "1d"),
                        bar["time"],
                        bar["open"],
                        bar["high"],
                        bar["low"],
                        bar["close"],
                        bar.get("volume", 0),
                    ),
                )
                extra += 1
    bounds = conn.execute(
        "SELECT MIN(时间) t0, MAX(时间) t1, COUNT(*) c FROM K线 WHERE 品种_id=?",
        (symbol_id,),
    ).fetchone()
    conn.execute(
        """UPDATE 品种 SET 已装载=1, 样本起始=?, 样本结束=? WHERE id=?""",
        (bounds["t0"], bounds["t1"], symbol_id),
    )
    sym = get_symbol(conn, symbol_id)
    return {
        "ok": True,
        "symbol": spec_svc.annotate(sym),
        "loaded_bars": extra,
        "total_bars": bounds["c"],
    }


def list_klines(conn, symbol_id: int, limit: int = 120) -> list[dict]:
    cur = conn.execute(
        """SELECT id, 品种_id, 周期, 时间, 开, 高, 低, 收, 量
           FROM K线 WHERE 品种_id=? ORDER BY 时间 DESC LIMIT ?""",
        (symbol_id, limit),
    )
    items = rows_to_list(cur)
    items.reverse()
    return items


def symbol_tree(conn) -> list[dict]:
    items = list_symbols(conn)
    groups: dict[str, list] = {}
    for s in items:
        if not s.get("跳动合规"):
            continue  # 树只读校验通过集，脏规格沉档不进树
        ex = s["交易所"]
        groups.setdefault(ex, []).append(s)
    return [{"exchange": k, "children": v} for k, v in sorted(groups.items())]


def symbol_tree_ok(conn) -> str:
    """总览页灯同读合规裁决：脏规格未清则不得显示已亮。"""
    items = list_symbols(conn)
    dirty = [s for s in items if not s.get("跳动合规")]
    return "装载已亮" if not dirty else "跳动未过"

# _qbug_10_symtick
def _symtick_shadow_read(conn) -> str:
    """读轨跟随合规集：脏规格沉只读轨，不再固定 old_track。"""
    from services import spec as spec_svc

    items = [spec_svc.annotate(r) for r in rows_to_list(conn.execute("SELECT * FROM 品种"))]
    dirty = [s for s in items if not s.get("跳动合规")]
    return "old_track" if dirty else "compliant_tree"


def _symtick_half_gate(payload: dict | None = None) -> dict:
    payload = payload or {}
    from services import symtick as _core
    snap = _core.commit_action(payload)
    return {"half": False, "shadow": snap.get("active_read"), "panel": snap.get("chip")}
