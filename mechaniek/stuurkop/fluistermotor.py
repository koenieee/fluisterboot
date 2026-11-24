"""Fluistermotor RTR-Tech BF33 (33 lbs, 12V, transom-montage) als build123d-model.

    ../../py fluistermotor.py

schrijft fluistermotor.step (samenstelling met benoemde delen) en
fluistermotor.stl naast dit bestand. stuur_slinger.py gebruikt de delen
hieruit met een stand (kantelen, sturen, diepte).

De beugel (klembeugel, zwenkbus, kantelhendel, dieptekraag) is nagebouwd
naar foto's van de echte motor; de rest komt nog van de Minn Kota Endura C2 55
die er het meest op leek (as Ø 1-1/8", 36"; motor Ø 3-1/4"), zonder vin.
Van de BF33 zijn geen maten bekend: alles met MEET DIT is geschat.

Assen: z = hartlijn van de onderwatermotor, de as staat verticaal op x=y=0.
+x = naar de boot: daar wijzen de neus van de motor, de helmstok en de
spiegelklem. De spiegel (transom) heeft zijn buitenkant op x = SPIEGEL_X.

Wat beweegt:
- sturen: as, motor, schroef, kop, helmstok en dieptekraag draaien om z;
- diepte: as, motor, schroef, kop en helmstok schuiven door de zwenkbus; de
  dieptekraag blijft op de zwenkbus liggen;
- kantelen: alles behalve de klembeugel draait om de kantelas KANTEL_AS
  (evenwijdig aan y); positief = kop naar de boot, motor uit het water.
"""
from math import cos, radians, sin
from pathlib import Path

from build123d import (Axis, Box, Color, Compound, Cone, Cylinder, Ellipse,
                       Part, Plane, Polygon, Pos, Rot, Sphere, Spline, Wire,
                       Circle, Rectangle, export_step, extrude,
                       fillet, loft, make_face, offset, scale)

HIER = Path(__file__).parent

AS_D = 28.8                           # gemeten 01-10-2026
AS_LENGTE = 914.0
MOTOR_D = 82.6
SCHROEF_D = 240.0                     # MKP-37 Power Prop, 2 bladen; geschat

AS_ONDER = MOTOR_D / 2                # as begint op de bovenkant van de motor
KOP_ONDER = AS_ONDER + AS_LENGTE      # 955: onderkant van de trechter onder de kop
STAART_X = -234.0
NEUS_X = 123.0

# Beugel van de BF33, alles t.o.v. de kantelpen; geschat uit de foto's van
# 30-09-2026 (geen maten bekend): MEET DIT
KANTEL_AS = (28.0, 718.0)             # (x, z) kantelpen: 28 mm van het hart van de as naar de boot
BOOG_R = 100.0                        # getande boog om de kantelpen
BEUGEL_BOVEN = KANTEL_AS[1] + 38      # bovenrand zijplaten
SPIEGEL_BOVEN = KANTEL_AS[1] - 34     # onderkant van de bak = bovenkant spiegel
SPIEGEL_X = KANTEL_AS[0] + 50         # ribbels van de vaste bek = buitenkant spiegel
SPIEGEL_DIK = 40.0                    # voorbeeld; de klem kan tot ~88
# zwart stuk (kantelstuk), gemeten 01-10-2026: rechts (+y, gezien van de
# voorkant) strak om de as, links een halve ovaal die uitloopt in de
# vastzetschroef; steun naar de rode hendel
OVAAL = (40.2, 50.2, 22.5)            # diepte (x), totale lengte (y, punt links tot rechts), hoogte (22,5 gemeten 03-10-2026; was 17,5)
BLOKJE = (10.7, 15.2, 15.1)           # schroefbus in de punt: -, breedte, hoogte (voor de hoogte van de schroef)
KNOP_AFSTAND = 18.5                   # van de punt van het ovaal tot de draaiknop (29,2 - 10,7)
KNOP = (5.7, 18.7, 32.0)              # schroefdraad Ø, knop dik, knop Ø (Ø geschat)
STEUN_B = 41.5                        # breedte van de steun naar de rode hendel (gemeten 03-10-2026)
HOUDER_H = 14.0                       # taps toelopende punten aan weerszijden van de rode hendel (houder
                                      # van de hendel): tot zo hoog boven de onderkant van de ring (gemeten 03-10-2026)
SCHROEF_H = 8.0                       # hart van de vastzetschroef boven de onderkant van de ring: proefprint
                                      # met 13 zat scheef, 5 mm lager (03-10-2026)
# rode hendel (origineel, niet te vervangen): halfrond lipje dat om een pen in
# de houder draait. Opgeklapt (om te kantelen) staat hij vlak tegen de as en
# komt hij 52,2 mm boven de onderkant van de ring (gemeten 03-10-2026).
# Draaipunt, breedte, dikte en de rusthoek zijn geschat: MEET DIT
HENDEL_OP = 52.2
HENDEL_PEN = (OVAAL[0] / 2 + 4.0, 11.0)       # draaipunt: x, hoogte boven de onderkant van de ring
HENDEL_B, HENDEL_DIK = 32.0, 3.0              # breedte (past tussen de houders), dikte van het lipje
HENDEL_RUST = 15.0                            # hoek boven de horizontaal in rust (lipje naar de boot)
HENDEL_AS = 6.5                               # opgeklapt zoveel van de as af (03-10-2026)
RICHEL = (15.0, 9.2, 7.0)             # obstakel bovenop bij de punt, tegen de as: breed (x, langs de
                                      # rand), diep (y, naar buiten), hoog (~7); kwartrond: recht aan
                                      # de kant van de as, rond aflopend naar buiten, sleufje erin
ZWENKBUS = (KANTEL_AS[1] + 60 - OVAAL[2], KANTEL_AS[1] + 60)   # ovaal, bovenkant 778
# obstakel (lipje bovenop de ring, bij de punt): iets breder en hoger dan de
# scan-omtrek (13,1 breed, 7 hoog) laat zien -- 01-10-2026 paste de kamer
# van de proefprint klem B bijna. De hoogteklem (KRAAG), de kamer in de klem
# (stuur_slinger.py) en de tandwielhoogte volgen deze maten automatisch.
OBSTAKEL_EXTRA_BREED = 2.5          # mm breder in x dan de gescande omtrek
OBSTAKEL_EXTRA_HOOG = 1.5           # mm hoger boven de ring dan de scan (7 mm)
KRAAG = (ZWENKBUS[1] + 7 + OBSTAKEL_EXTRA_HOOG, ZWENKBUS[1] + 7 + OBSTAKEL_EXTRA_HOOG + 22.6)   # klem met sterknop (hoogte gemeten), boven het obstakel


def blok(x0, y0, z0, x1, y1, z1) -> Part:
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def langs_x(p: Part) -> Part:
    """Cylinder/Cone uit build123d staan langs z; draai ze langs +x."""
    return Rot(0, 90, 0) * p


def langs_y(p: Part) -> Part:
    return Rot(90, 0, 0) * p


def zijprofiel(punten, dik) -> Part:
    """Veelhoek in het xz-vlak (punten als (x, z)), dik in y rond y=0."""
    return extrude(Plane.XZ * Polygon(*punten, align=None), dik / 2, both=True)


def as_() -> Part:
    return Pos(0, 0, (AS_ONDER + KOP_ONDER) / 2) * Cylinder(AS_D / 2, AS_LENGTE)


def motor() -> Part:
    r = MOTOR_D / 2
    neus_x0 = NEUS_X - 78
    romp = Pos((STAART_X + 8 + neus_x0) / 2, 0, 0) * langs_x(Cylinder(r, neus_x0 - STAART_X - 8))
    ring = Pos(STAART_X + 4, 0, 0) * langs_x(Cylinder(r - 4, 8))
    neus = scale(Sphere(r), (78 / r, 1, 1)) & blok(0, -r - 1, -r - 1, 79, r + 1, r + 1)
    neus = Pos(neus_x0, 0, 0) * neus
    mof = Pos(0, 0, r + 10) * Cylinder(20, 30)
    kap = zijprofiel([(0, r - 6), (0, r + 24), (70, r - 6)], 10)
    return romp + ring + neus + mof + kap


def schroef() -> Part:
    x = STAART_X - 20
    naaf = Pos(x, 0, 0) * langs_x(Cone(16, 28, 40))
    moer = Pos(x - 25, 0, 0) * langs_x(Cylinder(10, 10))
    span = SCHROEF_D / 2 - 22
    # sikkelblad: omtrek als (koorde, straal) vanaf de naaf; blad langs y, 30 graden gespoed
    omtrek = [(-26, 0), (26, 0), (40, 0.35), (34, 0.75), (12, 1.0),
              (-8, 0.9), (-26, 0.55), (-32, 0.2)]
    lijn = Spline(*[(u, 22 + v * span) for u, v in omtrek], periodic=True)
    blad = Rot(0, 0, -8) * Rot(0, 90 - 30, 0) * extrude(make_face(Wire([lijn])), 2.5, both=True)
    return naaf + moer + Pos(x, 0, 0) * blad + Pos(x, 0, 0) * Rot(180, 0, 0) * blad


def kop() -> Part:
    """Kop als druppel: dik achter (-x), smal naar de helmstok."""
    trechter = Pos(0, 0, KOP_ONDER + 30) * Cone(18, 30, 60)
    z0 = KOP_ONDER + 44
    doorsneden = [                    # x, halve breedte, halve hoogte, hart boven z0
        (-118, 10, 8, 38),
        (-108, 36, 30, 38),
        (-85, 46, 38, 38),
        (0, 48, 38, 40),
        (100, 38, 30, 44),
        (186, 26, 22, 48),
    ]
    romp = loft([Plane.YZ.offset(x) * Pos(0, z0 + zc) * Ellipse(b, h)
                 for x, b, h, zc in doorsneden])
    return trechter + romp


def helmstok() -> Part:
    """Stok met kraag, uitschuifbuis en geribbelde greep; 15 cm uitschuifbaar."""
    zs = KOP_ONDER + 44 + 48
    s = Pos(186, 0, zs) * langs_x(Pos(0, 0, 7) * Cylinder(27, 14))
    s += Pos(200, 0, zs) * langs_x(Pos(0, 0, 20) * Cylinder(17, 40))
    s += Pos(240, 0, zs) * langs_x(Pos(0, 0, 75) * Cylinder(19, 150))
    for i in range(7):
        s += Pos(262 + i * 18, 0, zs) * langs_x(Cylinder(20.5, 7))
    s += Pos(390, 0, zs) * langs_x(Pos(0, 0, 7) * Cylinder(22, 14))
    return Pos(0, 0, zs) * Rot(0, -5, 0) * Pos(0, 0, -zs) * s


def sterknop(d, dik) -> Part:
    """Sterknop langs z, onderkant op z=0, zes inkepingen; steel van 6 mm naar -z."""
    k = Pos(0, 0, dik / 2) * Cylinder(d / 2, dik)
    for i in range(6):
        a = radians(i * 60 + 30)
        k -= Pos(d * 0.56 * cos(a), d * 0.56 * sin(a), dik / 2) * Cylinder(d * 0.17, dik + 1)
    return k + Pos(0, 0, -3) * Cylinder(d * 0.22, 6)


def uw(u, w) -> Pos:
    """Plaats ten opzichte van de kantelpen (u naar de boot, w omhoog)."""
    return Pos(KANTEL_AS[0] + u, 0, KANTEL_AS[1] + w)


def dieptekraag() -> Part:
    """Blok op de koker met de grote sterknop: klemt op de as en draait mee.
    Houdt de diepte vast (de as hangt er via de koker aan)."""
    z0, z1 = KRAAG
    k = fillet(blok(-23, -20, z0, 23, 20, z1).edges().filter_by(Axis.Z), 8)
    k -= Pos(0, 0, (z0 + z1) / 2) * Cylinder(AS_D / 2 + 0.3, z1 - z0 + 2)
    k += Pos(0, -26, (z0 + z1) / 2) * Rot(90, 0, 0) * sterknop(z1 - z0 - 2, 10)
    return k


SCAN_PAD = HIER / "scan" / "zwart_profiel.json"   # uit scan_zwart.py (3D-scan 01-10-2026)
SCAN = __import__("json").loads(SCAN_PAD.read_text()) if SCAN_PAD.exists() else None
SCAN_KRIMP = 1.0                      # scan is ~1 mm per kant te dik: ring 42 breed, gemeten 40,2


def scan_vlak(naam: str, rand=0.0):
    """Omtrek uit de scan als vlak (tegen de klok in), met eventueel een rand eromheen."""
    p = SCAN[naam]
    opp = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))
    if opp < 0:
        p = p[::-1]
    vorm = make_face(Polygon(*[tuple(q) for q in p], align=None).wire())
    return offset(vorm, rand - SCAN_KRIMP)


# gladde vorm van de ring: twee cirkels met rechte raaklijnen, gepast op de scan
# (ronde kant om de as, en de punt met de schroef); straal al min SCAN_KRIMP
# Symmetrisch en op de gemeten maten (OVAAL): rond om de as, de punt recht
# eronder. De scan stond scheef (punt 2,9 mm opzij, rond 2,9 uit het midden) en
# was 2 mm te lang, waardoor de klem scheef stond en niet klemde (02-10-2026).
# Alleen de straal van de punt komt nog uit de scan.
_PUNT_R = (SCAN["glad"]["punt"][2] - SCAN_KRIMP) if SCAN and "glad" in SCAN else 12.05
GLAD = dict(rond=(0.0, 0.0, OVAAL[0] / 2), punt=(0.0, OVAAL[0] / 2 - OVAAL[1] + _PUNT_R, _PUNT_R))


def glad_vlak(rand=0.0):
    """Gladde ringvorm (convexe omhullende van twee cirkels), met eventueel een
    rand eromheen."""
    from math import cos, pi, sin
    pts = []
    for x, y, r in (GLAD["rond"], GLAD["punt"]):
        pts += [(x + (r + rand) * cos(2 * pi * i / 360), y + (r + rand) * sin(2 * pi * i / 360)) for i in range(360)]
    pts.sort()
    def kant(punten):                                   # monotone chain
        h = []
        for p in punten:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    rand_ = kant(pts)[:-1] + kant(pts[::-1])[:-1]       # tegen de klok in
    return make_face(Polygon(*rand_, align=None).wire())


def ovaal(dx, dy, z0, z1, rand=0.0) -> Part:
    """Omtrek van de ring van het zwarte stuk, van z0 tot z1; rand > 0 legt er een
    even dikke rand omheen. Met scan/zwart_profiel.json de gescande omtrek, anders
    de vorm uit de maten: rond om de as (straal dx/2), met rechte
    kanten naar een vierkant afgeknotte punt op y = dx/2 - dy, zo breed als het
    blokje waar de schroef uitkomt. rand > 0 legt er een even dikke rand omheen."""
    if SCAN:
        return Pos(0, 0, z0) * extrude(glad_vlak(rand), z1 - z0)
    from math import acos, atan2, cos, hypot, sin
    r = dx / 2
    hoeken = []
    for kant in (1, -1):                                  # rechts, dan links
        px, py = kant * BLOKJE[1] / 2, r - dy
        d, a = hypot(px, py), atan2(py, px)
        t = a + kant * acos(r / d)                        # raakpunt aan de buitenkant
        hoeken.append(((r * cos(t), r * sin(t)), (px, py)))
    (t_r, p_r), (t_l, p_l) = hoeken
    vorm = Circle(r) + Polygon(t_l, p_l, p_r, t_r, align=None)
    if vorm.area < Circle(r).area:                        # verkeerde draairichting
        vorm = Circle(r) + Polygon(t_r, p_r, p_l, t_l, align=None)
    if rand:
        vorm = offset(vorm, rand)
    return Pos(0, 0, z0) * extrude(vorm, z1 - z0)


def punt_y() -> float:
    """y van de punt van het zwarte stuk (waar de schroef uitkomt)."""
    return OVAAL[0] / 2 - OVAAL[1]


def schroef_xz() -> tuple[float, float]:
    """x en z van de vastzetschroef: in het midden (in de scan stond hij 5,5 mm
    opzij, maar op het echte stuk zit hij gecentreerd; 02-10-2026)."""
    return 0.0, ZWENKBUS[0] + SCHROEF_H


def obstakel(z1, rand=0.0, extra=0.0) -> Part:
    """Obstakel (met de binnenrand om de as) bovenop de ring, vanaf z1."""
    if SCAN:
        # alleen het lipje aan de kant van de schroef; de rand om de as die de
        # scan ook laat zien is een artefact van de scan (gebruiker, 01-10-2026)
        h = SCAN["obstakel_boven"] - SCAN["ring_boven"] + OBSTAKEL_EXTRA_HOOG
        lip = scan_vlak("obstakel", rand) & Pos(0, -21 - rand) * Rectangle(16 + 2 * rand, 18 + 2 * rand)
        vorm = Pos(0, 0, z1 - 0.5) * extrude(lip, h + 0.5 + extra)
        # breder dan de scan-omtrek: vlakke stroken aan weerszijden, net zo dik
        # als de speling eromheen (rand), zodat de kamer van de klem overal vrij
        # blijft; in y (naar buiten en naar de as) verandert niets. Elke strook
        # loopt diep ín de omtrek (e = d + 1), want aan de punt loopt de
        # scan-omtrek schuin naar binnen -- een strook die maar nét tegen de
        # breedste maat plakt laat daar een wigvormige spleet tussen omtrek en
        # strook (gemeten 9,8 mm3), en dat wordt dan een obstakelrand die door
        # de kamerwand steekt. De binnenrand verandert niets aan de vorm, die
        # zit toch binnen de omtrek.
        bb = lip.bounding_box()
        d = OBSTAKEL_EXTRA_BREED / 2 + rand
        e = d + 1.0
        for kant in (-1, 1):
            x0, x1 = ((bb.min.X - d, bb.min.X + e) if kant < 0 else (bb.max.X - e, bb.max.X + d))
            strook = Pos((x0 + x1) / 2, bb.center().Y, 0) * Rectangle(x1 - x0, bb.size.Y + 2 * rand)
            vorm += Pos(0, 0, z1 - 0.5) * extrude(strook, h + 0.5 + extra)
        return vorm
    rb, rl, rh = RICHEL
    y0 = -AS_D / 2 - 0.5
    return blok(-(rb + OBSTAKEL_EXTRA_BREED) / 2 - rand, y0 - rl - rand, z1 - 0.5,
                (rb + OBSTAKEL_EXTRA_BREED) / 2 + rand, y0 + rand,
                z1 + rh + OBSTAKEL_EXTRA_HOOG + extra)


def obstakel_hoogte() -> float:
    if SCAN:
        return SCAN["obstakel_boven"] - SCAN["ring_boven"] + OBSTAKEL_EXTRA_HOOG
    return RICHEL[2] + OBSTAKEL_EXTRA_HOOG


def zwenkbus() -> Part:
    """Kantelstuk (zwart): druppelvorm om de as met de vastzetschroef in de punt,
    bovenop bij de punt een obstakel; aan de kant van de rode hendel een schuine
    steun naar de kantelpen die half in de druppel zit. Onder de druppel is de
    as vrij. De as draait vrij door het ovaal; het stuk kantelt mee maar
    draait niet mee met sturen."""
    z0, z1 = ZWENKBUS
    kx, kz = KANTEL_AS
    dx, dy, _ = OVAAL
    b = ovaal(dx, dy, z0, z1)
    if SCAN:
        b += obstakel(z1)
    else:
        rb, rl, rh = RICHEL
        y0 = -AS_D / 2 - 0.5                             # tegen de as, naar de punt
        rond = Pos(-rb / 2, y0, z1 - 0.5) * extrude(Plane.YZ * Ellipse(rl, rh + 0.5), rb)
        b += rond & blok(-rb / 2, y0 - rl, z1 - 0.5, rb / 2, y0, z1 + rh)
        b -= blok(-4, y0 - rl - 1, z1 + 1.5, 4, y0 - rl + 4, z1 + 3.5)            # sleufje
    # schuine steun naast de as (kant van de rode hendel) naar de kantelpen; de
    # bovenkant zit in de druppel gegoten, onder de druppel is de as vrij
    steun = zijprofiel([(AS_D / 2 + 0.8, z0 + 8), (AS_D / 2 + 0.8, z0 - 8), (kx - 2, kz - 14),
                        (kx + 8, kz - 8), (kx + 8, kz + 8), (24, z0 + 8)], STEUN_B)
    # schuine overgang: de zijkanten van de steun lopen onder de ring schuin uit
    # naar de omtrek van de ring (de rode lijnen op de tekening)
    overgang = loft([Plane.XY.offset(z0 - 14) * Pos(24, 0) * Rectangle(20, STEUN_B - 8),
                     Plane.XY.offset(z0) * Pos(14, 0) * Rectangle(26, STEUN_B)])
    b += (steun & blok(-100, -100, kz - 50, 100, 100, z0)) + (steun & ovaal(dx, dy, z0 - 1, z0 + 8))
    b += overgang - Cylinder(AS_D / 2 + 0.5, 2000)
    b += Pos(kx, 0, kz) * langs_y(Cylinder(12, STEUN_B))
    # houder van de rode hendel: aan weerszijden een taps toelopende punt tegen
    # de buitenkant van de ring, tot HOUDER_H boven de onderkant (vorm geschat)
    r = dx / 2
    for y in (-1, 1):
        houder = zijprofiel([(r - 0.5, z0 - 4), (r + 14, z0 - 4), (r + 3, z0 + HOUDER_H), (r - 0.5, z0 + HOUDER_H)], 4.0)
        b += Pos(0, y * (STEUN_B / 2 - 2), 0) * houder - Cylinder(AS_D / 2 + 0.5, 2000)
    # vastzetschroef uit de punt (-y) met draaiknop
    sx, zb = schroef_xz()
    draad, dik, diam = KNOP
    py = punt_y()
    k0 = py - KNOP_AFSTAND
    b += Pos(sx, (py + k0) / 2, zb) * langs_y(Cylinder(draad / 2, KNOP_AFSTAND + 4))
    b += Pos(sx, k0 - 6, zb) * Rot(90, 0, 0) * sterknop(diam, dik)         # naaf van de knop op k0
    b -= Pos(0, 0, (kz - 22 + z1 + 20) / 2) * Cylinder(AS_D / 2 + 0.3, z1 + 20 - kz + 22)   # ook door het obstakel
    b -= Pos(kx, 0, kz) * langs_y(Cylinder(5.2, 80))
    return b


def hendel_maat() -> tuple[float, float, float, float]:
    """Draaipunt (x, z), lengte en de hoek opgeklapt (graden boven de
    horizontaal, naar de boot = 0): het puntje komt dan op HENDEL_OP,
    HENDEL_AS van de as."""
    from math import atan2, degrees, hypot
    px, pz = HENDEL_PEN[0], ZWENKBUS[0] + HENDEL_PEN[1]
    tx, tz = AS_D / 2 + HENDEL_AS + HENDEL_DIK / 2, ZWENKBUS[0] + HENDEL_OP
    return px, pz, hypot(tx - px, tz - pz), degrees(atan2(tz - pz, tx - px))


def kantelhendel(hoek=None, extra=0.0) -> Part:
    """Rode hendel: halfrond lipje om de pen in de houder; optillen (hoek
    groter) = pal uit de getande boog. hoek in graden boven de horizontaal,
    standaard de rusthoek. extra maakt hem rondom zoveel groter (voor de
    ruimte eromheen). Het haakje naar de pal (onder de pen) zit er niet in."""
    px, pz, lengte, _ = hendel_maat()
    lengte += extra
    r = HENDEL_B / 2 + extra
    vorm = Pos(lengte / 2 - r / 2, 0) * Rectangle(lengte - r, HENDEL_B) + Pos(lengte - r, 0) * Circle(r)
    vorm &= Pos(lengte / 2, 0) * Rectangle(lengte, 2 * r)
    lip = Pos(0, 0, -HENDEL_DIK / 2 - extra) * extrude(vorm, HENDEL_DIK + 2 * extra)   # plat, lengte langs x
    lip += langs_y(Cylinder(4.0 + extra, 2 * r))                       # naaf om de pen
    a = HENDEL_RUST if hoek is None else hoek
    return Pos(px, 0, pz) * Rot(0, -a, 0) * lip


def afronden(p: Part, hoeken, as_=Axis.Y) -> Part:
    """Rond de randen langs as_ af die door de hoeken (u, w) gaan, met eigen
    straal per hoek. Voor Axis.Z is de hoek (u, None): alle staande randen op u."""
    for (u, w), straal in hoeken:
        x, z = KANTEL_AS[0] + u, None if w is None else KANTEL_AS[1] + w
        randen = [e for e in p.edges().filter_by(as_)
                  if abs(e.center().X - x) < 0.5 and (z is None or abs(e.center().Z - z) < 0.5)]
        if randen:
            p = fillet(randen, straal)
    return p


# bovenkant van de wangen boven de kantelpen: 10 mm tussen de onderkant van
# het zwarte stuk en de beugel (motor recht naar beneden; gemeten 03-10-2026)
WANG_BOVEN = ZWENKBUS[0] - 10.0 - KANTEL_AS[1]


def zijplaat(t: float) -> Part:
    """Profiel van de zijplaat (alles boven de pen, de haak aan de bootkant, de
    getande boog eronder), t dik in y rond y=0."""
    r = BOOG_R
    doos = uw(28.5, -50) * Box(257, t, 176)
    hou = uw(0, 0) * langs_y(Cylinder(r, t)) + uw(28.5, 19) * Box(257, t, 38) \
        + uw(101.5, 2) * Box(111, t, 72) + uw(146.5, -14) * Box(21, t, 104)
    plaat = doos & hou
    plaat &= uw(0, WANG_BOVEN - 500) * Box(1000, t + 2, 1000)                      # bovenkant gemeten
    plaat -= uw(91, -52) * Box(90, t + 2, 36)                                     # C-opening
    for i in range(13):                                                           # tanden
        a = 186 + i * 8.5
        plaat -= uw(r * cos(radians(a)), r * sin(radians(a))) * Rot(0, -a, 0) * Box(10, t + 2, 3.5)
    return afronden(plaat, [((157, 38), 32), ((157, -66), 6), ((136, -66), 6),
                            ((136, -34), 6), ((-100, 38), 4)])


def klembeugel() -> Part:
    """Vaste klem, zoals op de foto's van de BF33: twee zijplaten met de C-vorm
    erin en een getande boog om de kantelpen, daartussen een bak (de bovenkant
    van de haak), een vaste klembek met ribbels en twee klemschroeven naast
    elkaar met sterknop. Maten t.o.v. de kantelpen, geschat uit de foto's."""
    plaat = zijplaat(5.0)
    b = Part()
    for y in (-38.5, 38.5):
        b += Pos(0, y, 0) * plaat

    # bak: bodem = bovenkant van de haak, eindwand en binnenpoot aan de bootkant
    b += uw(101.5, -30) * Box(111, 72, 8)
    b += zijplaat(72.0) & uw(146.5, -14) * Box(21, 72, 104)
    # vaste klembek met ribbels naar de spiegel
    b += uw(33, -56) * Box(26, 72, 60)
    for i in range(7):
        b += uw(48, -60) * Pos(0, -30 + i * 10, 0) * Box(4, 3, 48)
    # kantelpen
    b += uw(0, 0) * langs_y(Cylinder(5, 90))
    for y in (-42, 42):
        b += uw(0, 0) * Pos(0, y, 0) * langs_y(Cylinder(8, 3))

    x_bin = SPIEGEL_X + SPIEGEL_DIK
    for y in (-18, 18):
        z = KANTEL_AS[1] - 52
        b += Pos(x_bin + 2.5, y, z) * langs_x(Cylinder(17, 5))                  # drukschijf
        b += Pos((x_bin + 5 + KANTEL_AS[0] + 180) / 2, y, z) * langs_x(Cylinder(5, KANTEL_AS[0] + 175 - x_bin))
        b += uw(163, -52) * Pos(0, y, 0) * langs_x(Cylinder(11, 12))            # bus in de binnenpoot
        b += Pos(KANTEL_AS[0] + 182, y, z) * Rot(0, 90, 0) * sterknop(56, 18)
    return b


KLEUREN = {
    "as": Color(0.15, 0.15, 0.15), "motor": Color(0.1, 0.1, 0.1),
    "schroef": Color(0.2, 0.2, 0.2), "kop": Color(0.12, 0.12, 0.12),
    "helmstok": Color(0.25, 0.25, 0.25), "dieptekraag": Color(0.3, 0.3, 0.3),
    "zwenkbus": Color(0.28, 0.28, 0.28), "klembeugel": Color(0.2, 0.2, 0.2),
    "kantelhendel": Color(0.8, 0.1, 0.15),
}


def kantel(p: Part, graden: float) -> Part:
    kx, kz = KANTEL_AS
    return Pos(kx, 0, kz) * Rot(0, graden, 0) * Pos(-kx, 0, -kz) * p


def delen(kantelen=0.0, sturen=0.0, diepte=0.0, met_kraag=True, hendel=None) -> list[tuple[Part, str]]:
    """Alle delen in een stand. diepte < 0 = motor dieper, kop zakt naar de kraag."""
    as_deel = Pos(0, 0, diepte) * Rot(0, 0, sturen)
    uit = [(as_deel * f(), n) for f, n in
           ((as_, "as"), (motor, "motor"), (schroef, "schroef"), (kop, "kop"), (helmstok, "helmstok"))]
    if met_kraag:
        uit.append((Rot(0, 0, sturen) * dieptekraag(), "dieptekraag"))
    uit.append((zwenkbus(), "zwenkbus"))
    uit.append((kantelhendel(hendel), "kantelhendel"))
    uit = [(kantel(p, kantelen), n) for p, n in uit]
    uit.append((klembeugel(), "klembeugel"))
    return uit


def samenstelling(onderdelen) -> Compound:
    for p, naam in onderdelen:
        p.label, p.color = naam, KLEUREN.get(naam, Color(0.5, 0.5, 0.5))
    return Compound(label="fluistermotor", children=[p for p, _ in onderdelen])


if __name__ == "__main__":
    c = samenstelling(delen())
    export_step(c, HIER / "step" / "fluistermotor.step")
    print(f"vrije as boven de dieptekraag: z {KRAAG[1]:.0f} .. {KOP_ONDER:.0f}")
