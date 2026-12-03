/* 渥堆发酵仓 · 渥堆批 */
(function () {
  const api = "/api/piles";
  const title = "渥堆批";
  async function refresh() {
    const rows = await TP.get(api);
    TP.renderTable(document.getElementById("data-table"), rows.items || [], ["id", "status", "note"]);
    const sum = await TP.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
  }
  async function loadRevert() {
    const box = document.getElementById("rev-candidates");
    if (!box) return;
    const cand = await TP.get("/api/gate/revert-candidates");
    const ok = cand.items || [];
    const out = cand.excluded_outbound || [];
    const okList = ok.length
      ? ok.map(i => `<li><span class="chip ok">可回退</span>${i.pile_no} · ${i.status}
          <button type="button" class="secondary" data-rev-id="${i.id}">回退渥堆中</button></li>`).join("")
      : '<li class="muted">无可回退批</li>';
    const outList = out.length
      ? out.map(i => `<li><span class="chip warn">已出堆</span>${i.pile_no} · ${i.reason}</li>`).join("")
      : '<li class="muted">无已出堆批</li>';
    box.innerHTML = '<p class="muted">可回退集合（已出堆外）</p><ul class="hint-list">' + okList + '</ul>' +
      '<p class="muted">已出堆（旁列，拒回退）</p><ul class="hint-list">' + outList + '</ul>';
    box.querySelectorAll("[data-rev-id]").forEach((btn) => {
      btn.onclick = async () => {
        try {
          await TP.post("/api/piles/" + btn.dataset.revId + "/revert", {});
          TP.flash("已回退渥堆中", false);
        } catch (ex) {
          TP.flash(ex, true);
          const id = btn.dataset.revId;
          showRevDetail(id);
        }
        await refresh();
        await loadRevert();
      };
    });
  }
  async function showRevDetail(pileOrId) {
    const box = document.getElementById("rev-detail");
    if (!box) return;
    let pile = String(pileOrId || "").trim();
    if (pile && /^\d+$/.test(pile)) {
      const rows = await TP.get(api);
      const hit = (rows.items || []).find(r => String(r.id) === pile);
      pile = hit ? hit.pile_no : pile;
    }
    if (!pile) { box.textContent = ""; return; }
    const d = await TP.get("/api/gate/revert-detail?pile_no=" + encodeURIComponent(pile));
    box.textContent = JSON.stringify(d, null, 2);
    if (!d.can_revert) {
      TP.flash(d.reason, true);
    }
  }
  function bind() {
    TP.wireChrome();
    document.getElementById("btn-refresh").onclick = () => refresh().catch((e) => TP.flash(e, true));
    document.getElementById("action-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const fd = new FormData(e.target);
        const body = {};
        fd.forEach((v, k) => { body[k] = v; });
        await TP.post(api, body);
        TP.flash(title + "已写入", false);
        e.target.reset();
        await refresh();
      } catch (ex) {
        TP.flash(ex, true);
      }
    };
    document.getElementById("btn-cross").onclick = async () => {
      try {
        const pile = document.getElementById("cross-pile").value.trim();
        const out = await TP.get("/api/gate/snapshot?pile_no=" + encodeURIComponent(pile));
        document.getElementById("cross-out").textContent = JSON.stringify(out, null, 2);
        const readyBox = document.getElementById("readiness-box");
        if (readyBox) TP.renderReadiness(readyBox, out.readiness);
      } catch (ex) {
        TP.flash(ex, true);
      }
    };
    const revBtn = document.getElementById("btn-rev-detail");
    if (revBtn) revBtn.onclick = () => showRevDetail(document.getElementById("rev-pile").value);
  }
  function start() {
    bind();
    setTimeout(async () => {
      try {
        await TP.boot(title);
        await refresh();
        await loadRevert();
      } catch (e) {
        TP.flash(e, true);
      }
    }, 50);
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
