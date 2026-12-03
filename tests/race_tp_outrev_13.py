# -*- coding: utf-8 -*-
"""并发双请求脚本 race_tp_outrev_13：同一已出堆批两端同时回退，均须失败。"""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from wsgiref.simple_server import make_server, WSGIRequestHandler

ROOT = Path(__file__).resolve().parents[1]
os.environ["TEAPILE_DATA"] = tempfile.mkdtemp(prefix="tp_f13_race_")
os.environ["TEAPILE_FRONTEND"] = str(ROOT / "frontend")
sys.path.insert(0, str(ROOT / "backend"))

from app_factory import create_app  # noqa: E402
from auth import login  # noqa: E402
from db import connect  # noqa: E402

OUT_PILE = "PILE-勐海01"
REASON = "已出堆禁回退渥堆中"


class _QuietHandler(WSGIRequestHandler):
    def log_message(self, *args):  # noqa: D401
        return


def _post(port: int, path: str, body: dict, token: str):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Teapile-Token": token},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8") or "{}")


def _get(port: int, path: str, token: str):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        headers={"X-Teapile-Token": token},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8") or "{}")


def _state():
    with connect() as conn:
        row = conn.execute(
            "SELECT status, id FROM pile_batch WHERE pile_no=? ORDER BY id DESC LIMIT 1", (OUT_PILE,)
        ).fetchone()
        official = conn.execute(
            "SELECT COUNT(*) AS c FROM pile_batch WHERE status='正式渥堆' AND pile_no=?", (OUT_PILE,)
        ).fetchone()["c"]
        total = conn.execute("SELECT COUNT(*) AS c FROM pile_batch").fetchone()["c"]
    return {"status": row["status"], "id": int(row["id"]), "official": int(official), "total": int(total)}


def main() -> int:
    app = create_app()
    t1 = login("dispatcher", "teapile")
    t2 = login("dispatcher", "teapile")
    assert t1 and t2
    state = _state()
    print("[race] 起点", state)

    server = make_server("127.0.0.1", 0, app, handler_class=_QuietHandler)
    port = server.server_address[1]
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    time.sleep(0.5)

    barrier = threading.Barrier(2)
    results: dict[str, tuple[int, dict]] = {}

    def hit(name: str, token: str):
        barrier.wait()
        results[name] = _post(port, f"/api/piles/{state['id']}/revert", {}, token)

    g1 = threading.Thread(target=hit, args=("A", t1))
    g2 = threading.Thread(target=hit, args=("B", t2))
    g1.start(); g2.start(); g1.join(); g2.join()
    server.shutdown()

    after = _state()
    print("[race] 双路结果", {k: v[0] for k, v in results.items()})
    print("[race] 终点", after)

    ok = True
    for name, (code, body) in results.items():
        if code != 400 or REASON not in (body.get("error") or ""):
            print(f"[race] {name} 未按预期拒绝: {code} {body}")
            ok = False
    if after["status"] != "已出堆":
        print("[race] 状态被改动:", after["status"]); ok = False
    if after["official"] != state["official"] or after["total"] != state["total"]:
        print("[race] 条数上涨:", state, after); ok = False

    print("[race] PASS" if ok else "[race] FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
