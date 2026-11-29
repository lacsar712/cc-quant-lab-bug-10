# -*- coding: utf-8 -*-
"""失败测乙：脏规格被误标合规绿（校验层与品种树都必须看规格真值）。

- 列表要把脏品种标成 跳动合规=False，不能只画绿。
- 品种树只读校验通过集：非法跳动品种不得进树。
- 规格详情要暴露夹具规格跳动真值。
- 库内跳动与夹具规格不符（此处 RB 主连被改成 0.25）同样判脏。
"""
import sqlite3

import pytest

pytestmark = pytest.mark.asyncio

DIRTY_CODE = "脏跳动主连"
CLEAN_CODE = "IF主连"
MISMATCH_CODE = "RB主连"


async def _login(client):
    resp = await client.post(
        "/api/login", json={"username": "admin", "password": "123456"}
    )
    assert resp.status_code == 200


async def _symbols(client):
    resp = await client.get("/api/symbols")
    assert resp.status_code == 200
    return (await resp.get_json()).get("items") or []


async def _tree_codes(client):
    resp = await client.get("/api/symbols/tree")
    assert resp.status_code == 200
    tree = (await resp.get_json()).get("tree") or []
    return [c["代码"] for g in tree for c in (g.get("children") or [])]


def _by_code(items, code):
    for row in items:
        if row["代码"] == code:
            return row
    return None


async def test_dirty_spec_not_green_and_kept_out_of_tree(client):
    await _login(client)
    items = await _symbols(client)

    dirty = _by_code(items, DIRTY_CODE)
    assert dirty is not None, "夹具脏跳动品种未入库"
    assert dirty.get("跳动合规") is False, "脏规格不得被标合规绿"
    assert dirty.get("规格说明"), "脏规格需给出原因"

    clean = _by_code(items, CLEAN_CODE)
    assert clean is not None
    assert clean.get("跳动合规") is True

    codes = await _tree_codes(client)
    assert DIRTY_CODE not in codes, "非法跳动品种不得进树"
    assert CLEAN_CODE in codes

    detail = await client.get(f"/api/symbols/{dirty['id']}")
    assert detail.status_code == 200
    detail_json = await detail.get_json()
    assert detail_json.get("跳动合规") is False
    assert float(detail_json.get("规格跳动")) == 0.0

    # 库内跳动与夹具规格真值不符：同样判脏、同样不得进树。
    from app.config import Config

    conn = sqlite3.connect(Config.database())
    try:
        conn.execute("UPDATE 品种 SET 最小跳动=0.25 WHERE 代码=?", (MISMATCH_CODE,))
        conn.commit()
    finally:
        conn.close()

    items2 = await _symbols(client)
    mismatch = _by_code(items2, MISMATCH_CODE)
    assert mismatch is not None
    assert mismatch.get("跳动合规") is False, "规格对不上仍须判红"
    assert MISMATCH_CODE not in await _tree_codes(client)
