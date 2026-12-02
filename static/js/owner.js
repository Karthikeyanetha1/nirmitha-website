/* Owner area helpers: stop double submits and show that uploads are in progress. */
(function () {
  "use strict";
  document.querySelectorAll("form").forEach(function (form) {
    form.addEventListener("submit", function () {
      var btn = form.querySelector('button[type="submit"][data-busy]');
      if (!btn) return;
      if (btn.disabled) return;
      var text = btn.getAttribute("data-busy");
      window.setTimeout(function () { btn.disabled = true; btn.textContent = text; }, 0);
    });
  });
})();
