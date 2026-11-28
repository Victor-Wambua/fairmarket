(function () {
  "use strict";
  var tb = document.getElementById("theme-toggle");
  if (tb) tb.addEventListener("click", function () {
    var n = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", n);
    try { localStorage.setItem("fm-theme", n); } catch (e) { /* ignore */ }
  });
  // Live recalculation of comparison results (progressive enhancement: the form also works as a plain GET).
  var form = document.getElementById("assume-form"), out = document.getElementById("results-region");
  if (form && out) {
    var timer = null, live = document.getElementById("live");
    var err = document.getElementById("assume-error");
    var run = function () {
      var qs = new URLSearchParams(new FormData(form)); qs.set("partial", "1");
      fetch(form.action + "?" + qs.toString(), { headers: { "X-Requested-With": "fetch" } })
        .then(function (r) { return r.text().then(function (html) { return { ok: r.ok, html: html }; }); })
        .then(function (res) {
          if (res.ok) {
            out.innerHTML = res.html; if (err) err.innerHTML = "";
            qs.delete("partial"); history.replaceState(null, "", form.action + "?" + qs.toString());
            if (live) live.textContent = "Results updated";
          } else {
            if (err) err.innerHTML = res.html;  /* server-built, escaped fragment; old results stay visible */
            if (live) live.textContent = "Check your numbers";
          }
        }).catch(function () { if (live) live.textContent = "Could not update; showing the previous results"; });
    };
    form.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(run, 250); });
    form.addEventListener("submit", function (e) { e.preventDefault(); run(); });
  }
})();

// Print buttons (inline handlers are blocked by the CSP)
document.addEventListener("click", function (e) {
  var t = e.target.closest && e.target.closest("[data-print]");
  if (t) { window.print(); }
});

// Tables: label each cell from its column header so phones can show stacked cards (CSS), and make any
// table that still scrolls sideways reachable and named for keyboard and screen-reader users.
(function () {
  "use strict";
  function prep(root) {
    var wraps = (root || document).querySelectorAll(".tw");
    Array.prototype.forEach.call(wraps, function (w) {
      var t = w.querySelector("table");
      if (!t || t.classList.contains("maths")) return;
      var heads = Array.prototype.map.call(t.querySelectorAll("thead th"), function (h) { return h.textContent.trim(); });
      if (heads.length) {
        t.classList.add("stack");
        Array.prototype.forEach.call(t.querySelectorAll("tbody tr"), function (tr) {
          Array.prototype.forEach.call(tr.children, function (c, i) {
            if (c.tagName === "TD" && !c.hasAttribute("colspan") && heads[i] && !c.hasAttribute("data-label")) c.setAttribute("data-label", heads[i]);
          });
        });
      }
    });
  }
  function scrollers() {
    Array.prototype.forEach.call(document.querySelectorAll("pre"), function (p) {
      if (p.scrollWidth > p.clientWidth + 1) p.setAttribute("tabindex", "0");
    });
    Array.prototype.forEach.call(document.querySelectorAll(".tw"), function (w) {
      var over = w.scrollWidth > w.clientWidth + 1;
      if (over) {
        if (!w.hasAttribute("tabindex")) w.setAttribute("tabindex", "0");
        if (!w.hasAttribute("role")) w.setAttribute("role", "region");
        if (!w.hasAttribute("aria-label")) {
          var c = w.closest(".card"), h = c && c.querySelector("h2,h3"), d = w.closest("details"), s = d && d.querySelector("summary");
          w.setAttribute("aria-label", ((h && h.textContent) || (s && s.textContent) || "Table") .trim() + " (scrolls sideways)");
        }
      } else if (w.getAttribute("tabindex") === "0" && w.getAttribute("role") === "region") {
        w.removeAttribute("tabindex"); w.removeAttribute("role"); w.removeAttribute("aria-label");
      }
    });
  }
  prep(); scrollers();
  window.addEventListener("resize", scrollers);
  document.addEventListener("toggle", scrollers, true);
})();

// Printing: show every collapsed section (e.g. the observations table) on paper, then restore the page.
(function () {
  "use strict";
  var opened = [];
  window.addEventListener("beforeprint", function () {
    opened = [];
    Array.prototype.forEach.call(document.querySelectorAll("details:not([open])"), function (d) { d.open = true; opened.push(d); });
  });
  window.addEventListener("afterprint", function () { opened.forEach(function (d) { d.open = false; }); opened = []; });
})();
