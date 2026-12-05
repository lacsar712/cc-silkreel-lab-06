# -*- coding: utf-8 -*-
"""联读门闩 · 缫丝茧检台。"""
from __future__ import annotations
from typing import Any
from db import connect


def cleared_drops() -> list[dict[str, Any]]:
    """下游读集合：只认正式落绪 drop_end.status='已清'（被选轨=甲/正式轨）。

    影子/旁路账册（splice_recon.track='影子'）仅供对账，绝不进入本集合。
    """
    from services.drops_svc import cleared_drops as _drops_cleared
    return _drops_cleared()


def reconciliation() -> dict[str, Any]:
    """清档 × 接头影子 跨表双写联查（复核附页数据）。

    对每张正式/影子接头核对：同票与否、落绪正式清档态、是否假绿。
    假绿 = 影子已清或接头已正式，但正式 drop_end 仍未清。
    """
    with connect() as conn:
        splices = conn.execute("SELECT * FROM splice_desk ORDER BY id DESC").fetchall()
        drops = {int(r["id"]): dict(r) for r in conn.execute("SELECT * FROM drop_end").fetchall()}
        recon = conn.execute(
            "SELECT * FROM splice_recon ORDER BY id DESC"
        ).fetchall()
    items = []
    shadow_marks: dict[int, list[dict]] = {}
    for r in recon:
        rd = dict(r)
        if int(rd.get("splice_id") or 0):
            shadow_marks.setdefault(int(rd["splice_id"]), []).append(rd)
    for r in splices:
        sp = dict(r)
        drop = drops.get(int(sp.get("drop_id") or 0))
        if drop is None and sp.get("drop_no"):
            drop = next((d for d in drops.values() if d.get("drop_no") == sp.get("drop_no")), None)
        formal_clear = '已清' if (drop or {}).get("status") == '已清' else '未清'
        same_ticket = bool(drop) and str(sp.get("brush_no")) == str((drop or {}).get("brush_no"))
        shadows = shadow_marks.get(int(sp["id"]), [])
        shadow_clear = any(m.get("clear_state") == '已清' and m.get("track") == '影子'
                           for m in shadows)
        splice_formal = str(sp.get("status")) == '正式'
        false_green = formal_clear != '已清' and (shadow_clear or splice_formal)
        items.append({
            "splice_id": int(sp["id"]),
            "splice_no": sp.get("splice_no"),
            "splice_status": sp.get("status"),
            "drop_id": (drop or {}).get("id"),
            "drop_no": (drop or {}).get("drop_no"),
            "drop_status": (drop or {}).get("status"),
            "same_ticket": same_ticket,
            "clear_state": formal_clear,
            "shadow_clear": shadow_clear,
            "false_green": false_green,
            "reject_code": sp.get("reject_code") or "",
            "reject_detail": sp.get("reject_detail") or "",
        })
    return {
        "track": "formal",
        "note": "下游读集合只认 formal drop_end.status=已清；影子轨仅对账不入读。",
        "items": items,
        "false_green_count": sum(1 for i in items if i["false_green"]),
        "same_ticket_count": sum(1 for i in items if i["same_ticket"]),
    }


def snapshot(ref: str = "") -> dict[str, Any]:
    with connect() as conn:
        packs = {
        "cocoons": conn.execute("SELECT * FROM cocoon_intake ORDER BY id DESC LIMIT 8").fetchall(),
        "cooks": conn.execute("SELECT * FROM cook_batch ORDER BY id DESC LIMIT 8").fetchall(),
        "brushings": conn.execute("SELECT * FROM brushing_desk ORDER BY id DESC LIMIT 8").fetchall(),
        "deniers": conn.execute("SELECT * FROM denier_test ORDER BY id DESC LIMIT 8").fetchall(),
        "drops": conn.execute("SELECT * FROM drop_end ORDER BY id DESC LIMIT 8").fetchall(),
        "splices": conn.execute("SELECT * FROM splice_desk ORDER BY id DESC LIMIT 8").fetchall(),
        "reels": conn.execute("SELECT * FROM small_reel ORDER BY id DESC LIMIT 8").fetchall(),
        "tags": conn.execute("SELECT * FROM qc_tag ORDER BY id DESC LIMIT 8").fetchall(),
        }
    out = {k: [dict(r) for r in rows] for k, rows in packs.items()}
    out["drops_cleared"] = cleared_drops()
    checks = []
    for k, rows in out.items():
        ok = bool(rows)
        checks.append({
            "title": k,
            "ok": ok,
            "detail": ("已有记录" if ok else "尚无记录") + (f" · 引用={ref}" if ref else ""),
        })
    from services.rules import rules_bundle
    recon = reconciliation()
    return {
        "ref": ref,
        "pages": out,
        "rules": rules_bundle(),
        "readiness": {
            "summary_zh": "联读齐套概览（基线占位，功能题再钉门闩）",
            "checks": checks + [{
                "title": "清档×接头对账",
                "ok": recon["false_green_count"] == 0,
                "detail": "假绿=" + str(recon["false_green_count"]) + " · 同票=" + str(recon["same_ticket_count"]),
            }],
        },
        "reconciliation": recon,
    }


def triage() -> dict[str, Any]:
    items = []
    snap = snapshot()
    for c in snap["readiness"]["checks"]:
        if not c["ok"]:
            items.append({"kind": "缺册", "ref": c["title"], "text": c["detail"]})
    from services.rules import all_rule_entries
    for e in all_rule_entries():
        if e.get("status") in {"草稿", "试焙", "试煮", "试凝", "试拆", "试配", "失败"}:
            items.append({"kind": "规则提示", "ref": e["slug"], "text": e["hint"]})
    return {"count": len(items), "items": items}


def board() -> dict[str, Any]:
    t = triage()
    from services.rules import rules_bundle
    return {"title": '缫丝茧检台', "triage": t, "chain": '鲜茧点收 → 煮茧锅次 → 索绪台 → 纤度检定 → 切断落绪 → 捻接台 → 小籰成绞 → 公检标签', "rules": rules_bundle()}
