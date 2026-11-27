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
    var run = function () {
      var qs = new URLSearchParams(new FormData(form)); qs.set("partial", "1");
      fetch(form.action + "?" + qs.toString(), { headers: { "X-Requested-With": "fetch" } })
        .then(function (r) { return r.ok ? r.text() : Promise.reject(r.status); })
        .then(function (html) {
          out.innerHTML = html;
          qs.delete("partial"); history.replaceState(null, "", form.action + "?" + qs.toString());
          if (live) live.textContent = "Results updated";
        }).catch(function () { if (live) live.textContent = "Check your numbers"; });
    };
    form.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(run, 250); });
    form.addEventListener("submit", function (e) { e.preventDefault(); run(); });
  }
})();
