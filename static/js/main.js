/* Nirmitha site script: mobile menu and gentle reveal. The site works without it. */
(function () {
  "use strict";
  var REVEAL = true;

  var header = document.querySelector(".site-header");
  var btn = document.querySelector(".menu-btn");
  if (header && btn) {
    var setOpen = function (open) {
      header.classList.toggle("nav-open", open);
      document.documentElement.classList.toggle("menu-open", open);  // page behind the menu does not scroll
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      btn.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    };
    btn.addEventListener("click", function () {
      setOpen(btn.getAttribute("aria-expanded") !== "true");
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && btn.getAttribute("aria-expanded") === "true") {
        setOpen(false);
        btn.focus();
      }
    });
    header.querySelectorAll(".primary a").forEach(function (a) {
      a.addEventListener("click", function () { setOpen(false); });
    });
    window.matchMedia("(min-width: 900px)").addEventListener("change", function (m) {
      if (m.matches) setOpen(false);
    });
  }

  var items = document.querySelectorAll(".reveal");
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!REVEAL || reduce || !("IntersectionObserver" in window)) {
    items.forEach(function (el) { el.classList.add("in"); });
    return;
  }
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
    });
  }, { rootMargin: "0px 0px -8% 0px", threshold: 0.05 });
  items.forEach(function (el) { io.observe(el); });
  // The work video starts muted; people who ask for reduced motion get it paused.
  var wv = document.querySelector(".work-video");
  if (wv) {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { wv.removeAttribute("loop"); }
    else { var pr = wv.play(); if (pr && pr.catch) pr.catch(function () {}); }
  }
})();

/* Project lightbox and feedback form helpers */
(function () {
  "use strict";
  var dlg = document.getElementById("lightbox");
  var dataEl = document.getElementById("gal-data");
  if (dlg && dataEl && typeof dlg.showModal === "function") {
    var imgs = JSON.parse(dataEl.textContent);
    var i = 0, opener = null;
    var el = dlg.querySelector(".lb-img"), cap = dlg.querySelector(".lb-cap");
    var show = function (n) {
      i = (n + imgs.length) % imgs.length;
      el.src = imgs[i].src;
      el.alt = imgs[i].alt;
      cap.textContent = imgs[i].alt + (imgs.length > 1 ? "  (" + (i + 1) + " of " + imgs.length + ")" : "");
    };
    document.querySelectorAll(".gi-btn").forEach(function (b) {
      b.addEventListener("click", function () {
        opener = b; show(parseInt(b.getAttribute("data-index"), 10)); dlg.showModal();
      });
    });
    dlg.querySelector(".lb-close").addEventListener("click", function () { dlg.close(); });
    var prev = dlg.querySelector(".lb-prev"), next = dlg.querySelector(".lb-next");
    if (prev) prev.addEventListener("click", function () { show(i - 1); });
    if (next) next.addEventListener("click", function () { show(i + 1); });
    dlg.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft" && prev) show(i - 1);
      if (e.key === "ArrowRight" && next) show(i + 1);
    });
    dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });
    dlg.addEventListener("close", function () { if (opener) opener.focus(); });
  }

  var row = document.querySelector(".rate-row");
  if (row) {
    var labels = row.querySelectorAll("label");
    labels.forEach(function (l, idx) {
      l.addEventListener("mouseenter", function () {
        row.classList.add("hovering");
        labels.forEach(function (x, j) { x.classList.toggle("lit", j <= idx); });
      });
    });
    row.addEventListener("mouseleave", function () { row.classList.remove("hovering"); });
  }

  var fb = document.getElementById("fb-form");
  if (fb) {
    fb.addEventListener("submit", function () {
      var b = fb.querySelector('button[type="submit"]');
      if (b.disabled) return;
      window.setTimeout(function () { b.disabled = true; b.textContent = "Sending"; }, 0);
    });
  }
  // The work video starts muted; people who ask for reduced motion get it paused.
  var wv = document.querySelector(".work-video");
  if (wv) {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { wv.removeAttribute("loop"); }
    else { var pr = wv.play(); if (pr && pr.catch) pr.catch(function () {}); }
  }
})();

/* Enquiry form: loading state, no double submit, focus on errors */
(function () {
  "use strict";
  var form = document.getElementById("enq-form");
  var summary = document.getElementById("err-summary");
  if (summary) summary.focus();
  if (!form) return;
  var btn = document.getElementById("enq-submit");
  var original = btn.innerHTML;
  var sending = false;
  form.addEventListener("submit", function (e) {
    if (sending) { e.preventDefault(); return; }
    sending = true;
    window.setTimeout(function () {
      btn.disabled = true;
      btn.innerHTML = '<span class="spin" aria-hidden="true"></span> Sending';
    }, 0);
  });
  window.addEventListener("pageshow", function (ev) {
    if (ev.persisted) { sending = false; btn.disabled = false; btn.innerHTML = original; }
  });
  // The work video starts muted; people who ask for reduced motion get it paused.
  var wv = document.querySelector(".work-video");
  if (wv) {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { wv.removeAttribute("loop"); }
    else { var pr = wv.play(); if (pr && pr.catch) pr.catch(function () {}); }
  }
})();
