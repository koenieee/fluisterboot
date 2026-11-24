"""Bouwt de pagina's van de site: alle docs als HTML, API (Redoc), bedienpagina, de 3D-pagina met alle
printbestanden. De hele site (met viewers, code-docs en firmware) maakt `docs/maak_pages.sh`.

    python3 docs/maak_site.py <uitmap>      # vanuit de projectmap; vraagt pyyaml en markdown-it-py

bedien.html is de bedienpagina van de ESP (firmware/src/web/index.html). Op https praat die via
Bluetooth met de boot; manifest + service worker maken er een app van die ook zonder bereik opent.
"""
import re, sys, json, yaml, markdown_it
uit = sys.argv[1]
import os; os.makedirs(uit, exist_ok=True)
# Repo voor links naar bestanden die geen pagina zijn (zet maak_pages.sh uit `git remote`)
REPO = os.environ.get("FLSTR_REPO_URL", "").rstrip("/")
NAV = [("index.html", "Start"), ("bedien.html", "Bedienen"), ("handleiding.html", "Handleiding"),
       ("instellingen.html", "Instellingen"), ("3d.html", "3D en printen"), ("techniek.html", "Techniek"),
       ("bluetooth.html", "Bluetooth"), ("api.html", "API"), ("code/index.html", "Code")]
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
hr{border:0;border-top:1px solid var(--rand);margin:28px 0}
.tegels{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px;margin:18px 0}
.tegels a{display:block;padding:14px;border:1px solid var(--rand);border-radius:10px;text-decoration:none;color:inherit}
.tegels a b{display:block;color:var(--groen);font-size:1.05em} @media (prefers-color-scheme:dark){.tegels a b{color:#77EDD7}}"""
# Bron in de repo → pagina op de site. Links tussen deze bestanden worden links tussen pagina's.
PAGINAS = {
    "docs/HANDLEIDING.md": ("handleiding.html", "handleiding"),
    "docs/INSTELLINGEN.md": ("instellingen.html", "instellingen"),
    "docs/MODELLEN.md": ("modellen.html", "3D-modellen"),
    "docs/BESTELLIJST.md": ("bestellijst.html", "bestellijst"),
    "docs/BLUETOOTH.md": ("bluetooth.html", "Bluetooth"),
    "docs/api/BLE.md": ("ble-protocol.html", "Bluetooth-protocol"),
    "README.md": ("techniek.html", "techniek"),
    "firmware/README.md": ("firmware.html", "firmware"),
    "mechaniek/stuurkop/README.md": ("stuurkop.html", "stuurkop"),
    "mechaniek/bootkastje/README.md": ("bootkastje.html", "bootkastje"),
    "AGENTS.md": ("ontwikkelen.html", "ontwikkelen"),
}
EXTRA = {"docs/api/openapi.yaml": "api.html"}
md = markdown_it.MarkdownIt("commonmark").enable("table")
def link(bron, href):
    if re.match(r"[a-z]+:|#", href):
        return href
    pad, _, anker = href.partition("#")
    doel = os.path.normpath(os.path.join(os.path.dirname(bron), pad))
    if doel in PAGINAS: return PAGINAS[doel][0] + ("#" + anker if anker else "")
    if doel in EXTRA: return EXTRA[doel]
    return f"{REPO}/blob/main/{doel}" if REPO else None
def pagina(bron, doel, titel):
    body = md.render(open(bron).read())
    def vervang(m):
        nieuw = link(bron, m.group(1))
        return f'<a href="{nieuw}">' if nieuw else "<a>"
    body = re.sub(r'<a href="([^"]*)">', vervang, body)
    body = body.replace("<table>", '<div class="wrap"><table>').replace("</table>", "</table></div>")
    schrijf(doel, titel, body)
def schrijf(doel, titel, body):
    open(f"{uit}/{doel}", "w").write(f"""<!doctype html><html lang="nl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Fluisterboot — {titel}</title><style>{CSS}</style></head>
<body><div class="top"><b>Fluisterboot</b>{nav(doel)}</div>{body}</body></html>""")
for bron, (doel, titel) in PAGINAS.items():
    pagina(bron, doel, titel)

def tegels(lijst):
    return '<div class="tegels">' + "".join(f'<a href="{h}"><b>{t}</b>{u}</a>' for h, t, u in lijst) + "</div>"
schrijf("index.html", "start", "<h1>Fluisterboot</h1><p>Een trollingmotor die je bestuurt met een gamepad of de "
    "telefoon: een ESP32-S3 in Rust stuurt gas, richting en een servo die met tandwielen de kop van de motor draait. "
    "In een geprint bootje met e-paper, knoppen en een ledbumper.</p>" + tegels([
    ("bedien.html", "Bedienen", "Via Bluetooth vanaf de telefoon (Chrome, Edge, Samsung Internet). Ook als app op het beginscherm."),
    ("handleiding.html", "Handleiding", "Varen, knoppen, scherm, leds, WiFi, Bluetooth, problemen."),
    ("instellingen.html", "Instellingen", "Alle instellingen en profielen, en hoe ze samenwerken."),
    ("3d.html", "3D en printen", "Viewers met schuifjes, en alle printdelen als STL, 3MF en STEP."),
    ("techniek.html", "Techniek", "Pinnen, bedrading, PWM, USB-host, scherm, servo, leds, metingen."),
    ("bestellijst.html", "Bestellijst", "Alle koopdelen."),
    ("bluetooth.html", "Bluetooth", "Ontwerp: beveiliging, wachtwoorden in de ESP, firmware bijwerken."),
    ("ble-protocol.html", "Bluetooth-protocol", "UUID's en berichten, voor wie een eigen app bouwt."),
    ("api.html", "API", "OpenAPI-spec: dezelfde routes via WiFi en Bluetooth."),
    ("firmware.html", "Firmware", "Bouwen in een container, flashen, tests."),
    ("code/index.html", "Code", "De firmwaremodules die ook op de pc draaien (rustdoc)."),
    ("ontwikkelen.html", "Ontwikkelen", "Werkafspraken voor wie (of welke AI) iets verandert."),
    ] + ([(REPO, "Broncode", "De repo op GitHub.")] if REPO else [])))

# 3D: viewers (maak_pages.sh zet ze in 3d/) en alle printbestanden
import glob, shutil
rijen = []
for model in ("stuurkop", "bootkastje"):
    for bestand in sorted(glob.glob(f"mechaniek/{model}/print/**/*.*", recursive=True)
                          + glob.glob(f"mechaniek/{model}/step/*.step") + glob.glob(f"mechaniek/{model}/koopdelen/*.step")):
        if not bestand.endswith((".stl", ".3mf", ".step")): continue
        doel = "bestanden/" + bestand.removeprefix("mechaniek/")
        os.makedirs(os.path.dirname(f"{uit}/{doel}"), exist_ok=True)
        shutil.copy(bestand, f"{uit}/{doel}")
        soort = "koopdeel (vereenvoudigd)" if "/koopdelen/" in bestand else "STEP" if bestand.endswith(".step") else "print"
        rijen.append(f'<tr><td>{model}</td><td>{soort}</td><td><a href="{doel}">{os.path.basename(bestand)}</a></td>'
                     f'<td>{os.path.getsize(bestand) / 1e6:.1f} MB</td></tr>')
schrijf("3d.html", "3D en printen", "<h1>3D en printen</h1>" + tegels([
    ("3d/stuurkop/viewer.html", "Stuurkop", "Klem om de motor, servo, rondsel en tandwiel. Schuifjes voor sturen, kantelen en diepte."),
    ("3d/bootkastje/viewer.html", "Bootkastje", "Romp, dek met ledbumper, kajuit met scherm en knoppen. Dek en kajuit schuiven eraf."),
    ("modellen.html", "Alle modellen", "Wat elk deel is, waar het van gemaakt wordt, montage."),
    ("stuurkop.html", "Stuurkop: uitleg", "Printen, servo, rondsel los en vast, midden afstellen."),
    ("bootkastje.html", "Bootkastje: uitleg", "Koopdelen, e-paper inbouwen, printinstellingen."),
    ]) + "<h2>Bestanden</h2><p>STL en 3MF in printligging; STEP om aan te passen in je eigen CAD (FreeCAD, Fusion, "
    "Onshape, ...). De bron is de build123d-code in de repo.</p><div class=\"wrap\"><table><tr><th>Model</th><th>Soort</th>"
    "<th>Bestand</th><th>Grootte</th></tr>" + "".join(rijen) + "</table></div>")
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
bedien = bedien.replace('href="/handleiding"', 'href="handleiding.html"')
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
const VOORAF = ["bedien.html", "handleiding.html", "manifest.webmanifest", "icoon.svg"];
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
