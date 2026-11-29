# -*- coding: utf-8 -*-
"""争用失败测：双装载并发时不得绕过跳动校验。

并发发起「脏品种装载」与「干净品种装载」：
- 脏品种必须被拒，且不得留下 K 线 / 已装载 状态；
- 干净品种不得被脏品种的拒绝连坐，仍应装载成功。
"""
import asyncio

import pytest

pytestmark = pytest.mark.asyncio

DIRTY_CODE = "脏跳动主连"
CLEAN_CODE = "RB主连"


async def _login(client):
    resp = await client.post(
        "/api/login", json={"username": "admin", "password": "123456"}
    )
    assert resp.status_code == 200


async def _symbols(client):
    resp = await client.get("/api/symbols")
    assert resp.status_code == 200
    return (await resp.get_json()).get("items") or []


def _by_code(items, code):
    for row in items:
        if row["代码"] == code:
            return row
    return None


async def test_concurrent_load_still_gates_dirty_tick(client):
    await _login(client)
    items = await _symbols(client)
    dirty = _by_code(items, DIRTY_CODE)
    clean = _by_code(items, CLEAN_CODE)
    assert dirty is not None and clean is not None

    dirty_resp, clean_resp = await asyncio.gather(
        client.post(f"/api/symbols/{dirty['id']}/load"),
        client.post(f"/api/symbols/{clean['id']}/load"),
    )

    assert dirty_resp.status_code == 400
    dirty_json = await dirty_resp.get_json()
    assert dirty_json.get("ok") is False

    assert clean_resp.status_code == 200, "干净品种不得被连坐"
    clean_json = await clean_resp.get_json()
    assert clean_json.get("ok") is True

    items2 = await _symbols(client)
    assert _by_code(items2, DIRTY_CODE)["已装载"] == 0
    assert _by_code(items2, CLEAN_CODE)["已装载"] == 1

    bars = await client.get(f"/api/symbols/{dirty['id']}/klines")
    assert (await bars.get_json())["bars"] == []
