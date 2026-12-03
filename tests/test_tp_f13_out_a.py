# -*- coding: utf-8 -*-
"""红测 A（pile_svc）：已出堆批偷回退正式渥堆，正式渥堆条数不得上涨。"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
os.environ["TEAPILE_DATA"] = tempfile.mkdtemp(prefix="tp_f13_out_a_")
sys.path.insert(0, str(ROOT / "backend"))

from db import DB_PATH, connect, ensure_db  # noqa: E402
from seed import seed_data  # noqa: E402
from services import pile_svc  # noqa: E402

OUT_PILE = "PILE-勐海01"


def fresh_db() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    ensure_db()
    seed_data()


def out_row() -> dict:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM pile_batch WHERE pile_no=? ORDER BY id DESC LIMIT 1", (OUT_PILE,)
        ).fetchone()
    assert row is not None
    return dict(row)


def counts() -> tuple[int, int]:
    with connect() as conn:
        official = conn.execute(
            "SELECT COUNT(*) AS c FROM pile_batch WHERE status='正式渥堆'"
        ).fetchone()["c"]
        total = conn.execute("SELECT COUNT(*) AS c FROM pile_batch").fetchone()["c"]
    return int(official), int(total)


def test_outbound_update_status_rejected() -> None:
    fresh_db()
    row = out_row()
    assert row["status"] == "已出堆"
    official_before, rows_before = counts()

    with pytest.raises(Exception) as ei:
        pile_svc.update_status(int(row["id"]), "正式渥堆", "dispatcher")
    assert "已出堆禁回退渥堆中" in str(ei.value)

    assert out_row()["status"] == "已出堆"
    assert counts() == (official_before, rows_before)


def test_outbound_revert_endpoint_helper_rejected() -> None:
    fresh_db()
    row = out_row()
    official_before, rows_before = counts()

    with pytest.raises(Exception) as ei:
        pile_svc.revert_to_official(int(row["id"]), "dispatcher")
    assert "已出堆禁回退渥堆中" in str(ei.value)

    assert out_row()["status"] == "已出堆"
    assert counts() == (official_before, rows_before)


def test_outbound_duplicate_create_rejected() -> None:
    fresh_db()
    official_before, rows_before = counts()

    with pytest.raises(Exception) as ei:
        pile_svc.create_item(
            {
                "pile_no": OUT_PILE,
                "intake_no": "IN-勐海-01",
                "target_moisture": 18,
                "status": "正式渥堆",
            },
            "dispatcher",
        )
    assert "已出堆禁回退渥堆中" in str(ei.value)

    assert out_row()["status"] == "已出堆"
    assert counts() == (official_before, rows_before)
