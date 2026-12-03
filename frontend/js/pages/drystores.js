/* 渥堆发酵仓 · 出堆干仓 */
(function () {
  const api = "/api/drystores";
  const title = "出堆干仓";
  async function refresh() {
    const rows = await TP.get(api);
    TP.renderTable(document.getElementById("data-table"), rows.items || [], ["id", "status", "note"]);
    const sum = await TP.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
    await renderRevertLedger();
  }
  async function renderRevertLedger() {
    const box = document.getElementById("revert-ledger");
    if (!box) return;
    const data = await TP.get("/api/gate/revert-ledger");
    const items = data.items || [];
    box.innerHTML = '<p class="muted">回退对账灯 · 已出堆一律红，不得涂绿</p><ul class="hint-list">' +
      items.map(i => `<li><span class="chip ${i.light === "red" ? "warn" : "ok"}">${i.light === "red" ? "红 · 禁回退" : "绿 · 可回退"}</span>` +
        `${i.pile_no} · ${i.status} · ${i.text}</li>`).join("") + "</ul>";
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
  }
  function start() {
    bind();
    setTimeout(async () => {
      try {
        await TP.boot(title);
        await refresh();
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
