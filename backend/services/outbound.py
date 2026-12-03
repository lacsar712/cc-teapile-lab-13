# -*- coding: utf-8 -*-
"""出堆物化包：把已出堆指纹压进茶仓账册，拒回刷，供回退闸口与详情联读。

工程形态：已出堆指纹落 outbound_seal（茶仓物化包），一旦写入不再回刷；
回退页读可回退集合（已出堆外），写口在事务内联剔已出堆。
"""
from __future__ import annotations

import hashlib
from typing import Any

from db import connect, now_iso

REVERT_REASON = "已出堆禁回退渥堆中"
SEALED_STATUS = "已出堆"


def fingerprint(pile_no: str, intake_no: str | None, status: str) -> str:
    raw = f"outbound|{pile_no}|{intake_no or ''}|{status}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def materialize_seals() -> int:
    """把当前已出堆批压进物化包；已存在则拒回刷（不覆盖旧指纹）。"""
    inserted = 0
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        rows = conn.execute(
            "SELECT * FROM pile_batch WHERE status=? ORDER BY id", (SEALED_STATUS,)
        ).fetchall()
        ts = now_iso()
        for row in rows:
            if conn.execute(
                "SELECT 1 FROM outbound_seal WHERE pile_no=?", (row["pile_no"],)
            ).fetchone():
                continue  # 拒回刷：已有物化指纹不再改写
            conn.execute(
                "INSERT INTO outbound_seal(pile_no, intake_no, sealed_status, fingerprint,"
                " note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                (
                    row["pile_no"],
                    row["intake_no"],
                    SEALED_STATUS,
                    fingerprint(row["pile_no"], row["intake_no"], row["status"]),
                    "出堆指纹物化",
                    "system",
                    ts,
                    ts,
                ),
            )
            inserted += 1
        conn.commit()
    return inserted


def seal_row(conn, pile_no: str) -> dict[str, Any] | None:
    r = conn.execute("SELECT * FROM outbound_seal WHERE pile_no=?", (pile_no,)).fetchone()
    return dict(r) if r else None


def is_sealed(conn, pile_no: str | None) -> bool:
    if not pile_no:
        return False
    return conn.execute("SELECT 1 FROM outbound_seal WHERE pile_no=?", (pile_no,)).fetchone() is not None


def seal_within_conn(conn, pile_no: str, intake_no: str | None, status: str, actor: str = "system") -> bool:
    """在既有事务内压入出堆指纹；已存在则拒回刷。返回是否新写入。"""
    if conn.execute("SELECT 1 FROM outbound_seal WHERE pile_no=?", (pile_no,)).fetchone():
        return False  # 拒回刷
    ts = now_iso()
    conn.execute(
        "INSERT INTO outbound_seal(pile_no, intake_no, sealed_status, fingerprint,"
        " note, actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
        (pile_no, intake_no, SEALED_STATUS,
         fingerprint(pile_no, intake_no, status), "出堆指纹物化", actor, ts, ts),
    )
    return True


def is_outbound(pile_no: str) -> bool:
    with connect() as conn:
        row = conn.execute("SELECT 1 FROM outbound_seal WHERE pile_no=?", (pile_no,)).fetchone()
        if row is not None:
            return True
        pile = conn.execute(
            "SELECT status FROM pile_batch WHERE pile_no=? ORDER BY id DESC LIMIT 1", (pile_no,)
        ).fetchone()
    return bool(pile and pile["status"] == SEALED_STATUS)


def sealed_nos(conn) -> set[str]:
    return {r["pile_no"] for r in conn.execute("SELECT pile_no FROM outbound_seal").fetchall()}
