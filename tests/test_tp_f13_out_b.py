# -*- coding: utf-8 -*-
"""红测 B（store_svc）：回退对账灯不得把已出堆涂成可回渥堆中绿。"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["TEAPILE_DATA"] = tempfile.mkdtemp(prefix="tp_f13_out_b_")
sys.path.insert(0, str(ROOT / "backend"))

from db import DB_PATH, connect, ensure_db  # noqa: E402
from seed import seed_data  # noqa: E402
from services import store_svc  # noqa: E402

OUT_PILE = "PILE-勐海01"


def fresh_db() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    ensure_db()
    seed_data()


def test_revert_ledger_paints_outbound_red() -> None:
    fresh_db()
    ledger = store_svc.revert_ledger()
    assert isinstance(ledger.get("items"), list)
    entry = next(i for i in ledger["items"] if i["pile_no"] == OUT_PILE)

    # 出堆态：对账灯必须是红，且拒因亮在干仓侧详情。
    assert entry["outbound"] is True
    assert entry["light"] == "red"
    assert "已出堆禁回退渥堆中" in entry["text"]
    assert entry["status"] == "已出堆"


def test_no_outbound_pile_is_green() -> None:
    fresh_db()
    ledger = store_svc.revert_ledger()
    bad = [i for i in ledger["items"] if i["outbound"] and i["light"] != "red"]
    assert not bad, bad
    assert ledger["outbound_green_count"] == 0


def test_dry_store_state_carries_outbound_flag() -> None:
    fresh_db()
    state = store_svc.outbound_state(OUT_PILE)
    assert state["outbound"] is True
    assert state["status"] == "已出堆"
    assert state["revert_allowed"] is False
    assert "已出堆禁回退渥堆中" in state["reason"]
    with connect() as conn:
        assert conn.execute(
            "SELECT COUNT(*) AS c FROM dry_store WHERE pile_no=? AND status='已干仓'", (OUT_PILE,)
        ).fetchone()["c"] == 1
