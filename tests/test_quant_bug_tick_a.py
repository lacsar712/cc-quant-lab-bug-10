# -*- coding: utf-8 -*-
"""失败测甲：脏跳动品种仍装载成功（装载入口必须先校验最小跳动）。

复现：夹具 symbols.json 中「脏跳动主连」的 tick 为非法值 0，种子照单入库。
修复前：POST /api/symbols/<id>/load 直接写 K 线并把 已装载 置 1。
"""
import pytest

pytestmark = pytest.mark.asyncio

DIRTY_CODE = "脏跳动主连"


async def _login(client):
    resp = await client.post(
        "/api/login", json={"username": "admin", "password": "123456"}
    )
    assert resp.status_code == 200


async def _symbols(client):
    resp = await client.get("/api/symbols")
    assert resp.status_code == 200
    return (await resp.get_json()).get("items") or []


async def _find(client, code):
    for row in await _symbols(client):
        if row["代码"] == code:
            return row
    return None


async def test_dirty_tick_symbol_load_rejected(client):
    await _login(client)
    dirty = await _find(client, DIRTY_CODE)
    assert dirty is not None, "夹具脏跳动品种未入库"
    assert dirty["已装载"] == 0

    resp = await client.post(f"/api/symbols/{dirty['id']}/load")
    assert resp.status_code == 400
    body = await resp.get_json()
    assert body.get("ok") is False
    assert body.get("error")

    after = await _find(client, DIRTY_CODE)
    assert after["已装载"] == 0, "脏跳动品种不得被标记已装载"

    bars = await client.get(f"/api/symbols/{dirty['id']}/klines")
    assert (await bars.get_json())["bars"] == []
