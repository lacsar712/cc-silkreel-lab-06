# -*- coding: utf-8 -*-
"""SR06 甲路径：缺清档回写 → 整笔回滚，接头正式零增。

失败态（旧实现）：
  · 接头已被写成正式，而 drop_end 仍挂未清 → 本条断言必须红。
  · 缺回写时正式接头数量仍增加 → 本条断言必须红。
"""
from __future__ import annotations


def _mk_drop(drops, no="DROP-A1", brush="BRUS-A", status="未清"):
    return drops.create_item(
        {"drop_no": no, "brush_no": brush, "breaks_n": 2, "status": status}, "tester"
    )


def _mk_splice(splices, no="SPLI-A1", brush="BRUS-A", status="待捻"):
    return splices.create_item(
        {"splice_no": no, "brush_no": brush, "joints": 3, "status": status}, "tester"
    )


def _formal_count(db):
    with db.connect() as conn:
        return conn.execute(
            "SELECT COUNT(*) c FROM splice_desk WHERE status='正式'"
        ).fetchone()["c"]


def test_a_missing_writeback_rolls_back_splice(lab, monkeypatch):
    """模拟清档回写失败：接头不得升正式，落绪不得变已清，正式零增。"""
    import services.splices_svc as splices
    import services.drops_svc as drops

    drop = _mk_drop(drops)
    sp = _mk_splice(splices)

    # “缺回写”：清档更新返回 0 行，写不进去。
    monkeypatch.setattr(splices, "_clear_drop", lambda conn, drop_id, drop_no, actor: 0)

    res = splices.complete(sp["id"], {"drop_no": "DROP-A1"}, "tester")

    assert res["ok"] is False
    assert res["reject_code"] == "WRITEBACK_FAILED"
    assert splices.get_item(sp["id"])["status"] == "待捻"
    assert drops.get_item(drop["id"])["status"] == "未清"
    assert _formal_count(lab) == 0
    # 拒因写进捻接详情，列表同列可核。
    assert splices.get_item(sp["id"])["reject_code"] == "WRITEBACK_FAILED"
    listed = {r["splice_no"]: r for r in splices.list_items()}
    assert listed["SPLI-A1"]["reject_code"] == "WRITEBACK_FAILED"


def test_a_atomic_positive_same_transaction(lab):
    """同票、未清的落绪：同事务内清档 + 升正式，两轨账册可对账。"""
    import services.splices_svc as splices
    import services.drops_svc as drops

    drop = _mk_drop(drops, no="DROP-A2", brush="BRUS-A2")
    sp = _mk_splice(splices, no="SPLI-A2", brush="BRUS-A2")

    res = splices.complete(sp["id"], {"drop_no": "DROP-A2"}, "tester")

    assert res["ok"] is True
    assert res["item"]["status"] == "正式"
    assert drops.get_item(drop["id"])["status"] == "已清"
    assert _formal_count(lab) == 1

    import services.reel_gate as gate

    rev = gate.reconciliation()
    row = [i for i in rev["items"] if i["splice_id"] == sp["id"]][0]
    assert row["same_ticket"] is True
    assert row["clear_state"] == "已清"
    assert row["false_green"] is False
