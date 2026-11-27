(function () {
  var t = null;
  try { t = localStorage.getItem("fm-theme"); } catch (e) { /* storage unavailable */ }
  if (!t && window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches) t = "dark";
  document.documentElement.setAttribute("data-theme", t === "dark" ? "dark" : "light");
})();
