/* 缫丝茧检台 · 捻接台 */
(function () {
  const api = "/api/splices";
  const title = "捻接台";
  async function refresh() {
    const rows = await SR.get(api);
    SR.renderTable(document.getElementById("data-table"), rows.items || [],
      ["id", "splice_no", "brush_no", "status", "drop_no", "reject_code", "note"], {
        status: (v) => SR.badge(v),
        reject_code: (v) => (v ? SR.badge(v, "warn") : ""),
      });
    const sum = await SR.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
    await renderRecon();
  }
  async function renderRecon() {
    const out = await SR.get("/api/gate/reconciliation");
    const el = document.getElementById("recon-box");
    if (!el) return;
    const items = out.items || [];
    SR.renderTable(el, items,
      ["splice_no", "splice_status", "drop_no", "drop_status", "same_ticket", "clear_state", "false_green", "reject_code"], {
        splice_status: (v) => SR.badge(v),
        drop_status: (v) => SR.badge(v || "未清"),
        same_ticket: (v) => SR.badge(v ? "同票" : "不同票", v ? "ok" : "warn"),
        clear_state: (v) => SR.badge(v, v === "已清" ? "ok" : "warn"),
        false_green: (v) => (v ? SR.badge("假绿", "warn") : ""),
        reject_code: (v) => (v ? SR.badge(v, "warn") : ""),
      });
    const tag = document.getElementById("recon-tag");
    if (tag) tag.innerHTML = SR.badge("假绿=" + (out.false_green_count || 0), out.false_green_count ? "warn" : "ok") +
      " " + SR.badge("同票=" + (out.same_ticket_count || 0), "ok") + " " +
      '<span class="muted">下游只认 ' + (out.track || "formal") + ' 轨</span>';
  }
  async function showDetail(id) {
    const out = await SR.get(api + "/" + id);
    const item = out.item || {};
    const el = document.getElementById("detail-box");
    if (!el) return;
    el.innerHTML = SR.badge("接头详情", "ok") + " " +
      SR.badge(item.status || "未知", item.status === "正式" ? "ok" : "") + " " +
      SR.badge("落绪=" + (item.drop_no || "无"), item.drop_no ? "ok" : "warn") + " " +
      (item.reject_code ? SR.badge("拒因=" + item.reject_code, "warn") : "") +
      '<p class="mono">' + (item.reject_detail || item.note || "") + "</p>";
  }
  function bind() {
    SR.wireChrome();
    document.getElementById("btn-refresh").onclick = () => refresh().catch((e) => SR.flash(e, true));
    document.getElementById("action-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const fd = new FormData(e.target);
        const body = {};
        fd.forEach((v, k) => { body[k] = v; });
        await SR.post(api, body);
        SR.flash(title + "已写入", false);
        e.target.reset();
        await refresh();
      } catch (ex) { SR.flash(ex, true); }
    };
    document.getElementById("btn-complete").onclick = async () => {
      try {
        const id = document.getElementById("complete-id").value.trim();
        const dropNo = document.getElementById("complete-drop").value.trim();
        const res = await SR.post(api + "/" + id + "/complete", { drop_no: dropNo });
        SR.flash("已同事务清档并升正式 · " + (res.item && res.item.splice_no || ""), false);
        await refresh();
        await showDetail(id);
        await renderCleared();
      } catch (ex) {
        const body = ex && ex.data || {};
        const code = body.reject_code || "";
        SR.flash("未入正式" + (code ? " · 拒因 " + code : "") + " · " + (ex.message || ex), true);
        await refresh().catch(() => {});
        await showDetail(document.getElementById("complete-id").value.trim()).catch(() => {});
        await renderCleared().catch(() => {});
      }
    };
    document.getElementById("btn-detail").onclick = async () => {
      try { await showDetail(document.getElementById("complete-id").value.trim()); }
      catch (ex) { SR.flash(ex, true); }
    };
    document.getElementById("data-table").addEventListener("click", async (e) => {
      const tr = e.target.closest("tr[data-id]");
      if (!tr) return;
      try { await showDetail(tr.dataset.id); } catch (ex) { SR.flash(ex, true); }
    });
    document.getElementById("btn-cross").onclick = async () => {
      try {
        const ref = document.getElementById("cross-ref").value.trim();
        const out = await SR.get("/api/gate/snapshot?ref=" + encodeURIComponent(ref));
        document.getElementById("cross-out").textContent = JSON.stringify(out, null, 2);
        SR.renderReadiness(document.getElementById("readiness-box"), out.readiness);
      } catch (ex) { SR.flash(ex, true); }
    };
  }
  async function renderCleared() {
    await SR.renderClearedRead(document.getElementById("cleared-box"), document.getElementById("cleared-note"));
  }
  function start() {
    bind();
    setTimeout(async () => {
      try { await SR.boot(title); await refresh(); await renderCleared(); }
      catch (e) { SR.flash(e, true); }
    }, 50);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
