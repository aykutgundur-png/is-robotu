(function () {
  "use strict";

  var TABS = ["pending", "applied", "declined", "missed"];
  var URGENT_MS = 12 * 3600 * 1000;

  function panel(name) { return document.querySelector('[data-panel="' + name + '"]'); }

  function showTab(name) {
    if (TABS.indexOf(name) === -1) name = "pending";
    TABS.forEach(function (t) {
      var btn = document.getElementById("btn-" + t);
      var selected = t === name;
      btn.setAttribute("aria-selected", selected ? "true" : "false");
      btn.tabIndex = selected ? 0 : -1;
      panel(t).hidden = !selected;
    });
    if (location.hash !== "#" + name) history.replaceState(null, "", "#" + name);
  }

  function refreshCounts() {
    TABS.forEach(function (t) {
      var count = panel(t).querySelectorAll(".card").length;
      document.querySelectorAll('[data-count="' + t + '"]').forEach(function (el) {
        el.textContent = count;
      });
      panel(t).querySelector(".empty").hidden = count > 0;
    });
  }

  function formatLeft(ms) {
    if (ms <= 0) return "Süre doldu";
    var mins = Math.floor(ms / 60000);
    return Math.floor(mins / 60) + "s " + (mins % 60) + "dk";
  }

  function tick() {
    var now = Date.now();
    panel("pending").querySelectorAll(".card").forEach(function (card) {
      var left = Date.parse(card.dataset.deadline) - now;
      var box = card.querySelector(".countdown");
      if (!box) return;
      box.querySelector(".js-left").textContent = formatLeft(left);
      box.classList.toggle("urgent", left < URGENT_MS);
    });
  }

  function formatNow() {
    var d = new Date();
    function p(n) { return (n < 10 ? "0" : "") + n; }
    return p(d.getDate()) + "." + p(d.getMonth() + 1) + "." + d.getFullYear() +
      " " + p(d.getHours()) + ":" + p(d.getMinutes());
  }

  var DECISIONS = {
    apply: { url: "/api/apply/", tab: "applied", cls: "status-ok", label: "Başvuruldu" },
    decline: { url: "/api/decline/", tab: "declined", cls: "status-skip", label: "Başvurulmayacak" }
  };

  function moveCard(card, d) {
    var countdown = card.querySelector(".countdown");
    if (countdown) countdown.remove();
    card.querySelectorAll(".js-apply, .js-decline").forEach(function (b) { b.remove(); });

    var row = document.createElement("p");
    row.className = "status-row";
    var badge = document.createElement("span");
    badge.className = "status " + d.cls;
    badge.textContent = d.label;
    var date = document.createElement("span");
    date.className = "muted";
    date.textContent = formatNow();
    row.appendChild(badge);
    row.appendChild(document.createTextNode(" "));
    row.appendChild(date);
    card.querySelector(".card-meta").after(row);

    var grid = panel(d.tab).querySelector(".grid");
    grid.insertBefore(card, grid.firstChild);
    refreshCounts();
  }

  function decide(btn, d) {
    var card = btn.closest(".card");
    var buttons = card.querySelectorAll(".js-apply, .js-decline");
    buttons.forEach(function (b) { b.disabled = true; });
    function enable() { buttons.forEach(function (b) { b.disabled = false; }); }
    fetch(d.url + card.dataset.id, { method: "POST", headers: { "X-Requested-With": "IsRobotu" } })
      .then(function (resp) {
        return resp.json().then(function (data) { return { status: resp.status, data: data }; });
      })
      .then(function (res) {
        if (res.data && res.data.ok) {
          moveCard(card, d);
        } else if (res.status === 409) {
          alert("Bu ilanın durumu değişmiş; sayfa yenileniyor.");
          location.reload();
        } else {
          alert("İlan bulunamadı.");
          enable();
        }
      })
      .catch(function () {
        alert("Sunucuya ulaşılamadı. Panel çalışıyor mu?");
        enable();
      });
  }

  document.addEventListener("click", function (e) {
    var tab = e.target.closest(".tab");
    if (tab) { showTab(tab.dataset.tab); return; }

    var more = e.target.closest(".js-more");
    if (more) {
      var desc = more.closest(".desc");
      var full = desc.querySelector(".desc-full");
      var open = full.hidden;
      full.hidden = !open;
      desc.querySelector(".desc-short").hidden = open;
      more.textContent = open ? "Daha az göster" : "Devamını gör";
      return;
    }

    var applyBtn = e.target.closest(".js-apply");
    if (applyBtn) { decide(applyBtn, DECISIONS.apply); return; }

    var declineBtn = e.target.closest(".js-decline");
    if (declineBtn) decide(declineBtn, DECISIONS.decline);
  });

  document.querySelector(".tabs").addEventListener("keydown", function (e) {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    var current = TABS.indexOf(location.hash.slice(1));
    var next = (current + (e.key === "ArrowRight" ? 1 : TABS.length - 1)) % TABS.length;
    showTab(TABS[next]);
    document.getElementById("btn-" + TABS[next]).focus();
  });

  window.addEventListener("hashchange", function () { showTab(location.hash.slice(1)); });

  showTab(location.hash.slice(1));
  tick();
  setInterval(tick, 30000);
})();
