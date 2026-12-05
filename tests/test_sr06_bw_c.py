# -*- coding: utf-8 -*-
"""SR06 争用失败测：同一落绪双端抢完成，只许一路升正式。

德清双边并发双请求在服务层复现：两个线程各持独立连接同时 complete 同一落绪。
  · 两个接头只允许一个成为正式；
  · 落绪只被清档一次；
  · 失败端拒因码写入详情，并与列表/复核一致。
"""
from __future__ import annotations

import threading


def test_c_same_drop_two_endpoints_only_one_formal(lab):
    import services.splices_svc as splices
    import services.drops_svc as drops
    import services.reel_gate as gate

    drop = drops.create_item(
        {"drop_no": "DROP-C1", "brush_no": "BRUS-C", "breaks_n": 4, "status": "未清"},
        "tester",
    )
    sp1 = splices.create_item(
        {"splice_no": "SPLI-C1", "brush_no": "BRUS-C", "joints": 2, "status": "待捻"}, "racer"
    )
    sp2 = splices.create_item(
        {"splice_no": "SPLI-C2", "brush_no": "BRUS-C", "joints": 2, "status": "待捻"}, "racer"
    )

    barrier = threading.Barrier(2)
    results: dict[int, dict] = {}

    def worker(sid: int):
        barrier.wait()
        try:
            results[sid] = splices.complete(sid, {"drop_no": "DROP-C1"}, "racer")
        except Exception as e:  # noqa: BLE001
            results[sid] = {"ok": False, "error": str(e)}

    t1 = threading.Thread(target=worker, args=(sp1["id"],))
    t2 = threading.Thread(target=worker, args=(sp2["id"],))
    t1.start(); t2.start(); t1.join(); t2.join()

    winners = [sid for sid, r in results.items() if r.get("ok")]
    assert len(winners) == 1, results

    formal = [
        r for r in splices.list_items()
        if r["status"] == "正式" and r["splice_no"] in {"SPLI-C1", "SPLI-C2"}
    ]
    assert len(formal) == 1, formal

    assert drops.get_item(drop["id"])["status"] == "已清"

    loser = [sid for sid, r in results.items() if not r.get("ok")][0]
    code = results[loser].get("reject_code")
    assert code in {"DROP_ALREADY_CLEARED", "DROP_RACE"}, results[loser]
    assert splices.get_item(loser)["reject_code"] == code

    rev = gate.reconciliation()
    assert rev["false_green_count"] == 0
    cleared = {r["drop_no"] for r in gate.cleared_drops()}
    assert "DROP-C1" in cleared
