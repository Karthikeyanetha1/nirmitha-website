"""Automated accessibility checks on the running site (headless Chromium). Not a substitute for a screen-reader test."""
import os, sys, subprocess, time, json, tempfile, pathlib
tmp = tempfile.mkdtemp()
env = dict(os.environ, NIRMITHA_DB=tmp + "/a.db", NIRMITHA_QUIET="1", NIRMITHA_SHOW_TODO="0")
srv = subprocess.Popen([sys.executable, "-c", "import app;app.app.run(port=5099)"], cwd=str(__import__("pathlib").Path(__file__).resolve().parent.parent), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(3)
from playwright.sync_api import sync_playwright
JS = r"""
() => {
  const out = [];
  const lum = c => { const a = c.match(/[\d.]+/g).map(Number); const f = v => { v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4) }; return 0.2126*f(a[0])+0.7152*f(a[1])+0.0722*f(a[2]) };
  const alpha = c => { const a = c.match(/[\d.]+/g); return a.length>3? Number(a[3]) : 1 };
  const bgOf = el => { for (let e=el; e; e=e.parentElement) { const b = getComputedStyle(e).backgroundColor; if (alpha(b) >= 0.99) return b; if (getComputedStyle(e).backgroundImage !== 'none') return null; } return 'rgb(255,255,255)'; };
  if (document.documentElement.lang !== 'en') out.push('html lang missing');
  if (!document.title.trim()) out.push('no title');
  if (document.querySelectorAll('main').length !== 1) out.push('main landmark count ' + document.querySelectorAll('main').length);
  if (document.querySelectorAll('h1').length !== 1) out.push('h1 count ' + document.querySelectorAll('h1').length);
  let prev = 0; document.querySelectorAll('h1,h2,h3,h4').forEach(h => { const l = +h.tagName[1]; if (prev && l > prev + 1) out.push('heading jump ' + prev + '->' + l + ': ' + h.textContent.trim().slice(0,30)); prev = l; });
  document.querySelectorAll('img').forEach(i => { if (!i.hasAttribute('alt')) out.push('img without alt ' + i.src.slice(-30)); });
  document.querySelectorAll('input:not([type=hidden]):not([type=submit]),select,textarea').forEach(f => {
    const has = (f.id && document.querySelector('label[for="'+f.id+'"]')) || f.closest('label') || f.getAttribute('aria-label') || f.getAttribute('aria-labelledby');
    if (!has) out.push('unlabelled control ' + (f.name || f.type)); });
  document.querySelectorAll('a,button').forEach(a => { const n = (a.textContent.trim() || a.getAttribute('aria-label') || a.querySelector('img')?.alt || '').trim(); if (!n) out.push('empty link/button ' + a.outerHTML.slice(0,60)); });
  const ids = {}; document.querySelectorAll('[id]').forEach(e => { if (ids[e.id]) out.push('duplicate id ' + e.id); ids[e.id] = 1; });
  document.querySelectorAll('[aria-labelledby],[aria-describedby]').forEach(e => { (e.getAttribute('aria-labelledby')||e.getAttribute('aria-describedby')).split(' ').forEach(id => { if (!document.getElementById(id)) out.push('dangling aria ref ' + id); }); });
  // contrast of text nodes
  const seen = new Set();
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const t = w.currentNode; if (!t.textContent.trim()) continue; const el = t.parentElement; if (seen.has(el)) continue; seen.add(el);
    const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || cs.display === 'none' || el.closest('.sr,.hp,[hidden],script,style,svg,dialog:not([open])')) continue;
    const r = el.getBoundingClientRect(); if (r.width === 0 || r.height === 0 || r.right < 0 || r.left > innerWidth + 5 || (r.left < -500)) continue;
    const bg = bgOf(el); if (!bg) continue; const fg = cs.color; const fa = alpha(fg);
    const L1 = lum(fg), L2 = lum(bg); const ratio = (Math.max(L1,L2)+0.05)/(Math.min(L1,L2)+0.05);
    const size = parseFloat(cs.fontSize), bold = parseInt(cs.fontWeight) >= 700; const large = size >= 24 || (size >= 18.66 && bold);
    if (fa >= 0.99 && ratio < (large ? 3 : 4.5)) out.push('low contrast ' + ratio.toFixed(2) + ' "' + t.textContent.trim().slice(0,30) + '" ' + fg + ' on ' + bg); }
  // focus styles
  const f = document.querySelector('main a, main button'); 
  return out;
}
"""
pages = ["/", "/about", "/services", "/projects", "/projects/aruni-hospital", "/projects/hakim-house", "/contact", "/nope", "/owner/login", "/owner/forgot"]
bad = 0
with sync_playwright() as p:
    b = p.chromium.launch()
    for w in (375, 1280):
        pg = b.new_page(viewport={"width": w, "height": 900})
        for u in pages:
            pg.goto("http://127.0.0.1:5099" + u); pg.wait_for_timeout(200)
            issues = sorted(set(pg.evaluate(JS)))
            if issues:
                bad += len(issues); print(w, u); [print("   -", i) for i in issues[:12]]
        # keyboard focus visible check on contact page
        pg.goto("http://127.0.0.1:5099/contact")
        seen = 0
        for _ in range(14):
            pg.keyboard.press("Tab")
            vis = pg.evaluate("(()=>{const e=document.activeElement;if(!e||e===document.body)return 'none';const s=getComputedStyle(e);const o=parseFloat(s.outlineWidth)>0&&s.outlineStyle!=='none';const sh=s.boxShadow!=='none';return (o||sh)?'ok':'NO FOCUS STYLE '+e.tagName+' '+(e.className||e.name)})()")
            if vis not in ("ok", "none"): print(w, "focus:", vis); bad += 1
        pg.close()
    b.close()
srv.terminate()
print("issues:", bad)
