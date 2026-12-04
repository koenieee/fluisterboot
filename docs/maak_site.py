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
NAV = [ ("bedien.html", "Bedienen"), ("handleiding.html", "Handleiding"),
       ("instellingen.html", "Instellingen"), ("3d.html", "3D en printen"), ("techniek.html", "Techniek"),
       ("bluetooth.html", "Bluetooth"), ("api.html", "API"), ("code/index.html", "Code")]
def nav(actief):
    return "".join(f'<a href="{h}"{" class=act" if h == actief else ""}>{t}</a>' for h, t in NAV)
CSS = """:root{--groen:#034638;--groen2:#0b6b55;--geel:#FCE300;--teal:#77EDD7;--oranje:#FF671F;
--tekst:#1c2522;--zacht:#f2f6f4;--rand:#dbe3df;--kaart:#fff;--bg:#f7faf8;--schaduw:0 1px 2px #0001,0 4px 14px #03463814}
@media (prefers-color-scheme:dark){:root{--tekst:#e4ebe7;--zacht:#1a2420;--rand:#2c3a35;--kaart:#151e1b;--bg:#0e1412;--schaduw:0 1px 2px #0006}
 a{color:var(--teal)} .kaart b,.tegels a b{color:var(--teal)!important}}
*{box-sizing:border-box}
body{font:16px/1.6 "Inter","Segoe UI",system-ui,-apple-system,Roboto,sans-serif;margin:0;background:var(--bg);color:var(--tekst)}
main{max-width:900px;margin:0 auto;padding:8px 18px 70px}
a{color:var(--groen2)}
.top{position:sticky;top:0;z-index:5;display:flex;gap:2px;align-items:center;overflow-x:auto;white-space:nowrap;scrollbar-width:none;
 font-size:14.5px;padding:8px 14px;background:var(--groen);color:#fff;box-shadow:0 2px 10px #0003}
.top::-webkit-scrollbar{display:none}
.top .logo{display:flex;align-items:center;gap:8px;margin-right:12px;font-weight:700;color:#fff;text-decoration:none;padding:2px}
.top .logo svg{width:26px;height:26px}
.top a{color:#e8f3ef;text-decoration:none;padding:5px 11px;border-radius:16px} .top a:hover{background:#ffffff1f}
.top a.act{background:var(--geel);color:var(--groen);font-weight:650}
h1{font-size:1.9em;line-height:1.2;letter-spacing:-.01em} h2{margin-top:2.2em;padding-bottom:6px;border-bottom:3px solid var(--geel)}
h3{margin-top:1.6em} h2,h3{scroll-margin-top:60px}
.wrap{overflow-x:auto} table{border-collapse:collapse;margin:12px 0;font-size:14.5px;background:var(--kaart)}
th,td{border:1px solid var(--rand);padding:7px 10px;vertical-align:top;text-align:left} th{background:var(--zacht)} td{min-width:4.5em}
code{background:var(--zacht);padding:1px 5px;border-radius:5px;font-size:.9em;overflow-wrap:anywhere}
pre{background:var(--zacht);padding:12px;overflow-x:auto;border-radius:8px;line-height:1.3} pre code{background:none;padding:0}
hr{border:0;border-top:1px solid var(--rand);margin:30px 0}
.tegels{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;margin:18px 0}
.tegels a,.kaart{display:block;padding:14px 16px;border:1px solid var(--rand);border-radius:14px;text-decoration:none;color:inherit;
 background:var(--kaart);box-shadow:var(--schaduw);transition:transform .12s,box-shadow .12s}
.tegels a:hover{transform:translateY(-2px);box-shadow:0 6px 20px #03463826}
.tegels a b,.kaart b{display:block;color:var(--groen);font-size:1.05em;margin-bottom:2px}
.tegels.klein{grid-template-columns:repeat(auto-fill,minmax(180px,1fr))} .tegels.klein a{font-size:14px;padding:11px 13px}
/* voorpagina */
.held{background:radial-gradient(circle at 85% 20%,#0b6b55 0,transparent 55%),linear-gradient(160deg,#034638,#022a22);color:#fff;
 padding:46px 20px 70px;position:relative;overflow:hidden}
.held .in{max-width:900px;margin:0 auto;position:relative}
.held h1{font-size:clamp(2em,6vw,3.1em);margin:0 0 10px} .held p{font-size:1.12em;max-width:620px;color:#d6ebe4;margin:0 0 22px}
.held .golf{position:absolute;left:0;right:0;bottom:-1px;width:100%;height:46px}
.chip{display:inline-block;font-size:13px;background:#ffffff1c;border:1px solid #ffffff33;padding:3px 11px;border-radius:20px;margin-bottom:14px}
.knoppen{display:flex;gap:10px;flex-wrap:wrap}
.knop{display:inline-flex;align-items:center;gap:8px;padding:11px 20px;border-radius:30px;font-weight:650;text-decoration:none;
 background:#ffffff14;color:#fff;border:1.5px solid #ffffff55}
.knop:hover{background:#ffffff26} .knop.hoofd{background:var(--geel);color:var(--groen);border-color:var(--geel)}
.stappen{counter-reset:s;display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin:16px 0}
.stappen .kaart{position:relative;padding-left:56px}
.stappen .kaart:before{counter-increment:s;content:counter(s);position:absolute;left:14px;top:14px;width:30px;height:30px;border-radius:50%;
 background:var(--geel);color:var(--groen);font-weight:800;display:grid;place-items:center}
.kaart p{margin:4px 0 0;font-size:14.5px} .kaart a.meer{font-size:14px;font-weight:600}
.viewer{border:1px solid var(--rand);border-radius:16px;overflow:hidden;background:var(--kaart);box-shadow:var(--schaduw)}
.viewer .tabs{display:flex;gap:6px;padding:10px;border-bottom:1px solid var(--rand);flex-wrap:wrap;align-items:center}
.viewer .tabs button{font:inherit;font-size:14px;border:1px solid var(--rand);background:var(--zacht);color:inherit;padding:6px 14px;border-radius:18px;cursor:pointer}
.viewer .tabs button.act{background:var(--groen);color:#fff;border-color:var(--groen)}
.viewer .tabs a{margin-left:auto;font-size:14px}
.viewer .vak{height:min(70vh,520px);display:grid;place-items:center;background:linear-gradient(160deg,var(--zacht),var(--kaart))}
.viewer iframe{width:100%;height:100%;border:0}
.viewer .laad{font:inherit;font-weight:650;padding:12px 22px;border-radius:30px;border:0;background:var(--groen);color:#fff;cursor:pointer}
.knopjes td:first-child{white-space:nowrap;font-weight:650}
footer{border-top:1px solid var(--rand);margin-top:50px;padding-top:16px;font-size:14px;color:#7a8a84}"""
LOGO = ('<svg viewBox="0 0 512 512"><rect width="512" height="512" rx="110" fill="#FCE300"/><path d="M96 300h320l-48 84H144z" '
        'fill="#034638"/><path d="M248 120v164h-112z" fill="#034638"/><path d="M264 150v134h88z" fill="#0b6b55"/></svg>')
def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", t).lower()).strip("-")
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
    body = re.sub(r"<(h[23])>(.*?)</h[23]>", lambda m: f'<{m[1]} id="{slug(m[2])}">{m[2]}</{m[1]}>', body)
    body = body.replace("<table>", '<div class="wrap"><table>').replace("</table>", "</table></div>")
    schrijf(doel, titel, body)
def schrijf(doel, titel, body, voor=""):
    open(f"{uit}/{doel}", "w").write(f"""<!doctype html><html lang="nl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#034638">
<link rel="icon" href="icoon.svg"><title>Fluisterboot — {titel}</title><style>{CSS}</style></head>
<body><nav class="top"><a class="logo" href="index.html">{LOGO}Fluisterboot</a>{nav(doel)}</nav>{voor}<main>{body}</main></body></html>""")
for bron, (doel, titel) in PAGINAS.items():
    pagina(bron, doel, titel)

def tegels(lijst):
    return '<div class="tegels">' + "".join(f'<a href="{h}"><b>{t}</b>{u}</a>' for h, t, u in lijst) + "</div>"
# ── Voorpagina ──
# Links naar een kop: (pagina, kop zoals in de .md). Bestaat de kop niet (meer), dan stopt de build.
def kop(bron, tekst):
    doel = PAGINAS[bron][0]; anker = slug(tekst)
    assert f'id="{anker}"' in open(f"{uit}/{doel}").read(), f"kop '{tekst}' niet gevonden in {bron}"
    return f"{doel}#{anker}"
H, I = "docs/HANDLEIDING.md", "docs/INSTELLINGEN.md"
def kaart(titel, tekst, href, meer="Lees meer"):
    return f'<div class="kaart"><b>{titel}</b><p>{tekst}</p><a class="meer" href="{href}">{meer} →</a></div>'
GOLF = ('<svg class="golf" viewBox="0 0 1440 46" preserveAspectRatio="none"><path fill="var(--bg)" '
        'd="M0 26c120-18 240-18 360 0s240 18 360 0 240-18 360 0 240 18 360 0v20H0z"/></svg>')
held = f"""<header class="held"><div class="in"><span class="chip" id="versie">Open source · Rust · ESP32-S3</span>
<h1>Fluisterboot</h1><p>Stuur je trollingmotor met een gamepad of je telefoon. Een ESP32-S3 regelt gas, richting en een
servo die met tandwielen de kop van de motor draait, in een geprint bootje met e-paper, knoppen en een ledbumper.</p>
<div class="knoppen"><a class="knop hoofd" href="bedien.html">🎮 Bedienen</a><a class="knop" href="handleiding.html">📖 Handleiding</a>
<a class="knop" href="#bekijk">🧊 3D bekijken</a></div></div>{GOLF}</header>
<script>fetch("manifest.json").then(r=>r.json()).then(m=>{{document.getElementById("versie").textContent=
"Firmware "+m.versie+" · open source"}}).catch(()=>{{}})</script>"""
viewer = """<div class="viewer"><div class="tabs"><button class="act" data-v="3d/bootkastje/viewer.html">Bootkastje</button>
<button data-v="3d/stuurkop/viewer.html">Stuurkop</button><a id="vol" href="3d/bootkastje/viewer.html">Volledig scherm ↗</a></div>
<div class="vak" id="vak"><button class="laad" id="laad">▶ 3D-model laden</button></div></div>
<script>(()=>{let url="3d/bootkastje/viewer.html",aan=false;const vak=document.getElementById("vak"),vol=document.getElementById("vol");
const toon=()=>{vak.innerHTML='<iframe title="3D-viewer" src="'+url+'"></iframe>';aan=true};
document.getElementById("laad").onclick=toon;
document.querySelectorAll(".viewer .tabs button").forEach(b=>b.onclick=()=>{
 document.querySelectorAll(".viewer .tabs button").forEach(x=>x.classList.toggle("act",x===b));
 url=b.dataset.v;vol.href=url;if(aan)toon()})})()</script>"""
voorpagina = f"""<h2 id="varen">In drie stappen varen</h2><div class="stappen">
{kaart("Aanzetten", "Accu en motor aansluiten. Alles start veilig: gas 0, servo zonder kracht. Een oranje komeet = nog geen controller.", kop(H, "2. Aanzetten"))}
{kaart("Controller aan", "Zet de 8BitDo op 2.4G. Een regenboog rond de boot = verbonden. Gas gaat in stappen, L of R is altijd STOP.", kop(H, "3. Varen met de controller"), "Alle toetsen")}
{kaart("Telefoon koppelen", "Houd knop 3 drie seconden vast, tik op Bedienen → Verbinden en voer de pincode van het scherm in.", kop(H, "Bluetooth"), "Bluetooth")}
</div>
<h2 id="knoppen">De knoppen op het kastje</h2><div class="wrap"><table class="knopjes">
<tr><th>Knop</th><th>Kort</th><th>3 s vasthouden</th></tr>
<tr><td>knop 1</td><td>QR-code aan/uit</td><td>eigen hotspot <i>Fluisterboot</i> (<code>192.168.71.1</code>)</td></tr>
<tr><td>knop 2</td><td>volgend profiel</td><td>spiekbriefje met QR naar de handleiding</td></tr>
<tr><td>knop 3</td><td><b>STOP</b>: gas meteen 0</td><td>Bluetooth koppelen (60 s) · 10 s: herstart</td></tr>
<tr><td>1 + 2</td><td colspan="2">samen 5 s: fabrieksinstellingen (WiFi en wachtwoorden blijven)</td></tr></table></div>
<p><a href="{kop(H, "4. Knoppen op het kastje")}">Alle knoppen en combinaties →</a></p>
<h2 id="bekijk">Bekijk het in 3D</h2><p>Draai, zoom en beweeg: stuur de motor, kantel hem, schuif het dek eraf.
Alle printdelen staan als STL, 3MF en STEP op <a href="3d.html">3D en printen</a>.</p>{viewer}
<h2 id="instellen">Handig om te weten</h2><div class="tegels">
{kaart("Gas en richting", "Hoeveel stappen vooruit en achteruit, het gas per stap en de pauze rond het omzetten van het relais.", kop(I, "2.2 Gas en richting"), "Instellingen")}
{kaart("Roer en servo", "Uitslag, snelheid, midden afstellen, roermodus snelheid of terugveren.", kop(I, "2.3 Roer en servo"), "Instellingen")}
{kaart("Profielen", "Tot acht knopindelingen voor verschillende controllers; knop 2 wisselt.", kop(I, "3. Profielen: welke toets wat doet"), "Profielen")}
{kaart("WiFi en hotspot", "Thuis via flstrboot.local, op het water via de eigen hotspot (AP-wachtwoord van minstens 8 tekens).", kop(H, "7. WiFi"), "WiFi")}
{kaart("Accu en vaartijd", "Spanning, stroom en hoeveel je nog kunt varen; − en + samen toont de accu.", kop(H, "9. Accu en vaartijd"))}
{kaart("Firmware bijwerken", "Via de bedienpagina de nieuwste van deze site, via WiFi of Bluetooth. Mislukt het, dan rolt hij terug.", kop(H, "12. Firmware bijwerken"))}
{kaart("Iets werkt niet?", "Controller reageert niet, geen hotspot, Bluetooth vindt niets: de oplossingen op een rij.", kop(H, "11. Problemen oplossen"), "Problemen oplossen")}
{kaart("Veiligheid", "Stoppen kan altijd. Valt de controller of WiFi weg, of loopt de firmware vast: gas 0.", kop(H, "10. Veiligheid"))}
</div>
<h2 id="alles">Zelf bouwen en verder lezen</h2>""" + '<div class="tegels klein">' + "".join(f'<a href="{h}"><b>{t}</b>{u}</a>' for h, t, u in [
    ("bestellijst.html", "Bestellijst", "Alle koopdelen."),
    ("modellen.html", "3D-modellen", "Elk printdeel, koopdeel en de montage."),
    ("techniek.html", "Techniek", "Pinnen, bedrading, PWM, USB-host, servo, leds."),
    ("firmware.html", "Firmware", "Bouwen in een container, flashen, tests."),
    ("bluetooth.html", "Bluetooth", "Beveiliging, wachtwoorden, updates."),
    ("ble-protocol.html", "Bluetooth-protocol", "Voor wie een eigen app bouwt."),
    ("api.html", "API", "OpenAPI: dezelfde routes via WiFi en Bluetooth."),
    ("code/index.html", "Code", "De firmwaremodules (rustdoc)."),
    ("ontwikkelen.html", "Ontwikkelen", "Werkafspraken voor mensen en AI."),
    ] + ([(REPO, "Broncode", "MIT + CC BY-SA 4.0."), (REPO + "/releases/latest", "Downloads", "Nieuwste firmware-release.")] if REPO else [])) + "</div>"
voorpagina += '<footer>Fluisterboot · code MIT, 3D-modellen CC BY-SA 4.0' + (f' · <a href="{REPO}">GitHub</a>' if REPO else "") + "</footer>"
schrijf("index.html", "start", voorpagina, voor=held)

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
<nav class="top"><a class="logo" href="index.html">{LOGO}Fluisterboot</a>{nav("api.html")}</nav><div id="redoc"></div>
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
# Altijd met cache: "no-cache": GitHub Pages geeft max-age=600, en dan gaf fetch() tot 10 min de oude
# pagina uit de browsercache (vooral "/", dat los van index.html bewaard wordt). Nu een ETag-vraag (304).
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
  const net = fetch(r, {{cache: "no-cache"}}).then(a => {{
    if (a.ok) {{ const kopie = a.clone(); caches.open(CACHE).then(c => c.put(r, kopie)); }}
    return a;
  }});
  const traag = new Promise(ok => setTimeout(ok, 4000)).then(() => caches.match(r));
  e.respondWith(Promise.race([net, traag]).then(a => a || net).catch(() => caches.match(r)));
}});
""")
print("ok")
