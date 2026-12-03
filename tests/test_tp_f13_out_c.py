# -*- coding: utf-8 -*-
"""红测 C（pile_gate/pile_svc 读侧）：详情对出堆态、回退页读可回退集合。"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["TEAPILE_DATA"] = tempfile.mkdtemp(prefix="tp_f13_out_c_")
sys.path.insert(0, str(ROOT / "backend"))

from db import DB_PATH, connect, ensure_db  # noqa: E402
from seed import seed_data  # noqa: E402
from services import pile_gate, pile_svc  # noqa: E402

OUT_PILE = "PILE-勐海01"
REASON = "已出堆禁回退渥堆中"


def fresh_db() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    ensure_db()
    seed_data()


def test_gate_snapshot_shows_refusal_on_outbound() -> None:
    fresh_db()
    snap = pile_gate.snapshot(OUT_PILE)
    assert snap["pile"]["status"] == "已出堆"
    assert snap["outbound"] is True
    assert snap["revert"]["can_revert"] is False
    assert snap["revert"]["status"] == "已出堆"
    assert REASON in snap["revert"]["reason"]

    check = next(c for c in snap["readiness"]["checks"] if c["code"] == "revert_official")
    assert check["ok"] is False
    assert REASON in check["detail"]


def test_revert_detail_reads_outbound_state() -> None:
    fresh_db()
    detail = pile_gate.revert_detail(OUT_PILE)
    assert detail["outbound"] is True
    assert detail["can_revert"] is False
    assert detail["status"] == "已出堆"
    assert REASON in detail["reason"]
    assert detail["official_count"] == 2  # 景迈03 / 南糯04，未增


def test_board_and_triage_do_not_paint_outbound_green() -> None:
    fresh_db()
    board = pile_gate.board()
    card = next(i for i in board["items"] if i["pile_no"] == OUT_PILE)
    assert card["outbound"] is True
    assert card["revert_light"] == "red"

    triage = pile_gate.triage()
    hits = [h for h in triage["items"] if h["ref"] == OUT_PILE and "已出堆" in h["kind"]]
    assert hits and any(REASON in h["text"] for h in hits)


def test_revert_candidates_exclude_outbound() -> None:
    fresh_db()
    cand = pile_svc.revert_candidates()
    pile_nos = {i["pile_no"] for i in cand["items"]}
    assert OUT_PILE not in pile_nos
    assert OUT_PILE in {i["pile_no"] for i in cand["excluded_outbound"]}
    assert all(i["outbound"] is False for i in cand["items"])


def test_pile_list_separates_outbound_from_official() -> None:
    fresh_db()
    rows = pile_svc.list_items(500)
    out = next(r for r in rows if r["pile_no"] == OUT_PILE)
    assert out["outbound"] is True
    assert out["phase"] == "已出堆"

    summary = pile_svc.summarize()
    assert summary["outbound_count"] == 1
    assert summary["official_count"] == 2
    with connect() as conn:
        assert conn.execute(
            "SELECT COUNT(*) AS c FROM outbound_seal WHERE pile_no=?", (OUT_PILE,)
        ).fetchone()["c"] == 1
