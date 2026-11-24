"""Ledketting: de 17 losse leds als één doorgekoppelde ketting, met de draadlengte per tussenstuk.

19-10-2026: losse WS2812D-F5 in het kokertje van hun poortje (boot.py) i.p.v. stukjes strip. Elke led heeft 4 pootjes
(1 DOUT, 2 5V, 3 GND, 4 DIN, platte kant = pootje 1); tussen twee leds lopen 3 draadjes: 5V -> 5V, GND -> GND en
DOUT -> DIN. Op 5V en GND komen dus twee draadjes (van de vorige en naar de volgende led). De pootjes wijzen de goot
in; de draadjes lopen van de pootjes terug naar de wand en daarlangs naar de volgende led.

    ../../py ledketting.py              # tabel
    ../../py ledketting.py <viewer-uitmap>   # tabel + 3D-viewer

De afstand is gemeten langs de binnenkant van de bumper (waar de draadjes liggen), van het eind van het ene
printje tot het begin van het volgende, op de plekken van led_plekken() in boot.py (= het geprinte dek, 16-10-2026).
Kettingvolgorde = src/leds.rs: led 0 voor aan stuurboord, naar achter, over de spiegel, bakboord naar voren.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import boot as b                                                    # noqa: E402
from build123d import (Align, Compound, Cylinder, Pos, Rot, Sphere, Text, Vector,  # noqa: E402
                       extrude)

DRAAD_V = b.WAND + 0.65               # hart van een draadje (Ø 1.3) tegen de binnenkant van de wand
SOLDEER, SPELING = 1.5, 2.0           # draad op het padje (per kant), en wat ruimte om de stukjes in te klikken
# klikslot van naad 1 (stuurboord achter, tussen led 6 en 7): de verdikking steekt op ledhoogte 6 mm de boot in
# en loopt schuin omhoog tot de wand (LED_Z + 6,3). De draadjes gaan over die schuinte.
KLIK_X = (-17.8, 20.5)
KLIK_OP, KLIK_IN, KLIK_AANLOOP = 5.5, 1.5, 6.0    # zoveel hoger en verder naar binnen, aanloop langs de wand


def _wand():
    return b.vlak(0, b.DEK, DRAAD_V).face().outer_wire()


def ketting():
    """Per tussenstuk (i -> i+1): dict met de route (3D-punten) en de lengtes."""
    w = _wand()
    lengte = w.length
    n = 4000
    ts = [i / n for i in range(n)]
    pts = [w.position_at(t) for t in ts]

    def t_van(x, y):
        return min(range(n), key=lambda i: (pts[i].X - x) ** 2 + (pts[i].Y - y) ** 2) / n

    plekken = b.led_plekken()
    tt = [t_van(x, y) for x, y, _ in plekken]
    r = 1 if (tt[1] - tt[0]) % 1.0 < 0.5 else -1
    uit = []
    for i in range(len(plekken) - 1):
        hoh = ((tt[i + 1] - tt[i]) * r % 1.0) * lengte
        gat = hoh - b.STUK[0]
        stappen = max(8, round(gat / (0.4 if i == 6 else 1.5)))
        vlak_ = []                                                       # (afstand vanaf het printje, punt, naar binnen)
        for k in range(stappen + 1):
            s = gat * k / stappen
            t = (tt[i] + r * (b.STUK[0] / 2 + s) / lengte) % 1.0
            q, u = w.position_at(t), w.tangent_at(t)
            n_ = Vector(-u.Y, u.X)
            vlak_.append((s, q, n_ if n_.dot(Vector(95, 0, 0) - q) > 0 else -n_))
        route = []
        # over de klikslotverdikking: meteen achter het printje omhoog (de verdikking begint 1 mm na het printje),
        # na het eind (KLIK_X[0]; de route ligt DRAAD_V binnen de spiegel) over KLIK_AANLOOP weer omlaag
        s_k = next((s for s, q, _ in vlak_ if q.X < KLIK_X[0] + DRAAD_V + 0.5), None) if i == 6 else None
        for s, q, n_ in vlak_:
            f = 0.0
            if s_k is not None:
                f = min(1.0, s / 1.2) if s < s_k else max(0.0, 1 - (s - s_k) / KLIK_AANLOOP)
                f = 0.5 - 0.5 * math.cos(math.pi * f)
            route.append(Vector(q.X, q.Y, b.LED_Z + KLIK_OP * f) + n_ * (KLIK_IN * f))
        weg = sum((route[k + 1] - route[k]).length for k in range(len(route) - 1))
        extra = 2 * 3.0 if i == 6 else 0.0                               # onderste draadje (pad 3 lager) klimt verder
        knip = math.ceil(weg + extra + 2 * SOLDEER + SPELING)
        uit.append(dict(van=i, naar=i + 1, hoh=hoh, gat=gat, weg=weg, knip=knip, route=route))
    return uit


POOT = 4.0                            # pootjes zo lang laten (afknippen), daar komen de draadjes op
PINNEN = {"DOUT": 0, "5V": 1, "GND": 2, "DIN": 3}       # index = pootje - 1
ADERS = [("5V", "5V", "#e53935", 1.6), ("GND", "GND", "#212121", -1.6), ("DOUT", "DIN", "#fdd835", 0.0)]


def pin_punt(i, pin, z=None):
    """Punt op pootje pin van led i (wereld); z = diepte in poortje-coordinaten (standaard het puntje)."""
    x, y, h = b.led_plekken()[i]
    eind = b.led_d_koker()[2]
    p = ((1.5 - PINNEN[pin]) * b.LED_D["steek"], b.LED_D_HART, eind + POOT if z is None else z)
    return (Pos(x, y, b.LED_Z) * Rot(0, 0, h) * Pos(0, -b.POORT[1], 0) * b._NAAR_WAND * Pos(*p)).position


def draden(k):
    """Per tussenstuk 3 draadjes: (van, aan, kleur, route, knip). Van het puntje van het pootje van led i
    terug naar de wand, langs de wand (ketting-route, per ader iets hoger of lager) en naar led i + 1."""
    uit = []
    for g in k:
        for pin_van, pin_naar, kleur, dz in ADERS:
            route = [pin_punt(g["van"], pin_van, b.led_d_koker()[2] + 1.0), pin_punt(g["van"], pin_van)]
            midden = [q + Vector(0, 0, dz) for q in g["route"][1:-1]]
            route += [q for j, q in enumerate(midden) if j % 4 == 0 or j == len(midden) - 1]   # minder bolletjes in de viewer
            route += [pin_punt(g["naar"], pin_naar), pin_punt(g["naar"], pin_naar, b.led_d_koker()[2] + 1.0)]
            weg = sum((route[j + 1] - route[j]).length for j in range(1, len(route) - 2))
            uit.append(dict(van=g["van"], naar=g["naar"], pin=pin_van, aan=pin_naar, kleur=kleur, route=route,
                            knip=math.ceil(weg + 2 * SOLDEER + SPELING)))
    return uit


def plek_naam(i):
    """Leesbare plek van led i (boeg, stuurboord, spiegel, ...)."""
    p = b.led_plekken()[i]
    if p[2] == -90.0:
        return "spiegel"
    kant = "stuurboord" if p[1] < 0 else "bakboord"
    return f"boeg {kant}" if p[0] > b.DEK["x_recht"] else kant


def tabel(k):
    """Knipmaat per tussenstuk voor de WS2812D's (pootje tot pootje, langs de wand); led-nummers vanaf 1."""
    dr = draden(k)
    print(f"{'van':>3} {'naar':>4}  {'plek':<18} {'hart-hart':>9} {'knip':>5}")
    for g in k:
        knip = max(d["knip"] for d in dr if d["van"] == g["van"])
        print(f"{g['van'] + 1:3d} {g['naar'] + 1:4d}  {plek_naam(g['van']) + ' -> ' + plek_naam(g['naar']):<18}"
              f" {g['hoh']:9.1f} {knip:5d}")
    print(f"totaal draad: {sum(d['knip'] for d in dr) / 3:.0f} mm per kleur (5V rood, GND zwart, data geel)")


def buis(route, d=2.2, bol=True):
    """Draadbundel als ketting van cilindertjes (geen union: snel en tessellate blijft heel); bol=False zonder
    bolletjes in de knikken (veel minder driehoeken in de viewer)."""
    stukken = []
    for a, c in zip(route, route[1:]):
        v = c - a
        if v.length < 0.05:
            continue
        stukken.append(Pos(*a) * Rot(0, 0, math.degrees(math.atan2(v.Y, v.X))) *
                       Rot(0, math.degrees(math.acos(max(-1, min(1, v.Z / v.length)))), 0) *
                       Cylinder(d / 2, v.length, align=(Align.CENTER, Align.CENTER, Align.MIN)))
        if bol:
            stukken.append(Pos(*c) * Sphere(d / 2))
    return Compound(stukken)


def detail():
    """Eén led 5x vergroot naast de boot (stuurboord), bol omlaag en pootjes omhoog, met de draadjes en de namen.
    Lijst (deel, naam, kleur, titel)."""
    from build123d import scale
    top, hart, f = b.led_d_koker()[2] + POOT, b.LED_D_HART, 5.0
    x_ = {p_: (1.5 - n) * b.LED_D["steek"] for p_, n in PINNEN.items()}     # DIN -x, DOUT +x (platte kant)
    naar = Pos(95, -125, 0)

    def groot(d):
        return naar * scale(d, f)

    uit = [(groot(b.led_d(POOT)), "detail_led", "#fafafa", "Detail: WS2812D (5x vergroot)")]

    def draad(pin, hoog, kant, dy, naam, kleur, titel):
        x = x_[pin]
        pts = [Vector(x, hart, top - 1), Vector(x, hart, top + hoog), Vector(x, hart + dy, top + hoog),
               Vector(kant * 9, hart + dy, top + hoog)]
        uit.append((groot(buis(pts, d=0.45)), naam, kleur, titel))
    draad("DIN", 1.2, -1, 0, "detail_din", "#fdd835", "Detail: DIN, van DOUT van de vorige led")
    draad("DOUT", 1.2, 1, 0, "detail_dout", "#fdd835", "Detail: DOUT, naar DIN van de volgende led")
    for pin, kleur, hoog in (("5V", "#e53935", 2.8), ("GND", "#212121", 4.4)):
        draad(pin, hoog, -1, 0.7, f"detail_{pin}_in", kleur, f"Detail: {pin} van de vorige led")
        draad(pin, hoog, 1, -0.7, f"detail_{pin}_uit", kleur, f"Detail: {pin} naar de volgende led")
    # namen plat, voor de pootjes (naar stuurboord), om en om iets verder zodat ze niet overlappen
    tekst = []
    for n, (pin, x) in enumerate(x_.items()):
        t = extrude(Text(pin, font_size=4.0, align=(Align.CENTER, Align.CENTER)), 0.8)
        tekst.append(naar * Pos(f * x, f * hart - 22 - 7 * (n % 2), f * top) * t)
    for woord, kant in (("van vorige led", -1), ("naar volgende led", 1)):
        t = extrude(Text(woord, font_size=4.5, align=(Align.CENTER, Align.CENTER)), 0.8)
        tekst.append(naar * Pos(kant * f * 9, f * hart + 12, f * (top + 5)) * t)
    uit.append((Compound(tekst), "detail_tekst", "#263238", "Detail: namen van de pootjes"))
    return uit


def nummer(i):
    """Cijfer plat boven de bumper, net buiten de romp: leesbaar in het bovenaanzicht (boeg naar boven)."""
    x, y, h = b.led_plekken()[i]
    hk = math.radians(h)
    nx, ny = math.sin(hk), -math.cos(hk)                                 # naar buiten
    t = Text(str(i), font_size=9, align=(Align.CENTER, Align.CENTER))
    return Pos(x + 9 * nx, y + 9 * ny, b.Z2 + 1) * Rot(0, 0, -90) * extrude(t, 1.5)


if __name__ == "__main__":
    k = ketting()
    tabel(k)
    if len(sys.argv) > 1:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gereedschap" / "viewer"))  # export.py
        from export import exporteer
        z_snee = b.Z2 - b.DEKRING - 0.5                                  # dek open: je kijkt van boven in de bumper
        dek = b.dek() & b.blok(-100, -100, 0, 300, 100, z_snee)
        v = [(dek, "dek", "#d82d2b", "Dek (bovenkant weg)", "Het geprinte dek tot net onder de dekrand, zodat je van "
              "boven langs de binnenkant van de bumper kijkt. Tik op een draad of led voor de maat.", "print")]
        led1 = Pos(0, -b.POORT[1], 0) * b._NAAR_WAND * b.led_d(POOT)
        for i, (x, y, hk) in enumerate(b.led_plekken()):
            kleur, wat = "#fafafa", ""
            if i == 0:
                kleur, wat = "#00c853", " BEGIN: DIN (geel), 5V en GND komen van de draagprint."
            elif i == 16:
                kleur, wat = "#ff1744", " EINDE: DOUT blijft vrij."
            v.append((b._op_wand(x, y, hk, led1), f"led{i}", kleur, f"Led {i + 1} ({plek_naam(i)})",
                      f"WS2812D-F5 in het kokertje van zijn poortje, platte kant (pootje 1, DOUT) naar led {min(i + 2, 17)}."
                      f" Pootjes {POOT:g} mm laten staan; 5V en GND krijgen elk twee draadjes.{wat}", "koop"))
            v.append((nummer(i), f"nr{i}", kleur if i in (0, 16) else "#263238", f"Nummer {i + 1}", "Alleen een label.", "label"))
        v.append((b.poortjes(), "poortjes", "#d6e4e8", "17 poortjes", "Helder PETG met zwarte rand, van buiten in het gat; "
                  "het kokertje steekt de goot in.", "print"))
        for d in draden(k):
            extra = " Gaat over de schuinte van de klikslotverdikking." if d["van"] == 6 else ""
            v.append((buis(d["route"], d=1.3, bol=False), f"draad{d['van']}_{d['pin']}", d["kleur"],
                      f"Led {d['van'] + 1} {d['pin']} → led {d['naar'] + 1} {d['aan']}: knip {d['knip']} mm",
                      f"Van het puntje van het pootje terug naar de wand en daarlangs. Knippen op {d['knip']} mm (incl. "
                      f"{SOLDEER:g} op elk pootje en {SPELING:g} speling).{extra}", "draad"))
        for s_, naam, kleur, titel in detail():
            v.append((s_, naam, kleur, titel, "Eén led 5x vergroot naast de boot (stuurboord). Pootjes van links naar "
                      "rechts: DIN, GND, 5V, DOUT (platte kant). Geel = data: DIN van de vorige, DOUT naar de volgende. "
                      "Rood 5V en zwart GND: twee draadjes op één pootje.", "detail"))
        for s_, naam, kleur, titel in b.binnenwerk():
            if b.groep(naam) == "Dek":
                v.append((s_, naam, kleur, titel, "Binnenwerk op de tussenvloer.", "binnenwerk"))
        exporteer(v, sys.argv[1], titel="Fluisterboot – ledketting",
                  sub="17 losse WS2812D's, één ketting: begin groen (voor stuurboord), eind rood (voor bakboord). "
                      "Per tussenstuk 3 draadjes: rood 5V, zwart GND, geel data (DOUT → DIN). Detail 5x vergroot naast de boot.")
