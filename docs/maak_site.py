"""Bouwt de documentatiesite uit docs/: handleiding, instellingen, API (Redoc).

    python3 docs/maak_site.py <uitmap>      # vanuit de projectmap; vraagt pyyaml en markdown-it-py

bedien.html is de bedienpagina van de ESP (firmware/src/web/index.html). Op https praat die via
Bluetooth met de boot; manifest + service worker maken er een app van die ook zonder bereik opent.
"""
import re, sys, json, yaml, markdown_it
uit = sys.argv[1]
import os; os.makedirs(uit, exist_ok=True)
NAV = [("bedien.html", "Bedienen"), ("index.html", "Handleiding"), ("instellingen.html", "Instellingen"), ("modellen.html", "3D-modellen"), ("api.html", "API")]
def nav(actief):
    return "".join(f'<a href="{h}"{" class=act" if h == actief else ""}>{t}</a>' for h, t in NAV)
CSS = """:root{--groen:#034638;--rand:#d8dedb;--zacht:#f3f6f4}
@media (prefers-color-scheme:dark){:root{--rand:#33403b;--zacht:#1b2420} body{background:#111614;color:#e4ebe7} a{color:#77EDD7}}
body{font:16px/1.55 system-ui,sans-serif;max-width:860px;margin:0 auto;padding:0 16px 60px}
.top{position:sticky;top:0;z-index:5;display:flex;gap:4px;align-items:center;flex-wrap:wrap;font-size:15px;padding:8px 16px;margin:0 -16px 8px;background:var(--groen);color:#fff}
.top b{margin-right:10px} .top a{color:#fff;text-decoration:none;padding:4px 10px;border-radius:14px} .top a.act{background:#FCE300;color:#034638;font-weight:600}
h1{font-size:1.6em} h2{margin-top:2em;border-bottom:2px solid var(--groen);padding-bottom:4px}
.wrap{overflow-x:auto} table{border-collapse:collapse;margin:12px 0;font-size:14.5px}
th,td{border:1px solid var(--rand);padding:6px 9px;vertical-align:top;text-align:left} th{background:var(--zacht)}
code{background:var(--zacht);padding:1px 4px;border-radius:4px;font-size:.92em;overflow-wrap:anywhere}
td{min-width:4.5em}
pre{background:var(--zacht);padding:12px;overflow-x:auto;border-radius:6px;line-height:1.25} pre code{background:none;padding:0}
hr{border:0;border-top:1px solid var(--rand);margin:28px 0}"""
LINKS = {'href="INSTELLINGEN.md"': 'href="instellingen.html"', 'href="HANDLEIDING.md"': 'href="index.html"',
         'href="api/openapi.yaml"': 'href="api.html"', 'href="MODELLEN.md"': 'href="modellen.html"'}
md = markdown_it.MarkdownIt("commonmark").enable("table")
def pagina(bron, doel, titel):
    body = md.render(open(bron).read())
    for a, b in LINKS.items(): body = body.replace(a, b)
    body = re.sub(r'<a href="(\.\./[^"]*|BESTELLIJST\.md)">(.*?)</a>', r"\2", body)   # links naar de repo werken niet op de site
    body = body.replace("<table>", '<div class="wrap"><table>').replace("</table>", "</table></div>")
    open(f"{uit}/{doel}", "w").write(f"""<!doctype html><html lang="nl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Fluisterboot — {titel}</title><style>{CSS}</style></head>
<body><div class="top"><b>Fluisterboot</b>{nav(doel)}</div>{body}</body></html>""")
pagina("docs/HANDLEIDING.md", "index.html", "handleiding")
pagina("docs/INSTELLINGEN.md", "instellingen.html", "instellingen")
pagina("docs/MODELLEN.md", "modellen.html", "3D-modellen")
spec = yaml.safe_load(open("docs/api/openapi.yaml"))
open(f"{uit}/api.html", "w").write(f"""<!doctype html><html lang="nl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Fluisterboot — API</title>
<style>{CSS} body{{max-width:none;padding:0}} .top{{margin:0}}</style></head><body>
<div class="top"><b>Fluisterboot</b>{nav("api.html")}</div><div id="redoc"></div>
<script src="https://cdn.jsdelivr.net/npm/redoc@2.1.5/bundles/redoc.standalone.js"></script>
<script>Redoc.init({json.dumps(spec, ensure_ascii=False)}, {{expandResponses:"200", scrollYOffset:".top",
theme:{{colors:{{primary:{{main:"#034638"}}}}}}}}, document.getElementById("redoc"));</script></body></html>""")

# ── Bedienpagina als PWA ──
bedien = open("firmware/src/web/index.html").read()
assert 'href="/handleiding"' in bedien and "</head>" in bedien
bedien = bedien.replace('href="/handleiding"', 'href="index.html"')
bedien = bedien.replace("</head>", """<link rel="manifest" href="manifest.webmanifest">
<meta name="theme-color" content="#034638">
<link rel="icon" href="icoon.svg">
<script>if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js");</script>
</head>""", 1)
open(f"{uit}/bedien.html", "w").write(bedien)
ICOON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><rect width="512" height="512" rx="96" fill="#034638"/>
<path d="M96 300h320l-48 84H144z" fill="#FCE300"/><path d="M248 120v164h-112z" fill="#fff"/><path d="M264 150v134h88z" fill="#77EDD7"/></svg>"""
open(f"{uit}/icoon.svg", "w").write(ICOON)
iconen = [{"src": "icoon.svg", "sizes": "any", "type": "image/svg+xml"}]
try:   # PNG's voor Android (installeren); zonder Pillow alleen de SVG
    from PIL import Image, ImageDraw
    for n in (192, 512):
        im = Image.new("RGB", (n, n), "#034638"); d = ImageDraw.Draw(im); f = n / 512
        d.polygon([(96*f, 300*f), (416*f, 300*f), (368*f, 384*f), (144*f, 384*f)], fill="#FCE300")
        d.polygon([(248*f, 120*f), (248*f, 284*f), (136*f, 284*f)], fill="#FFFFFF")
        d.polygon([(264*f, 150*f), (264*f, 284*f), (352*f, 284*f)], fill="#77EDD7")
        im.save(f"{uit}/icoon-{n}.png"); iconen.append({"src": f"icoon-{n}.png", "sizes": f"{n}x{n}", "type": "image/png", "purpose": "any maskable"})
except ImportError:
    print("geen Pillow: alleen icoon.svg")
open(f"{uit}/manifest.webmanifest", "w").write(json.dumps({
    "name": "Fluisterboot", "short_name": "Fluisterboot", "start_url": "bedien.html", "scope": "./",
    "display": "standalone", "background_color": "#f4f6f8", "theme_color": "#034638", "lang": "nl", "icons": iconen},
    ensure_ascii=False, indent=1))
# Service worker: eerst het net (nieuwste versie), na 4 s of zonder bereik de kopie uit de cache.
# De versie verandert met de pagina, dan ruimt hij de oude cache op.
import hashlib
versie = hashlib.sha256(bedien.encode()).hexdigest()[:10]
open(f"{uit}/sw.js", "w").write(f"""// Gemaakt door docs/maak_site.py
const CACHE = "fluisterboot-{versie}";
const VOORAF = ["bedien.html", "index.html", "manifest.webmanifest", "icoon.svg"];
self.addEventListener("install", e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(VOORAF)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys()
  .then(l => Promise.all(l.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {{
  const r = e.request;
  if (r.method !== "GET" || new URL(r.url).origin !== location.origin) return;
  const net = fetch(r).then(a => {{
    if (a.ok) {{ const kopie = a.clone(); caches.open(CACHE).then(c => c.put(r, kopie)); }}
    return a;
  }});
  const traag = new Promise(ok => setTimeout(ok, 4000)).then(() => caches.match(r));
  e.respondWith(Promise.race([net, traag]).then(a => a || net).catch(() => caches.match(r)));
}});
""")
print("ok")
