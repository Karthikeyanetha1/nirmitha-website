"""Build a single-file static preview of a rendered page (images and CSS inlined)."""
import base64, pathlib, re, sys, urllib.request
BASE = pathlib.Path(__file__).resolve().parent.parent
route, out = sys.argv[1], sys.argv[2]
if route.startswith("file:"):
    html = pathlib.Path(route[5:]).read_text()
else:
    html = urllib.request.urlopen("http://127.0.0.1:5000" + route).read().decode()

def datauri(path, mime):
    return f"data:{mime};base64," + base64.b64encode((BASE / path.lstrip("/")).read_bytes()).decode()

# images: keep one size per image, inline as data URI
def img_sub(m):
    tag = m.group(0)
    sm = re.search(r' src="([^"]+)"', tag)
    if not sm: return tag
    src = sm.group(1)
    if "/img/web/" not in src: return tag
    name = re.search(r'/img/web/(.+)-(\d+)\.webp', src).group(1)
    want = 1200 if "three-storey" in name else 800
    cands = sorted(p for p in (BASE/"static/img/web").glob(f"{name}-*.webp"))
    pick = min(cands, key=lambda p: abs(int(p.stem.rsplit('-',1)[1]) - want))
    tag = re.sub(r' srcset="[^"]*"', '', tag)
    tag = re.sub(r' sizes="[^"]*"', '', tag)
    tag = re.sub(r' src="[^"]+"', f' src="{datauri(str(pick.relative_to(BASE)), "image/webp")}"', tag, 1)
    return tag
html = re.sub(r'<img [^>]+>', img_sub, html)

# lightbox data: embed large images so the viewer works in a single file
import json as _json
def gal_sub(m):
    data = _json.loads(m.group(1))
    for d in data:
        pick = sorted((BASE/"static/img/web").glob(f"{d['image']}-*.webp"), key=lambda p: abs(int(p.stem.rsplit('-',1)[1]) - 1200))[0]
        d["src"] = datauri(str(pick.relative_to(BASE)), "image/webp")
    return '<script type="application/json" id="gal-data">' + _json.dumps(data).replace("</", "<\\/") + '</script>'
html = re.sub(r'<script type="application/json" id="gal-data">(.*?)</script>', gal_sub, html, flags=re.S)

css = (BASE/"static/css/main.css").read_text()
js = (BASE/"static/js/main.js").read_text().replace("var REVEAL = true;", "var REVEAL = false;")
js = js.replace('el.src = "/static/img/web/" + imgs[i].image + "-1200.webp";', 'el.src = imgs[i].src || ("/static/img/web/" + imgs[i].image + "-1200.webp");')
js = js.replace('form.addEventListener("submit", function (e) {', 'form.addEventListener("submit", function (e) { e.preventDefault(); var n=document.getElementById("pv-note"); if(!n){n=document.createElement("p");n.id="pv-note";n.className="notice";n.setAttribute("role","status");form.appendChild(n);} n.textContent="Preview only. Nothing was sent or saved."; return;')
js = js.replace('fb.addEventListener("submit", function () {', 'fb.addEventListener("submit", function (ev) { ev.preventDefault(); var n=document.createElement("p"); n.className="notice"; n.setAttribute("role","status"); n.textContent="Preview only. Nothing was sent or saved."; var old=fb.querySelector(".notice"); if(old) old.remove(); fb.appendChild(n); return;')
js = js.replace('el.onerror = function () {', 'el.onerror = imgs[i].src ? null : function () {')
html = re.sub(r'<link rel="stylesheet" href="/static/css/main.css">', lambda m: f"<style>\n{css}\n</style>", html)
html = re.sub(r'<script src="/static/js/main.js" defer></script>', lambda m: f"<script>\n{js}\n</script>", html)
# internal page links are not available in a single-file preview
html = re.sub(r'href="/(?!static)[^"]*?(#[^"]*)?"', lambda m: f'href="{m.group(1) or "#"}"', html)
# artifact skeleton supplies doctype/html/head/body
title = re.search(r"<title>.*?</title>", html, re.S).group(0)
head_links = "".join(re.findall(r'<link rel="(?:preconnect|stylesheet)" href="https://fonts[^>]*>', html))
style = re.search(r"<style>.*?</style>", html, re.S).group(0)
body = re.search(r"<body>(.*)</body>", html, re.S).group(1)
page = f'{title}\n<meta name="claude:viewport-fit-sides" content="cover">\n{head_links}\n{style}\n{body}'
pathlib.Path(out).write_text(page)
print(len(page)//1024, "KB")
