import os, sys, subprocess, time, tempfile
tmp = tempfile.mkdtemp()
env = dict(os.environ, NIRMITHA_DB=tmp + "/a.db", NIRMITHA_QUIET="1")
srv = subprocess.Popen([sys.executable, "-c", "import app;app.app.run(port=5098)"], cwd=str(__import__("pathlib").Path(__file__).resolve().parent.parent), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(3)
from playwright.sync_api import sync_playwright
OBS = """() => new Promise(res => { let lcp = 0, cls = 0;
  new PerformanceObserver(l => { for (const e of l.getEntries()) lcp = e.startTime }).observe({type:'largest-contentful-paint', buffered:true});
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) cls += e.value }).observe({type:'layout-shift', buffered:true});
  setTimeout(() => res({lcp: Math.round(lcp), cls: +cls.toFixed(3)}), 1500) })"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, extra_http_headers={"Accept-Encoding": "gzip"})
    print(f"{'page':28}{'requests':>9}{'KB total':>10}{'html':>7}{'css':>6}{'js':>6}{'img':>7}{'LCP ms':>8}{'CLS':>7}")
    for u in ["/", "/about", "/services", "/projects", "/projects/aruni-hospital", "/contact"]:
        pg = ctx.new_page(); sizes = {"html": 0, "css": 0, "js": 0, "img": 0, "other": 0}; n = [0]
        def on_resp(r, sizes=sizes, n=n):
            if not r.url.startswith("http://127.0.0.1"): return
            try: body = len(r.body())
            except Exception: return
            enc = r.headers.get("content-encoding")
            ct = r.headers.get("content-type", ""); n[0] += 1
            k = "html" if "html" in ct else "css" if "css" in ct else "js" if "javascript" in ct else "img" if "image" in ct else "other"
            sizes[k] += int(r.headers.get("content-length", body))
        pg.on("response", on_resp)
        pg.goto("http://127.0.0.1:5098" + u, wait_until="load")
        m = pg.evaluate(OBS)
        tot = sum(sizes.values())
        print(f"{u:28}{n[0]:>9}{tot//1024:>10}{sizes['html']//1024:>7}{sizes['css']//1024:>6}{sizes['js']//1024:>6}{sizes['img']//1024:>7}{m['lcp']:>8}{m['cls']:>7}")
        pg.close()
    b.close()
srv.terminate()
