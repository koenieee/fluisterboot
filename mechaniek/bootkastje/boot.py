"""Bootkastje (concept): het motorkastje als bootje. Zelfde binnenwerk, andere buitenkant.

    ../../py boot.py [viewer-uitmap]
    ../../py boot.py --proef [kajuit spiegel controller dek leds xt60 usbgat led]

- romp (groen): de motorcontroller ligt onderin, de stekkers (accu, motor, servo) zitten in
  de spiegel (achterkant);
- dek (geel, v2 19-10-2026): gaatjesprint (hoger), relais (laag) en de twee XL4015 op een tussenvloer; de rand rondom is de
  bumper, met 17 losse leds achter gaatjes: 7 in de spiegel, 5 per zijkant (src/leds.rs);
- kajuit (blauw): het deksel van het motorkastje (EE04, scherm in het dak, knoppen, dongle),
  met een dakrand en luchtroosters in de zijwanden.

Coordinaten: x naar voren (boeg), y naar bakboord, z omhoog; z = 0 is de onderkant.
Het binnenwerk komt uit motorkastje.py/kastje.py, verschoven met (DX, DY).
Concept: sluitingen tussen romp, dek en kajuit, en de botsingstest komen na akkoord op de vorm.
"""
import math
import sys
from functools import lru_cache
from pathlib import Path

from contextlib import contextmanager

from build123d import (Align, Axis, Box, BuildLine, Circle, Compound, Cone, Cylinder, Edge, Face, FontStyle, Kind, Line, Part, Plane, Polygon, Pos, Rectangle, RectangleRounded, Rot, Sphere,
                       Spline, Text, Torus, Vector, export_step, extrude, fillet, loft, make_face, mirror, offset, sweep, Transition, Wire)

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
import kastje as k  # noqa: E402
import motorkastje as m  # noqa: E402
import onderdelen as o  # noqa: E402
from onderdelen import blok  # noqa: E402

DX, DY = 9.0, -7.0              # motorkastje-coordinaten -> boot
WAND, BODEM = 2.5, 2.5
Z1, Z2, Z_K, TOP = m.Z1, m.Z2, m.Z_K, m.TOP    # naad romp-dek, naad dek-kajuit, z = 0 van kastje.py, dak

# omtrek: spiegel recht op x = SPIEGEL, rechte zijden tot x_recht, dan een spline naar de boeg
SPIEGEL = -20.0
ONDER = dict(x_recht=155.0, b=52.0, x_neus=172.0, b_neus=34.0, x_boeg=185.0, hoek=14.0)
DEK = dict(x_recht=165.0, b=68.0, x_neus=190.0, b_neus=45.0, x_boeg=212.0, hoek=8.0)
KIM = (10.0, 8.0)                # afronding van de kim (bodem naar zijkant): buiten, binnen
# verschansing: rand van 3 breed langs de zijkanten, 2 hoog en naar de boeg oplopend tot 14
VERSCHANSING = dict(b=3.0, x0=-5.0, x1=100.0, h0=2.0, h1=14.0)

# stekkers in de spiegel (romp): y, z
STEKKER_Z = 24.0                 # hart van de stekkers: de onderkant blijft boven de ronde kim (r 10)
STEKKERS = [("ld16", -32.0, STEKKER_Z), ("xt60", 0.0, STEKKER_Z), ("xt60", 32.0, STEKKER_Z)]
# XT60 vastschroeven (13-10-2026): de kraag achter de wand is in de hoogte gedeeld. De onderste helft
# zit aan de romp, de bovenste is een los kapje met twee M3 x 12 (zelftappend in de romp).
# 13-10-2026: de XT60U's zaten te los. Het kapje raakt het huis nu meteen (zijn opening is 0.15 lager,
# het huis is 0.15 kleiner dan de opening) en hangt dan nog 0.8 boven de oren van de romp: hoe hard je
# klemt bepalen de schroeven, de oren raken elkaar pas als het huis 0.8 is ingedrukt.
# 13-10-2026: nog strakker, er komt veel kracht op als je hem heen en weer beweegt. De opening in de romp
# (wand en kraag) is 0.1 per kant kleiner dan die van de panel-mount (huis 0.05 speling i.p.v. 0.15) en het
# kapje heeft 1.5 slag.
XT60_OOR = 11.5                  # halve breedte van de oren met de schroeven
XT60_SCHROEF = 8.5               # schroeven naast het hart van de XT60
XT60_SCHROEF_X = (WAND + m.XT60_KRAAG) / 2 + 0.6   # midden van de kraag achter de wand
XT60_KAP_OOR = 5.0               # dikte van de oren van het kapje (kop M3 ligt erop)
XT60_GROEI = -0.1               # opening in romp en kapje t.o.v. de panel-mount
XT60_KLEM = 1.5                  # slag van het kapje: ruimte tussen de oren als het kapje het huis raakt
XT60_AANLEG = 0.15 + XT60_GROEI  # opening in het kapje zoveel lager: het ligt op het huis

DEKRING = 5.0                    # dikte van het dek rond de kajuit
# leds: losse stukjes WS2812B-strip (10 x 11.4, led 5050), elk achter een vierkant gaatje in de bumper.
# Volgorde van de ketting = src/leds.rs: voor stuurboord -> achter, spiegel rechts -> links, bakboord -> voor.
LED_Z = (Z_K + Z2 - DEKRING) / 2         # midden tussen tussenvloer en dek
LED_GAT = (8.0, -4.5, 5.0)               # rondboog-gat voor het poortje (14-10-2026): breed, onderkant, top (t.o.v. de led)
POORT = (2.0, 1.2, 0.15, 5.6)            # poortje: flensrand, flensdikte, speling prop, vierkante kuil voor de 5050
POORT_ZWART = 0.6                        # 14-10-2026: glaasje zo diep verzonken; tot hier alleen de ring -> zwart, dan wissel naar helder
# 19-10-2026: losse WS2812D-F5 (diffuus, Bens Electronics) i.p.v. de stukjes strip: de led valt van binnen in een
# kokertje achter het poortje; solderen per led aan de pootjes, niets lijmen. Het dek blijft zoals geprint (de
# klemlijstjes voor de strip zitten er nog, het kokertje blijft eronder). Maten uit het datasheet: MEET DIT.
LED_D = dict(lijf=5.0, kraag=5.8, kraag_h=1.0, hoog=8.7, plat=2.6, poot=0.5, steek=1.27)
LED_D_HART = 1.0                         # hart van de led t.o.v. het oude 5050-hart: midden van de rondboog
LED_D_GLAS = 0.8                         # helder glaasje voor de bol, achter de verzonken voorkant (POORT_ZWART)
LED_D_GAT = 5.2                          # gat voor het lijf; drie ribbeltjes klemmen tot LED_D_KLEM
LED_D_KLEM = 4.9
LED_D_LIJST = 4.45                       # kokertje achter de wand niet hoger: het lipje van de oude klemlijst zit op 4.6
STUK = (16.7, 10.0, 0.3)                 # één led los geknipt (60/m): langs de wand, hoog, printdikte (13-10-2026)
LED_DRAAD = 1.3                          # 3 draadjes per kant, op de ledkant gesoldeerd: MEET DIT (Ø met isolatie)
LED_LIP = 0.6                            # klemlipjes boven en onder grijpen zoveel achter het printje
# 13-10-2026: gelijk verdeeld over de hele omtrek, symmetrisch: één led midden op de spiegel, de laatste
# twee om de boeg heen. Het klikslot van naad 1 (stuurboord achter, x -17..20) houdt de hoek vrij: de
# eerste led op de zijkant staat op LED_HOEK_X, daarna gelijke stappen tot de boeg, en die stap ook
# vanaf het midden van de spiegel.
LED_HALF = 8                             # leds aan één kant van het midden (src/leds.rs: HALF)
LED_HOEK_X = 30.0                        # printje (16.7) blijft vrij van de klikverdikking (tot x 20.5)

# schuifnaden zoals in het motorkastje: zwaluwstaarten langs de zijkanten en een klikslot.
# Naad 1 (romp | dek, Z1): het dek schuift naar voren van de romp af, klikslot aan stuurboord achter.
# Naad 2 (dek | kajuit, Z2): de kajuit schuift naar achteren van het dek af (voor staat de hoorn);
# dat is motorkastje.py gespiegeld in x, klikslot aan stuurboord voor.
NAAD1_X = (-12.0, 155.0)                 # staart: van na de spiegelhoek tot voor het eind van de rechte zijde
NAAD1_YC = DEK["b"] - m.BAND / 2         # hart van de staart
NAAD1_NOK = -2.0                         # x van de nok
KASTJE_XC = (m.BX0 + m.BX1) / 2          # spiegelvlak voor naad 2 (motorkastje-x)
# klemnokjes (22-10-2026): het klikslot liet soms los en het dek schoof eraf. Op de flanken van elke groef, vlak voor
# het dichte eind, twee nokjes die KLEM in de staart drukken: de laatste ~13 mm schuif je met kracht, daarna klemt de
# staart en rammelt hij niet. NIET in dek/kajuit gezet: dan moeten die opnieuw geprint worden; zonder herprint gaat
# het niet (22-10-2026). Uitwijkroute bij een volgende print van dek en kajuit; KLEM eerst passen (klem_0.1/0.2/0.3).
KLEM = 0.2
KLEM_NOK = ((-13.3, -8.3), (-6.3, -1.3))   # x van de nokjes t.o.v. het dichte eind van de groef
KLEM_SCHUIN = 2.0                          # oploop aan elk eind van een nokje (in x)


@lru_cache(maxsize=1)
def led_plekken():
    """(x, y, draaiing) per led in kettingvolgorde; draaiing zet het lokale stelsel (u langs de wand,
    v naar binnen) op de wand: 0 = stuurboord, -90 = spiegel, 180 = bakboord. Plekken op de buitenrand
    van het dek, afgeteld langs de omtrek (s = 0 midden spiegel, naar stuurboord)."""
    w = vlak(0, DEK).outer_wire()
    lengte = w.length

    def dichtst(p, t0=0.0, t1=1.0, n=400):
        for _ in range(3):
            ts = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
            t = min(ts, key=lambda t_: (w.position_at(t_ % 1.0) - p).length)
            t0, t1 = t - (t1 - t0) / n, t + (t1 - t0) / n
        return t % 1.0
    t_mid = dichtst(Vector(SPIEGEL, 0, 0))
    richting = -1 if w.tangent_at(t_mid).Y > 0 else 1          # naar stuurboord (y < 0)
    t_hoek = dichtst(Vector(LED_HOEK_X, -DEK["b"], 0))
    s_hoek = ((t_hoek - t_mid) * richting % 1.0) * lengte
    stap = (lengte / 2 - s_hoek) / (LED_HALF - 1.5)            # halve stap over de boeg
    s_ = {0: 0.0, 1: stap} | {k: s_hoek + (k - 2) * stap for k in range(2, LED_HALF + 1)}
    zij = []                                                    # stuurboord, van het midden naar voor
    for k in range(LED_HALF + 1):
        t = (t_mid + richting * s_[k] / lengte) % 1.0
        q, u = w.position_at(t), w.tangent_at(t) * richting      # u tegen de klok in: v = links = binnen
        zij.append((round(q.X, 2), round(q.Y, 2), round(math.degrees(math.atan2(u.Y, u.X)), 2)))
    zij[0] = (SPIEGEL, 0.0, -90.0)
    # bakboord is het spiegelbeeld: y en de draaiing om
    return zij[::-1] + [(x, -y, 180.0 - h if h != -90.0 else h) for x, y, h in zij[1:]]


def _op_wand(x, y, hoek, deel):
    return Pos(x, y, LED_Z) * Rot(0, 0, hoek) * deel


def omtrek(z, d) -> "Wire":
    """Omtrek van de romp op hoogte z volgens de maten in d (ONDER of DEK): spiegel, rechte zijden, boeg."""
    with BuildLine() as lijn:
        xr, b, xn, bn, xb = d["x_recht"], d["b"], d["x_neus"], d["b_neus"], d["x_boeg"]
        Line((xr, -b), (SPIEGEL, -b))
        Line((SPIEGEL, -b), (SPIEGEL, b))
        Line((SPIEGEL, b), (xr, b))
        Spline((xr, b), (xn, bn), (xb, 0), (xn, -bn), (xr, -b), tangents=[(1, 0), (-1, 0)])
    return lijn.wires()[0]


def vlak(z, d, krimp=0.0):
    """Het vlak binnen omtrek(), met afgeronde hoeken aan de spiegel, eventueel krimp mm naar binnen, op hoogte z."""
    f = make_face(omtrek(0, d)).face()
    f = f.fillet_2d(d["hoek"], f.vertices().filter_by_position(Axis.X, SPIEGEL - 0.1, SPIEGEL + 0.1))
    f = offset(f, -krimp, kind=Kind.INTERSECTION) if krimp else f
    return Pos(0, 0, z) * f


def _kim(p, r) -> Part:
    """Rond de onderste rand af; lukt dat niet (spline-loft), dan blijft hij scherp."""
    try:
        return fillet(p.edges().group_by(Axis.Z)[0], r)
    except Exception as e:  # noqa: BLE001
        print("kim niet afgerond:", e)
        return p


def romp_buiten() -> Part:
    """Buitenvorm van de romp: loft van het onder- naar het dekvlak, met de kim afgerond."""
    return _kim(loft([vlak(0, ONDER), vlak(Z1, DEK)]), KIM[0])


@contextmanager
def wand(by0, nok_x):
    """Laat de klikslot-functies van motorkastje.py op een andere wand werken (stuurboord van de boot)."""
    oud = (m.BY0, m.BX0, m.NOK_X)
    m.BY0, m.BX0, m.NOK_X = by0, nok_x - 14.0, nok_x
    try:
        yield
    finally:
        m.BY0, m.BX0, m.NOK_X = oud


def klik_lip(zn) -> Part:
    """m.klik_lip met de spleet tussen lip en band dicht (14-10-2026): de schuine kant van de band raakte de lip
    in één lijn, dat gaf een niet-dichte rand in de STL."""
    return m.klik_lip(zn) + blok(m.NOK_X - 10, m.BY0 + 1.99, zn, m.NOK_X + 8, m.BY0 + 2.25, zn + 2.5)


def naad1_staarten(groef=False) -> Part:
    """Zwaluwstaarten van naad 1 (romp/dek); groef=True geeft de groef met speling om uit te snijden."""
    s = Part()
    for yc in (-NAAD1_YC, NAAD1_YC):
        if groef:
            s += m._prisma(m._zw_profiel(yc, Z1 - 0.2, m.ZW_SPEL, m.ZW_SPEL + 0.2), SPIEGEL - 1, NAAD1_X[1] + m.SPEL, Plane.YZ)
        else:
            s += m._prisma(m._zw_profiel(yc, Z1), *NAAD1_X, Plane.YZ)
    return s


def klemnokjes(yc, z, x_eind, klem=None) -> Part:
    """Klemnokjes op beide flanken van één groef (profiel van m.groeven), vlak voor het dichte eind x_eind.
    Elk nokje vult de speling en steekt klem over de flank van de staart, met een oploop aan beide einden."""
    klem = KLEM if klem is None else klem
    a, b, h = m.ZW_ONDER / 2, m.ZW_BOVEN / 2, m.ZW_H
    w = lambda zz: a + (b - a) * (zz - z) / h - klem          # flank van de staart, klem naar binnen
    z0, z1 = z - 0.5, z + h + 1
    strak = [(yc - w(z0), z0), (yc + w(z0), z0), (yc + w(z1), z1), (yc - w(z1), z1)]
    breed, smal = b + m.ZW_SPEL + 0.5, a - klem - 0.5         # halve breedte van de snede aan het eind en in het midden
    n = Part()
    for d0, d1 in KLEM_NOK:
        x0, x1 = x_eind + d0, x_eind + d1
        groef = m._prisma(m._zw_profiel(yc, z - 0.2, m.ZW_SPEL, m.ZW_SPEL + 0.2), x0, x1, Plane.YZ)
        s = KLEM_SCHUIN
        snede = [(x0 - 0.1, yc - breed), (x0 + s, yc - smal), (x1 - s, yc - smal), (x1 + 0.1, yc - breed),
                 (x1 + 0.1, yc + breed), (x1 - s, yc + smal), (x0 + s, yc + smal), (x0 - 0.1, yc + breed)]
        snede = extrude(Pos(0, 0, z - 1) * Polygon(*snede, align=None), h + 3)
        n += (groef - m._prisma(strak, x0 - 1, x1 + 1, Plane.YZ) - snede) & blok(x0, yc - 5, z, x1, yc + 5, z + h + 1)
    return n


def naad1_klemnokjes(klem=None) -> Part:
    """Klemnokjes in de groeven van naad 1, zodat het dek niet vanzelf van de romp schuift."""
    return Part() + [klemnokjes(yc, Z1, NAAD1_X[1] + m.SPEL, klem) for yc in (-NAAD1_YC, NAAD1_YC)]


def romp_band() -> Part:
    """Verdikking bovenin de zijwanden (BAND), schuin naar binnen, voor de staarten en de lip."""
    s = Part()
    d = m.BAND - WAND
    for kant in (-1, 1):
        yw, yb = kant * (DEK["b"] + 1), kant * (DEK["b"] - m.BAND)
        s += m._prisma([(yw, Z1 - m.BAND_H - d), (yw, Z1), (yb, Z1), (yb, Z1 - m.BAND_H)], SPIEGEL, DEK["x_recht"], Plane.YZ)
    return s & romp_buiten()


# luchtsleuven in de zijkanten van de romp, onder de band: per zone twee schuine sleuven (buiten laag,
# binnen hoog, 45 graden) door een verdikking met een schuine onderkant, zoals in het motorkastje
LUCHT_ZONES = [(10.0, 45.0), (60.0, 95.0), (110.0, 140.0)]
LUCHT_Z = (27.0, 33.0)           # onderkant van de sleuven aan de buitenkant
LUCHT_DIK = 7.0                  # wand plus verdikking
TEKST_Z = STEKKER_Z + m.LD16_FLENS[1] / 2 + 3.0                          # boven de stekkers in de spiegel


def _wand_y(z):
    """Buitenkant van de rechte zijwand op hoogte z (de romp loopt schuin uit van ONDER naar DEK)."""
    return ONDER["b"] + (DEK["b"] - ONDER["b"]) * z / Z1


def lucht(wat) -> Part:
    """Luchtsleuven in de zijkanten van de romp: wat='blok' de verdikking om toe te voegen, 'sleuven' de sleuven om af te trekken (LUCHT_ZONES)."""
    s = Part()
    for kant in (-1, 1):
        for a0, a1 in LUCHT_ZONES:
            zb = LUCHT_Z[0] - 2
            yb = _wand_y(zb) - LUCHT_DIK                     # binnenkant van de verdikking
            if wat == "blok":
                prof = [(_wand_y(zb) + 1, zb - 1), (_wand_y(zb) + 1, LUCHT_Z[1] + 3 + LUCHT_DIK + 1),
                        (yb, LUCHT_Z[1] + 3 + LUCHT_DIK + 1), (yb, zb + LUCHT_DIK - WAND)]
                p = m._prisma(prof, a0, a1, Plane.YZ)
            else:
                p = Part()
                for z in LUCHT_Z:
                    yo = _wand_y(z) + 1
                    prof = [(yo, z), (yo, z + 3), (yb - 0.1, z + 3.2 + LUCHT_DIK), (yb - 0.1, z + LUCHT_DIK)]
                    p += m._prisma(prof, a0 + 1, a1 - 1, Plane.YZ)
            s += p if kant > 0 else mirror(p, about=Plane.XZ)
    return s & romp_buiten() if wat == "blok" else s


NAAM = ("EVERGIVEN", 9.0, 70.0, 16.0)      # tekst, grootte, x midden, z midden: op beide zijkanten van de romp


# losse opschriften (14-10-2026): in een eigen kleur printen. EVERGIVEN (lijnen 1.1 breed): losse letters in
# lettervormige kuiltjes, 0.6 erin en 0.6 eruit, lijmen. De kleine opschriften (lijnen 0.4 tot 0.7, te dun om los te
# printen) als bordje: een plaatje van BORD_DIK in de kleur van het deel met de letters erop; plat printen met één
# filamentwissel op BORD_DIK. Het bordje ligt gelijk met de wand in een kuil en klikt met een nokje aan elk eind in
# een putje; een druppel lijm mag ook.
LETTER_DIK, LETTER_SPEL = 1.2, 0.1
BORD_DIK, BORD_RAND, BORD_SPEL = 0.6, 0.8, 0.1
NOK = (0.15, 1.4)                        # nokje aan de uiteinden van een bordje: uitsteek, breedte


def _naam_letters() -> Face:
    tekst, grootte, _, _ = NAAM
    return Text(tekst, font_size=grootte, font_style=FontStyle.BOLD)


def _naam_vlakken():
    _, _, x, z = NAAM
    helling = (DEK["b"] - ONDER["b"]) / Z1
    for kant in (-1, 1):
        y = kant * (ONDER["b"] + helling * z)
        yield Plane(origin=(x, y, z), x_dir=(-kant, 0, 0), z_dir=(0, kant, -helling))


def romp_naam(kuil=False) -> Part:
    """De naam op de schuine zijkant van de romp, leesbaar van opzij: losse letters, 0.6 in het vlak en
    0.6 eruit. kuil=True: de kuiltjes in de romp (LETTER_SPEL ruimer)."""
    f = _naam_letters()
    if kuil:
        f, z0, h = offset(f, LETTER_SPEL), -LETTER_DIK / 2 - 0.05, LETTER_DIK
    else:
        z0, h = -LETTER_DIK / 2, LETTER_DIK
    return Part() + [v * (Pos(0, 0, z0) * extrude(f, h)) for v in _naam_vlakken()]


def naam_print() -> Part:
    """De letters voor beide kanten plat, achterkant op het bed."""
    l_ = extrude(_naam_letters(), LETTER_DIK)
    return l_ + Pos(0, 10, 0) * l_


def _bord(letters, as_, s, n, c=None):
    """Bordje onder de letters: as_ "x" (wand, buitenkant naar -x als n = -1) of "z" (dak, n = 1), oppervlak
    op s. Lang in y. Geeft (plaat, kuil); de plaat heeft de nokjes, de kuil de putjes."""
    bb = letters.bounding_box()
    y0, y1 = bb.min.Y - BORD_RAND, bb.max.Y + BORD_RAND
    if c is None:
        c = (bb.min.Z, bb.max.Z) if as_ == "x" else (bb.min.X, bb.max.X)
        c = (c[0] - BORD_RAND, c[1] + BORD_RAND)
    c0, c1 = c

    def kist(ya, yb, ca, cb, da, db):                 # d: diepte vanaf het oppervlak naar binnen
        a, b_ = sorted((s - n * da, s - n * db))
        return blok(a, ya, ca, b_, yb, cb) if as_ == "x" else blok(ca, ya, a, cb, yb, b_)
    sp, (u, b) = BORD_SPEL, NOK
    plaat = kist(y0, y1, c0, c1, 0, BORD_DIK)
    kuil = kist(y0 - sp, y1 + sp, c0 - sp, c1 + sp, -0.1, BORD_DIK + 0.05)
    cm = (c0 + c1) / 2
    for ya, yb, yc, yd in ((y1 - 0.01, y1 + u, y1 + sp - 0.01, y1 + sp + u + 0.1),
                           (y0 - u, y0 + 0.01, y0 - sp - u - 0.1, y0 - sp + 0.01)):
        plaat += kist(ya, yb, cm - b / 2, cm + b / 2, 0.2, BORD_DIK - 0.15)
        kuil += kist(yc, yd, cm - b / 2 - 0.2, cm + b / 2 + 0.2, 0.15, BORD_DIK - 0.1)
    return plaat, kuil


# 14-10-2026: de bordjesletters (lijnen 0.4 tot 0.7) werden in Bambu Studio deels weggeslicet (S en U van STUUR):
# rondom TEKST_DIKKER erbij, dan zijn de lijnen 0.9 tot 1.2, twee printlijnen.
TEKST_DIKKER = 0.25


def _tekst(woord, grootte, dikker=TEKST_DIKKER) -> Face:
    return offset(Text(woord, font_size=grootte, font_style=FontStyle.BOLD), dikker)


def _woord_links(woord, y, z, grootte, x=SPIEGEL) -> Part:
    """Letters op een wand met de buitenkant naar -x, leesbaar van buiten, 0.6 eruit."""
    vlak_ = Plane(origin=(x, y, z), x_dir=(0, -1, 0), z_dir=(-1, 0, 0))
    return vlak_ * extrude(_tekst(woord, grootte), m.TEKST_HOOG)


def _woord_boven(woord, x, y, grootte) -> Part:
    """Letters bovenop het dak (motorkastje-TOP), leesbaar van links (de knoppenkant), 0.6 eruit."""
    return Pos(x, y, m.TOP) * Rot(0, 0, -90) * extrude(_tekst(woord, grootte, 0.2), m.TEKST_HOOG)


def spiegel_bordjes():
    """ACCU, MOTOR en STUUR boven de stekkers: [(letters, plaat, kuil)] in bootcoordinaten."""
    b_ = []
    for i, (soort, y, z) in enumerate(STEKKERS):
        woord = "STUUR" if soort == "ld16" else ("ACCU" if i == 1 else "MOTOR")
        l_ = _woord_links(woord, y, TEKST_Z, 4.5)
        b_.append((l_, *_bord(l_, "x", SPIEGEL, -1)))
    return b_


# kajuit (motorkastje-coordinaten, zonder KAJUIT_OP): 14-10-2026 het resetsymbool (5 s RESET) is weg; de
# knopnamen 1, 2, 3, RST en 1/0 staan op één bordje bovenop het dak, langs de knoppenkant, elk recht boven
# zijn knopje en leesbaar van die kant.
KNOPNAAM_X = m.BX0 + 6.5


def kajuit_bordjes():
    """Bordjes met de knopnamen (1, 2, 3, RST, 1/0) op het dak van de kajuit: (letters, plaat, kuil)."""
    l_ = Part()
    for naam, y in zip(m.EE04_KNOPNAMEN, o.EE04_KNOPPEN_Y):
        l_ += _woord_boven(naam, KNOPNAAM_X, k.EE_Y + y, 3.5 if len(naam) > 1 else 4.0)
    l_ += _woord_boven("1/0", KNOPNAAM_X, k.EE_Y + o.EE04_SCHUIF_Y, 3.5)
    return [(l_, *_bord(l_, "z", m.TOP, 1))]


def tweekleurig() -> dict:
    """Wat in twee kleuren geprint wordt, in printligging op het bed: naam -> (onderkant, bovenkant). De
    kleuren wisselen op één hoogte (BORD_DIK of POORT_ZWART), dus één STL met een kleurwissel in de laagschuif
    werkt; de 3MF heeft de twee als losse parts van één object om per part een filament te kiezen."""
    namen = ["STUUR" if soort == "ld16" else ("ACCU" if i == 1 else "MOTOR") for i, (soort, _, _) in enumerate(STEKKERS)]
    uit = {}
    for naam, (l_, plaat, _) in zip(namen + ["knopnamen"], spiegel_bordjes() + kajuit_bordjes()):
        # letters staan precies op de plaat; niet samenvoegen (die boolean faalde bij de dikkere letters van
        # STUUR): STL en 3MF krijgen twee losse schillen die op 0.6 op elkaar staan
        if (l_ + plaat).bounding_box().size.Z > (l_ + plaat).bounding_box().size.X:   # wand: buitenkant (-x) naar boven
            l_, plaat = Rot(0, 90, 0) * l_, Rot(0, 90, 0) * plaat
        bb = plaat.bounding_box()
        naar = Pos(-bb.min.X, -bb.min.Y, -bb.min.Z)
        uit[naam] = (naar * plaat, naar * l_)
    uit["poortje"] = (poortje_rand(True), poortje_rand(False))
    return uit


def _mesh(d, tol=0.01, hoek=0.2):
    """Driehoeken met gedeelde hoekpunten: tessellate geeft elk vlak eigen punten, en aan de polen van een bol
    driehoeken zonder oppervlak. Samenvoegen en die weglaten, anders ziet de slicer open randen (14-10-2026)."""
    pts, tri = d.tessellate(tol, hoek)
    nr, uniek = {}, []
    for p_ in pts:
        uniek.append(nr.setdefault((round(p_.X, 4), round(p_.Y, 4), round(p_.Z, 4)), len(nr)))
    v = list(nr)
    tri = [(uniek[a], uniek[b_], uniek[c]) for a, b_, c in tri]
    tri = [q for q in tri if len(set(q)) == 3]
    # driehoekjes zonder oppervlak (drie punten op een lijn, bij de verdikte letters): het middelste punt hoort
    # ook in de buurdriehoek over de lange zijde; splits die daar en laat het splintertje weg
    def opp(q):
        a, b_, c = (Vector(*v[i]) for i in q)
        return (b_ - a).cross(c - a).length / 2
    for _ in range(20):
        nul = next((q for q in tri if opp(q) < 1e-9), None)
        if nul is None:
            break
        pv = [Vector(*v[i]) for i in nul]
        lang = max(range(3), key=lambda i: (pv[(i + 1) % 3] - pv[(i + 2) % 3]).length)
        m_, a, c = nul[lang], nul[(lang + 1) % 3], nul[(lang + 2) % 3]
        tri.remove(nul)
        buur = next(q for q in tri if a in q and c in q)          # bevat de rand c -> a (andere richting)
        tri.remove(buur)
        i = buur.index(c)
        d = buur[(i + 2) % 3] if buur[(i + 1) % 3] == a else buur[(i + 1) % 3]
        if buur[(i + 1) % 3] == a:                                # buur = (c, a, d)
            tri += [(c, m_, d), (m_, a, d)]
        else:                                                     # buur = (a, c, d) gedraaid
            tri += [(a, m_, d), (m_, c, d)]
    return v, tri


def schrijf_stl(d, pad):
    """Binaire STL uit _mesh (i.p.v. export_stl)."""
    import struct
    v, tri = _mesh(d)
    with open(pad, "wb") as f:
        f.write(b"\0" * 80 + struct.pack("<I", len(tri)))
        for q in tri:
            a, b_, c = (Vector(*v[i]) for i in q)
            n = (b_ - a).cross(c - a)
            n = n.normalized() if n.length > 0 else n
            f.write(struct.pack("<12fH", n.X, n.Y, n.Z, a.X, a.Y, a.Z, b_.X, b_.Y, b_.Z, c.X, c.Y, c.Z, 0))


def schrijf_3mf(pad, delen_, instellingen=None, filamenten=None):
    """Eén object met een part per (naam, deel[, subtype]) in de opbouw die Bambu Studio zelf opslaat (meshes in
    3D/Objects, componenten met een verschuiving); part i krijgt filament i. subtype bv. "support_blocker"
    (15-10-2026). Met instellingen komt er een volledig project bij: bambu_p1s_petg.json (P1S, PETG Basic,
    Textured PEI, opgeslagen uit Bambu Studio 2.08) met de instellingen erover; zonder printerprofiel gaf Bambu
    Studio een fout bij het openen. filamenten: filamentnummer per part (anders part i = filament i); een
    instelling als lijst gaat per filament (bv. filament_colour, 27-10-2026)."""
    import json
    import zipfile
    P = "http://schemas.microsoft.com/3dmanufacturing"
    kop = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="{P}/core/2015/02" '
           f'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="{P}/production/2015/06" '
           'requiredextensions="p">\n' + (' <metadata name="Application">BambuStudio-02.08.02.61</metadata>\n' if instellingen
           else '') + ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n <resources>\n')   # Application: project
    n = len(delen_) + 1
    bb = Compound([d for _, d, *_ in delen_]).bounding_box()
    meshes, comps, conf = [], [], []
    for i, (naam, d, *soort) in enumerate(delen_, start=1):
        soort = soort[0] if soort else "normal_part"
        verts, tri = _mesh(d)                  # gedeelde hoekpunten: Bambu Studio gaf anders open randen
        c = d.bounding_box().center()
        c = (c.X - bb.center().X, c.Y - bb.center().Y, c.Z - bb.min.Z)      # part t.o.v. het object (midden, bed)
        o_ = Vector(*c) + Vector(bb.center().X, bb.center().Y, bb.min.Z)
        v = "".join(f'<vertex x="{x - o_.X:.4f}" y="{y - o_.Y:.4f}" z="{z - o_.Z:.4f}"/>' for x, y, z in verts)
        t = "".join(f'<triangle v1="{a}" v2="{b_}" v3="{c_}"/>' for a, b_, c_ in tri)
        meshes.append(f'  <object id="{i}" p:UUID="0001{i:04x}-81cb-4c03-9d28-80fed5dfa1dc" '
                      f'type="{"model" if soort == "normal_part" else "other"}"><mesh><vertices>{v}</vertices>'
                      f'<triangles>{t}</triangles></mesh></object>\n')
        comps.append(f'<component p:path="/3D/Objects/object_1.model" objectid="{i}" '
                     f'p:UUID="0001{i - 1:04x}-b206-40ff-9872-83e8017abed1" transform="1 0 0 0 1 0 0 0 1 {c[0]:.4f} {c[1]:.4f} {c[2]:.4f}"/>')
        conf.append(f'<part id="{i}" subtype="{soort}"><metadata key="name" value="{naam}"/>'
                    f'<metadata key="matrix" value="1 0 0 {c[0]:.4f} 0 1 0 {c[1]:.4f} 0 0 1 {c[2]:.4f} 0 0 0 1"/>'
                    + (f'<metadata key="extruder" value="{filamenten[i - 1] if filamenten else i}"/>' if soort == "normal_part" else "") + '</part>')
    plaats = "1 0 0 0 1 0 0 0 1 128 128 0"                                  # midden van het bed (P1S 256 x 256)
    model = (kop + f'  <object id="{n}" p:UUID="0000000{n}-61cb-4c03-9d28-80fed5dfa1dc" type="model"><components>'
             + "".join(comps) + '</components></object>\n </resources>\n <build p:UUID="2c7c17d8-22b5-4d84-8835-1976022ea369">'
             f'<item objectid="{n}" p:UUID="0000000{n}-b1ec-4553-aec9-835e5b724bb4" transform="{plaats}" printable="1"/>'
             '</build>\n</model>\n')
    objecten = kop + "".join(meshes) + ' </resources>\n <build/>\n</model>\n'
    # per object alleen wat Bambu Studio per object toestaat (rechtsklik > instellingen): dan staat het tandwieltje
    # in de objectlijst; eerste laag, snelheid en reizen zijn printbreed en staan alleen in het project
    per_obj = "".join(f'<metadata key="{k_}" value="{v_}"/>' for k_, v_ in (instellingen or {}).items() if k_ in PER_OBJECT)
    config = (f'<?xml version="1.0" encoding="UTF-8"?>\n<config><object id="{n}"><metadata key="name" '
              f'value="{Path(pad).stem}"/><metadata key="extruder" value="1"/>' + per_obj + "".join(conf) + '</object>'
              f'<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value=""/>'
              f'<metadata key="locked" value="false"/><model_instance><metadata key="object_id" value="{n}"/>'
              '<metadata key="instance_id" value="0"/></model_instance></plate>'
              f'<assemble><assemble_item object_id="{n}" instance_id="0" transform="{plaats}" offset="0 0 0"/></assemble></config>\n')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/'
            '2006/relationships"><Relationship Target="/3D/{}" Id="rel-1" Type="' + P + '/2013/01/3dmodel"/></Relationships>\n')
    with zipfile.ZipFile(pad, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.'
                   'openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/'
                   'vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/'
                   'vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="png" ContentType="image/png"/>'
                   '<Default Extension="gcode" ContentType="text/x.gcode"/></Types>\n')
        z.writestr("_rels/.rels", rels.format("3dmodel.model"))
        z.writestr("3D/3dmodel.model", model)
        z.writestr("3D/_rels/3dmodel.model.rels", rels.format("Objects/object_1.model"))
        z.writestr("3D/Objects/object_1.model", objecten)
        z.writestr("Metadata/model_settings.config", config)
        z.writestr("Metadata/slice_info.config", '<?xml version="1.0" encoding="UTF-8"?>\n<config><header><header_item '
                   'key="X-BBL-Client-Type" value="slicer"/><header_item key="X-BBL-Client-Version" value="02.08.02.61"/>'
                   '</header></config>\n')
        if instellingen:
            proj = json.loads((HIER / "bambu_p1s_petg.json").read_text())
            # snelheden e.d. zijn in 2.08 een lijst per extruder-variant; een losse waarde daar gaf de fout
            proj.update({k_: v_ if isinstance(v_, list) else [v_] * len(proj[k_]) if isinstance(proj.get(k_), list) else v_
                         for k_, v_ in instellingen.items()})
            # zonder deze lijst (proces; filamenten; printer) toont Bambu de systeemwaarden i.p.v. de gewijzigde
            proj["different_settings_to_system"] = [";".join(sorted(instellingen))] + [""] * (len(proj["filament_settings_id"]) + 1)
            z.writestr("Metadata/project_settings.config", json.dumps(proj, indent=4))


# printinstellingen van het dek (15-10-2026), in boot_dek.3mf. Een klodder aan de nozzle die tegen een rib stoot
# laat het deel los: niet over de open vakken reizen, brim tegen omkrullen, gyroid (kruist zichzelf niet).
# Printer, PETG Basic en Textured PEI komen uit bambu_p1s_petg.json (opgeslagen uit Bambu Studio); drogen staat in de LEESMIJ.
# normal(auto) met bridge_no_support en bruggen tot 16 vrij: tree(auto) zette het hele zijdek (brug van 14) toch
# op support (26 g), zonder de brugsleutels doet normal(auto) dat ook (23 g); zo blijft er 3 g over onder het
# voordek. Nagerekend met de bambu-studio-CLI (2.08), P1S, PETG Basic, Textured PEI.
DEK_PRINT = {"wall_loops": "4", "top_shell_layers": "5", "bottom_shell_layers": "4", "sparse_infill_density": "15%",
             "sparse_infill_pattern": "gyroid", "brim_type": "outer_only", "brim_width": "6",
             "reduce_crossing_wall": "1", "initial_layer_print_height": "0.25", "initial_layer_speed": "35",
             "outer_wall_speed": "60", "enable_support": "1", "support_type": "normal(auto)",
             "support_on_build_plate_only": "0", "bridge_no_support": "1", "max_bridge_length": "16"}
# dek v2 (19-10-2026): support ook op de vloer (band van naad 2 en het dek rond de kajuit, geen steunwand meer)


# romp en kajuit (16-10-2026): zonder support. Wat Bambu met normal(auto) steunde, print beter zonder: de ronde kim
# onderaan (eerste 2 mm, onderkant van de boot), de kuiltjes van de letters (0,6 diep), de uiteinden van de
# luchtsleuven (45 graden) en de schachtvloer van de kajuit (brug van 22). Kleur via filament_colour.
_ZONDER_SUPPORT = {k_: v_ for k_, v_ in DEK_PRINT.items() if not k_.startswith(("support", "bridge", "max_bridge"))}
PRINT_3MF = {"romp": dict(_ZONDER_SUPPORT, enable_support="0", filament_colour="#000000"),
             "kajuit": dict(_ZONDER_SUPPORT, enable_support="0", filament_colour="#FFFFFF"),
             # hoorn (20-10-2026): rechtop in één stuk met tree(auto), 4,3 g support (één takje door de hals, er van
             # onderen uit te trekken); normal(auto) gaf 12,9 g. Alternatief: twee helften plat, zonder support, gelijmd
             "hoorn": dict(DEK_PRINT, support_type="tree(auto)")}

# sleutels die Bambu Studio per object accepteert (de rest alleen in project_settings)
PER_OBJECT = {"wall_loops", "top_shell_layers", "bottom_shell_layers", "sparse_infill_density", "sparse_infill_pattern",
              "brim_type", "brim_width", "enable_support", "support_type", "support_on_build_plate_only",
              "bridge_no_support", "max_bridge_length"}


def dek_blokkers() -> list:
    """Support blockers voor de slicer: de zwaluwstaartgroeven van naad 1 en de klikruimte. Die smalle plafonds
    printen als brug; support erin krijg je er niet meer uit en dan schuift de naad niet."""
    a = m.ZW_BOVEN / 2 + 1.0
    uit = [(f"blocker groef {'sb' if yc < 0 else 'bb'}", blok(SPIEGEL - 2, yc - a, Z1 - 0.5, NAAD1_X[1] + 2, yc + a,
                                                             Z1 + m.ZW_H + 1.0)) for yc in (-NAAD1_YC, NAAD1_YC)]
    with wand(-DEK["b"], NAAD1_NOK):
        bb = m.klik_ruimte(Z1).bounding_box()
    uit.append(("blocker klikslot", blok(bb.min.X - 1, bb.min.Y - 1, bb.min.Z - 0.5, bb.max.X + 1, bb.max.Y + 1, bb.max.Z + 1)))
    # 20-10-2026: ook de ledgaten (rondboog, print zonder) en de kegelkopjes van de XL4015-klikpalen (support in
    # de spleet breekt de paal): 23,0 -> 19,1 g support. Over blijven de dekring langs de kajuit en het voordek.
    for i, (x, y, _) in enumerate(led_plekken()):
        uit.append((f"blocker led {i + 1}", blok(x - 7, y - 7, LED_Z - 7, x + 7, y + 7, LED_Z + 7)))
    for plaats in xl_plaatsen().values():
        for gx, gy in o.XL_GATEN:
            q = (Pos(DX, DY, 0) * plaats * Pos(gx, gy, 0)).position
            uit.append(("blocker klikpaal", blok(q.X - 4, q.Y - 4, Z_K - 0.5, q.X + 4, q.Y + 4, Z_K + 12)))
    return uit


def spiegel(p: Part) -> Part:
    """Spiegelt een deel van motorkastje- naar bootcoördinaten (de kajuit staat andersom)."""
    return mirror(p, about=Plane.YZ.offset(KASTJE_XC))


def xt60_kapje(y=0.0, z=STEKKER_Z) -> Part:
    """Bovenste helft van de XT60-kraag, los; aan de romp geschroefd. Printen met de bovenkant op het bed."""
    x0, x1 = SPIEGEL + WAND + 0.2, SPIEGEL + m.XT60_KRAAG
    b_, h = m.XT60_GAT[0] / 2 + 2.35, m.XT60_GAT[1] / 2 + 2.35
    k_ = blok(x0, y - b_, z + XT60_KLEM, x1, y + b_, z + h)
    k_ += blok(x0, y - XT60_OOR, z + XT60_KLEM, x1, y + XT60_OOR, z + XT60_KAP_OOR)
    k_ -= m.xt60_profiel(y, z - XT60_AANLEG, x0 - 1, x1 + 1, XT60_GROEI)
    for dy in (-XT60_SCHROEF, XT60_SCHROEF):
        k_ -= Pos(SPIEGEL + XT60_SCHROEF_X, y + dy, z + 3) * Cylinder(1.7, 10)
    return k_


def xt60_kapjes() -> list:
    """De klemkapjes achter alle XT60's in de spiegel, op hun plek."""
    return [xt60_kapje(y, z) for soort, y, z in STEKKERS if soort == "xt60"]


def romp() -> Part:
    """Printdeel romp: buitenvorm min de binnenkant, met de motorcontroller op klikpaaltjes, stekkers, luchtsleuven en letterkuiltjes."""
    r = romp_buiten() - _kim(loft([vlak(BODEM, ONDER, WAND), vlak(Z1 + 0.01, DEK, WAND)]), KIM[1])
    r += romp_band() + naad1_staarten()
    r += lucht("blok")
    r -= lucht("sleuven")
    with wand(-DEK["b"], NAAD1_NOK):
        r += klik_lip(Z1)
    # controller op vier klikpaaltjes (14-10-2026, waren M3 zelftappend)
    for gx, gy in o.MC_GATEN:
        r += o.klikpaal(m.MC_X + DX + gx, m.MC_Y + DY + gy, BODEM, m.MC_Z, 7.0, o.MC_GAT, o.MC_T)
    # spiegel: kraag voor de XT60's, paaltjes voor de LD16-schroeven, dan de gaten
    # naven tot de bodem (geen overhang), afgesneden op de rompvorm: de ronde kim blijft rond
    naven = Part()
    for soort, y, z in STEKKERS:
        if soort == "xt60":
            b_, h = m.XT60_GAT[0] / 2 + 2.35, m.XT60_GAT[1] / 2 + 2.35
            naven += blok(SPIEGEL - 1, y - b_, BODEM - 0.1, SPIEGEL + m.XT60_KRAAG, y + b_, z + h)
            naven += blok(SPIEGEL + WAND - 0.1, y - XT60_OOR, BODEM - 0.1, SPIEGEL + m.XT60_KRAAG, y + XT60_OOR, z)
        else:
            for dy in (-m.LD16_STEEK / 2, m.LD16_STEEK / 2):
                naven += Pos(SPIEGEL + 4, y + dy, (BODEM + z) / 2) * Cylinder(3.5, z - BODEM)
                naven += Pos(SPIEGEL + 4, y + dy, z) * Rot(0, 90, 0) * Cylinder(3.5, 8)
    r += naven & romp_buiten()
    for soort, y, z in STEKKERS:
        if soort == "xt60":
            # bovenste helft van de kraag (achter de wand) is het losse klemkapje
            r -= blok(SPIEGEL + WAND, y - XT60_OOR - 0.1, z, SPIEGEL + m.XT60_KRAAG + 0.1, y + XT60_OOR + 0.1, z + 20)
            r -= m.xt60_profiel(y, z, SPIEGEL - 1, SPIEGEL + m.XT60_KRAAG + 1, XT60_GROEI)
            for dy in (-XT60_SCHROEF, XT60_SCHROEF):                       # M3 zelftappend
                r -= Pos(SPIEGEL + XT60_SCHROEF_X, y + dy, z - 4.5) * Cylinder(1.25, 9.1)
        else:
            for dy in (-m.LD16_STEEK / 2, m.LD16_STEEK / 2):
                r -= Pos(SPIEGEL, y + dy, z) * Rot(0, 90, 0) * Cylinder(1.25, 20)
            r -= Pos(SPIEGEL, y, z) * Rot(0, 90, 0) * Cylinder(m.LD16_GAT / 2 + 0.2, 20)
    r -= romp_naam(kuil=True)
    for _, _, kuil in spiegel_bordjes():
        r -= kuil
    return r


def kajuit_voet():
    """Binnenkant van de kajuitwand (kastje.py), in bootcoordinaten: daar staat de kajuit op het dek."""
    return k.X0 + DX, k.Y0 + DY, k.X1 + DX, k.Y1 + DY


# ribben onder het voordek (14-10-2026): het dek voor de kajuit is 5 dik en hing vlak over een holte van 15 hoog,
# tot 50 lang en 136 breed. Ribben in de lengte van de vloer tot onder het dek; daartussen brugt het 20 over.
# Ze blijven RIB_VRIJ van de buitenwand (leds en hun draadjes) en ver genoeg van de radarschroeven (y = 7 / -3.5).
# 15-10-2026: de ribben dragen het voordek tijdens het printen (aan de kajuitkant hangt het vrij, dus geen brug).
# Ze lopen nu door tot op het bed, dwars door de open vakken: de vloer eronder hoeft niet meer dicht.
RIB_Y = (-54.0, -34.0, -14.0, 14.0, 34.0, 54.0)
RIB_DIK, RIB_VRIJ = 1.6, 14.0         # 10 vrij (14-10-2026): pincet en draadjes langs de voordekleds; 19-10-2026 (v2): 14,
                                      # de WS2812D steekt met pootjes 10.5 van de buitenkant naar binnen

RIB_PIJLER = 5.0
RIB_PIJLERS = [(-16.0, -16.0), (-16.0, 16.0)]   # t.o.v. het hart van de hoorn, buiten het opvangbakje; ervoor zitten led 1 en 17 (14 vrij)

# dek v2 (19-10-2026): het rode dek (v1, commit 5550a6b) is niet te onderhouden: de stukjes strip zaten met hete
# lijm in klemlijstjes, in een gang tussen vloer, dek en een dichte steunwand, alleen via gaatjes in de vloer te
# bereiken. Nu: WS2812D's in hun poortje, dat je van buiten uitwrikt (de led komt aan zijn draadjes mee naar
# buiten); geen klemlijstjes en geen steunwand meer: met de kajuit eraf ligt de ledgang open naar het midden.
# Gaatjesprint door de vloer (kabels eronder), relais laag in een kuil in de vloer. Romp en kajuit blijven gelijk.
# gaatjesprint (19-10-2026): totaal ~22 hoog (gebruiker, MEET DIT: van de soldeerpunten onder tot het hoogste onderdeel).
# Hij hangt in een gat in de tussenvloer (kabels eronder, open naar de romp), op vier pootjes onder de hoeken vanaf de
# onderkant van het dek (Z1, bedvlak). 20-10-2026: klemhoeken met houtschroefjes 3 x 16 (alternatief, commit-geschiedenis)
# weer weg; de print ligt PERF_POOT hoger dan Z1 en in elk pootje draait een kort schroefje door het hoekgat van de print,
# in een voorboorgat dat niet tot onderin loopt. De bovenkant komt daardoor iets boven de naad (in de kajuit).
PERF_HOOG = 22.0
PERF_POOT = (8.0, 4.5, 1.8, 6.0)      # hoogte vanaf Z1, vierkant onder de hoek (soldeerpunten vanaf 5, MEET DIT), voorboorgat, diepte
PERF_Z = Z1 + PERF_POOT[0]            # onderkant van de print

# indeling van de vloer (dek v2, 19-10-2026): gaatjesprint en XL4015's zoals in kastje.py (PERF_POS, XL_POS). Een
# versie met de servo-XL4015 gedraaid achterin en de print 12 naar voren paste niet: de PCA steekt 18 buiten de print
# uit (PERF_VRIJ, aan een korte kant), daar moet aan beide korte kanten ruimte blijven. Op de vloer is geen plek meer over (tussen print en relais hangt de PCA): de metingen zitten in de romp.
PERF_POS = k.PERF_POS
# metingen (20-10-2026): spanningssensor in de romp op de bodem naast de stroomsensor, met dubbelzijdig tape (de romp
# blijft zoals geprint), korte draden naar de XT60 van de accu. De ADS1115 op de vloer van het dek tussen de twee
# XL4015's (daar is 41 x 27 vrij), op een dicht vloerplaatje met tape: korte I2C-draden naar de PCA. Alternatief
# (19-10-2026): ADS1115 ook in de romp, alleen I2C omhoog. (x, y) linksonder in bootcoordinaten, l, b, h.
MODULES = {
    "spanningssensor": ((-2.0, -39.0), (27.0, 14.0, 10.0)),
}
ADS = ((65.5, -39.25), (28.0, 17.5, 8.0))   # MEET DIT: 28 x 17.5
# ventilator (20-10-2026): 5 V borstelloos 30 x 30 x 10, recht onder de luchthoorn tegen het plafond van het voordek
# (op VENT_NOK hoge nokjes), blaast omhoog de hoorn in: lucht door de sleuven van de romp (lucht()) erin, door de open
# vloer, onder de ventilator door (VENT_ONDER vrij) en de hoorn uit. Vast met vier schroefjes 3 x 16 (zoals de print) door
# de hoekgaten van onder in de nokjes; eerst de hoorn vastschroeven, de ventilator zit voor zijn schroeven.
# De vloer onder de ventilator is open (rastervakken, gebruiker 20-10-2026): meer lucht; een dicht plaatje ving de
# regen op die door de hoorn druppelt.
# Alternatief (20-10-2026): op de vloer met een luchtgat, en een opvangbakje onder de hoorn (zat voor de leds).
# (x, y) midden in bootcoordinaten (8 achter de hoorn: verder naar voren raakt hij led 1 en 17), maat, hoogte,
# gatafstand, voorboorgat; MEET DIT: gatafstand 24.
VENT = ((176.0, 0.0), 30.0, 10.0, 24.0, 2.5)
VENT_NOK = 1.5


def vent_z() -> float:
    """Onderkant van de ventilator."""
    return Z2 - DEKRING - VENT_NOK - VENT[2]


ADS_PLAAT = 1.0                             # dicht plaatje op de vloer onder de ADS1115 (geen rastervak eronder)
# stroomsensor (IR65, WCS1800) in de romp, op de bodem tussen de spiegel en de controller, met de accu-plus van de
# middelste XT60 (ACCU) door het gat. De romp blijft zoals geprint: vast met dubbelzijdig tape (MEET DIT: 37 x 31).
STROOMSENSOR = ((-5.0, -18.5), (31.0, 37.0, 14.0))      # bootcoordinaten linksonder, l (x), b (y), h; gat langs x
RELAIS_Z = Z1 + 1.0                   # relaishouder in een kuil, 1.0 vloer eronder (kastje: op de vloer, Z_K); 4 lager
# 20-10-2026: zonder de ribbels (7) eronder, de print ligt direct op de kuilvloer: 7 lager. De soldeerpunten steken
# door een gat in die vloer; de print rust op een rand van RELAIS_RAND langs de lange kanten (MEET DIT: daar geen
# soldeerpunten). Alternatief: de ribbels terug (k.RELAIS_RIB), dan is het gat niet nodig.
RELAIS_RIB_BOOT, RELAIS_RAND = 0.0, 2.0


def voordek_ribben() -> Part:
    """v2 (19-10-2026): twee pilaartjes Ø RIB_PIJLER achter de greep (hoorn) i.p.v. zes ribben over de hele lengte (je kon slecht
    bij het voordek). Ze dragen de greep; de rest van het voordek print op support uit de slicer."""
    r = Part()
    for dx, dy in RIB_PIJLERS:
        r += Pos(GREEP_XY[0] + dx, GREEP_XY[1] + dy, Z1) * Cylinder(RIB_PIJLER / 2, Z2 - DEKRING - Z1 + 0.01, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return r


# open vakken in de tussenvloer (15-10-2026): op het dichte bovenvlak (290 cm2) groeide een klodder PETG aan de
# nozzle. Een raster van VAK met ribben van VAK_RIB, door en door (rechte wanden, geen support); VAK_MARGE dicht
# rond alles wat op de vloer staat (paaltjes, relaishouder, ribben, wand) en rond de gaten.
VAK, VAK_RIB, VAK_MARGE = 20.0, 2.4, 2.5        # 19-10-2026 (v2): ribben 4 -> 2.4, marge 4 -> 2.5


# steunwand (15-10-2026) weg in dek v2 (19-10-2026): een dichte wand van de vloer tot onder de band van naad 2,
# langs de zijkanten en achter, sloot de ledgang af van het midden. Nu staan de band en het dek rond de kajuit op
# support uit de slicer (ook op de vloer, niet alleen op het bed), die je na het printen weghaalt. Alternatief
# (v1, commit 5550a6b): steunwand zonder support, met ramen erin was nog te dicht.
STEUN_DIK, RAND_MARGE, RAND_GAT = 1.6, 2.0, 24.0   # vloergaatjes onder de leds: vrij van wand en groef, lengte langs de wand


def vloer_binnen() -> Part:
    """Wat op de tussenvloer staat (kastje.bak zonder wanden), in bootcoordinaten: XL4015's zoals in het kastje,
    relaishouder op RELAIS_Z (in zijn kuil, relais_kuil)."""
    b_ = Part()
    for plaats in xl_plaatsen().values():
        for x, y in o.XL_GATEN:
            q = (plaats * Pos(x, y, 0)).position
            b_ += o.klikpaal(q.X, q.Y, 0, k.XL_PAAL, 6.0, 3.0, o.XL_T)
    b_ += Pos(0, 0, RELAIS_Z - Z_K) * k.relais_houder(RELAIS_RIB_BOOT)
    (x0, y0), (l_, bb, _) = ADS
    return Pos(DX, DY, Z_K) * b_ + perf_paaltjes() + blok(x0 - 1.5, y0 - 1.5, Z_K - 0.01, x0 + l_ + 1.5, y0 + bb + 1.5, Z_K + ADS_PLAAT)


def vent_nokjes() -> Part:
    """Vier nokjes onder het voordek op de hoekgaten van de ventilator."""
    (vx, vy), _, _, gat, _ = VENT
    n = Part()
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = vx + sx * gat / 2, vy + sy * gat / 2
            n += blok(x - 2.5, y - 2.5, vent_z() + VENT[2], x + 2.5, y + 2.5, Z2 - DEKRING + 0.01)   # 5: vrij van het luchtgat
    return n


def vent_gaten() -> Part:
    """Voorboorgaten in de nokjes, tot 1 onder het dek (het schroefje komt niet boven)."""
    (vx, vy), _, h, gat, voor = VENT
    g = Part()
    for sx in (-1, 1):
        for sy in (-1, 1):
            g += Pos(vx + sx * gat / 2, vy + sy * gat / 2, vent_z() + h - 1) * Cylinder(voor / 2, Z2 - 1 - vent_z() - h + 1, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return g


def xl_plaatsen() -> dict:
    """Plaats (motorkastje-coordinaten, z = 0 op de vloer) per XL4015; lokaal zoals o.xl4015()."""
    return {naam: Pos(x0, y0, 0) for naam, (x0, y0) in k.XL_POS.items()}


def perf_gaten():
    """Gaten van de gaatjesprint in bootcoördinaten (voor de klikpaaltjes)."""
    x0, y0 = PERF_POS
    l_, b_ = k.PERF[:2]
    return [(x0 + x, y0 + y) for x in (k.PERF_GAT, l_ - k.PERF_GAT) for y in (k.PERF_GAT, b_ - k.PERF_GAT)]


def perf_kuil() -> Part:
    """Gat door de tussenvloer voor de gaatjesprint: zijn voetafdruk plus 0.6 rondom."""
    x0, y0 = PERF_POS
    l_, b_ = k.PERF[:2]
    return Pos(DX, DY, 0) * blok(x0 - 0.6, y0 - 0.6, Z1 - 1, x0 + l_ + 0.6, y0 + b_ + 0.6, Z_K + 1)


def perf_paaltjes() -> Part:
    """Pootjes onder de hoeken van de print, van Z1 tot PERF_Z, vast aan de rand van het vloergat (aan de lange zijde;
    aan de korte kanten steekt de PCA uit, PERF_VRIJ), met een voorboorgat van boven op het hoekgat."""
    x0, y0 = PERF_POS
    l_, b_ = k.PERF[:2]
    h, a, d, diep = PERF_POOT
    p = Part()
    for sx in (-1, 1):
        for sy in (-1, 1):
            hx, hy = DX + x0 + (l_ if sx > 0 else 0), DY + y0 + (b_ if sy > 0 else 0)
            xs, ys = sorted((hx, hx - sx * a)), sorted((hy + sy * 2.6, hy - sy * a))
            p += blok(xs[0], ys[0], Z1, xs[1], ys[1], PERF_Z)
            gx, gy = hx - sx * k.PERF_GAT, hy - sy * k.PERF_GAT
            p -= Pos(gx, gy, PERF_Z - diep) * Cylinder(d / 2, diep + 1, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return p


def relais_kuil() -> Part:
    """Kuil in de tussenvloer voor de relaishouder: zijn voetafdruk plus 0.6 rondom, tot RELAIS_Z."""
    l_, b_ = k.RELAIS[:2]
    a, r = k.SPEL + 1.6 + 0.6, RELAIS_RAND
    gat = blok(r, r, Z1 - 1, l_ - r, b_ - r, RELAIS_Z + 0.01)          # soldeerpunten door de vloer
    return Pos(DX, DY, 0) * k.relais_plaats() * (blok(-a, -a, RELAIS_Z, l_ + a, b_ + a, Z_K + 1) + gat)


def _doorsnede(p, z):
    """Doorsnede van p op hoogte z, naar z = 0 gezet."""
    return Pos(0, 0, -z) * (p & Pos(0, 0, z) * Rectangle(600, 400))


def _groei(f, a):
    """f a mm groter; lukt de offset niet, dan zijn omhullende rechthoek (ruimer, dus veilig)."""
    try:
        g = offset(f, a, kind=Kind.ARC)
        if g.area > f.area:
            return g
    except Exception:  # noqa: BLE001
        pass
    bb = f.bounding_box()
    return Pos(bb.center().X, bb.center().Y) * Rectangle(bb.size.X + 2 * a, bb.size.Y + 2 * a)


def _vrij(d, marge):
    """Waar de vloer van d over de hele dikte dicht is en marge vrij van alles wat erop staat (z = 0)."""
    binnen = vlak(0, DEK, WAND + 0.5)
    vloer = _doorsnede(d, Z1 + 0.3) & _doorsnede(d, (Z1 + Z_K) / 2) & _doorsnede(d, Z_K - 0.3)
    vrij = vlak(0, DEK, WAND + marge)
    for f in (binnen - vloer).faces() + (_doorsnede(d, Z_K + 0.3) & binnen).faces():
        vrij -= _groei(f, marge)
    return vrij


def _glad(f, r):
    """f zonder smalle puntjes (smaller dan 2 r); lijst van Faces."""
    try:
        f = offset(offset(f, -r, kind=Kind.ARC), r, kind=Kind.ARC)
    except Exception:  # noqa: BLE001
        return []
    return [g for g in f.faces() if g.area > 30]


def vloer_vakken(d) -> list:
    """De open vakken (Faces op z = 0) in de tussenvloer van het dek d: per led een gat onder de led (RAND_MARGE
    vrij), daarna rastervakken, VAK_MARGE vrij van alles wat erop staat; smalle puntjes vallen af."""
    vrij, vakken = _vrij(d, RAND_MARGE), []
    for x, y, h in led_plekken():
        for f in (Pos(x, y) * Rot(0, 0, h) * Pos(0, RAND_GAT / 2) * RectangleRounded(RAND_GAT, RAND_GAT, 3) & vrij).faces():
            vakken += _glad(f, 1.5)
    vrij = _vrij(d, VAK_MARGE)
    for f in vakken:
        vrij -= _groei(f, VAK_MARGE)
    st = VAK + VAK_RIB
    for i in range(round((DEK["x_boeg"] - SPIEGEL) / st) + 1):
        for j in range(-3, 3):
            x, y = SPIEGEL + WAND + VAK_MARGE + VAK / 2 + i * st, (j + 0.5) * st
            for f in (Pos(x, y) * RectangleRounded(VAK, VAK, 3) & vrij).faces():
                vakken += _glad(f, 2.0)
    return vakken


def dek() -> Part:
    """Tussenvloer met de paaltjes uit kastje.bak(), rechte wand (bumper) en het dek rond de kajuit."""
    d = extrude(vlak(Z1, DEK), Z2 - Z1) - extrude(vlak(Z1 - 1, DEK, WAND), Z2 - Z1 + 2)
    d += extrude(vlak(Z1, DEK, WAND - 0.1), Z_K - Z1)                    # tussenvloer
    d -= relais_kuil() + perf_kuil()
    d += vloer_binnen()
    x0, y0, x1, y1 = kajuit_voet()
    # 2 mm verder naar binnen dan de kajuitwand: daar hangen de band en de zwaluwstaarten van naad 2 aan
    # achter tot de kajuitwand (x0), de band loopt alleen langs de zijkanten (v2: op support, geen steunwand)
    ring = extrude(vlak(Z2 - DEKRING, DEK, 0.5), DEKRING) - blok(x0, y0 + 2, Z2 - DEKRING - 1, x1 - 2, y1 - 2, Z2 + 1)
    d += ring
    # verschansing langs de zijkanten, naar de boeg oplopend
    v = VERSCHANSING
    rand = extrude(vlak(Z2 - 0.01, DEK), v["h1"] + 1) - extrude(vlak(Z2 - 1, DEK, v["b"]), v["h1"] + 3)
    xb = DEK["x_boeg"] + 1
    zeeg = m._prisma([(v["x0"], Z2 - 0.01), (v["x0"], Z2 + v["h0"]), (v["x1"], Z2 + v["h0"]), (xb, Z2 + v["h1"]),
                      (xb, Z2 - 0.01)], -DEK["b"] - 5, DEK["b"] + 5, Plane.XZ)
    d += rand & zeeg
    # naad 1: groeven en klikslot (bovenste helft); naad 2: band, staarten en lip (onderste helft)
    with wand(-DEK["b"], NAAD1_NOK):
        d += m.klik_verdikking(Z1)
        d -= naad1_staarten(groef=True)
        d -= m.klik_ruimte(Z1)
        d += m.klik_tong(Z1)
    # v2: de band alleen zo diep als het dek rond de kajuit (DEKRING), plat aan de onderkant; was 12 diep met een
    # schuinte (uit het motorkastje, daar droeg hij de wand). De staarten (2.5) hebben aan 5 genoeg.
    band = m.band(Z2 - m.BAND_H, Z2) & blok(m.BX0 - 5, m.BY0 - 5, Z2 - DEKRING, m.BX1 + 5, m.BY1 + 5, Z2 + 1)
    d += Pos(DX, DY, 0) * (band + spiegel(m.staarten(Z2) + klik_lip(Z2)))
    # geen draadgaten meer (15-10-2026): de kabels gaan door de open vakken van de tussenvloer
    d += kabelklemmen()
    d -= greep_gaten()
    # v2: geen klemlijstjes meer (led_houder, led_uitsparing): de WS2812D zit in zijn poortje
    for x, y, h in led_plekken():
        d -= _op_wand(x, y, h, _NAAR_WAND * _boog(*LED_GAT, -1, WAND))
        d -= _op_wand(x, y, h, _NAAR_WAND * _boog(*LED_GAT, -5, 0, POORT[0] + 0.3))   # vlak zitje voor de flens (boeg)
        d -= koker_vrij(x, y, h)
    for f in vloer_vakken(d):
        d -= extrude(Pos(0, 0, Z1 - 0.5) * f, Z_K - Z1 + 1)
    # v2 (20-10-2026): geen pilaartjes meer onder het voordek (voordek_ribben, zaten voor de leds): het voordek print op
    # support uit de slicer, de ventilator hangt eronder
    d += vent_nokjes()
    d -= vent_gaten()
    return d


def led_houder() -> Part:
    """Klemmetje voor één los ledje: een lijst boven en onder met een lipje achter het printje. Het
    flexprintje klikt er van binnen in (onderrand eerst, dan de bovenrand langs de schuine kant);
    de led in het gaatje houdt het op zijn plek. De uiteinden blijven vrij voor de draadjes.
    Lokaal: u langs de wand, v naar binnen."""
    l_, h, t = STUK
    v0, va = WAND, WAND - 1.2                     # 1.2 de wand in: in de bocht van de boeg wijkt de wand
    vt = v0 + t + 0.15                            # achterkant printje + speling
    lu = l_ / 2 - 3.0                             # lijst korter dan het printje: 3 mm vrij voor de soldeerpads
    h_ = Part()
    for s_ in (-1, 1):
        w0 = s_ * (h / 2 + 0.2)                   # rand van het printje
        lijst = blok(-lu, va, min(w0, w0 + s_ * 1.2), lu, vt + 1.2, max(w0, w0 + s_ * 1.2))
        lip = Plane.YZ * Polygon((vt, w0), (vt, w0 - s_ * LED_LIP), (vt + 0.3, w0 - s_ * LED_LIP),
                                             (vt + 1.2, w0), align=None)
        h_ += lijst + extrude(lip, lu, both=True)  # schuine kant naar binnen: het printje glijdt eroverheen
    return h_


def led_uitsparing(x, y, hoek) -> Part:
    """Plat zitvlak voor het printje (in de bocht van de boeg loopt de wand er anders in) en kuiltjes aan
    beide uiteinden: de soldeerpads en de 3 draadjes zitten aan de ledkant. Nooit dieper dan
    WAND - LED_DRAAD vanaf de buitenkant, zodat de wand niet doorbreekt."""
    l_, h, t = STUK
    k = blok(-l_ / 2 - 0.3, WAND, -h / 2 - 0.2, l_ / 2 + 0.3, WAND + t + 0.15, h / 2 + 0.2)
    for s_ in (-1, 1):
        u0, u1 = s_ * (l_ / 2 - 3.0), s_ * (l_ / 2 + 2.0)
        k += blok(min(u0, u1), WAND - LED_DRAAD, -h / 2 + 0.5, max(u0, u1), WAND + 0.1, h / 2 - 0.5)
    grens = extrude(vlak(LED_Z - h, DEK, WAND - LED_DRAAD), 2 * h)
    return _op_wand(x, y, hoek, k) & grens


def koker_vrij(x, y, hoek) -> Part:
    """v2: ruimte achter het gat voor het kokertje en de pootjes van de WS2812D. In de bocht van de boeg loopt de
    binnenkant van de wand er anders in; de buitenste 1.0 van de wand blijft altijd staan."""
    b, onder, boven = LED_GAT
    eind = led_d_koker()[2]
    k_ = blok(-b / 2 - 0.3, onder - 0.3, POORT[1] + 1.0, b / 2 + 0.3, boven + 0.3, eind + 4.5)
    grens = extrude(vlak(LED_Z - 10, DEK, 1.0), 20)
    return _op_wand(x, y, hoek, Pos(0, -POORT[1], 0) * _NAAR_WAND * k_) & grens


def _boog(b, onder, boven, z0, z1, rand=0.0) -> Part:
    """Rondboog in xy (onder recht met hoeken, boven een halve cirkel), van z0 tot z1; rand > 0 maakt hem
    rondom zoveel groter."""
    r = b / 2 + rand
    zc = boven - b / 2                                            # middelpunt van de boog
    p = blok(-r, onder - rand, z0, r, zc, z1)
    return p + Pos(0, zc, z0) * Cylinder(r, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))


_NAAR_WAND = Rot(-90, 0, 0) * Rot(0, 0, 180)                      # xy-boog (top +y, diepte +z) naar u, v, w


def led_d_koker():
    """z-bereik (diepte vanaf de voorkant van het poortje) van de bol tot het eind van het kokertje:
    bol, schouder van de kraag, eind (de kraag ligt verzonken in het kokertje)."""
    bol = POORT_ZWART + LED_D_GLAS + 0.1
    schouder = bol + LED_D["hoog"] - LED_D["kraag_h"]
    return bol, schouder, schouder + LED_D["kraag_h"]


def poortje() -> Part:
    """Rondboograampje van helder PETG, één per led, van buiten in het gat gedrukt. Printligging: de
    voorkant op het bed (z = 0). Flens met acht boutjes (kuiltjes) en een verdiept glaasje; de prop vult de
    wand, vier ribbeltjes klemmen. Erachter loopt de prop door als kokertje waar de WS2812D van binnen in
    valt (19-10-2026): bol tegen het glaasje, kraag verzonken met de platte kant als sleutel (DOUT naar de
    volgende led, -u = +x hier), drie ribbeltjes klemmen het lijf."""
    b, onder, boven = LED_GAT
    rand, tf, sp, _ = POORT
    bol, schouder, eind = led_d_koker()
    p = _boog(b, onder, boven, 0, tf, rand)
    p += _boog(b - 2 * sp, onder + sp, boven - sp, tf - 0.01, eind)
    p -= blok(-b, LED_D_LIJST, tf + WAND, b, boven + 1, eind + 1)  # onder het lipje van de oude klemlijst door
    for x in (-1, 1):                                             # net achter de wand smaller: bij de boeg is de wand bol
        p -= blok(min(x * 3.4, x * b), onder - 1, tf + WAND, max(x * 3.4, x * b), boven + 1, tf + WAND + 1.2)
    for x in (-1, 1):                                             # ribbeltjes op de rechte zijkanten, 0.15 klem
        for y in (onder + 1.5, boven - b / 2 - 0.5):
            xs = sorted((x * (b / 2 - sp - 0.3), x * (b / 2 + 0.15)))
            p += blok(xs[0], y - 0.4, tf + 0.3, xs[1], y + 0.4, tf + WAND - 0.4)
    hart = Pos(0, LED_D_HART, 0)
    p -= hart * Pos(0, 0, bol - 0.1) * Cylinder(LED_D_GAT / 2, eind - bol + 1, align=(Align.CENTER, Align.CENTER, Align.MIN))
    kraag = Cylinder(LED_D["kraag"] / 2 + 0.1, eind - schouder + 1, align=(Align.CENTER, Align.CENTER, Align.MIN))
    kraag -= blok(LED_D["plat"] + 0.1, -5, -1, 5, 5, eind)       # platte kant: de led kan maar op één manier
    p -= hart * Pos(0, 0, schouder - 0.05) * kraag
    for a_ in (90, 210, 330):                                     # klemribbeltjes in het gat, niet bij het glaasje
        r_ = Rot(0, 0, a_) * blok(LED_D_KLEM / 2, -0.3, bol + 1.5, LED_D_GAT / 2 + 0.1, 0.3, schouder - 0.05)
        p += hart * r_
    p -= _boog(b - 1.6, onder + 0.8, boven - 0.8, -0.1, POORT_ZWART)  # glaasje
    p -= blok(-2.0, onder - rand - 0.1, tf - 0.6, 2.0, onder - 0.3, tf + 0.1)   # wrikgleufje achter de flens (v2)
    zc, rm = boven - b / 2, b / 2 + rand / 2                       # boutjes op het midden van de flens
    bout = [(rm * math.cos(math.radians(a_)), zc + rm * math.sin(math.radians(a_))) for a_ in (0, 45, 90, 135, 180)]
    bout += [(-rm, onder - rand / 2), (0, onder - rand / 2), (rm, onder - rand / 2)]
    for x, y in bout:
        p -= Pos(x, y, -0.1) * Cylinder(0.45, 0.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return p


def poortje_rand(zwart=True) -> Part:
    """De zwarte ring (de lagen onder POORT_ZWART, voorkant op het bed) of het heldere rest."""
    p, z = poortje(), blok(-20, -20, -1, 20, 20, POORT_ZWART)
    return p & z if zwart else p - z


def poortjes(deel=None) -> Part:
    """De 17 poortjes op hun plek (voorkant tegen de buitenkant van de wand)."""
    op = Pos(0, -POORT[1], 0) * _NAAR_WAND * (deel or poortje())
    s = Part()
    for x, y, hk in led_plekken():
        s += _op_wand(x, y, hk, op)
    return s


def naad_proef(deel) -> Part:
    """Stuurboord achter van naad 1: zwaluwstaart en klikslot, uit romp of dek gesneden (46 lang)."""
    bx = blok(-16, -DEK["b"] - 1, Z1 - 8, 30, -DEK["b"] + 13, Z1 + 12)
    return deel() & bx


KLEM_BLOK = blok(NAAD1_X[1] - 18, -DEK["b"] - 1, Z1 - 6, NAAD1_X[1] + 6, -DEK["b"] + 10, Z1 + 8)


@lru_cache(maxsize=1)
def _klem_dek_basis() -> Part:
    return (dek() & KLEM_BLOK) - naad1_klemnokjes()


def klem_proef(klem) -> Part:
    """Stuurboord voor van naad 1 uit het dek (24 lang): het dichte eind van de groef met klemnokjes van klem.
    Samen met klem_staart (uit de romp) passen: de staart moet met kracht tot de aanslag schuiven en dan vastzitten."""
    return _klem_dek_basis() + (naad1_klemnokjes(klem) & KLEM_BLOK)


def poortjes_proef() -> Part:
    """Drie patrijspoortjes naast elkaar, voorkant op het bed."""
    return Part() + [Pos(i * (LED_GAT[0] + 2 * POORT[0] + 3), 0, 0) * poortje() for i in range(3)]


def led_d(poten=4.0) -> Part:
    """Eén WS2812D-F5 in poortje-coordinaten (bol naar -z), pootjes poten lang (afgeknipt, rechte stompjes)."""
    d = LED_D
    bol, schouder, eind = led_d_koker()
    r = d["lijf"] / 2
    led = Pos(0, 0, bol + r) * Sphere(r) + Pos(0, 0, bol + r) * Cylinder(r, schouder - bol - r, align=(Align.CENTER, Align.CENTER, Align.MIN))
    kraag = Pos(0, 0, schouder) * Cylinder(d["kraag"] / 2, d["kraag_h"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    led += kraag - blok(d["plat"], -5, schouder - 1, 5, 5, eind + 1)
    for i in range(4):                                            # 1 DOUT (+x, platte kant), 2 5V, 3 GND, 4 DIN
        x = (1.5 - i) * d["steek"]
        led += Pos(x, 0, eind) * Cylinder(d["poot"] / 2, poten, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Pos(0, LED_D_HART, 0) * led


def leds() -> Part:
    """De 17 WS2812D's op hun plek, in het kokertje van hun poortje (19-10-2026; eerder stukjes strip)."""
    op = Pos(0, -POORT[1], 0) * _NAAR_WAND * led_d()
    s = Part()
    for x, y, hk in led_plekken():
        s += _op_wand(x, y, hk, op)
    return s


KAJUIT_HOOG = 12.0                                    # zoveel hoger dan het deksel van het motorkastje
RAMEN_X = [(2.0, 38.0), (48.0, 92.0), (102.0, 138.0)]   # luchtroosters in de zijwanden (motorkastje-x)
ROOSTER = (6.0, 1.6)                                   # 14-10-2026: sleufjes zo lang, staafjes ertussen
CABINE = ("EE04", "E-paper", "ontvanger", "OTG", "USB-C")  # binnenwerk dat met de kajuit omhoog gaat


def rooster_sleufjes():
    """(x0, x1) per sleufje: elk roostervak verdeeld in sleufjes van ROOSTER[0] met staafjes van ROOSTER[1]."""
    l_, st = ROOSTER
    uit = []
    for x0, x1 in RAMEN_X:
        n = max(1, round((x1 - x0 - 4 + st) / (l_ + st)))
        lv = (x1 - x0 - 4 - (n - 1) * st) / n
        uit += [(x0 + 2 + i * (lv + st), x0 + 2 + i * (lv + st) + lv) for i in range(n)]
    return uit


def kajuit_lucht() -> Part:
    """Luchtroosters in de zijwanden (14-10-2026: i.p.v. raampjes): per vak twee rijen sleufjes, buiten laag en
    binnen 45 graden hoger, door de wand en de band erachter (4 diep), met staafjes ertussen, niet bij het
    klikslot. De warme lucht van de XL4015's gaat via de kajuit eruit. Bakboord is het spiegelbeeld in het
    midden van de kajuit (14-10-2026: Plane.XZ.offset spiegelde om y = -7, de sleuven sneden binnenin)."""
    s = Part()
    midden = Plane(origin=(0, (m.BY0 + m.BY1) / 2, 0), z_dir=(0, 1, 0))
    klik = spiegel(blok(m.BX0 - 1, m.BY0 - 1, Z2 - 1, m.NOK_X + 24, m.BY0 + 11, Z2 + 20))   # klikslot naad 2
    for x0, x1 in rooster_sleufjes():
        for z in (Z2 + 4.5, Z2 + 7.5):
            prof = [(m.BY0 - 1, z), (m.BY0 - 1, z + 2.0), (m.BY0 + 4, z + 2.0 + 5), (m.BY0 + 4, z + 5)]
            sl = m._prisma(prof, x0, x1, Plane.YZ)
            if (sl & klik).volume < 0.01:                # bij het klikslot het hele sleufje weg, geen stukjes
                s += sl
            s += mirror(sl, about=midden)
    return s


# kabelclips onder de dekselplaat voor de Y-kabel (13-10-2026): USB-C in de XIAO, splitst in de OTG-kabel
# naar de slede en een USB-A-kabel om te debuggen (blijft los binnen). Beide 4.5 dik. Route van de OTG-kabel:
# van de bocht achter de USB-C-stekker onder het knoppenblok door naar de voorwand, langs de voorwand en
# dan naar de trekontlasting van de schacht. Dubbele clip onder het knoppenblok: OTG en debug naast elkaar.
KABEL_D = 4.5
KABEL_Y = -38.3                  # langs de voorwand: vrij van de luchtsleuven (y < -42) en de hoekklemmen van de EE04
CLIPS = [  # x, y, as ("x" of "y"), aantal kabels, onderkant van wat erboven zit (motorkastje-z)
    (-6.0, -12.0, "y", 2, "knop"),
    (8.0, KABEL_Y, "x", 1, "plaat"),
    (43.0, KABEL_Y, "x", 1, "plaat"),
    (66.0, KABEL_Y, "x", 1, "plaat"),
    (100.0, 45.0, "x", 1, "plaat"),          # debugkabel, achter het scherm (13-10-2026)
]


def kabelclip(n=1) -> Part:
    """C-clip, lokaal: as langs x, bovenkant op z = 0, opening onder (de kabel drukt erin, 0.8 x d breed).
    n kabels naast elkaar langs y."""
    r, w, l_ = KABEL_D / 2 + 0.2, 1.4, 5.0
    zc = -(w + r)
    ys = [(i - (n - 1) / 2) * (2 * r + w) for i in range(n)]
    c = blok(-l_ / 2, ys[0] - r - w, zc, l_ / 2, ys[-1] + r + w, 0.01)
    for y in ys:
        c += Pos(0, y, zc) * Rot(0, 90, 0) * Cylinder(r + w, l_)
    for y in ys:
        c -= Pos(0, y, zc) * Rot(0, 90, 0) * Cylinder(r, l_ + 1)
        c -= blok(-l_, y - KABEL_D * 0.4, zc - r - w - 1, l_, y + KABEL_D * 0.4, zc)
    return c


def kabelclips() -> Part:
    """Kabelclips onder het kajuitdak (CLIPS), waar de draden langs de voorwand lopen."""
    zp = Z_K + k.Z_DEKSEL
    zk = Z_K + k.Z_EE + o.EE04_T + o.KNOP_Z - 4          # onderkant knoppenblok
    c = Part()
    for x, y, as_, n, boven in CLIPS:
        c += Pos(x, y, zp if boven == "plaat" else zk) * Rot(0, 0, 90 if as_ == "y" else 0) * kabelclip(n)
    return c


def _buis(punten, d=KABEL_D) -> Part:
    p_ = Part()
    for a_, b_ in zip(punten, punten[1:]):
        a_, b_ = Vector(*a_), Vector(*b_)
        v = b_ - a_
        p_ += Plane(origin=a_, z_dir=v) * Pos(0, 0, v.length / 2) * Cylinder(d / 2, v.length)
        p_ += Pos(*b_) * Sphere(d / 2)
    return p_


def y_kabel() -> tuple:
    """Alleen voor de viewer, indicatief: (OTG-kabel, debugkabel) langs de clips. Waar de Y splitst: MEET DIT."""
    zp = Z_K + k.Z_DEKSEL - 1.4 - KABEL_D / 2 - 0.2
    zk = Z_K + k.Z_EE + o.EE04_T + o.KNOP_Z - 4 - 1.4 - KABEL_D / 2 - 0.2
    zu = Z_K + k.Z_EE + o.EE04_T + o.USB_Z
    yu = k.EE_Y + o.EE04_USB_Y
    dx = KABEL_D / 2 + 0.2 + 0.7
    x0, y0 = CLIPS[0][:2]
    xt = m.SCH_X0 - m.OTG_KOP[0] * 0 - 0.6 - m.OTG_TREK
    otg = [(k.X0 + 2.5, yu, zu), (k.X0 + 2.5, yu, zk), (x0 + dx, y0 + 18, zk), (x0 + dx, -34.0, zk),
           (2.0, KABEL_Y, zp), (70.0, KABEL_Y, zp), (75.0, -30.0, zp), (xt - 2.5, m.Y_U, m.Z_U - 2.2), (xt, m.Y_U, m.Z_U)]
    # de debugkabel gaat met de OTG-kabel terug naar de achterkant, langs de achterwand (tussen EE04 en band)
    # en naar de clip achter het scherm
    debug = [(x0 + dx, y0 + 18, zk), (x0 - dx, y0 + 6, zk), (x0 - dx, y0 + 18, zk), (-7.0, 49.5, zk), (60.0, 49.5, zk),
             (92.0, 45.0, zp), (108.0, 45.0, zp), (116.0, 45.0, zp - 6)]
    return _buis(otg), _buis(debug)


def kajuit() -> Part:
    """Het deksel van het motorkastje (zonder sluitingen en ledsleuven) op een wand van KAJUIT_HOOG,
    met dakrand, luchtroosters en de schachtkap."""
    d = Pos(0, 0, Z_K) * k.deksel()
    d += m.schacht_wanden()
    d -= m.schacht_open()
    d -= m.trek_kanaal()
    d -= m.kap_pengaten()
    for _, _, kuil in kajuit_bordjes():                 # knopnamen als los bordje op het dak (14-10-2026)
        d -= kuil
    d += kabelclips()
    bx0, by0, bx1, by1 = m.BX0, m.BY0, m.BX1, m.BY1
    rand = blok(bx0 - 3, by0 - 3, TOP - 2.5, bx1 + 3, by1 + 3, TOP)
    # binnenkant 1 de wand in: de wand heeft ronde hoeken, een scherpe uitsparing liet daar sikkeltjes open
    rand = fillet(rand.edges().filter_by(Axis.Z), 8) - blok(bx0 + 1, by0 + 1, TOP - 3, bx1 - 1, by1 - 1, TOP + 1)
    d += rand - m.schacht_open() - blok(bx1 - 0.1, m.KRAAG_Y[0] - 0.4, TOP - 4, bx1 + 4, m.KRAAG_Y[1] + 0.4, TOP + 1)   # kraag slede
    d = Pos(0, 0, KAJUIT_HOOG) * d
    # de wand eronder, met luchtroosters (kajuit_lucht) in de lange zijden
    w = Pos(0, 0, Z_K) * k.buitenkant(k.Z_NAAD, k.Z_NAAD + KAJUIT_HOOG + 0.01)
    w -= blok(k.X0, k.Y0, Z2 - 1, k.X1, k.Y1, Z2 + KAJUIT_HOOG + 1)
    # naad 2, bovenste helft, gespiegeld: band, groeven, klikslot
    tot = Z2 + KAJUIT_HOOG + (k.Z_DEKSEL - k.Z_NAAD)
    w += m.band(Z2, Z2 + m.BAND_H, afschuin_onder=False)
    w += spiegel(m.klik_verdikking(Z2, tot))
    w -= spiegel(m.groeven(Z2) + m.klik_ruimte(Z2))
    w += spiegel(m.klik_tong(Z2))
    w -= kajuit_lucht()
    return Pos(DX, DY, 0) * (d + w)


# greep: luchthoorn (scheepsventilator) midden op het voordek (20-10-2026, i.p.v. de radarkoepel; alternatief: radar(),
# commit bcd5050), bootcoordinaten. De ventilator (VENT) blaast de warme lucht uit de romp omhoog en de hoorn uit.
# Hals Ø 24 zoals de radar, om je vingers omheen; bovenin splitst hij in twee hoorns naar de zijkanten (20-10-2026,
# gebruiker; eerst één mond naar achteren). In elke mond een drempel (HOORN_DREMPEL) onderin: spatwater tegen de mond
# loopt terug naar buiten in plaats van de schacht in. De uitgeschoven dongleslede (tot z 113) gaat langs de hals, de
# bochten en de monden zitten erboven.
GREEP_XY = (184.0, 0.0)            # 20-10-2026: 190 -> 184, de ventilator eronder moet achter de voorste leds blijven
# twee krulhoorns (20-10-2026, gebruiker; eerst een T met een dwarsbuis, daarvoor één mond naar achteren): elk een eigen
# buis Ø 14 (binnen) die 3 onder de top van de hals begint, 2 uit het hart (twee bochten uit dezelfde schijf gaven een
# ongeldig deel), en in een boog van 110 graden naar de zijkant krult, met een klokmond en een opgerold randje.
# top: waar de bochten beginnen, zo hoog dat de monden 2 boven de uitgeschoven slede (y -44..-16, tot z 113) blijven.
HOORN = dict(voet_r=17.0, voet_h=6.0, hals_r=12.0, wand=2.5, top=119.0, uit=2.0, buis_r=7.0, krul_r=14.0, krul=110.0,
             mond_l=9.0, mond_wijd=4.5)
HOORN_DREMPEL = (0.4, 1.6, 3.0)  # hoogte (deel van de binnenmaat), dikte, afstand achter de mond
# overgang (25-10-2026, gebruiker: "speling in de overgang"): de hals liep plat dood onder de buizen, een richel van 2.5
# voor en achter, buiten en binnen. Nu loopt hij over HOORN_OVERGANG in een loft van rond naar de sleufvorm om de
# twee buisvoeten (2 uit het hart, Ø 14 binnen), met de wand van 2.5 overal gelijk.
HOORN_OVERGANG = 12.0
GREEP_SCHROEF_R = 12.5           # 3 schroeven van onderen door het dek, op 0, 120 en 240 graden: vrij van de nokjes
                                 # van de ventilator; de gaten in het dek (Ø 3.4) blijven zoals geprint
# 25-10-2026: houtschroefjes 15.7 lang, as Ø 2.6, scherpe punt (gemeten door de gebruiker), i.p.v. M3 in inserts
# (Ø 4.2, 5 diep in de voet van 6: de schroef prikte erdoor). Door 5 dek blijft 10.7 in de hoorn: voorgat Ø 2.2,
# 12.5 diep met een kegelpunt, in een kokertje Ø 7 langs de hals (1.9 wand naar de luchtpijp, 2.4 naar buiten).
HOORN_SCHROEF = dict(voorgat=2.2, diep=12.5, koker_r=3.5, koker_h=15.0)


def greep_gaten() -> Part:
    """Drie gaten Ø 3.4 in het voordek voor de M3-schroeven van onderen, en het luchtgat van de hoorn."""
    g = Pos(*GREEP_XY, Z2 - DEKRING - 1) * Cylinder(HOORN["hals_r"] - HOORN["wand"], DEKRING + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
    for i in range(3):
        g += Pos(*GREEP_XY, Z2) * Rot(0, 0, 120 * i) * Pos(GREEP_SCHROEF_R, 0, 0) * Cylinder(1.7, 20)
    return g


def _hoorn_mond(s: int):
    """(begin van de klokmond, richting) van de hoorn aan kant s (lokaal, z = 0 op het dek)."""
    h = HOORN
    a = math.radians(h["krul"])
    zt, c, rk = h["top"] - Z2, h["uit"], h["krul_r"]
    return Vector(0, s * (c + rk - rk * math.cos(a)), zt + rk * math.sin(a)), Vector(0, s * math.sin(a), math.cos(a))


def _hoorn_vorm(dikker: float) -> Part:
    """Massieve hoorns (lokaal, z = 0 op het dek), alle stralen `dikker` groter: hals tot de top, daaruit twee buizen
    die naar de zijkanten krullen, elk met een klokmond."""
    h = HOORN
    zt, c, rk = h["top"] - Z2, h["uit"], h["krul_r"]
    zo = zt - HOORN_OVERGANG
    rh, r = h["hals_r"] - h["wand"] + dikker, h["buis_r"] + dikker
    # cirkel -> sleuf als gesloten splines met dezelfde punten (een loft van Circle naar een Slot gaf "not done");
    # de sleuf 0.4 binnen de buizen: precies op hun wand gaf raakvlakken waarop de booleans faalden
    ri = r - 0.4
    hoeken = [math.radians(f) for f in range(5, 360, 10)]
    def rand(z, punt):
        return Face(Wire([Edge.make_spline([Vector(*punt(f), z) for f in hoeken], periodic=True)]))
    # hals onder de overgang uit dezelfde spline-rand: een echte Cylinder eronder gaf splinters van 0 mm2 op de naad
    rond = lambda f: (rh * math.cos(f), rh * math.sin(f))
    v = extrude(rand(-1, rond), zo + 1)
    v += loft([rand(zo, rond),
               rand(zt - 0.5, lambda f: (ri * math.cos(f), math.copysign(c, math.sin(f)) + ri * math.sin(f)))])
    for s in (-1, 1):
        boog = [Vector(0, s * (c + rk - rk * math.cos(math.radians(f))), zt + rk * math.sin(math.radians(f)))
                for f in (0, h["krul"] / 2, h["krul"])]
        pad = Wire([Edge.make_line(Vector(0, s * c, zt - 3), boog[0]), Edge.make_three_point_arc(*boog)])
        v += sweep(Plane(origin=(0, s * c, zt - 3), z_dir=(0, 0, 1)) * Circle(r), pad, transition=Transition.ROUND)
        p, t = _hoorn_mond(s)
        v += Plane(origin=p, z_dir=t) * Cone(r, r + h["mond_wijd"], h["mond_l"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    return v


def hoorn() -> Part:
    """Luchthoorns als greep: voet met drie inserts, hals Ø 24, twee krulhoorns met 2.5 wand en een opgerold randje,
    in elke mond een drempel tegen spatwater. Los geprint, rechtop, met support onder de krullen (uit de slicer)."""
    h = HOORN
    binnen = _hoorn_vorm(0.0)
    k_ = Cylinder(h["voet_r"], h["voet_h"], align=(Align.CENTER, Align.CENTER, Align.MIN)) + _hoorn_vorm(h["wand"])
    hs = HOORN_SCHROEF
    for i in range(3):
        # kokertje met een kegeldak van 45 graden tegen de hals: print zonder support
        koker = Cylinder(hs["koker_r"], hs["koker_h"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        koker += Pos(0, 0, hs["koker_h"]) * Cone(hs["koker_r"], 0, hs["koker_r"], align=(Align.CENTER, Align.CENTER, Align.MIN))
        k_ += Rot(0, 0, 120 * i) * Pos(GREEP_SCHROEF_R, 0, 0) * koker
    k_ -= binnen
    deel, dik, af = HOORN_DREMPEL
    for s in (-1, 1):
        p, t = _hoorn_mond(s)
        eind = p + t * h["mond_l"]
        k_ -= Plane(origin=eind - t * 0.01, z_dir=t) * Box(80, 80, 20, align=(Align.CENTER, Align.CENTER, Align.MIN))
        rm = h["buis_r"] + h["mond_wijd"]
        k_ += Plane(origin=eind, z_dir=t) * Torus(rm + h["wand"] / 2, h["wand"] * 0.75)
        # drempel: plaatje dwars in de mond, af achter de rand, onderin deel van de buis
        q = eind - t * af
        plaat = Plane(origin=q, z_dir=t) * Box(80, 80, dik, align=(Align.CENTER, Align.CENTER, Align.MAX))
        ri = h["buis_r"] + h["mond_wijd"] * (h["mond_l"] - af) / h["mond_l"]
        k_ += binnen & plaat & blok(-40, -60, -10, 40, 60, q.Z - ri + 2 * ri * deel)
    k_ -= Pos(0, 0, -50) * Box(100, 100, 100)
    rv = hs["voorgat"] / 2
    gat = Pos(0, 0, -0.01) * Cylinder(rv, hs["diep"], align=(Align.CENTER, Align.CENTER, Align.MIN))
    gat += Pos(0, 0, hs["diep"] - 0.01) * Cone(rv, 0, rv, align=(Align.CENTER, Align.CENTER, Align.MIN))
    gat += Pos(0, 0, -0.01) * Cone(rv + 0.5, rv, 0.5, align=(Align.CENTER, Align.CENTER, Align.MIN))   # afschuining
    for i in range(3):
        k_ -= Rot(0, 0, 120 * i) * Pos(GREEP_SCHROEF_R, 0, 0) * gat
    return Pos(GREEP_XY[0], GREEP_XY[1], Z2) * k_


# kabelklemmen op de zijdekken achterin: C-vorm, een kabel van Ø 6 drukt er van boven in (MEET DIT)
KLEM_X = 8.0
KLEM_Y = 59.0                    # midden van het zijdek, tussen kajuit (53) en verschansing (65)
KLEM_KABEL = 6.2


def kabelklemmen() -> Part:
    """C-vormige kabelklemmen op de zijdekken achterin; een kabel van Ø 6 drukt er van boven in."""
    k_ = Part()
    zc = Z2 + 5.5
    for kant in (-1, 1):
        y = kant * KLEM_Y
        c = Pos(KLEM_X, y, zc) * Rot(0, 90, 0) * Cylinder(5, 10)
        c += blok(KLEM_X - 5, y - 4, Z2 - 0.01, KLEM_X + 5, y + 4, zc)
        c -= Pos(KLEM_X, y, zc) * Rot(0, 90, 0) * Cylinder(KLEM_KABEL / 2, 12)
        c -= blok(KLEM_X - 6, y - 2.4, zc, KLEM_X + 6, y + 2.4, zc + 6)          # opening boven, 4.8 breed
        k_ += c
    return k_


def binnenwerk() -> list:
    """(shape, naam, kleur, titel) uit het motorkastje, verschoven."""
    p = Pos(DX, DY, 0)
    uit = [(p * m.controller(), "controller", "#2e7d32", "Motorcontroller 60 A")]
    for b in m.binnenwerk()[1:]:
        if b.label.startswith("knopje") or b.label in ("schuifje", "schuimstrip", "klemraampje"):
            continue
        hoog = KAJUIT_HOOG if any(w in b.label for w in CABINE) else 0.0
        if b.label == "Gaatjesprint":                    # dek v2: door de vloer gezakt, PERF_HOOG met de soldeerpunten
            l_, b__, t = k.PERF[:3]
            b = k.perfbord() - blok(5, 5, t, l_ - 5, b__ - 5, 30)
            b += blok(5, 5, t, l_ - 5, b__ - 5, PERF_HOOG - 1.5) + blok(5, 5, -1.5, l_ - 5, b__ - 5, 0)
            b = Pos(*PERF_POS, PERF_Z) * b
            b.label = "Gaatjesprint"
        hoog += {"Relais 43x17": RELAIS_Z - Z_K + RELAIS_RIB_BOOT - k.RELAIS_RIB}.get(b.label, 0.0)   # dek v2
        uit.append((Pos(DX, DY, hoog) * b,"bw_" + b.label.replace(" ", "_"), "#37474f", b.label))
    for naam, ((x0, y0), (l_, bb, h)) in MODULES.items():            # metingen in de romp (README §8)
        mod = blok(0, 0, 0, l_, bb, 1.6) + blok(4, 1, 1.6, l_ - 1, bb - 1, h)
        uit.append((Pos(x0, y0, BODEM + 1.0) * mod, "bw_" + naam, "#37474f", naam))
    (x0, y0), (l_, bb, h) = ADS
    mod = blok(0, 0, 0, l_, bb, 1.6) + blok(4, 1, 1.6, l_ - 1, bb - 1, h)
    uit.append((Pos(x0, y0, Z_K + ADS_PLAAT) * mod, "bw_ADS1115", "#37474f", "ADS1115"))
    (vx, vy), w, h, gat, _ = VENT
    v = blok(-w / 2, -w / 2, 0, w / 2, w / 2, h) - Cylinder(14, 3 * h) + Pos(0, 0, h / 2) * Cylinder(6, h)
    for sx in (-1, 1):
        for sy in (-1, 1):
            v -= Pos(sx * gat / 2, sy * gat / 2, 0) * Cylinder(1.6, 3 * h)
    uit.append((Pos(vx, vy, vent_z()) * v, "bw_ventilator", "#263238", "Ventilator 30 x 30 x 10 (5 V)"))
    (x0, y0), (l_, bb, h) = STROOMSENSOR
    ss = blok(0, 0, 0, l_, bb, 1.6) + (blok(6, 3, 1.6, 25, 17, h) - Pos(15.5, 10, 0) * blok(-5, -1.5, 0, 5, 1.5, 30))
    uit.append((Pos(x0, y0, BODEM + 1.0) * ss, "bw_stroomsensor", "#37474f", "Stroomsensor 35 A (WCS1800)"))
    return uit


# --- printdelen en binnenwerk op hun plek ---------------------------------------------
KAJUIT_OP = Pos(DX, DY, KAJUIT_HOOG)        # motorkastje-deksel -> kajuit van de boot


def knopjes() -> Part:
    """De knopjes en het schuifje van de kajuit, op hun plek in de boot."""
    k_ = Part()
    for kn in k.knopjes_op_plek() + [k.schuifje_op_plek(), k.schuifdop_op_plek()]:
        k_ += kn
    return Pos(DX, DY, Z_K + KAJUIT_HOOG) * k_


# breekpilaartje (16-10-2026): de tong van het klikslot hangt in de print aan één kant vast, 3,5 boven het bed
# (dek) of 1,3 boven het plafond van de klikruimte (kajuit, op zijn dak). Het losse uiteinde zakte door. Een
# pilaartje van 2 x 1,5 onder dat uiteinde: de tong print als brug van 24. Na het printen losknippen. Alleen in de
# printdelen, niet in dek()/kajuit(): het staat waar de romp en de lip van het dek komen.
def breekpilaartje(deel) -> Part:
    """Steunpilaartje onder een vrij hangende tong (alleen in het printbestand, na het printen losknippen)."""
    if deel == "dek":
        with wand(-DEK["b"], NAAD1_NOK):
            return blok(m.NOK_X - 4, m.BY0 + 2.55, Z1, m.NOK_X - 2, m.BY0 + 4.05, Z1 + 3.7)
    return Pos(DX, DY, 0) * spiegel(blok(m.NOK_X - 4, m.BY0 + 2.55, Z2 + 8.8, m.NOK_X - 2, m.BY0 + 4.05, Z2 + 10.5))


def printdelen() -> dict:
    """Wat je print, op de plek in de boot. Printligging: romp en dek rechtop, kajuit met het dak op het
    bed, hoorn rechtop, de rest plat."""
    return {"romp": romp(), "dek": dek() + breekpilaartje("dek"), "kajuit": kajuit() + breekpilaartje("kajuit"), "hoorn": hoorn(),
            "schachtkap": KAJUIT_OP * m.schachtkap(), "slede": KAJUIT_OP * m.slede(),
            "klemraam": KAJUIT_OP * (Pos(0, 0, Z_K) * k.klemraam()),
            "knopje": k.knopje(), "schuifje": k.schuifje(), "schuifdop": k.schuifdop(), "xt60kapje": xt60_kapje(), "poortje": poortje(),
}


# Printligging van de STL's (de viewer toont alles op de plek in de boot). 14-10-2026: de slede kwam rechtop uit
# de export en had zo overal support nodig; met kraag, steel en greep op het bed blijft alleen het brugje over de
# USB-opening over.
# 14-10-2026 voor alle delen nagerekend (overhang > 45 graden en bedvlak per ligging): de kajuit en de schachtkap
# moeten omgekeerd (dak op het bed), de rest ligt al goed. Romp en dek blijven rechtop, ook al
# heeft het dek op zijn kant minder overhang: dan staat het 232 hoog op een smalle rand.
OMGEKEERD, BUITEN_OP_BED, ACHTER_OP_BED = Rot(180, 0, 0), Rot(0, 90, 0), Rot(0, -90, 0)   # dak / +x / -x op het bed
PRINTLIGGING = {"slede": BUITEN_OP_BED, "kajuit": OMGEKEERD, "schachtkap": OMGEKEERD, "schuifdop": ACHTER_OP_BED}
# proefjes liggen zoals hun deel (kajuit en schacht met het dak op het bed), de spiegel- en ledproefjes plat op de
# buitenkant van de spiegel. Naadproefjes rechtop zoals romp en dek: dan pas je wat je echt print.
PROEF_LIGGING = {"kajuit": OMGEKEERD, "usbgat": OMGEKEERD, "spiegel": ACHTER_OP_BED, "xt60": ACHTER_OP_BED,
                 "led": ACHTER_OP_BED, "leds": ACHTER_OP_BED, "bordje": ACHTER_OP_BED}


# proefplak van de kajuit: alleen de bovenste PROEF_H mm, recht uit het echte deel gesneden. Daarin zitten
# het dak met venster en glaskamer, de haakjes van het klemraampje, de hoekklemmen van de EE04, het blok met
# de knopgaatjes, de bovenkant van de dongleschacht en het kanaal van de OTG-kabel. Dak op het bed printen.
# Van het dak gaat de bovenste PROEF_DAK af: alle pasvlakken (glaskamer, klemmen, knopjes) zitten aan de
# onderkant, en dat scheelt de helft van het filament.
PROEF_H, PROEF_DAK = 13.0, 2.6
# de snede liet maar 0.3 van de schachtvloer over (13-10-2026): onder de schacht loopt de proef door tot
# onder de vloer (m.SCH_VLOER, 2 mm)


def kajuit_proef() -> Part:
    """Proefplak: de bovenste PROEF_H mm van de kajuit, met een dunner dak."""
    zt = TOP + KAJUIT_HOOG
    d = kajuit()
    p = d & blok(-100, -100, zt - PROEF_H, 400, 100, zt - PROEF_DAK)
    zv = Z2 + 0.3 + KAJUIT_HOOG                                       # onderkant schachtvloer
    x0, x1 = m.SCH_X0 - 1.2 + DX, k.X1 + DX
    y0, y1 = m.Y_U - m.SCH_B - 1.2 + DY, m.Y_U + m.SCH_B + 1.2 + DY
    return p + (d & blok(x0, y0, zv - 0.01, x1, y1, zt - PROEF_H + 0.01))


def spiegel_proef() -> Part:
    """Achterwand van de romp met de XT60-kragen (onderste helft), de LD16 met zijn schroefpaaltjes en een
    strook bodem van 1 mm. Kaarsrecht: de afgeronde kim en hoeken zijn vervangen door een vlakke plaat,
    zonder opschriften, zodat hij plat op de buitenkant ligt en niet loslaat. Het klemkapje is boot_xt60kapje."""
    r = romp()
    yb, hoog = 52.0, TEKST_Z + 6
    p = r & blok(SPIEGEL - 2, -yb, BODEM - 1, SPIEGEL + m.XT60_KRAAG + 1, yb, hoog)
    p += blok(SPIEGEL, -yb, BODEM - 1, SPIEGEL + WAND, yb, hoog)                     # vlakke plaat
    p += blok(SPIEGEL, -yb, BODEM - 1, SPIEGEL + m.XT60_KRAAG + 1, yb, BODEM)         # bodemstrook
    for soort, y, z in STEKKERS:                                                     # gaten opnieuw door de plaat
        if soort == "xt60":
            p -= m.xt60_profiel(y, z, SPIEGEL - 1, SPIEGEL + WAND + 1, XT60_GROEI)
        else:
            for dy in (-m.LD16_STEEK / 2, m.LD16_STEEK / 2):
                p -= Pos(SPIEGEL, y + dy, z) * Rot(0, 90, 0) * Cylinder(1.25, 20)
            p -= Pos(SPIEGEL, y, z) * Rot(0, 90, 0) * Cylinder(m.LD16_GAT / 2 + 0.2, 20)
    return p


def controller_proef() -> Part:
    """De vier klikpaaltjes van de motorcontroller op een raamwerk van 1 mm bodem (strook van 8 door de gaten)."""
    r = romp()
    pts = [(m.MC_X + DX + gx, m.MC_Y + DY + gy) for gx, gy in o.MC_GATEN]
    xs, ys = sorted({round(x, 2) for x, _ in pts}), sorted({round(y, 2) for _, y in pts})
    raam = Part()
    for x in (xs[0], xs[-1]):
        raam += blok(x - 4, ys[0] - 4, -1, x + 4, ys[-1] + 4, BODEM + 0.01)
    for y in (ys[0], ys[-1]):
        raam += blok(xs[0] - 4, y - 4, -1, xs[-1] + 4, y + 4, BODEM + 0.01)
    paal = Part()
    for x, y in pts:
        paal += blok(x - 4.5, y - 4.5, BODEM - 0.01, x + 4.5, y + 4.5, m.MC_Z + o.MC_T + o.KLIK_KOP + 1)   # met de pen
    return (r & raam) + (r & paal) - blok(-100, -100, -1, 400, 100, BODEM - 1)


def dek_proef() -> Part:
    """De bovenste 1 mm van de tussenvloer onder de gaatjesprint, het relais en de twee XL4015, met hun
    paaltjes en de klikhouder, verbonden door twee stroken. Plat printen."""
    def vakken(z0, z1):
        v, r_ = Part(), 3.0
        xs, xl = k.XL_POS["XL4015 servo"], k.XL_POS["XL4015 logica"]
        for (x0, y0), (l_, b_) in [(PERF_POS, k.PERF[:2]), (k.RELAIS_POS, k.RELAIS_VOET), (xs, (o.XL_L, o.XL_B)),
                                   (xl, (o.XL_L, o.XL_B))]:
            v += blok(x0 - r_, y0 - r_, z0, x0 + l_ + r_, y0 + b_ + r_, z1)
        v += blok(xs[0], -12.0, z0, xl[0] + o.XL_L, 6.0, z1)                               # XL4015's naar de print
        v += blok(PERF_POS[0] + k.PERF[0], k.RELAIS_POS[1] + 2, z0, k.RELAIS_POS[0] + 1, k.RELAIS_POS[1] + 12, z1)
        return Pos(DX, DY, 0) * v
    d = dek()
    plaat = d & vakken(Z_K - 1, Z_K + 0.01)
    houders = d & (vakken(Z_K, Z_K + 8) & extrude(vlak(Z_K, DEK, m.BAND + 1), 8))   # paaltjes 4
    (x0, y0), (l_, b_) = k.RELAIS_POS, k.RELAIS_VOET                                    # klikhouder tot 10.8 met lipjes
    houders += d & (Pos(DX, DY, 0) * blok(x0 - 3, y0 - 3, Z_K + 8, x0 + l_ + 3, y0 + b_ + 3, Z_K + 11))
    return plaat + houders


def leds_proef() -> Part:
    """Een stuk achterbumper met drie ledgaatjes en hun railtjes. Rechtop printen (wand op het bed)."""
    d = dek()
    y = led_plekken()[LED_HALF][1]
    return d & blok(SPIEGEL - 2, y - 26 - 22, LED_Z - 9, SPIEGEL + 8, y + 26 + 22, LED_Z + 9)


def xt60_proef() -> Part:
    """Eén XT60U-opening uit de proefplak van de spiegel: wand, onderste helft van de kraag en de twee
    schroefgaten. Plat op de buitenkant printen; het klemkapje is boot_xt60kapje."""
    y, z = 0.0, STEKKER_Z
    h = m.XT60_GAT[1] / 2 + 2.35
    return spiegel_proef() & blok(SPIEGEL - 2, y - XT60_OOR - 2, z - h - 3, SPIEGEL + m.XT60_KRAAG + 1, y + XT60_OOR + 2,
                                  z + h + 3)


def usbgat_proef() -> Part:
    """Eind van de dongleschacht: eindwand met het USB-gat (17.5 x 9.2), het kanaal in de dakplaat erachter
    en een stuk schachtvloer. Dak op het bed printen."""
    g = m.USB_C_GAT
    x0, x1 = m.SCH_X0 - m.OTG_TREK - 4, m.SCH_X0 + 4
    y0, y1 = m.Y_U - g[0] / 2 - 4, m.Y_U + g[0] / 2 + 4
    return kajuit() & (KAJUIT_OP * blok(x0, y0, Z2 + 0.3, x1, y1, TOP))


def led_proef() -> Part:
    """Eén ledgaatje (midden spiegel) met zijn railtjes. Rechtop printen (wand op het bed)."""
    x, y, _ = led_plekken()[LED_HALF]
    return dek() & blok(x - 2, y - STUK[0] / 2 - 5, LED_Z - 9, x + 8, y + STUK[0] / 2 + 5, LED_Z + 9)


def klik_proef(d, h, gat, t) -> Part:
    """Eén klikpaaltje zoals in het echte deel op een plaatje van 12 x 12 x 1.2: rechtop printen, print erop drukken."""
    return blok(-6, -6, 0, 6, 6, 1.2) + o.klikpaal(0, 0, 1.0, 1.0 + h, d, gat, t)


def bordje_proef() -> Part:
    """Stukje spiegel met de kuil van het ACCU-bordje (2 nokputjes). Buitenkant op het bed; het bordje zelf
    komt uit teksten/ACCU."""
    _, y, _ = STEKKERS[1]
    return romp() & blok(SPIEGEL - 1, y - 12, TEKST_Z - 5, SPIEGEL + WAND, y + 12, TEKST_Z + 5)


def letters_proef() -> Part:
    """Stukje stuurboordwand met de kuiltjes van de eerste letters van EVERGIVEN, rechtop zoals de romp."""
    _, _, x, z = NAAM
    w = romp() & blok(x - 30, -DEK["b"] - 2, z - 6, x - 14, -ONDER["b"] + 6, z + 6)
    return max(w.solids(), key=lambda s_: s_.volume)


PROEVEN = {"klik_perf": lambda: klik_proef(5.0, k.PERF_PAAL, k.PERF_GAT_D, k.PERF[2]),
           "klik_xl": lambda: klik_proef(6.0, k.XL_PAAL, 3.0, o.XL_T),
           "klik_mc": lambda: klik_proef(7.0, m.MC_Z - BODEM, o.MC_GAT, o.MC_T),
           "naad_romp": lambda: naad_proef(romp), "naad_dek": lambda: naad_proef(dek),
           "klem_staart": lambda: romp() & KLEM_BLOK, "klem_0.1": lambda: klem_proef(0.1),
           "klem_0.2": lambda: klem_proef(0.2), "klem_0.3": lambda: klem_proef(0.3), "poortjes": poortjes_proef,
           "xt60": xt60_proef, "usbgat": usbgat_proef, "led": led_proef, "kajuit": kajuit_proef, "spiegel": spiegel_proef, "controller": controller_proef,
           "dek": dek_proef, "leds": leds_proef, "bordje": bordje_proef, "letters": letters_proef}


# Filament in huis (Bambu-bestelling 04-10-2026, kleur uit de productfoto's) en wie wat krijgt: de Ever Given
# (Evergreen): groene romp met witte letters, rode rand, witte brug. Zo geprint (17-10-2026): zwarte romp, rood dek,
# witte kajuit, knopjes en schuifje, oranje slede. Ongebruikt: Dark Brown, Matte Pink, TPU Neon Green.
# Doorzichtig in de viewer: de poortjes (helder PETG), met een zwarte rand (POORT_ZWART).
PINE, ROOD, WIT, ZWART = "#1d3832", "#d82d2b", "#e8e5e3", "#1f201f"     # PETG Basic 30503, 30201, 30106, 30105
ORANJE, GEEL = "#f7470e", "#f0c825"                                     # PETG Basic 30301, 30402
TEAL, HELDER = "#67e3cf", "#d6e4e8"                                     # PETG Translucent 32501, 32101
BRUIN, ROZE = "#37221c", "#f2c3ca"                                      # PETG Basic 30800, PETG Matte 35700
# andere combinaties om in de viewer te kiezen (14-10-2026); de eerste is de standaard (de kleuren hierboven bij
# de delen). Per set alleen wat anders is; poortjes blijven helder, de leds wit.
KLEURSETS = {
    "Zo geprint": {},
    "Oranje hoorn": {"hoorn": ORANJE},              # 17-10-2026: zoals geprint (toen de radar), in de kleur van de slede
    "Sleepboot": {"romp": ZWART, "romp_tekst": WIT, "kajuit_tekst": ZWART, "dek": ORANJE, "kajuit": WIT, "schachtkap": WIT, "hoorn": ROZE,
                  "knopjes": ROOD, "slede": GEEL, "xt60kapjes": ROOD, "klemraam": ZWART},
    "Reddingsboot": {"romp": ORANJE, "romp_tekst": WIT, "kajuit_tekst": WIT, "dek": WIT, "kajuit": ORANJE, "schachtkap": ORANJE,
                     "hoorn": WIT, "knopjes": ZWART, "slede": ZWART, "xt60kapjes": ZWART},
    "Houten sloep": {"romp": BRUIN, "romp_tekst": GEEL, "kajuit_tekst": GEEL, "dek": WIT, "kajuit": PINE, "schachtkap": PINE, "hoorn": WIT,
                     "knopjes": GEEL, "slede": GEEL, "xt60kapjes": ZWART},
    "Snoepje": {"romp": ROZE, "romp_tekst": WIT, "kajuit_tekst": WIT, "dek": WIT, "kajuit": TEAL, "schachtkap": WIT, "hoorn": ROZE,
                "knopjes": GEEL, "slede": GEEL, "xt60kapjes": ZWART},
}


# viewer: groepen en schuifjes (zoals viewer_export.py van het motorkastje)
BEWEGINGEN = [
    {"id": "dek", "label": "Dek eraf (naar voren)", "max": 200, "eenheid": "mm"},
    {"id": "kajuit", "label": "Kajuit eraf (naar achter)", "max": 200, "eenheid": "mm"},
    {"id": "dongle", "label": "Dongle eruit", "max": int(m.SLEDE_UIT), "eenheid": "mm"},
]
GROEP = {"romp": "Romp", "romp_tekst": "Romp", "romp_bordjes": "Romp", "kajuit_tekst": "Kajuit", "kajuit_bordjes": "Kajuit", "bw_controller": "Romp", "bw_stroomsensor": "Romp", "bw_spanningssensor": "Romp", "xt60kapjes": "Romp",
         "dek": "Dek", "hoorn": "Dek", "leds": "Dek", "poortjes": "Dek", "poortranden": "Dek", "bw_dek": "Dek", "bw_ADS1115": "Dek", "bw_ventilator": "Dek",
         "kajuit": "Kajuit", "breek_dek": "Dek", "breek_kajuit": "Kajuit", "schachtkap": "Kajuit", "klemraam": "Kajuit",
         "knopjes": "Kajuit", "bw_kajuit": "Kajuit",
         "otg_kabel": "Kajuit", "debug_kabel": "Kajuit", "slede": "Dongle", "bw_dongle": "Dongle"}


def groep(naam):
    """Viewer: in welke groep (schuifje) een deel meebeweegt."""
    if naam in GROEP:
        return GROEP[naam]
    if naam.startswith("bw_"):
        return GROEP["bw_dongle"] if "ontvanger" in naam else (
            "Kajuit" if any(c in naam for c in CABINE) else ("Romp" if "controller" in naam.lower() else "Dek"))
    return "Romp"


def beweeg(naam):
    """Viewer: de bewegingen (as, richting, afstand) van een deel bij de schuifjes."""
    g = groep(naam)
    b = []
    if g in ("Dek", "Kajuit", "Dongle"):
        b.append({"id": "dek", "schuif": [1, 0, 0]})
    if g in ("Kajuit", "Dongle"):
        b.append({"id": "kajuit", "schuif": [-1, 0, 0]})
    if g == "Dongle":
        b.append({"id": "dongle", "schuif": [1, 0, 0]})
    return b


# botsingstest (20-10-2026, na akkoord op dek v2 met hoorn en ventilator): alle delen in de boot, plus het dek naar
# voren, de kajuit naar achter en de dongle eruit in stappen. Bedoelde klemmen staan in VERWACHT als bovengrens.
PRINT = HIER / "print"                # STL en 3MF in printligging
STEP = HIER / "step"                  # STEP per printdeel, voor andere CAD-programma's
CONTROLE = PRINT / "controle.json"
CONTROLE_BRON = [HIER / "boot.py", HIER / "motorkastje.py", HIER / "kastje.py", HIER / "onderdelen.py"]
CONTROLE_STANDEN = [{}, {"dongle": 25}, {"dongle": m.SLEDE_UIT}, {"kajuit": 5}, {"kajuit": 20}, {"kajuit": 60},
                    {"dek": 5}, {"dek": 20}, {"dek": 60}]
# Eerste run (20-10-2026) gaf alleen deze, allemaal bedoeld: de rest (hoorn, ventilator, relais, ADS, pootjes) vrij.
VERWACHT = {("dek", "poortjes"): 17 * 1.2,          # ribbeltjes van de poortjes klemmen in de ledgaten (6.0)
            ("leds", "poortjes"): 17 * 1.0,         # drie klemribbeltjes om elk ledlijf (7.35)
            ("kajuit", "schachtkap"): 4.0,          # klemribbeltjes op de pennen van de schachtkap (3.0)
            ("kajuit", "slede"): 2.0,               # klemribbels van de slede in de schacht (6 x 0.24)
            ("slede", "bw_8BitDo-ontvanger"): 5.0,  # 4 ribbels klemmen de ontvanger (4.2)
            ("knopjes", "bw_EE04_ePaper_board"): 7.0,              # staafjes rusten op de knopjes (6.15, al geprint)
            ("bw_USB-C-stekker_(OTG-kabel)", "bw_EE04_ePaper_board"): 80.0,   # stekker in de bus (70.2)
            ("klemraam", "bw_E-paper_2.66_Waveshare"): 4.0}  # nokjes van de veertongetjes 0,4 in het glas (TONG_VOOR; 3.29)
# alleen tijdens het schuiven: de klikslottong veert over de nok (29.6 bij 5 mm), ook rond de breekpilaartjes
KLIK = {("romp", "dek"): 40.0, ("dek", "kajuit"): 32.0}


def vingerafdruk() -> str:
    """Hash van de modelbestanden (CONTROLE_BRON): verandert de vorm, dan geldt de botsingstest niet meer."""
    import hashlib
    return hashlib.sha256(b"".join(p.read_bytes() for p in CONTROLE_BRON)).hexdigest()[:16]


def controle() -> dict:
    """Elk paar delen dat verschillend beweegt (of in de rust-stand elk paar) met (a & b).volume > 0.01."""
    import json
    import time
    delen = printdelen()
    sb, kb = spiegel_bordjes(), [tuple(KAJUIT_OP * x for x in b_) for b_ in kajuit_bordjes()]
    # zonder de breekpilaartjes: die knip je na het printen weg
    stukken = [("romp", delen["romp"]), ("xt60kapjes", sum(xt60_kapjes(), Part())),
               ("romp_bordjes", sum((p_ for _, p_, _ in sb), Part())), ("dek", delen["dek"] - breekpilaartje("dek")),
               ("hoorn", delen["hoorn"]), ("kajuit", delen["kajuit"] - breekpilaartje("kajuit")), ("kajuit_bordjes", sum((p_ for _, p_, _ in kb), Part())),
               ("schachtkap", delen["schachtkap"]), ("klemraam", delen["klemraam"]), ("knopjes", knopjes()),
               ("slede", delen["slede"]), ("leds", leds()), ("poortranden", poortjes(poortje_rand(True))),
               ("poortjes", poortjes(poortje_rand(False)))] + [(n_, s_) for s_, n_, _, _ in binnenwerk()]
    t0, uit = time.time(), []
    for stand in CONTROLE_STANDEN:
        def op(naam, s_):
            for b_ in beweeg(naam):
                d_ = stand.get(b_["id"], 0)
                s_ = Pos(*(d_ * c for c in b_["schuif"])) * s_
            return s_
        geplaatst = [(n_, op(n_, s_), s_.bounding_box()) for n_, s_ in stukken]
        for i, (na, a, _) in enumerate(geplaatst):
            for nb, b_, _ in geplaatst[i + 1:]:
                if stand and beweeg(na) == beweeg(nb):
                    continue                     # bewegen samen: al getest in de rust-stand
                if not a.bounding_box().overlaps(b_.bounding_box()):
                    continue
                v = (a & b_).volume
                grens = VERWACHT.get((na, nb), VERWACHT.get((nb, na), 0.01))
                if stand:
                    grens = max(grens, KLIK.get((na, nb), KLIK.get((nb, na), 0.0)))
                if v > 0.01:
                    uit.append({"stand": stand, "a": na, "b": nb, "volume": round(v, 2),
                                "ok": v <= max(grens, 0.01)})
                    print("  ", stand or "rust", na, nb, f"{v:.2f}", "verwacht" if v <= max(grens, 0.01) else "BOTSING")
        print(f"stand {stand or 'rust'} klaar ({time.time() - t0:.0f} s)")
    res = {"vingerafdruk": vingerafdruk(), "datum": time.strftime("%Y-%m-%d %H:%M"),
           "standen": CONTROLE_STANDEN, "botsingen": [u for u in uit if not u["ok"]], "verwacht": [u for u in uit if u["ok"]]}
    CONTROLE.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    return res


def controle_status() -> str:
    """Uitslag van de laatste botsingstest en of die voor de huidige vorm geldt."""
    import json
    if not CONTROLE.exists():
        return "botsingstest nog niet gedraaid"
    c = json.loads(CONTROLE.read_text())
    if c["vingerafdruk"] != vingerafdruk():
        return f"botsingstest NIET gedraaid voor deze vorm (laatste: {c['datum']})"
    return f"botsingstest {c['datum']}: " + (f"{len(c['botsingen'])} botsing(en)" if c["botsingen"] else "geen botsingen")


if __name__ == "__main__":
    if "--controle" in sys.argv:
        r_ = controle()
        print(controle_status())
        sys.exit(1 if r_["botsingen"] else 0)
    if "--proef" in sys.argv:
        # python boot.py --proef [kajuit spiegel controller dek leds xt60 usbgat led]  (zonder namen: alle)
        namen = sys.argv[sys.argv.index("--proef") + 1:] or list(PROEVEN)
        for naam in namen:
            p_ = PROEVEN[naam]()
            p_ = PROEF_LIGGING[naam] * p_ if naam in PROEF_LIGGING else p_
            p_ = Pos(0, 0, -p_.bounding_box().min.Z) * p_                  # op het bed
            (HIER / "proef").mkdir(exist_ok=True)
            schrijf_stl(p_, HIER / "proef" / f"boot_proef_{naam}.stl")
            bb = p_.bounding_box().size
            print(f"proef {naam}: geldig {p_.is_valid}, {len(p_.solids())} stuk(ken), "
                  f"{bb.X:.0f} x {bb.Y:.0f} x {bb.Z:.0f} mm, {p_.volume / 1000:.1f} cm3 massief")
        sys.exit(0)
    delen = printdelen()
    for naam, s_ in delen.items():
        print(naam, s_.is_valid, len(s_.solids()), f"{s_.volume / 1000:.1f} cm3")
        p_ = PRINTLIGGING[naam] * s_ if naam in PRINTLIGGING else s_
        p_ = Pos(0, 0, -p_.bounding_box().min.Z) * p_                  # op het bed
        schrijf_stl(p_, PRINT / f"boot_{naam}.stl")
        STEP.mkdir(exist_ok=True)
        export_step(p_, STEP / f"boot_{naam}.step")
        if naam in PRINT_3MF:                   # romp zwart, kajuit wit, hoorn met tree support
            schrijf_3mf(PRINT / f"boot_{naam}.3mf", [(naam, p_)], PRINT_3MF[naam])
        if naam == "dek":                       # met support blockers en printinstellingen (Bambu Studio)
            op_bed = Pos(0, 0, -s_.bounding_box().min.Z)
            schrijf_3mf(PRINT / "boot_dek.3mf", [("dek", op_bed * s_)] +
                        [(n_, op_bed * b_, "support_blocker") for n_, b_ in dek_blokkers()], DEK_PRINT)
    # opschriften in een eigen map (14-10-2026): elk woord een STL; de bordjes en het poortje ook als 3MF
    tk, map_ = tweekleurig(), PRINT / "teksten"
    map_.mkdir(exist_ok=True)
    schrijf_stl(naam_print(), map_ / "EVERGIVEN_2x.stl")
    for naam, (onder, boven) in tk.items():
        pad = (map_ / naam) if naam != "poortje" else (PRINT / "boot_poortje")
        if naam != "poortje":
            schrijf_stl(Compound([onder, boven]), pad.with_suffix(".stl"))
        schrijf_3mf(pad.with_suffix(".3mf"), [("onder", onder), ("boven", boven)])
        print(naam, onder.is_valid and boven.is_valid, "tweekleurig, wissel op",
              f"{onder.bounding_box().max.Z:.1f} mm")
    if len(sys.argv) > 1:
        import json
        import shutil
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gereedschap" / "viewer"))  # export.py
        from export import exporteer
        sb, kb = spiegel_bordjes(), [tuple(KAJUIT_OP * x for x in b_) for b_ in kajuit_bordjes()]
        v = [(delen["romp"], "romp", ZWART, "Romp", "Motorcontroller onderin op paaltjes; accu, motor en servo in de "
              "spiegel (hart 24 mm, de kim blijft rond). Luchtsleuven in de zijkanten, de bodem is helemaal vlak. "
              "Het dek schuift er naar voren af (zwaluwstaarten, klikslot stuurboord achter).", "print"),
             (romp_naam() + sum((l_ for l_, _, _ in sb), Part()), "romp_tekst", WIT, "Romp: opschriften (los)",
              "EVERGIVEN op beide zijkanten: losse letters (teksten/EVERGIVEN_2x) in kuiltjes van hun eigen vorm, 0,6 erin en 0,6 "
              "eruit, lijmen. ACCU, MOTOR en STUUR op de spiegel: letters van een bordje.", "print"),
             (sum((p_ for _, p_, _ in sb), Part()), "romp_bordjes", ZWART, "Romp: bordjes", "Plaatje (0,6) onder ACCU, MOTOR "
              "en STUUR, in de kleur van de romp; ligt gelijk met de wand in een kuil en klikt met een nokje aan elk eind. "
              "Plat printen (teksten/ACCU, MOTOR, STUUR): STL met een kleurwissel op 0,6, of de 3MF met twee parts.", "print"),
             (sum(xt60_kapjes(), Part()), "xt60kapjes", ZWART, "XT60-klemkapjes (2x)", "Bovenste helft van de kraag "
              "achter de spiegel, los: met twee M3 x 12 op de romp geschroefd klemt hij de XT60 vast. Hij ligt meteen op het "
              "huis met 1,5 ruimte tussen de oren: hoe hard je klemt bepaal je met de schroeven. Print 2x, bovenkant op het bed.", "print"),
             (delen["dek"] - breekpilaartje("dek"), "dek", ROOD, "Dek met bumper (v2)", "Nieuwe versie (19-10-2026), romp en kajuit blijven gelijk. "
              "Gaatjesprint (22 hoog) zakt door de vloer, op paaltjes vanaf de onderkant van het dek, op vier pootjes uit de vloer, vast met korte schroefjes in de hoekgaten, kabels gaan eronder door naar de romp. Relais 4 lager in een kuil in de vloer. Geen "
              "klemlijstjes meer: elke WS2812D zit in zijn poortje, dat je met een schroevendraaiertje in het wrikgleufje "
              "onder de flens van buiten uitwrikt; de led komt aan zijn draadjes mee naar buiten. Geen steunwand meer: met "
              "de kajuit eraf ligt de ledgang open naar het midden; de band en het dek rond de kajuit printen op support. Rand: 17 leds (7 spiegel, 5 per zijkant), oplopende "
              "verschansing, twee kabelklemmen. De kajuit schuift er naar achter af.", "print"),
             *[(breekpilaartje(n_), f"breek_{n_}", "#ffd600", f"Breekpilaartje {n_} (geel)",
                "Onder het losse uiteinde van de klikslottong: de tong print dan als brug in plaats van door te zakken. "
                "Zit in het printbestand vast aan het deel; na het printen losknippen.", "print") for n_ in ("dek", "kajuit")],
             (delen["kajuit"] - breekpilaartje("kajuit"), "kajuit", WIT, "Kajuit", "Het deksel van het motorkastje op een wand van 12: EE04 (4 hoek- en 3 zijklemmen), scherm "
              "in het dak, knoppen aan de achterkant, dongle voorin. Luchtroosters aan beide kanten (sleufjes van 6 met staafjes). Print met "
              "het dak op het bed.", "print"),
             (sum((l_ for l_, _, _ in kb), Part()), "kajuit_tekst", PINE, "Kajuit: knopnamen (bordje)", "1, 2, 3, RST en 1/0 "
              "bovenop het dak, elk recht boven zijn knopje, leesbaar van de knoppenkant.", "print"),
             (sum((p_ for _, p_, _ in kb), Part()), "kajuit_bordjes", WIT, "Kajuit: bordje", "Plaatje onder de "
              "knopnamen, in de kleur van de kajuit; klikt met een nokje aan elk eind in zijn kuil in het dak.", "print"),
             (delen["schachtkap"], "schachtkap", WIT, "Schachtkap", "Dak van de dongleschacht: vier pennen met klemribbeltjes drukken in het dak.", "print"),
             (delen["klemraam"], "klemraam", ZWART, "Klemraampje", "Schuift van de flexkant onder vier haakjes tot de aanslag. Vier "
              "veertongetjes drukken het glas 0,4 tegen het venster; een kliktongetje aan elke buitenrand valt in een kuiltje "
              "in het dak. Eruit: de kliktongetjes van onder omlaag drukken. Plat printen, nokjes boven.", "print"),
             (knopjes(), "knopjes", WIT, "Knopjes en schuifje", "Bedienen 1–3 (KEY1–3), RST en de aan/uit-schuif (1/0) van de EE04. "
              "Het dopje (17-10-2026) gaat van buiten op het staafje, plat in de nagelkuil: zo kan het staafje niet meer draaien en neemt het SW1 mee.", "print"),
             (delen["slede"], "slede", ORANJE, "Dongleslede", "Met de 8BitDo-ontvanger, schuift voorin uit de kajuit. "
              "De ontvanger klikt er van boven in (2 klikhaakjes), 4 ribbels klemmen hem, en de lipjes vooraan trekken hem mee uit de bus. "
              "Printen met de buitenkant (kraag, steel en greep in één vlak) op het bed: bijna geen support.", "print"),
             (delen["hoorn"], "hoorn", WIT, "Luchthoorn (greep)", "Midden op het voordek, i.p.v. de radar (20-10-2026): "
              "de ventilator blaast de warme lucht uit de romp door de hoorn naar buiten; bovenin twee monden naar de zijkanten, "
              "met onderin elke mond een drempel tegen spatwater. Hals Ø 24 om vast te pakken; de uitgeschoven slede gaat onder de bochten door. Rechtop printen in één stuk, tree support (boot_hoorn.3mf): 4,3 g, één takje door de hals. "
              "Vast met 3 x M3 van onder het dek in inserts (Ø 4,2).", "print"),
             (leds(), "leds", "#fafafa", "17 leds (WS2812D-F5, diffuus)", "Losse 5 mm-leds (19-10-2026, eerder stukjes strip): "
              "elk valt van binnen in het kokertje van zijn poortje, platte kant naar de volgende led. Pootjes afknippen en per "
              "led solderen (1 DOUT, 2 5V, 3 GND, 4 DIN); bij de boeg de pootjes langs de wand ombuigen. Ketting: voor "
              "stuurboord -> achter, spiegel rechts -> links, bakboord -> voor.", "koop"),
             (poortjes(poortje_rand(True)), "poortranden", ZWART, "Rand van de raampjes (zwart)", "De eerste "
              f"{POORT_ZWART:.1f} mm van elk poortje (voorkant op het bed): daar is alleen de flensring, het glaasje "
              "ligt verzonken. Zwart printen en op die hoogte wisselen naar helder PETG: één filamentwissel.", "print"),
             (poortjes(poortje_rand(False)), "poortjes", HELDER, "17 raampjes (helder PETG)", "Eén per led, rondboog (onder recht, boven "
              "rond), van buiten in het gat gedrukt (vier ribbeltjes klemmen). Flens van 2 met acht boutjes en een verdiept glaasje. "
              "19-10-2026: de prop loopt door als kokertje (Ø 5,2, drie klemribbeltjes) waar de WS2812D van binnen in valt, past in het "
              "geprinte dek. Voorkant op het bed, 100% infill: dan strooit het licht mooi door het hele poortje.", "print")]
        otg, dbg = (Pos(DX, DY, KAJUIT_HOOG) * c for c in y_kabel())
        v += [(otg, "otg_kabel", "#ff6f00", "OTG-kabel (route, indicatief)", "Van de USB-C in de XIAO onder het knoppenblok "
               "door (dubbele clip), langs de voorwand (2 clips) naar de schacht. Waar de Y splitst: MEET DIT.", "koop"),
              (dbg, "debug_kabel", "#7e57c2", "Debugkabel USB-A (indicatief)", "Splitst af bij de dubbele clip, gaat langs de "
               "achterwand naar een clip achter het scherm en blijft daar binnen liggen.", "koop")]
        for s_, naam, kleur, titel in binnenwerk():
            v.append((s_, naam, kleur, titel, "Binnenwerk uit het motorkastje.", "binnenwerk"))
        uit = exporteer(v, sys.argv[1], titel="Fluisterboot – bootkastje",
                        sub="Romp met de controller, dek met de ledbumper, kajuit met scherm en knoppen. Dek schuift naar "
                            "voren, kajuit naar achter. Past op een Bambu P1S.")
        pj = Path(sys.argv[1]) / "parts.json"
        meta = json.loads(pj.read_text())
        meta["bewegingen"] = BEWEGINGEN
        meta["kleursets"] = {n: s_ | {"romp_bordjes": s_.get("romp", ZWART), "kajuit_bordjes": s_.get("kajuit", WIT)}
                             for n, s_ in KLEURSETS.items()}   # bordjes in de kleur van hun deel
        meta["doorzichtig"] = {"poortjes": 0.35}
        for d in meta["delen"]:
            d["groep"] = groep(d["naam"])
            d["beweeg"] = beweeg(d["naam"])
        pj.write_text(json.dumps(meta, ensure_ascii=False))
        shutil.copy(HIER / "viewer.html", Path(sys.argv[1]) / "viewer.html")
