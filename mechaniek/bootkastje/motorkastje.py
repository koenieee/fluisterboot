"""Bouwstenen voor boot.py, als een kastje in drie verdiepingen die op elkaar schuiven.

    ../../py motorkastje.py   # controleert alleen de bouwstenen

boot.py gebruikt hieruit de zwaluwstaarten, het klikslot, de dongleschacht met de slede,
de stekkeropeningen en het deksel (de kajuit); de printbestanden maakt boot.py.

Coordinaten: x en y zijn die van kastje.py; z = 0 is de onderkant.
- 1 onder: dichte bak met de controller op paaltjes, links twee XT60s en een LD16 (alle
  kabels), ventilatie hoog met schuine lamellen (geen afdakjes), rubber voetjes;
- 2 midden: de bak uit kastje.py (gaatjesprint, relais, twee XL4015) met een dikke vloer;
- 3 deksel: het deksel uit kastje.py (e-paper, EE04, knoppen) met de dongleschacht;
- de verdiepingen schuiven naar rechts van elkaar af: zwaluwstaarten langs de lange
  wanden, de groef is rechts dicht (aanslag bij het inschuiven van rechts naar links);
  aan het eind klikt een veertje met een nok in het venster van een lip (voorwand,
  links). Loslaten: nok induwen en naar rechts schuiven;
- hengsel: één klapbeugel op twee oren van het deksel; ingeklapt ligt hij plat;
- dongle: de 8BitDo-ontvanger in een slede, rechtsvoor in het deksel; hij schuift in de
  USB-A-bus van een korte OTG-kabel (haakse USB-C in de XIAO). Knop bovenop; de slede klemt
  op het eind met ribbeltjes.
"""
import sys
from pathlib import Path

from build123d import (Axis, Cylinder, FontStyle, Part, Plane, Polygon, Pos, Rot, Text,
                       extrude, fillet)

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
import kastje as k  # noqa: E402
import onderdelen as o  # noqa: E402
from onderdelen import blok  # noqa: E402

WAND = 2.5                       # verdieping 1
BODEM = 2.5
SPEL = 0.3

# buitenmaat = die van kastje.py, voor alle verdiepingen gelijk
BX0, BX1 = k.X0 - k.WAND, k.X1 + k.WAND
BY0, BY1 = k.Y0 - k.WAND, k.Y1 + k.WAND
IX0, IX1, IY0, IY1 = BX0 + WAND, BX1 - WAND, BY0 + WAND, BY1 - WAND

PAAL = 8.0                       # onderkant print boven de onderkant
MC_X = k.X1_MC + k.WAND - WAND - 1.5 - o.MC_L    # linksvoor van de print; links ~18 mm voor de draden naar de stekkers
MC_Y = (IY0 + IY1) / 2 - o.MC_B / 2
MC_Z = BODEM + PAAL
LUCHT = 13.7                     # boven het hoogste onderdeel (12.5 bij 30 hoog; Z1 blijft gelijk na de meting van 13-10)
Z1 = MC_Z + o.MC_H + LUCHT       # naad 1-2
VLOER = 5.0                      # vloer van verdieping 2 (de zwaluwstaartgroef zit erin)
Z_K = Z1 + VLOER                 # z = 0 van kastje.py
Z2 = Z_K + k.Z_NAAD              # naad 2-3
TOP = Z_K + k.Z_DEKSEL + k.PLAAT

# zwaluwstaart langs de lange wanden; de wand is daar verdikt tot BAND
BAND, BAND_H = 8.0, 6.0
ZW_ONDER, ZW_BOVEN, ZW_H, ZW_SPEL = 2.5, 4.0, 2.5, 0.25
ZW_X0, ZW_X1 = BX0 + 2.0, BX1 - 4.0   # staart; de groef is links open en rechts dicht (aanslag)
NOK_X = BX0 + 14.0               # klikslot per naad, voorwand: lip onder, tong met nok boven

# stekkers in de linkerwand, steken naar buiten uit (Tinytronics, kabel-op-kabel; vastlijmen)
# XT60: opening en kraag van de XT60-panel-mount van Fuzebox (Printables, xt60-panel_mount.stl, gemeten
# in het STL 13-10-2026): opening 8.3 x 16.64 met aan één korte kant schuine hoeken van 2.8 x 3.1 (de D-vorm),
# kraag 14 diep (3 plaat + 11), wanden 2.35. Staand ingebouwd, schuine kant boven: geen brug bij het printen.
XT60_GAT = (8.3, 16.64, 2.8, 3.1)  # b (y), h (z), afschuining in y en in z
XT60_KRAAG = 14.0                # diepte van buitenkant wand tot eind kraag
XT60_UIT = 8.0                   # zo ver steekt het huis buiten de wand (MEET DIT)
XT60_L = 16.0                    # lengte van het huis zonder soldeerbekers
Z_XT60 = MC_Z + o.MC_T + 6       # midden van de opening, op de hoogte van de kabelingang van de klemmen
# servo: JiXiang LD16-03 ZS (two hole socket), datasheet: paneelgat Ø16.5, twee gaten Ø3.5 op 26,
# 17.5 achter het paneel, 12.5 ervoor (schroefdraad voor de stekker). Flens geschat 33 x 23 (MEET DIT).
LD16_GAT, LD16_STEEK, LD16_ACHTER, LD16_VOOR = 16.5, 26.0, 17.5, 12.5
LD16_FLENS = (33.0, 23.0, 2.5)   # langs de schroeven, dwars, dik: MEET DIT
NAAF = 6.0                       # verdikking binnen rond de servobus, voor de schroeven
DRAADGATEN = [((132.0, -30.0), 12.0),  # pot- en schakelaarstekker, temperatuursensor
              ((63.0, -6.0), 10.0)]    # 12 V naar de XL4015's, servokabel
VOET_D = 12.5                    # rubber voetjes Ø 12, 5 mm hoog
LAMEL_Z = (Z1 - 20.5, Z1 - 14.5)  # onderkant van de sleuven aan de buitenkant
LAMEL_DIK = 7.0                  # wand plus verdikking; de sleuf stijgt evenveel naar binnen (45 graden)
LAMELLEN = [("R", -38, -14), ("R", -8, 16), ("R", 22, 50),
            ("L", -40, -10), ("L", 5, 50),
            ("V", 25, 65), ("V", 75, 135),
            ("A", 0, 36), ("A", 102, 135)]       # achter niet bij de relais van de controller

# hengsel: klapbeugel op twee oren van het deksel, klapt naar links plat over het deksel
H_X = 56.0                       # as; tussen EE04 en scherm, ingeklapt boven de EE04
H_B = 14.0                       # breedte van greep en poten (x)
H_DIK = 7.0                      # dikte van de poten (y)
H_GREEP = 12.0                   # dikte van de greep
H_ARM = 32.0                     # as tot midden greep
OOR_DIK = 7.0
P_Z = TOP + H_B / 2 + 1.5        # ingeklapt blijft de poot 1.5 boven het deksel

# dongle: 8BitDo-ontvanger in een slede, schuift rechtsvoor in het deksel in een USB-A-bus
# (breakout). Een haakse USB-C-stekker met vier draadjes gaat naar de XIAO; 5 V komt van
# de logica-XL4015 (in host-modus geeft de XIAO zelf geen 5 V op VBUS).
DO_L, DO_B, DO_H = 30.2, 18.3, 8.4     # ontvanger zonder stekker, gemeten 13-10-2026
DO_STEKKER = (12.0, 12.0, 4.5)         # USB-A-stekker van de ontvanger, midden in de dikte: MEET DIT
# OTG-kabel, gemeten 13-10-2026: kop 17.7 breed, 11.5 dik; van het begin van de kop tot het eind van de
# ingestoken ontvanger 62.2, dus de dikke kop is 62.2 - 30.2 = 32 lang; tot de kabel 40.5, dus 8.5
# trekontlasting die taps door het gat in de eindwand gaat
OTG_KOP = (32.0, 17.7, 11.5)           # l, b, h
OTG_TREK = 8.5
# gat in de eindwand van de schacht, naar de rest van de elektronica: de haakse USB-C-stekker van de
# OTG-kabel moet erdoor (stekker 15.5 x 7.2, gemeten 13-10-2026) + 1 rondom
USB_C_GAT = (17.5, 9.2)
SL_W = 0.8                             # slede: wanddikte
SCH_B = DO_B / 2 + SL_W + SPEL         # halve binnenbreedte schacht
Y_U = -23.0                            # midden schacht: tussen de band (voor) en het klemraampje
SCH_VLOER = 2.0                        # 13-10-2026: 1 mm was te slap
SCH_Z0 = Z2 + 0.3 + SCH_VLOER          # binnenkant vloer schacht (0.3 boven de naad)
Z_U = max(SCH_Z0 + SPEL + SL_W + DO_H / 2, SCH_Z0 + OTG_KOP[2] / 2 + 0.2)  # midden ontvanger = midden OTG-kop
USB_A_GAT = (17.5, 11.0)               # opening in de kap van de slede: USB-A-stekker 15.5 x 7.2 (gemeten 13-10-2026)
SCH_Z1 = max(Z_U + USB_A_GAT[1] / 2 + 1.3, TOP)   # binnenkant dak (de schachtkap): 1 mm kap boven de USB-A-opening
KAP = 2.0                              # dikte van de schachtkap
KAP_RAND = 6.0                         # zo ver ligt de schachtkap naast het gat op het dak
KAP_PEN = (4.0, 3.0, 0.15)             # klempennen onder de schachtkap: Ø, lengte, klem per ribbeltje
KAP_IN = k.X1 - 1.5                    # binnenkant van de kap van de slede
X_DO1 = KAP_IN - 0.3                   # achterkant ontvanger (de kap duwt hiertegen)
X_DO0 = X_DO1 - DO_L                   # voorkant ontvanger = mond van de bus
SCH_X0 = X_DO0 - OTG_KOP[0] - 0.5      # eind van de schacht
KNOP_X = (KAP_IN + BX1) / 2            # knop bovenop de kap van de slede
SLEDE_UIT = 50.0                       # zo ver komt de slede eruit (naar rechts)
KRAAG = 2.0                            # kraag van de slede buiten de rechterwand (aanslag, dekt de naad)
KRAAG_Y = (Y_U - SCH_B - 4.0, Y_U + SCH_B + 4.0)
RIB = SPEL + 0.1                       # klemribbels: 0.1 mm te dik, ze worden bij het insteken ingedrukt
# de slede neemt de ontvanger mee uit de bus (13-10-2026): per zijwand twee ribbels die 0.25 te dik zijn,
# twee klikhaakjes over de bovenrand, en de lipjes vooraan grijpen 0.2 achter de ontvanger (die is 0.3 per
# kant breder dan de bus)
DO_RIB = 0.25                          # ribbels: zoveel kleiner dan de ontvanger
DO_HAAK = (6.0, 0.6)                   # klikhaakje: lengte, zo ver over de bovenrand
DO_LIP = OTG_KOP[1] / 2 + 0.1          # lipjes vanaf hier naar buiten
# uitkepingen in de hoeken: 18.3 breed, behalve een nokje van 3 hoog midden aan elke kant; die
# nokjes duwen de ontvanger (18.3 breed) de bus in
USB_A_HOEK = (18.3, 3.0)               # breedte in de hoeken (0.8 wand over), hoogte van het nokje
# drie aansluitingen gelijk verdeeld rond het midden van de linkerwand (y = 7), teksten op één hoogte
XT60_Y = (7.0, 37.0)             # accu, motor
TEKST_Z = Z_XT60 + XT60_GAT[1] / 2 + 2.5   # midden van ACCU, MOTOR en SERVO, onder de luchtsleuven
SERVO_STEKKER = (LD16_GAT, TEKST_Z - 2.5 - LD16_FLENS[1] / 2, -23.0)  # LD16-03: Ø gat, z, y; schroeven langs y
SERVO_GAT = ((6.0, -5.0), 8.0)         # draden van de servostekker naar boven, door de tussenvloer


# ledstrip: kale WS2812B, 10 breed (gebruiker 13-10-2026), ~2 dik (5050-led 1.6 + print), steek 11.4 (MEET DIT).
# Twee stroken in sleuven bovenop het deksel, met een doorschijnend kapje (PETG naturel) gelijk met de bovenkant.
# Gas eerst in de ketting (src/leds.rs): links, van voor naar achter, data komt voor binnen; dan het roer
# achter het scherm van links naar rechts. Een kort kanaaltje verbindt het eind van gas met het begin van roer.
LED_STEEK, LED_B, LED_DIK = 11.4, 10.0, 2.0
LED_SLEUF_B = LED_B + 0.4
KAP_B, KAP_DIK = LED_B + 2.0, 1.0     # sponning voor het kapje
LED_GAS = (30.0, -40.5, 8)            # x midden, y begin, aantal leds (langs +y)
LED_ROER = (38.0, 44.0, 9)            # x begin, y midden, aantal leds (langs +x)
LED_GAT = (30.0, -38.0, 5.0)          # draden (DIN, 5V, GND) naar binnen: x, y, Ø


def led_lengte(n):
    """Lengte van het ledvenster bij een groei (speling) rondom."""
    return n * LED_STEEK + 0.6


def led_sleuven(groei=0.0, alleen_kap=False) -> Part:
    """Sleuven voor de strip (LED_DIK diep onder de sponning) en de sponning voor het kapje (KAP_DIK).
    groei: alleen_kap=True geeft de kapjes zelf (groei negatief = speling)."""
    s = Part()
    xg, yg, ng = LED_GAS
    xr, yr, nr = LED_ROER
    stroken = [(xg - KAP_B / 2, yg - 0.8, xg + KAP_B / 2, yg + led_lengte(ng) + 0.8),
               (xr - 0.8, yr - KAP_B / 2, xr + led_lengte(nr) + 0.8, yr + KAP_B / 2)]
    for x0, y0, x1, y1 in stroken:
        s += blok(x0 - groei, y0 - groei, TOP - KAP_DIK, x1 + groei, y1 + groei, TOP + (0 if alleen_kap else 1))
    if alleen_kap:
        return s
    s += blok(xg - LED_SLEUF_B / 2, yg, TOP - KAP_DIK - LED_DIK, xg + LED_SLEUF_B / 2, yg + led_lengte(ng), TOP)
    s += blok(xr, yr - LED_SLEUF_B / 2, TOP - KAP_DIK - LED_DIK, xr + led_lengte(nr), yr + LED_SLEUF_B / 2, TOP)
    # kanaaltje voor de drie draadjes van gas naar roer, en het gat naar binnen
    s += blok(xg - 3, yg + led_lengte(ng) - 4, TOP - KAP_DIK - LED_DIK, xr + 2, yg + led_lengte(ng), TOP + 1)
    x, y, d = LED_GAT
    s += Pos(x, y, TOP - 4) * Cylinder(d / 2, 10)
    return s


def ledstrip() -> Part:
    """De twee stroken: printje 0.2 met 5050-leds, eerste led 5.7 van het eind."""
    s = Part()
    z0 = TOP - KAP_DIK - LED_DIK
    xg, yg, ng = LED_GAS
    xr, yr, nr = LED_ROER
    s += blok(xg - LED_B / 2, yg + 0.3, z0, xg + LED_B / 2, yg + led_lengte(ng) - 0.3, z0 + 0.2)
    s += blok(xr + 0.3, yr - LED_B / 2, z0, xr + led_lengte(nr) - 0.3, yr + LED_B / 2, z0 + 0.2)
    for i in range(ng):
        y = yg + 0.3 + LED_STEEK / 2 + i * LED_STEEK
        s += blok(xg - 2.5, y - 2.5, z0 + 0.2, xg + 2.5, y + 2.5, z0 + 1.8)
    for i in range(nr):
        x = xr + 0.3 + LED_STEEK / 2 + i * LED_STEEK
        s += blok(x - 2.5, yr - 2.5, z0 + 0.2, x + 2.5, yr + 2.5, z0 + 1.8)
    return s


# --- opschriften: dikgedrukt, 0.6 mm in reliëf ---------------------------------
TEKST_HOOG = 0.6
EE04_KNOPNAMEN = ("1", "2", "3", "RST")   # KEY1..3 zonder "KEY" (14-10-2026), bij EE04_KNOPPEN_Y


def tekst_links(woord, y, z, grootte) -> Part:
    """Opschrift op de buitenkant van de linkerwand (x = BX0), leesbaar van links."""
    vlak = Plane(origin=(BX0 + 0.01, y, z), x_dir=(0, -1, 0), z_dir=(-1, 0, 0))
    return vlak * extrude(Text(woord, font_size=grootte, font_style=FontStyle.BOLD), TEKST_HOOG + 0.01)


def tekst_boven(woord, x, y, z, grootte) -> Part:
    """Opschrift bovenop een vlak op hoogte z, leesbaar van voren."""
    return Pos(x, y, z - 0.01) * extrude(Text(woord, font_size=grootte, font_style=FontStyle.BOLD), TEKST_HOOG + 0.01)


HAAK_X = (12.0, 128.0)           # twee haspelhaken op de achterwand van verdieping 1
HAAK_Z, HAAK_UIT, HAAK_LIP = 14.0, 13.0, 6.0


def opschriften_deksel() -> Part:
    """Knopnamen in reliëf op het deksel."""
    t = Part()
    z = Z_K + k.Z_DEKSEL + 1.4                      # boven de knopjes, net onder de bovenrand
    for naam, y in zip(EE04_KNOPNAMEN, o.EE04_KNOPPEN_Y):
        t += tekst_links(naam, k.EE_Y + y, z, 2.8 if len(naam) > 1 else 3.5)
    t += tekst_links("1/0", k.EE_Y + o.EE04_SCHUIF_Y, z, 3.0)            # aan/uit-schuif
    return t + fabriek_symbool()


def fabriek_symbool() -> Part:
    """Fabrieksinstellingen: KEY1 en KEY2 (firmware KEY0 + KEY1) samen 5 s. Op de linkerwand een
    beugel onder de twee knopjes, bovenop het deksel links twee knopjes met '+' en '5 s RESET'."""
    y1, y2 = (k.EE_Y + y for y in o.EE04_KNOPPEN_Y[:2])
    zk = Z_K + k.Z_EE + o.EE04_T + o.KNOP_Z
    zb = zk - 3.2                                   # onder de boringen (Ø 3.6), boven de naad
    beugel = blok(BX0 - TEKST_HOOG, y2 - 0.4, zb - 0.4, BX0 + 0.01, y1 + 0.4, zb + 0.4)
    for y in (y1, y2):
        beugel += blok(BX0 - TEKST_HOOG, y - 0.4, zb - 0.4, BX0 + 0.01, y + 0.4, zb + 1.0)
    # bovenop: leesbaar van links, zoals de knopnamen; de bolletjes recht boven KEY1 en KEY2
    xr, xt = BX0 + 6.5, BX0 + 13.0
    s = Part()
    for y, nr in ((y1, "1"), (y2, "2")):
        ring = Pos(xr, y, TOP + TEKST_HOOG / 2 - 0.01) * (Cylinder(3.2, TEKST_HOOG + 0.01) - Cylinder(2.4, 1))
        s += ring + tekst_boven_links(nr, xr, y, TOP, 3.0)
    s += tekst_boven_links("+", xr, (y1 + y2) / 2, TOP, 4.0)
    s += tekst_boven_links("5 s RESET", xt, (y1 + y2) / 2, TOP, 3.2)
    return beugel + s


def tekst_boven_links(woord, x, y, z, grootte) -> Part:
    """Opschrift bovenop een vlak op hoogte z, leesbaar van links (zoals tekst_links)."""
    return Pos(x, y, z - 0.01) * Rot(0, 0, -90) * extrude(Text(woord, font_size=grootte, font_style=FontStyle.BOLD), TEKST_HOOG + 0.01)


def buitenkant(z0, z1) -> Part:
    """Buitenvorm van z0 tot z1 met afgeronde staande hoeken."""
    b = blok(BX0, BY0, z0, BX1, BY1, z1)
    return fillet(b.edges().filter_by(Axis.Z), 3)


def _prisma(punten, v0, v1, vlak=Plane.XZ) -> Part:
    """Profiel uitgetrokken van v0 tot v1 (langs y bij Plane.XZ, langs x bij Plane.YZ)."""
    p = extrude(vlak * Polygon(*punten, align=None), v1 - v0)
    bb = p.bounding_box()
    return Pos(0, v0 - bb.min.Y, 0) * p if vlak == Plane.XZ else Pos(v0 - bb.min.X, 0, 0) * p


# --- zwaluwstaarten ----------------------------------------------------------
def _zw_profiel(yc, z, breder=0.0, hoger=0.0):
    a, b = ZW_ONDER / 2 + breder, ZW_BOVEN / 2 + breder
    return [(yc - a, z - 0.01), (yc + a, z - 0.01), (yc + b, z + ZW_H + hoger), (yc - b, z + ZW_H + hoger)]


def staarten(z) -> Part:
    """Zwaluwstaarten op de bovenkant van de lange wanden (naad op hoogte z)."""
    s = Part()
    for yc in (BY0 + BAND / 2, BY1 - BAND / 2):
        s += _prisma(_zw_profiel(yc, z), ZW_X0, ZW_X1, Plane.YZ)
    return s


def groeven(z) -> Part:
    """Zwaluwstaartgroeven langs de lange wanden op hoogte z."""
    s = Part()
    for yc in (BY0 + BAND / 2, BY1 - BAND / 2):
        s += _prisma(_zw_profiel(yc, z - 0.2, ZW_SPEL, ZW_SPEL + 0.2), BX0 - 1, ZW_X1 + SPEL, Plane.YZ)
    return s


def band(z0, z1, afschuin_onder=True) -> Part:
    """Verdikking van de lange wanden tot BAND, met een schuine kant naar binnen."""
    s = Part()
    d = BAND - WAND
    for y_buiten, kant in ((BY0, 1), (BY1, -1)):
        yw, yb = y_buiten + kant * 1.9, y_buiten + kant * BAND      # 1.9: ook de wanden van 2 mm (kastje.py)
        if afschuin_onder:
            pts = [(yw, z0 - d), (yw, z1), (yb, z1), (yb, z0)]
        else:
            pts = [(yw, z0), (yb, z0), (yb, z1), (yw, z1 + d)]
        s += _prisma(pts, BX0 + 3, BX1 - 3, Plane.YZ)
    return s


def klik_lip(zn) -> Part:
    """Onderste helft van het klikslot: een lip met een venster, boven de naad, vlak met de voorwand."""
    lip = blok(NOK_X - 10, BY0, zn - 0.01, NOK_X + 8, BY0 + 2, zn + 10)
    return lip - blok(NOK_X - 3.3, BY0 - 1, zn + 3.7, NOK_X + 3.3, BY0 + 3, zn + 8.8)


def klik_verdikking(zn, tot=None) -> Part:
    """Bovenste verdieping: verdikte voorwand waar de tong in zit, schuin naar boven (print zonder steun).
    tot: niet hoger dan dit (het deksel: de verdikking loopt dan recht door tot de dekselplaat)."""
    v = _prisma([(BY0 + 1.9, zn), (BY0 + 9, zn), (BY0 + 9, zn + 12), (BY0 + 1.9, zn + 19)], BX0 + 1, NOK_X + 22, Plane.YZ)
    return v if tot is None else v & blok(BX0 - 1, BY0 - 1, zn - 1, NOK_X + 23, BY0 + 10, tot)


def klik_ruimte(zn) -> Part:
    """Uitsparing voor de lip (links open, daar komt de lip in) en de ruimte rond de tong."""
    r = blok(BX0 - 1, BY0 - 1, zn - 0.2, NOK_X + 9, BY0 + 2.3, zn + 10.3)
    return r + blok(NOK_X - 5, BY0 + 2.2, zn + 2.5, NOK_X + 20, BY0 + 7, zn + 10.3)


def klik_tong(zn) -> Part:
    """Veertje met nok: schuin aan de linkerkant (klikt erover bij het inschuiven), recht aan de
    rechterkant (houdt). Loslaten: nok door het venster van de lip induwen en naar rechts schuiven."""
    t = blok(NOK_X - 4, BY0 + 2.3, zn + 3.5, NOK_X + 20.1, BY0 + 4.3, zn + 9)
    nok = [(NOK_X + 3, BY0 + 2.35), (NOK_X + 3, BY0 + 0.3), (NOK_X + 0.5, BY0 + 0.3), (NOK_X - 3, BY0 + 2.35)]
    n = extrude(Polygon(*nok, align=None), 4.5)                           # richting volgt de draaizin
    return t + Pos(0, 0, zn + 4 - n.bounding_box().min.Z) * n


def klikslot_boven(deel, zn, tot=None) -> Part:
    """Voegt het klikslot (veertje met nok) toe aan deel d op naadhoogte z."""
    return deel + klik_verdikking(zn, tot) - groeven(zn) - klik_ruimte(zn) + klik_tong(zn)


# --- verdieping 1 ------------------------------------------------------------
def lamellen(wand, a0, a1, wat) -> Part:
    """Ventilatie in een wand: schuine sleuven (buiten laag, binnen hoog) door een
    verdikking met een schuine onderkant, en een afdakje erboven.
    wand: R/L (korte wanden, a = y) of V/A (lange wanden, a = x)."""
    cx, cy = (BX0 + BX1) / 2, (BY0 + BY1) / 2
    hoek = {"R": 0, "A": 90, "L": 180, "V": 270}[wand]
    r = (BX1 - BX0) / 2 if wand in "RL" else (BY1 - BY0) / 2
    c = cx if wand in "VA" else cy
    v0, v1 = {"R": (a0 - c, a1 - c), "L": (c - a1, c - a0), "A": (c - a1, c - a0), "V": (a0 - c, a1 - c)}[wand]
    t, zb = LAMEL_DIK, LAMEL_Z[0] - 2
    if wat == "blok":
        p = _prisma([(r - WAND + 0.1, zb), (r - WAND + 0.1, Z1), (r - t, Z1), (r - t, zb + t - WAND)], v0, v1)
    elif wat == "sleuven":
        p = Part()
        for z in LAMEL_Z:
            p += _prisma([(r + 0.1, z - 0.1), (r + 0.1, z + 3.1), (r - t - 0.1, z + 3.2 + t), (r - t - 0.1, z + t)],
                         v0 + 1, v1 - 1)
    else:
        z = LAMEL_Z[-1] + 3 + 6
        p = _prisma([(r - 0.1, z), (r + 5, z), (r - 0.1, z - 5.1)], v0 - 2, v1 + 2)
    return Pos(cx, cy, 0) * Rot(0, 0, hoek) * p


def xt60_profiel(y, z, x0, x1, groei=0.0) -> Part:
    """D-vormig XT60-huis, staand, schuine hoeken boven, van x0 tot x1; kan er maar op één manier in.
    groei 0 = de opening van de panel-mount; het huis zelf is 0.15 kleiner."""
    b_, h, cy, cz = XT60_GAT[0] / 2 + groei, XT60_GAT[1] / 2 + groei, XT60_GAT[2], XT60_GAT[3]
    pts = [(y - b_, z - h), (y + b_, z - h), (y + b_, z + h - cz), (y + b_ - cy, z + h), (y - b_ + cy, z + h), (y - b_, z + h - cz)]
    return _prisma(pts, x0, x1, Plane.YZ)


# --- verdieping 2 ------------------------------------------------------------
# --- verdieping 3: deksel met dongleschacht en oren -----------------------------
def schacht_open(krimp=0.0) -> Part:
    """Ruimte van de schacht, door de rechterwand en de dekselplaat."""
    return blok(SCH_X0 + krimp, Y_U - SCH_B + krimp, SCH_Z0, BX1 + 1, Y_U + SCH_B - krimp, TOP + 1)


def schacht_wanden() -> Part:
    # de vloer blijft 0.3 boven de naad, anders schuift het deksel er niet af
    """Wanden van de dongleschacht met het vak voor de USB-A-bus van de OTG-kabel."""
    w = blok(SCH_X0 - 1.2, Y_U - SCH_B - 1.2, Z2 + 0.3, k.X1 + 0.1, Y_U + SCH_B + 1.2, TOP)
    w -= schacht_open()
    # vak voor de USB-A-bus van de OTG-kabel: opstapje zodat hij op de hoogte van de ontvanger ligt,
    # en per kant twee klemribbels
    xa = SCH_X0
    w += blok(xa, Y_U - SCH_B, SCH_Z0 - 0.01, X_DO0 - 0.1, Y_U + SCH_B, Z_U - OTG_KOP[2] / 2)
    for x in (xa + 6, X_DO0 - 8):
        for kant in (-1, 1):
            yb = Y_U + kant * (OTG_KOP[1] / 2 - 0.1)
            w += blok(x - 0.5, min(yb, Y_U + kant * SCH_B), SCH_Z0, x + 0.5, max(yb, Y_U + kant * SCH_B), min(SCH_Z1, TOP))
    # gat in de eindwand: de USB-C-stekker van de OTG-kabel past erdoor
    g = USB_C_GAT
    w -= blok(SCH_X0 - 2, Y_U - g[0] / 2, Z_U - g[1] / 2, SCH_X0 + 0.1, Y_U + g[0] / 2, Z_U + g[1] / 2)
    return w


def trek_kanaal() -> Part:
    """Kanaal in de onderkant van de dakplaat achter de schacht: de trekontlasting van de OTG-kabel komt
    recht uit de eindwand (hart op Z_U, vlak onder het dak) voordat de kabel naar beneden buigt. Even breed
    en hoog als het gat in de eindwand: de haakse USB-C-stekker gaat er bij het inbouwen doorheen."""
    g = USB_C_GAT
    return blok(SCH_X0 - OTG_TREK - 3, Y_U - g[0] / 2, Z_K + k.Z_DEKSEL - 1, SCH_X0 + 0.1, Y_U + g[0] / 2,
                max(Z_U + 4.2, Z_U + g[1] / 2))


def kraag() -> Part:
    """Kraag buiten de rechterwand: aanslag, en dekt de naad rond de opening af."""
    return blok(BX1, KRAAG_Y[0], Z2 + 0.6, BX1 + KRAAG, KRAAG_Y[1], SCH_Z1 - 0.3)


def klemribbels(zb) -> Part:
    """Ribbeltjes op de kap van de slede, alleen in de opening van de wand: de laatste
    3 mm gaat stroef, daarna zit hij vast. Twee per kant en twee onder."""
    r = Part()
    x0, x1 = KAP_IN + 0.5, BX1
    for z in (zb + 2, SCH_Z1 - 2.5):
        for kant in (-1, 1):
            y = Y_U + kant * (SCH_B - SPEL)
            r += blok(x0, min(y, y + kant * RIB), z - 0.4, x1, max(y, y + kant * RIB), z + 0.4)
    for y in (Y_U - 5, Y_U + 5):
        r += blok(x0, y - 0.4, zb - RIB, x1, y + 0.4, zb)
    return r


def kabelhaakjes() -> Part:
    """Twee haakjes onder de dekselplaat voor de draadjes van de bus naar de haakse USB-C
    (strook voor de EE04 langs). Een tiewrap erdoor of de draadjes erin klemmen."""
    h = Part()
    z1 = Z_K + k.Z_DEKSEL
    for x in (42.0, 60.0):                          # niet onder het draadgat van de ledstrip
        y = BY0 + BAND + 1.5
        h += blok(x - 2, y, z1 - 5, x + 2, y + 1.5, z1 + 0.01) + blok(x - 2, y - 2.5, z1 - 5, x + 2, y, z1 - 3.8)
    return h


def oren() -> Part:
    """Oren voor het hengsel (vierkant kastje; nog nodig voor deksel())."""
    s = Part()
    for kant, yw in ((1, BY0), (-1, BY1)):
        ys = sorted((yw, yw + kant * OOR_DIK))
        oor = blok(H_X - 9, ys[0], TOP - 0.1, H_X + 9, ys[1], P_Z)
        oor += Pos(H_X, (ys[0] + ys[1]) / 2, P_Z) * Rot(90, 0, 0) * Cylinder(9, OOR_DIK)
        oor -= Pos(H_X, (ys[0] + ys[1]) / 2, P_Z) * Rot(90, 0, 0) * Cylinder(2.65, OOR_DIK + 1)   # M5
        s += oor
    return s


def deksel() -> Part:
    """Deksel van het vierkante kastje met de dongleschacht; de tests gebruiken het voor de schacht."""
    d = Pos(0, 0, Z_K) * k.deksel()
    d += band(Z2, Z2 + BAND_H, afschuin_onder=False)
    d -= groeven(Z2)
    d += schacht_wanden()
    d -= schacht_open()
    d -= trek_kanaal()
    d -= kap_pengaten()
    d += oren()
    d += kabelhaakjes()
    return klikslot_boven(d, Z2, tot=TOP) + opschriften_deksel() - led_sleuven()


def kap_pennen():
    """Plekken van de vier klempennen van de schachtkap: naast het gat, 3.5 uit de rand van de schacht."""
    ya = SCH_B + 3.5
    return [(x, Y_U + kant * ya) for x in (SCH_X0 + 6, BX1 - 8) for kant in (-1, 1)]


def kap_pengaten() -> Part:
    """Blinde gaten in het dak voor de klempennen (0.5 dieper dan de pen)."""
    d, l_, _ = KAP_PEN
    g = Part()
    for x, y in kap_pennen():
        g += Pos(x, y, TOP - (l_ + 0.5) / 2 + 0.01) * Cylinder(d / 2 + SPEL / 2, l_ + 0.5)
    return g


def schachtkap() -> Part:
    """Dak van de schacht: plaatje op het deksel over het gat, met een gleuf voor de knop,
    open aan de rechterkant zodat de slede er helemaal uit kan. Vier pennen met klemribbeltjes
    drukken in blinde gaten in het dak: de kap klemt (lijm mag, hoeft niet)."""
    y0, y1 = Y_U - SCH_B, Y_U + SCH_B
    r = KAP_RAND
    kap = blok(SCH_X0 - r, y0 - r, TOP, BX1, y1 + r, SCH_Z1 + KAP)
    if SCH_Z1 > TOP:                                                        # dikke ontvanger: holte erin
        kap -= blok(SCH_X0, y0, TOP - 1, BX1 + 1, y1, SCH_Z1)
    kap -= blok(KNOP_X - 2.3, Y_U - 3.3, TOP - 1, BX1 + 1, Y_U + 3.3, SCH_Z1 + KAP + 1)
    d, l_, klem = KAP_PEN
    for x, y in kap_pennen():
        pen = Pos(x, y, TOP - l_ / 2 + 0.01) * Cylinder(d / 2 - 0.05, l_)
        # vier ribbeltjes langs de pen: ze steken klem over de wand van het gat uit
        rib = d / 2 + SPEL / 2 + klem
        for a in (0, 90):
            pen += Pos(x, y, TOP - l_ / 2 + 0.5) * Rot(0, 0, a) * blok(-rib, -0.3, -l_ / 2 + 0.5, rib, 0.3, l_ / 2 - 0.5)
        kap += pen
    return kap


# --- slede met de ontvanger ----------------------------------------------------
def slede() -> Part:
    """Draagt de ontvanger: lipjes voor trekken hem uit de bus, de kap duwt hem erin en
    sluit de schacht af. Knop bovenop de kap. Printen met de buitenkant (kraag, steel en greep in één
    vlak, 14-10-2026) op het bed: dan is er bijna geen support nodig."""
    zb = SCH_Z0 + SPEL                       # glijdt op de schachtvloer; de bodem is dikker als de OTG-kop dat vraagt
    s = blok(X_DO0 - 0.8, Y_U - DO_B / 2 - SL_W - 0.15, zb, KAP_IN, Y_U + DO_B / 2 + SL_W + 0.15, Z_U)
    s -= blok(X_DO0, Y_U - DO_B / 2 - 0.15, Z_U - DO_H / 2, KAP_IN + 0.1, Y_U + DO_B / 2 + 0.15, Z_U + 1)
    s -= blok(X_DO0 - 1, Y_U - DO_LIP, zb - 1, X_DO0 + 0.1, Y_U + DO_LIP, Z_U + 1)   # lipjes naast de bus
    s += dongle_klem()
    s += blok(KAP_IN, Y_U - SCH_B + SPEL, zb, BX1, Y_U + SCH_B - SPEL, SCH_Z1 - 0.3)       # kap
    s += blok(KNOP_X - 1.5, Y_U - 2.8, SCH_Z1 - 0.5, BX1 + KRAAG, Y_U + 2.8, SCH_Z1 + KAP + 0.5)  # steel
    greep = blok(BX1 - 12, Y_U - 8, SCH_Z1 + KAP + 0.5, BX1 + KRAAG, Y_U + 8, SCH_Z1 + KAP + 5)
    # alleen de hoeken aan de binnenkant rond: de buitenkant ligt plat op het bed
    s = s + fillet(greep.edges().filter_by(Axis.Z).filter_by_position(Axis.X, BX1 - 12.1, BX1 - 11.9), 2) + kraag() + klemribbels(zb)
    s += tekst_boven("USB", BX1 - 6, Y_U, SCH_Z1 + KAP + 5, 4.0)
    # opening in de kap: zonder ontvanger gaat er een gewone USB-A-kabel door, recht de bus in.
    # Met ontvanger duwt de rand eromheen hem erin (de ontvanger is breder dan de opening).
    g, (bh, nok) = USB_A_GAT, USB_A_HOEK
    x0, x1 = KAP_IN - 0.5, BX1 + KRAAG + 1
    s -= blok(x0, Y_U - g[0] / 2, Z_U - g[1] / 2, x1, Y_U + g[0] / 2, Z_U + g[1] / 2)
    for za, zb_ in ((nok / 2, g[1] / 2), (-g[1] / 2, -nok / 2)):
        s -= blok(x0, Y_U - bh / 2, Z_U + za, x1, Y_U + bh / 2, Z_U + zb_)
    return s


def dongle_klem() -> Part:
    """Ribbels en klikhaakjes in de slede: de ontvanger klikt er van boven in en zit vast."""
    k_ = Part()
    yi = DO_B / 2 + 0.15                                   # binnenkant zijwand
    zo, zt = Z_U - DO_H / 2, Z_U + DO_H / 2                # onder- en bovenkant ontvanger
    xm = (X_DO0 + X_DO1) / 2
    for kant in (-1, 1):
        for x in (X_DO0 + 6, X_DO1 - 6):
            ys = sorted((Y_U + kant * (DO_B / 2 - DO_RIB), Y_U + kant * (yi + 0.1)))
            k_ += blok(x - 0.5, ys[0], zo, x + 0.5, ys[1], Z_U)
        # klikhaakje: de zijwand loopt door tot boven de ontvanger, met een lipje met een schuine bovenkant
        l_, over = DO_HAAK
        ys = sorted((Y_U + kant * (yi - 0.01), Y_U + kant * (yi + SL_W)))
        k_ += blok(xm - l_ / 2, ys[0], Z_U - 0.01, xm + l_ / 2, ys[1], zt + 1.2)
        yb, yp = Y_U + kant * (yi + 0.01), Y_U + kant * (DO_B / 2 - over)
        k_ += _prisma([(yb, zt + 0.1), (yp, zt + 0.1), (yb, zt + 1.2)], xm - l_ / 2, xm + l_ / 2, Plane.YZ)
    return k_


def ontvanger() -> Part:
    """De 8BitDo-ontvanger met zijn USB-A-stekker (koopdeel)."""
    d = blok(X_DO0, Y_U - DO_B / 2, Z_U - DO_H / 2, X_DO1, Y_U + DO_B / 2, Z_U + DO_H / 2)
    st = DO_STEKKER
    d += blok(X_DO0 - st[0], Y_U - st[1] / 2, Z_U - st[2] / 2, X_DO0, Y_U + st[1] / 2, Z_U + st[2] / 2)
    return o.benoem(d, "8BitDo-ontvanger", "black")


def otg_kop() -> Part:
    """USB-A-bus aan het eind van de OTG-kabel, in zijn vak in de schacht."""
    l, b_, h = OTG_KOP
    k_ = blok(X_DO0 - l - 0.1, Y_U - b_ / 2, Z_U - h / 2, X_DO0 - 0.1, Y_U + b_ / 2, Z_U + h / 2)
    k_ -= blok(X_DO0 - DO_STEKKER[0] - 0.1, Y_U - DO_STEKKER[1] / 2 - 0.1, Z_U - DO_STEKKER[2] / 2 - 0.1,
               X_DO0 + 1, Y_U + DO_STEKKER[1] / 2 + 0.1, Z_U + DO_STEKKER[2] / 2 + 0.1)
    x0 = X_DO0 - l - 0.1
    k_ += Pos(x0 - OTG_TREK / 2, Y_U, Z_U) * Rot(0, 90, 0) * Cylinder(3.5, OTG_TREK)          # trekontlasting
    xk = x0 - OTG_TREK - 2
    k_ += Pos(xk, Y_U, (Z2 + 1 + Z_U) / 2) * Cylinder(2, Z_U - Z2 - 1)                       # kabel, naar beneden
    return o.benoem(k_, "OTG-kabel: USB-A-bus", "silver")


def haakse_stekker() -> Part:
    """USB-C-stekker in de XIAO: kop 12 lang, dan kabel en een bocht naar beneden; tot de bocht
    28.8 voorbij de print (k.STEKKER, gemeten 13-10-2026). Kop en kabeldikte: MEET DIT."""
    x1 = k.EE_X - o.USB_UIT
    y = k.EE_Y + o.EE04_USB_Y
    z = Z_K + k.Z_EE + o.EE04_T + o.USB_Z
    x0 = x1 - k.STEKKER + 1
    h = blok(x1 - 12, y - 6, z - 3.5, x1, y + 6, z + 3.5) + blok(x1 + 0.0, y - 4.2, z - 1.3, x1 + 6.5, y + 4.2, z + 1.3)
    h += blok(x0, y - 2.5, z - 2.5, x1 - 12, y + 2.5, z + 2.5)
    h += blok(x0, y - 2.5, Z2 + 0.5, x0 + 5, y + 2.5, z + 2.5)
    return o.benoem(h, "USB-C-stekker (OTG-kabel)", "silver")


# --- alles ----------------------------------------------------------------------
def controller() -> Part:
    """De motorcontroller op zijn plek."""
    return Pos(MC_X, MC_Y, MC_Z) * o.motorcontroller()


def binnenwerk() -> list:
    """Alles wat in het kastje zit, behalve de printdelen."""
    c = k.samenstelling()
    p = Pos(0, 0, Z_K)
    return [o.benoem(controller(), "controller", "green"), otg_kop(), ontvanger(), haakse_stekker()] + \
        [p * d for d in c.children if d.label not in ("bak", "deksel", "klemraampje")]


if __name__ == "__main__":
    # Alleen bouwstenen voor het bootje (boot.py); controleer dat ze geldig zijn.
    for naam, s in {"deksel": deksel(), "schachtkap": schachtkap(), "slede": slede()}.items():
        print(naam, s.is_valid, len(s.solids()))
