# -*- coding: utf-8 -*-
"""SR06 乙路径失败测：drops 页不得把“影子完成”当成已清（假绿）。

影子账册（旁路）写 clear_state=已清，但正式 drop_end 仍挂未清：
  · 清档徽必须仍是未清；
  · 下游读集合不得包含该落绪；
  · 复核附页必须把该条标成 false_green 并给出同票结论。
"""
from __future__ import annotations



def test_b_shadow_completion_not_false_green(lab):
    import services.splices_svc as splices
    import services.drops_svc as drops
    import services.reel_gate as gate

    drop = drops.create_item(
        {"drop_no": "DROP-B1", "brush_no": "BRUS-B", "breaks_n": 1, "status": "未清"},
        "tester",
    )
    sp = splices.create_item(
        {
            "splice_no": "SPLI-B1",
            "brush_no": "BRUS-B",
            "joints": 2,
            "status": "正式",
            "drop_no": "DROP-B1",
        },
        "tester",
    )

    # 乙路径的影子轨：写完成意图“已清”，正式 drop_end 不动。
    with lab.connect() as conn:
        conn.execute(
            "INSERT INTO splice_recon(splice_id, splice_no, drop_id, drop_no, brush_no,"
            " track, clear_state, same_ticket, reject_code, detail, actor, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                sp["id"], "SPLI-B1", drop["id"], "DROP-B1", "BRUS-B",
                "影子", "已清", 1, "", "shadow-complete-intent", "tester", lab.now_iso(),
            ),
        )
        conn.commit()

    # 清档徽只看正式 drop_end，不看影子。
    assert drops.clear_badge(drops.get_item(drop["id"])) == "未清"
    listed = {r["drop_no"]: r for r in drops.list_items()}
    assert listed["DROP-B1"]["clear_badge"] == "未清"

    # 下游读集合只认被选轨（正式落绪状态）。
    assert "DROP-B1" not in {r["drop_no"] for r in gate.cleared_drops()}

    # 复核附页：同票可得，但不许把影子当已清。
    rev = gate.reconciliation()
    row = [i for i in rev["items"] if i["splice_id"] == sp["id"]][0]
    assert row["same_ticket"] is True
    assert row["clear_state"] == "未清"
    assert row["false_green"] is True
    assert rev["false_green_count"] >= 1
