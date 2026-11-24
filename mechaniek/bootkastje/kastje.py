"""Bovenste verdieping van het motorkastje: carrier, relais, EE04 en e-paper.

    ../../py kastje.py

controleert alleen op botsingen; de printbestanden maakt motorkastje.py.

Opbouw, coordinaten = die van de carrier (onderdelen.py), z=0 = binnenkant bodem:
- bak: carrier op pootjes, relais en twee XL4015-omvormers (servo, logica) op
  paaltjes. De AQMH is vervangen door de servo; de servokabel gaat via de
  tussenvloer naar de motorwartel. In motorkastje.py wordt de bodem van deze
  bak de tussenvloer;
- deksel: EE04 hangt er met de componenten naar boven in klemmen onder, het
  scherm ligt rechts ernaast in een kamer achter het venster. De flex loopt
  zonder knik naar J2. Links van de EE04 is ruimte voor een USB-C-stekker; de
  knoppen en de schuif worden via een blok in de linkerwand bediend;
- geen schroeven: in motorkastje.py schuiven bak en deksel met zwaluwstaarten op elkaar.
"""
import sys
from pathlib import Path

from build123d import (Axis, Compound, Cylinder, GeomType, Part, Pos, Rot,
                       chamfer, fillet)

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
import onderdelen as o  # noqa: E402
from onderdelen import blok  # noqa: E402

WAND = 2.0
BODEM = 2.0
PLAAT = 5.0        # dekselplaat; het glas ligt er 1.2 in verzonken; 5 dik voor de ledsleuven (motorkastje.py)
SPEL = 0.3

# binnenmaten
X0, X1_MC = -13.0, 142.0                     # binnenmaat: voetafdruk van de motorcontroller, links 12 langer voor de USB-kabel
X1 = X1_MC + 12.0                            # 13-10-2026: kajuit 12 langer naar voren (USB-kabel en scherm verder van de EE04)
Y0, Y1 = -44.0, 58.0

# carrier en relais
POOT = 3.0                                  # carrier ligt hierop
Z_MODULE = POOT + o.CARRIER_T + o.STAPEL    # onderkant PCA en level shifter
# gaatjesprint (zelf gesoldeerd, 13-10-2026) i.p.v. de geprinte carrier: 70.3 x 50.1, met onderdelen 20 hoog,
# vier hoekgaten 0.8 uit de rand (gemeten 13-10-2026), Ø 2.2 volgens de STEP van het bord (Universal_board_50x70mm,
# 50 x 70, gaten 2.0 uit de rand: hart op hart 46 x 66), dus hart op 0.8 + 1.1 = 1.9. Eén onderdeel steekt
# 18.2 uit, aan de relaiskant of aan de achterkant (nog niet bekend): aan beide kanten blijft PERF_VRIJ vrij.
PERF = (70.3, 50.1, 1.6, 20.0)              # l, b, printdikte, totale hoogte
PERF_POS = (6.0, 4.0)                       # linksonder; links tot X0 is 19 vrij
PERF_GAT = 1.9
PERF_GAT_D = 2.2
PERF_VRIJ = 18.2
PERF_PAAL = 4.0                             # soldeerpunten eronder vrij
# relais (13-10-2026): print 43 x 17, 18 hoog, geen schroefgaten: klikt in een houder met lipjes
RELAIS = (43.0, 17.0, 18.0, 1.6)            # l, b, h, printdikte
# een kwartslag gedraaid (13-10-2026): de header wijst naar de achterwand (y = Y1), de schroefklem naar
# het midden; voor de klem een rond gat door de vloer, de draden gaan omlaag naar de motorcontroller
# 15-10-2026: 8 naar het midden; de header zat onder de dekrand van de boot (band van naad 2 tot y = 50)
RELAIS_POS = (100.0, Y1 - 2.0 - 43.0 - 8.0)  # linksonder van de voetafdruk (17 in x, 43 in y)
RELAIS_VOET = (17.0, 43.0)
RELAIS_GAT = ((RELAIS_POS[0] + 8.5, RELAIS_POS[1] - 7.5), 10.0)    # (x, y), diameter
RELAIS_RIB = 7.0                            # ribbels onder de print: soldeerpunten vrij (13-10-2026: 4.0 -> 5.5, pinnen raakten; 14-10-2026: -> 7.0, past beter)
RELAIS_LIP = (1.2, 0.6)                     # lip over de print: zoveel erover, zo dik aan de punt (was 0.8 en spits)
RELAIS_KLEM_X = (8.5, 13.5)                 # klemmetjes alleen tussen de header en het relaishuis (lokaal x)
RELAIS_KOP_B = 5.0                          # klemmetjes aan de korte kanten: zo breed, midden op de print (tussen de leds)
RELAIS_KLEM_RAND = 1.0                      # print vrij voorbij de schroefklem (MEET DIT: rand print tot klem)
# twee XL4015 (servo 6,0 V en logica 5,1 V) op paaltjes, voor de print langs, ver uit elkaar zodat
# de klemmen bereikbaar zijn (13-10-2026: ~29 mm tussen de printjes)
XL_PAAL = 4.0
XL_POS = {"XL4015 servo": (X0 + 1.0, -36.5), "XL4015 logica": (X1 - 1.0 - o.XL_L, -36.5)}

# deksel en EE04
Z_DEKSEL = 29.5                             # onderkant dekselplaat
Z_NAAD = 20.5                               # naad tussen bak en deksel
# USB-C-stekker met kabel, gemeten 13-10-2026: van de verre rand van de EE04 tot waar de kabel omlaag
# kan buigen 70, dus 70 - EE04_L = 28.8 voorbij de print; plus 1 speling
STEKKER = 70.0 - o.EE04_L + 1.0 - o.USB_UIT
EE_X, EE_Y = X0 + o.USB_UIT + STEKKER, -34.0  # linksonder EE04
KNOP_BLOK = EE_X - 3.2                      # binnenkant van het blok voor knoppen en schuif
SCHUIF_SLAG = 2.0                           # slag van SW1 (geschat)
Z_EE = Z_DEKSEL - 6.4                       # onderkant EE04, USB-C net vrij van de plaat
EE_KLEM_Y = (56.0, 25.0, 68.0)              # extra zijklemmen (y op de EE04): links, rechts, rechts
FLEX_GAT = 11.6                             # EE04-rand tot glas, gemeten 13-10-2026
SCHERM_X = EE_X + o.EE04_L + FLEX_GAT + o.GL / 2
SCHERM_Y = EE_Y + 49.91                     # midden J2
Z_GLAS = Z_DEKSEL + 0.2
# klemraampje onder het glas (14-10-2026: zonder schuimtape zat het glas los en schoof het raampje eruit):
# veertongetjes in het raampje drukken het glas tegen het venster, een kliktongetje valt in een kuiltje in de
# dekselplaat en aan het eind houdt een aanslag het tegen
RAAM_SPEL = 0.3                             # tussen raampje en glas: zoveel ruimte om eronder te schuiven
RAAM_T, RAAM_OVER, RAAM_RAND = 1.5, 2.5, 3.0   # dikte, stuk onder het glas, rand buiten het glas
RAAM_HAAK_X = (-25.0, 25.0)                 # haakjes langs de lange kanten, t.o.v. het midden van het scherm
TONG_L, TONG_B, TONG_SLEUF = 12.0, 1.6, 0.5  # veertongetjes: lengte, breedte, sleufje eromheen
TONG_VOOR = 0.4                             # zoveel drukt een tongetje het glas omhoog (voorspanning)
TONG_X = (-20.0, 12.0)                      # wortel van de glastongetjes, t.o.v. het midden van het scherm
KLIK_X, KLIK_H = -4.0, 0.4                  # wortel van het kliktongetje (buitenrand), hoogte van het nokje



def perf_gaten():
    """Gaten van de gaatjesprint in kastje-coördinaten."""
    l_, b_ = PERF[:2]
    x0, y0 = PERF_POS
    return [(x0 + x, y0 + y) for x in (PERF_GAT, l_ - PERF_GAT) for y in (PERF_GAT, b_ - PERF_GAT)]


def perfbord() -> Part:
    """Gaatjesprint met een omhullende voor de onderdelen (PCA, level shifter, headers): MEET DIT."""
    l_, b_, t, h = PERF
    p = o.benoem(blok(0, 0, 0, l_, b_, t), "gaatjesprint", "#c8a165")
    for x, y in [(PERF_GAT, PERF_GAT), (l_ - PERF_GAT, PERF_GAT), (PERF_GAT, b_ - PERF_GAT), (l_ - PERF_GAT, b_ - PERF_GAT)]:
        p -= Pos(x, y, t / 2) * Cylinder(PERF_GAT_D / 2, t + 1)
    p += blok(5, 5, t, l_ - 5, b_ - 5, h)
    return p


def relais_plaats():
    """Lokaal (x langs de print, header aan x = 0) naar het kastje: header naar Y1, klem naar het midden."""
    return Pos(RELAIS_POS[0], RELAIS_POS[1] + RELAIS_VOET[1], 0) * Rot(0, 0, -90)


def relais_model() -> Part:
    """Indeling uit 1-channel-relay-module (STEP, SRD-05VDC): 3p-header (IN, GND, VCC, pinnen rechtop)
    en twee leds aan x = 0 naar de gaatjesprint, dan het relais, aan het andere eind de schroefklem."""
    l_, b_, h, t = RELAIS
    r = blok(0, 0, 0, l_, b_, t)                                             # print
    r += blok(l_ - 7.5 - RELAIS_KLEM_RAND, 1.5, t, l_ - RELAIS_KLEM_RAND, b_ - 1.5, 11.5)   # schroefklem 3p
    r += blok(l_ - 28.5, 1, t, l_ - 8.5, b_ - 1, h)                          # relais
    r += o.header(3, l_ - 36.5, b_ / 2, t, Axis.Y, boven=6.0, onder=1.4)
    for y in (3, b_ - 3):                                                    # leds
        r += Pos(l_ - 40.5, y, t + 2.7) * Cylinder(1.5, 5.4)
    return r


def relais_houder(rib=RELAIS_RIB) -> Part:
    """Klikhouder: ribbels onder de print, per lange kant een veerwandje met een lip over de print
    (schuin aan de bovenkant, klikt erover) tussen de header en het relaishuis, en aanslagen aan de korte kanten
    met elk een smal klemmetje in het midden. rib = 0: zonder ribbels, de print ligt op de vloer (bootkastje)."""
    l_, b_, h, t = RELAIS
    x0, y0 = 0.0, 0.0
    z1 = rib + t
    hd = Part()
    for y in ((y0 + 3, y0 + b_ - 3) if rib > 0 else ()):
        hd += blok(x0 + 2, y - 1, 0, x0 + l_ - 2, y + 1, rib)
    ka, kb = RELAIS_KLEM_X
    for kant, y in ((-1, y0 - SPEL), (1, y0 + b_ + SPEL)):
        ys = sorted((y, y + kant * 1.6))
        lo, ld = RELAIS_LIP
        hd += blok(ka, ys[0], 0, kb, ys[1], z1 + 2.2)
        lip = [(y, z1 + 0.1), (y - kant * lo, z1 + 0.1), (y - kant * lo, z1 + 0.1 + ld), (y, z1 + 2.2)]
        hd += _prisma_y(lip, ka, kb)
    # korte kanten: aanslag met in het midden een smal klemmetje. Aan de klemkant ligt de lip alleen op
    # de strook print voorbij de schroefklem.
    for x, kant, lo in ((x0 - SPEL, -1, RELAIS_LIP[0]), (x0 + l_ + SPEL, 1, min(RELAIS_LIP[0], RELAIS_KLEM_RAND - 0.2))):
        xs = sorted((x, x + kant * 1.6))
        hd += blok(xs[0], y0 + 4, 0, xs[1], y0 + b_ - 4, z1 + 1.0)
        ya, yb = y0 + (b_ - RELAIS_KOP_B) / 2, y0 + (b_ + RELAIS_KOP_B) / 2
        ld = RELAIS_LIP[1]
        hd += blok(xs[0], ya, 0, xs[1], yb, z1 + 2.2)
        lip = [(x, z1 + 0.1), (x - kant * lo, z1 + 0.1), (x - kant * lo, z1 + 0.1 + ld), (x, z1 + 2.2)]
        hd += _prisma_x(lip, ya, yb)
    return relais_plaats() * hd


def _prisma_y(punten, x0, x1) -> Part:
    """Profiel in het YZ-vlak, uitgetrokken van x0 tot x1."""
    from build123d import Plane, Polygon, extrude
    p = extrude(Plane.YZ * Polygon(*punten, align=None), x1 - x0)
    return Pos(x0 - p.bounding_box().min.X, 0, 0) * p


def _prisma_x(punten, y0, y1) -> Part:
    """Profiel in het XZ-vlak, uitgetrokken van y0 tot y1."""
    from build123d import Plane, Polygon, extrude
    p = extrude(Plane.XZ * Polygon(*punten, align=None), y1 - y0)
    bb = p.bounding_box()
    return Pos(0, y0 - bb.min.Y, 0) * p


def paal(x, y, z0, z1, d=7.0, gat=2.5) -> Part:
    """Paaltje Ø d met een gat voor een zelftapper."""
    p = Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, z1 - z0)
    return p - Pos(x, y, z1 - 4) * Cylinder(gat / 2, 8.2)


def buitenkant(z0, z1) -> Part:
    """Buitenvorm van het kastje van z0 tot z1, met afgeronde staande hoeken."""
    b = blok(X0 - WAND, Y0 - WAND, z0, X1 + WAND, Y1 + WAND, z1)
    return fillet(b.edges().filter_by(Axis.Z), 3)


def bak() -> Part:
    """De bak met gaatjesprint, relais en XL4015's op klikpaaltjes (bouwsteen voor het dek)."""
    b = buitenkant(-BODEM, Z_NAAD) - blok(X0, Y0, 0, X1, Y1, Z_NAAD + 1)
    # gaatjesprint en omvormers op klikpaaltjes (14-10-2026, waren M2 en M3 zelftappend), relais in zijn klikhouder
    for x, y in perf_gaten():
        b += o.klikpaal(x, y, 0, PERF_PAAL, 5.0, PERF_GAT_D, PERF[2])
    b += relais_houder()
    for x0, y0 in XL_POS.values():
        for x, y in o.XL_GATEN:
            b += o.klikpaal(x0 + x, y0 + y, 0, XL_PAAL, 6.0, 3.0, o.XL_T)
    return b


def ee04_positie():
    """Plaats van het EE04 onder het dak."""
    return Pos(EE_X, EE_Y, Z_EE)


def deksel() -> Part:
    """Het deksel met venster, EE04-klemmen, knopgaten en klemraam: de basis van de kajuit."""
    top = Z_DEKSEL + PLAAT
    d = buitenkant(Z_NAAD, top) - blok(X0, Y0, Z_NAAD - 1, X1, Y1, Z_DEKSEL)
    # venster op het zichtbare vlak, met een schuine rand
    ax1 = SCHERM_X + o.GL / 2 - o.ACTIEF_RAND
    ax0 = ax1 - o.ACTIEF_L
    vx0, vx1 = ax0 - 0.5, ax1 + 0.5
    vy0, vy1 = SCHERM_Y - o.ACTIEF_B / 2 - 0.5, SCHERM_Y + o.ACTIEF_B / 2 + 0.5
    venster = blok(vx0, vy0, Z_DEKSEL, vx1, vy1, top + 1)
    d -= venster
    d = chamfer(d.edges().filter_by(GeomType.LINE).filter_by_position(Axis.Z, top - 0.01, top + 0.01)
                .filter_by(lambda e: vx0 - 0.1 <= e.center().X <= vx1 + 0.1
                           and vy0 - 0.1 <= e.center().Y <= vy1 + 0.1), 2.5)
    # kamer voor het glas
    gx0, gx1 = SCHERM_X - o.GL / 2 - 0.2, SCHERM_X + o.GL / 2 + 0.2
    gy0, gy1 = SCHERM_Y - o.GB / 2 - 0.2, SCHERM_Y + o.GB / 2 + 0.2
    d -= blok(gx0, gy0, Z_DEKSEL - 0.1, gx1, gy1, Z_DEKSEL + 1.2)
    # J3 (accustekker, 7.1 hoog) steekt 0.7 mm in de dekselplaat: kuiltje
    d -= blok(EE_X + 24.3 - 0.5, EE_Y + 69.57 - 0.5, Z_DEKSEL - 0.1, EE_X + 32.21 + 0.5, EE_Y + 77.17 + 0.5,
              Z_EE + 7.1 + 0.3)
    # USB-C-stekker in de XIAO: kuiltje erboven in de dekselplaat, over de hele STEKKER-ruimte (MEET DIT)
    yu = EE_Y + o.EE04_USB_Y
    d -= blok(X0 + 0.5, yu - 6.5, Z_DEKSEL - 0.1, EE_X - o.USB_UIT + 0.5, yu + 6.5, Z_DEKSEL + 1.5)
    # haakjes voor het klemraampje
    d += raam_haken()
    d -= klik_kuil()
    # ruimte voor de flex onder de glasrand, richting J2
    d -= blok(EE_X + o.EE04_L - 9, SCHERM_Y - o.FPC_B / 2 - 1, Z_DEKSEL - 0.1,
              gx0 + 4, SCHERM_Y + o.FPC_B / 2 + 1, Z_DEKSEL + 0.6)
    # EE04: vier hoekklemmen met een haakje onder de print
    ex0, ex1 = EE_X - SPEL, EE_X + o.EE04_L + SPEL
    ey0, ey1 = EE_Y - SPEL, EE_Y + o.EE04_B + SPEL
    zo = Z_EE - 1.2
    for x, sx in ((ex0, -1), (ex1, 1)):
        for y, sy in ((ey0, -1), (ey1, 1)):
            wx = sorted((x, x + sx * 1.6))
            wy = sorted((y - sy * 5, y + sy * 1.6))
            d += blok(wx[0], wy[0], zo, wx[1], wy[1], Z_DEKSEL)
            d += blok(min(x, x - sx * 0.8), wy[0], zo, max(x, x - sx * 0.8), wy[1], Z_EE)
    # extra klemmen halverwege de lange zijden (13-10-2026), tussen wat over de rand steekt: links tussen de
    # knoppen en de USB-C, rechts naast J1 en boven de flex van J2
    for x, sx, y in ((ex0, -1, EE_KLEM_Y[0]), (ex1, 1, EE_KLEM_Y[1]), (ex1, 1, EE_KLEM_Y[2])):
        wx = sorted((x, x + sx * 1.6))
        d += blok(wx[0], EE_Y + y - 3, zo, wx[1], EE_Y + y + 3, Z_DEKSEL)
        d += blok(min(x, x - sx * 0.8), EE_Y + y - 3, zo, max(x, x - sx * 0.8), EE_Y + y + 3, Z_EE)
    # bedieningskant: een blok van de linkerwand tot vlak voor de EE04, met
    # een boring per knopje en een kanaal voor de schuif. De USB-C krijgt de
    # dongle in een schacht (motorkastje.py).
    zk = Z_EE + o.EE04_T + o.KNOP_Z
    ys = EE_Y + o.EE04_SCHUIF_Y
    d += blok(X0 - 0.1, ys - 7, zk - 4, KNOP_BLOK, EE_Y + max(o.EE04_KNOPPEN_Y) + 5, Z_DEKSEL + 0.1)
    for y in o.EE04_KNOPPEN_Y:
        d -= Pos((X0 - WAND + KNOP_BLOK) / 2, EE_Y + y, zk) * Rot(0, 90, 0) * Cylinder(1.8, KNOP_BLOK - X0 + WAND + 1)
    kw, kh = SCHUIFJE_B + SCHUIF_SLAG + 0.6, SCHUIFJE_H + 0.6
    d -= blok(X0 - WAND - 1, ys - kw / 2, zk - kh / 2, KNOP_BLOK + 0.1, ys + kw / 2, zk + kh / 2)
    d -= blok(X0 - WAND - 1, ys - 6, zk - 3, X0 - WAND + 1, ys + 6, zk + 3)  # nagelkuil
    return d


def _raam_maat():
    z1 = Z_GLAS - RAAM_SPEL                 # bovenkant raampje, 0.1 onder de dekselplaat
    x0, x1 = SCHERM_X - o.GL / 2, SCHERM_X + o.GL / 2 + RAAM_RAND
    y0, y1 = SCHERM_Y - o.GB / 2 - RAAM_RAND, SCHERM_Y + o.GB / 2 + RAAM_RAND
    return x0, x1, y0, y1, z1 - RAAM_T, z1


def _tong(xw, ya, yb, z1, nok, sleuf_kant):
    """Tongetje van xw tot xw + TONG_L tussen ya en yb, met een sleufje aan de kant sleuf_kant (+1/-1 in y)
    en aan het vrije eind; nok = profiel (x, dz) bovenop het vrije eind. Geeft (sleuven, nokje)."""
    ys = sorted((ya, yb))
    yr = ys[1] if sleuf_kant > 0 else ys[0]
    sl = blok(xw, min(yr, yr + sleuf_kant * TONG_SLEUF), z1 - RAAM_T - 1,
              xw + TONG_L + TONG_SLEUF, max(yr, yr + sleuf_kant * TONG_SLEUF), z1 + 1)
    sl += blok(xw + TONG_L, ys[0], z1 - RAAM_T - 1, xw + TONG_L + TONG_SLEUF, ys[1], z1 + 1)
    n = _prisma_x([(xw + TONG_L + x, z1 + dz) for x, dz in nok], ys[0], ys[1])
    return sl, n


def _klik_plek():
    """Waar het nokje van het kliktongetje zit (x0, x1, y-stroken): ook het kuiltje in de dekselplaat."""
    x0, x1, y0, y1, z0, z1 = _raam_maat()
    xw = SCHERM_X + KLIK_X
    return xw + TONG_L - 3.2, xw + TONG_L - 0.2, [(y0, y0 + TONG_B), (y1 - TONG_B, y1)]


def klemraam() -> Part:
    """U-vormig raampje onder het glas, open aan de kant van de flex; schuift onder vier haakjes, van de
    flexkant in. Per lange kant twee veertongetjes onder het glas (nokje drukt het TONG_VOOR omhoog) en aan de
    buitenrand een kliktongetje: het nokje veert langs de dekselplaat en valt aan het eind in een kuiltje.
    Losmaken: het kliktongetje van onder omlaag drukken. Plat printen, nokjes boven."""
    x0, x1, y0, y1, z0, z1 = _raam_maat()
    r = blok(x0, y0, z0, x1, y1, z1)
    r -= blok(x0 - 1, SCHERM_Y - o.GB / 2 + RAAM_OVER, z0 - 1,
              SCHERM_X + o.GL / 2 - RAAM_OVER, SCHERM_Y + o.GB / 2 - RAAM_OVER, z1 + 1)
    h = RAAM_SPEL + TONG_VOOR                                # nokje tot in het glas
    glas_nok = [(-3.0, 0), (-1.8, h), (-1.2, h), (0, 0)]
    klik_nok = [(-3.0, 0), (-2.4, KLIK_H), (-1.8, KLIK_H), (-0.2, 0)]   # steil naar achter: houdt, flauw naar voor
    nokken = Part()
    for s_ in (-1, 1):
        ge = SCHERM_Y + s_ * o.GB / 2                        # rand van het glas
        for dx in TONG_X:                                    # onder het glas, aan de binnenrand
            sl, n = _tong(SCHERM_X + dx, ge - s_ * (RAAM_OVER - TONG_B), ge - s_ * RAAM_OVER, z1, glas_nok, s_)
            r -= sl
            nokken += n
        yo = SCHERM_Y + s_ * (o.GB / 2 + RAAM_RAND)          # buitenrand
        sl, n = _tong(SCHERM_X + KLIK_X, yo, yo - s_ * TONG_B, z1, klik_nok, -s_)
        r -= sl
        nokken += n
    return r + nokken


def raam_haken() -> Part:
    """Vier haakjes van de dekselplaat omlaag, met een lipje onder het raampje (zoals bij de EE04), en een
    aanslag aan het dichte eind."""
    x0, x1, y0, y1, z0, z1 = _raam_maat()
    h = Part()
    for dx in RAAM_HAAK_X:
        x = SCHERM_X + dx
        for y, s_ in ((y0 - SPEL, -1), (y1 + SPEL, 1)):
            wy = sorted((y, y + s_ * 1.6))
            h += blok(x - 3, wy[0], z0 - 1.0, x + 3, wy[1], Z_DEKSEL + 0.01)
            h += blok(x - 3, min(y, y - s_ * 0.8), z0 - 1.0, x + 3, max(y, y - s_ * 0.8), z0)
    h += blok(x1 + SPEL, y0, z0, x1 + SPEL + 1.6, y1, Z_DEKSEL + 0.01)
    return h


def klik_kuil() -> Part:
    """Kuiltjes in de onderkant van de dekselplaat voor de nokjes van de kliktongetjes."""
    xa, xb, stroken = _klik_plek()
    return sum((blok(xa - 0.3, ya - 0.3, Z_DEKSEL - 0.1, xb + 0.3, yb + 0.3, Z_DEKSEL + KLIK_H + 0.3)
                for ya, yb in stroken), Part())


def knopje() -> Part:
    """Drukknopje door het blok: flens binnen (vangt het), steel 1.5 mm naar buiten, neus tot tegen de knop."""
    lengte = KNOP_BLOK - X0 + WAND + 1.5
    flens = Pos(0, 0, 0.4) * Cylinder(2.5, 0.8)
    neus = Pos(0, 0, -KNOP_NEUS / 2) * Cylinder(1.2, KNOP_NEUS)
    steel = Pos(0, 0, 0.8 + lengte / 2) * Cylinder(1.6, lengte)
    k = flens + neus + steel
    return fillet(k.edges().filter_by(GeomType.CIRCLE).group_by(Axis.Z)[-1], 0.6)


SCHUIFJE_B, SCHUIFJE_H = 3.0, 2.2
# 14-10-2026: de neus kwam 1.1 voor de knop te staan (knopjes los); nu drukt hij er KNOP_KLEM in
KNOP_KLEM = 0.2
KNOP_NEUS = (EE_X - o.KNOP_UIT + KNOP_KLEM) - (KNOP_BLOK + 0.8)


def schuifje() -> Part:
    """Verlengstuk voor SW1: staafje door het kanaal, vork om de schuifknop.

    Oorsprong in het hart van de schuifknop, staaf naar -x. De vork is breder
    dan het kanaal, dus het ligt vast zodra de EE04 erin zit. Het knopje van SW1 (GrabCAD) steekt
    SCHUIF_UIT uit de printrand, 1.5 x 1.5; het huisje begint bij de printrand. 14-10-2026: de vork hield
    0.3 voor het knopje op en viel er dus niet overheen; nu loopt hij door tot 0.3 voor het huisje."""
    x0 = KNOP_BLOK - EE_X                 # binnenkant van het blok, t.o.v. de printrand
    vork = blok(x0, -4.5, -SCHUIFJE_H / 2, -0.3, 4.5, SCHUIFJE_H / 2)
    vork -= blok(-o.SCHUIF_UIT - 0.3, -0.9, -2, 0, 0.9, 2)
    staaf = blok(X0 - WAND - 1.5 - EE_X, -SCHUIFJE_B / 2, -SCHUIFJE_H / 2, x0, SCHUIFJE_B / 2, SCHUIFJE_H / 2)
    return vork + staaf


# 17-10-2026: het schuifje nam SW1 niet mee. Het staafje is 28 mm vrij tussen de vork en de wand: met de
# nagel aan het uiteinde draait het om de knop (de vork heeft 0.3 ruimte tegen het blok) en buigt het door,
# en na 2.6 zijdelings staat het tegen de kanaalwand terwijl SW1 2.1 nodig heeft. Een dopje van buiten op het
# staafje, plat in de nagelkuil: vork en dop klemmen samen de wand, zodat beide uiteinden niet kunnen draaien
# (4x stijver dan een uiteinde los). Past op het al geprinte schuifje, de kajuit blijft zoals hij is.
DOP_B, DOP_H = 9.0, 5.2           # nagelkuil 12 x 6; het staafje gaat 1.3 opzij
DOP_SPEL = 0.05                   # tussen dop en kuilvloer als het staafje tot de bodem in de dop zit
DOP_BODEM = 0.6


def schuifdop() -> Part:
    """Dopje op het uiteinde van het schuifje, zelfde oorsprong als schuifje(). Blind gat (klemt, druppel
    secondelijm), aan de buitenkant twee groefjes voor de nagel. Print met de buitenkant op het bed."""
    vloer = X0 - WAND + 1 - EE_X                    # bodem van de nagelkuil, t.o.v. de printrand
    eind = X0 - WAND - 1.5 - EE_X                   # uiteinde van het staafje
    x1 = vloer - DOP_SPEL
    x0 = eind - DOP_BODEM
    d = blok(x0, -DOP_B / 2, -DOP_H / 2, x1, DOP_B / 2, DOP_H / 2)
    d -= blok(eind, -SCHUIFJE_B / 2 - 0.05, -SCHUIFJE_H / 2 - 0.05, x1 + 1, SCHUIFJE_B / 2 + 0.05, SCHUIFJE_H / 2 + 0.05)
    for y in (-3.0, 3.0):
        d -= blok(x0 - 1, y - 0.4, -DOP_H, x0 + 0.5, y + 0.4, DOP_H)
    return d


def knopjes_op_plek():
    """De drie knopjes op hun plek boven de knoppen van het EE04."""
    zk = Z_EE + o.EE04_T + o.KNOP_Z
    # flens tegen het blok, neus op 0.2 van de knop
    x_flens = KNOP_BLOK + 0.8
    return [o.benoem(Pos(x_flens, EE_Y + y, zk) * Rot(0, -90, 0) * knopje(), f"knopje {i + 1}", "lightgray")
            for i, y in enumerate(o.EE04_KNOPPEN_Y)]


def schuifje_op_plek():
    """Het schuifje op de aan/uit-schuif van het EE04."""
    zk = Z_EE + o.EE04_T + o.KNOP_Z
    return o.benoem(Pos(EE_X, EE_Y + o.EE04_SCHUIF_Y, zk) * schuifje(), "schuifje", "lightgray")


def schuifdop_op_plek():
    """De dop van het schuifje, op zijn plek."""
    zk = Z_EE + o.EE04_T + o.KNOP_Z
    return o.benoem(Pos(EE_X, EE_Y + o.EE04_SCHUIF_Y, zk) * schuifdop(), "schuifdop", "lightgray")


def samenstelling() -> Compound:
    """Alles van het kastje als benoemde samenstelling (bak, deksel, koopdelen)."""
    delen = [
        o.benoem(bak(), "bak", "lightgray"),
        o.benoem(deksel(), "deksel", "lightgray"),
        o.benoem(Pos(*PERF_POS, PERF_PAAL) * perfbord(), "Gaatjesprint", "#c8a165"),
        o.benoem(Pos(0, 0, RELAIS_RIB) * relais_plaats() * relais_model(), "Relais 43x17", "#1565c0"),
        ee04_positie() * o.ee04(),
        Pos(SCHERM_X, SCHERM_Y, Z_GLAS) * o.epaper(),
        o.benoem(klemraam(), "klemraampje", "lightgray"),
        *knopjes_op_plek(),
        schuifje_op_plek(),
        *[o.benoem(Pos(x, y, XL_PAAL) * o.xl4015(), naam, "blue") for naam, (x, y) in XL_POS.items()],
    ]
    return Compound(label="Fluisterboot kastje", children=delen)


def botsingen(c: Compound):
    """Geeft (a, b, volume) voor elk paar onderdelen dat elkaar raakt."""
    platte = []
    for d in c.children:
        for s in d.solids():
            platte.append((d.label, s))
    uit = []
    for i, (na, a) in enumerate(platte):
        for nb, b in platte[i + 1:]:
            if na == nb or not a.bounding_box().overlaps(b.bounding_box()):
                continue
            x = a.intersect(b)
            v = sum(s.volume for s in x.solids()) if x else 0
            if v > 0.01:
                uit.append((na, nb, round(v, 2)))
    return uit


if __name__ == "__main__":
    # Dit is nu een bouwsteen van motorkastje.py (verdieping 2 en het deksel). De losse
    # bestanden van het oude kastje staan in de git-geschiedenis (vóór 23-11-2026).
    c = samenstelling()
    for b in botsingen(c):
        print("botsing", *b)
    print("gebruik motorkastje.py om de printbestanden te maken")
