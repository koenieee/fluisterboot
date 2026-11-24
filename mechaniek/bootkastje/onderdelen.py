"""Alle onderdelen van de Fluisterboot-elektronica als build123d-model, voor het kastje.

    ../../py onderdelen.py

schrijft per koopdeel een STEP naar koopdelen/. `carrier()` (de oude geprinte
draagprint) hoort alleen bij het oude motorkastje; in de boot zit een gaatjesprint (kastje.py).

Elk onderdeel heeft z=0 aan de onderkant van zijn eigen print en staat met
de componenten naar +z. Maten komen uit de gedownloade STEP's in
referentie/, uit de KiCad-print van de EE04, uit de footprints van V9 of
uit datasheets; wat geschat is staat in README.md.
"""
from functools import lru_cache
from pathlib import Path

from build123d import (Axis, Box, Color, Compound, Cone, Cylinder, Part, Pos, Rot,
                       export_step, import_step)

HIER = Path(__file__).parent

STAPEL = 2.5     # plastic van een pinheader: ruimte tussen carrier en module
CARRIER_T = 3.2  # geprinte carrier (pcb_forge STACKED, 2x 1.6)
PITCH = 2.54


def blok(x0, y0, z0, x1, y1, z1) -> Part:
    """Doos van (x0, y0, z0) tot (x1, y1, z1)."""
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


# klikpaaltjes i.p.v. schroefjes (14-10-2026): gespleten pen door het printgat met een kegelkopje dat erboven
# over de rand grijpt. Om de pen 0.1 speling; pen en spleet lopen KLIK_SPLEET diep het paaltje in (ringgleufje
# om de pen), zodat de pootjes lang genoeg zijn om te veren. Proefjes: boot.py --proef klik_perf klik_xl klik_mc
KLIK_KOP, KLIK_SPLEET = 1.6, 2.0             # hoogte van het kopje, diepte van de spleet onder de print


def klik_over(gat):
    """Zoveel steekt het kopje rondom over de rand van het gat: bij Ø 2.2 zijn de helften dun."""
    return 0.2 if gat < 2.6 else 0.3


def klikpaal(x, y, z0, z1, d, gat, t) -> Part:
    """Paaltje Ø d van z0 tot z1 (onderkant print) met een klikpen door een gat Ø gat in een print van t dik."""
    over, r = klik_over(gat), gat / 2 - 0.1
    zk = z1 + t + 0.1                                                  # onderkant kopje
    zs = z1 - KLIK_SPLEET                                              # pen zakt in een ringgleufje: langere pootjes
    p = Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, z1 - z0)
    p -= Pos(x, y, (zs + z1) / 2 + 0.05) * Cylinder(r + 0.5, KLIK_SPLEET + 0.1)
    p += Pos(x, y, (zs + zk) / 2) * Cylinder(r, zk - zs)
    p += Pos(x, y, zk + KLIK_KOP / 2) * Cone(gat / 2 + over, r - 0.4, KLIK_KOP)
    sp = 2 * over + 0.2                                                # dicht = kopje net door het gat
    return p - blok(x - sp / 2, y - d, z1 - KLIK_SPLEET, x + sp / 2, y + d, zk + KLIK_KOP + 1)


def gat(x, y, d, t) -> Part:
    """Cilinder Ø d door een print van t dik op (x, y), om af te trekken."""
    return Pos(x, y, t / 2) * Cylinder(d / 2, t + 0.2)


def header(n, x, y, z=0.0, langs=Axis.X, boven=6.0, onder=3.0) -> Part:
    """Rechte mannelijke pinheader, gecentreerd op (x, y), plastic op z..z+2.5."""
    lx, ly = (n * PITCH, PITCH) if langs == Axis.X else (PITCH, n * PITCH)
    h = blok(x - lx / 2, y - ly / 2, z, x + lx / 2, y + ly / 2, z + 2.5)
    for i in range(n):
        d = (i - (n - 1) / 2) * PITCH
        px, py = (x + d, y) if langs == Axis.X else (x, y + d)
        h += blok(px - 0.32, py - 0.32, z - onder, px + 0.32, py + 0.32, z + 2.5 + boven)
    return h


def benoem(p: Part, naam: str, kleur: str) -> Part:
    """Geeft een deel een naam en kleur (voor STEP en viewer)."""
    p.label, p.color = naam, Color(kleur)
    return p


# --- PCA9685, Adafruit 815 -------------------------------------------------
# Gemeten in referentie/pca9685_adafruit815.step. Oorsprong linksonder, de
# servoheaders langs y=0 met S1 links, GND-rij aan de rand.
PCA_L, PCA_B, PCA_T = 62.23, 25.4, 1.57
PCA_GATEN = [(4.425, 3.177), (60.305, 3.177), (4.425, 22.227), (60.305, 22.227)]
PCA_GROEP_X = [7.0, 19.7, 34.95, 47.65]  # eerste pin van elk blok van vier
PCA_RIJ_Y = [1.4, 3.95, 6.5]             # GND, V+, PWM


def pca9685() -> Part:
    """PCA9685 (Adafruit 815): print met gaten, headers en chip."""
    p = blok(0, 0, 0, PCA_L, PCA_B, PCA_T)
    for x, y in PCA_GATEN:
        p -= gat(x, y, 2.5, PCA_T)
    for gx in PCA_GROEP_X:
        p += blok(gx - 1.3, 0.1, PCA_T, gx + 3 * PITCH + 1.3, 7.8, 4.1)
        for i in range(4):
            for y in PCA_RIJ_Y:
                x = gx + i * PITCH
                p += blok(x - 0.32, y - 0.32, -1.4, x + 0.32, y + 0.32, 10.0)
    p += Pos(31.1, 21.55, (PCA_T + 10.1) / 2) * Cylinder(3.5, 10.1 - PCA_T)  # elco
    p += blok(15.4, 18.3, PCA_T, 24.4, 24.9, 4.2)  # schroefklem V+
    return benoem(p, "PCA9685 Adafruit 815", "blue")


# --- XIAO ESP32-S3 Plus ----------------------------------------------------
# Gemeten in referentie/xiao_esp32s3_plus.step. Lengte langs x, USB-C aan +x.
XIAO_L, XIAO_B, XIAO_T = 21.14, 17.78, 1.2


def xiao() -> Part:
    """XIAO ESP32-S3 Plus met RF-kapje en USB-C."""
    p = blok(0, 0, 0, XIAO_L, XIAO_B, XIAO_T)
    p += blok(3.8, 2.57, XIAO_T, 14.4, 15.17, 3.2)       # RF-kapje
    p += blok(15.34, 4.43, XIAO_T, 22.64, 13.37, 4.42)   # USB-C, steekt 1.5 uit
    return benoem(p, "XIAO ESP32-S3 Plus", "gray")


# --- EE04, Seeed XIAO ePaper Display Board ---------------------------------
# Posities uit XIAO ePaper Display Board EE04_V1.2.kicad_pcb, omgerekend naar
# een oorsprong linksonder (KiCad-y gespiegeld). Alles zit op de bovenkant.
# De linkerrand (x=0) is de bedieningskant: vier zijknoppen, de aan/uit-schuif
# en de USB-C van de XIAO steken daar over de rand uit.
EE04_L, EE04_B, EE04_T = 41.23, 80.0, 1.6
EE04_KNOPPEN_Y = (48.40, 39.07, 29.74, 20.40)  # SW3, SW4, SW5, SW2
EE04_SCHUIF_Y = 10.34                          # SW1
EE04_USB_Y = 65.615                            # midden USB-C
KNOP_Z = 2.23      # hart van knop en schuif boven de print: GrabCAD-STEP, knopjes z 2.74-4.96 en SW1 3.07-4.57 vanaf de onderkant print (14-10-2026, was 1.25 = hart van het hele huisje: neusjes en vork raakten alleen de onderrand)
KNOP_UIT = 0.46    # knop steekt zover over de rand (GrabCAD)
SCHUIF_UIT = 2.6   # GrabCAD
USB_Z = 2.22       # hart van de USB-C boven de print (GrabCAD: 3.82 boven de onderkant)
USB_UIT = 1.56     # GrabCAD
EE04_STEP = HIER / "referentie" / "ee04_grabcad.step"   # "XIAO ePaper Display Board EE04 v2", GrabCAD, 29 MB, niet in git


@lru_cache(maxsize=1)
def _ee04_grabcad():
    """Het volledige bord met de XIAO erop, verschoven naar een oorsprong linksonder."""
    s = import_step(EE04_STEP)
    return [Pos(EE04_L / 2, EE04_B / 2, 0) * x for x in s.solids() if x.volume > 0.3]


def ee04(met_xiao=True):
    """GrabCAD-model als het er is (referentie/ee04_grabcad.step), anders blokken op de
    KiCad-posities. Het GrabCAD-model heeft de XIAO er altijd op."""
    if EE04_STEP.exists():
        return benoem(Compound(_ee04_grabcad()), "EE04 ePaper board", "green")
    p = blok(0, 0, 0, EE04_L, EE04_B, EE04_T)
    t = EE04_T
    p += blok(36.29, 42.16, t, 41.19, 57.66, t + 3.2)                 # J2 FPC 24p, scherm
    p += blok(35.58, 10.69, t, 40.48, 39.29, t + 2.1)                 # J1 FPC 50p
    for y in EE04_KNOPPEN_Y:                                          # zijknoppen
        p += blok(-0.45, y - 2.25, -0.4, 4.95, y + 2.25, 6.1)
    y = EE04_SCHUIF_Y                                                 # SW1 aan/uit
    p += blok(-SCHUIF_UIT, y - 4.5, -1.9, 5.0, y + 4.5, 4.7)
    p += blok(24.2, 69.35, t, 32.3, 77.2, 7.1)                        # J3 accu, JST PH
    p += blok(16.41, 76.65, -2.5, 21.49, 79.19, 0)                    # J4 I2C, pinnen naar onder
    for x in (17.68, 20.22):
        p += blok(x - 0.32, 77.6, -8.5, x + 0.32, 78.24, t + 1)
    p += blok(9.42, 30.07, t, 17.04, 35.57, t + 2.54)                 # J5 haaks
    if met_xiao:  # U3, lange kant langs x, USB-C over de linkerrand
        p += Pos(21.2, EE04_USB_Y + XIAO_B / 2, t - 0.1) * Rot(0, 0, 180) * xiao()
    return benoem(p, "EE04 ePaper board", "green")


# --- E-paper 2.66", Waveshare (SSD1680, 152 x 296) -----------------------------
# Glas gecentreerd op de oorsprong, onderkant op z=0, flexkabel naar -x
# (onder het glas vandaan). Het zichtbare vlak is een los dun plaatje erbovenop,
# zodat je er in het kastje het venster op kunt uitlijnen.
# Maten uit de Waveshare-tekening (2.66inch-e-paper-specification.pdf, blz. 6):
# glas 71.82 x 36.30 x 1.0, actief vlak 30.704 x 60.088, 2.801 van de kant zonder
# flex en midden in de breedte; flex 14.0 breed bij het glas, 14 uit het glas.
GL, GB, GT = 71.82, 36.30, 1.0
ACTIEF_L, ACTIEF_B, ACTIEF_RAND = 60.088, 30.704, 2.801  # rand aan de kant zonder flex
FPC_B, FPC_UIT, FPC_T = 14.0, 14.0, 0.3


def epaper() -> Compound:
    """Waveshare 2,66": glas, zichtbaar vlak en flex, als aparte delen."""
    glas = benoem(blok(-GL / 2, -GB / 2, 0, GL / 2, GB / 2, GT), "glas", "white")
    ax1 = GL / 2 - ACTIEF_RAND
    actief = benoem(blok(ax1 - ACTIEF_L, -ACTIEF_B / 2, GT, ax1, ACTIEF_B / 2, GT + 0.05),
                    "zichtbaar vlak", "black")
    fpc = benoem(blok(-GL / 2 - FPC_UIT, -FPC_B / 2, -FPC_T, -GL / 2 + 3, FPC_B / 2, 0),
                 "flex 24p", "orange")
    return Compound(label="E-paper 2.66 Waveshare", children=[glas, actief, fpc])


# --- Level shifter, 4 kanalen BSS138 ---------------------------------------
LS_L, LS_B = 13.208, 15.748


def levelshifter() -> Part:
    """Level shifter 4 kanalen (BSS138) met twee rijen pinnen."""
    p = blok(-LS_L / 2, -LS_B / 2, 0, LS_L / 2, LS_B / 2, 1.6)
    for x in (-5.08, 5.08):
        for i in range(6):
            p -= gat(x, (i - 2.5) * PITCH, 1.0, 1.6)
    p += blok(-3, -5, 1.6, 3, 5, 2.8)                   # FET's en weerstanden
    return benoem(p, "Level shifter 4ch", "red")


# --- XL4015 5A step-down met stroombegrenzer (Tinytronics 003615) -------------
# Eigen vereenvoudigd model (23-11-2026). De maten en plekken komen uit de omhullende van elk
# onderdeel in het GrabCAD-model "XL4015 DC-DC Board" (dat zelf niet in de repo zit). Print 61.75 x
# 26.1 x 1.5, vier gaten Ø 3; klopt met de 62 x 26 van de winkel. Hoogste deel: de spoel, 16 mm.
XL_L, XL_B, XL_T = 61.75, 26.1, 1.5
XL_GATEN = [(2.62, 2.55), (59.12, 2.55), (2.62, 23.55), (59.12, 23.55)]


def xl4015_stukken() -> dict:
    """De vaste delen: print, 2 elco's, 2 klemmen (met pootjes eronder), spoel, 2 potmeters, chip."""
    print_ = blok(0, 0, 0, XL_L, XL_B, XL_T)
    for x, y in XL_GATEN:
        print_ -= gat(x, y, 3.0, XL_T)
    elco = Part() + [Pos(x, 19.25, (XL_T + 12.35) / 2) * Cylinder(5.0, 12.35 - XL_T) for x in (13.68, 48.08)]
    klemmen = blok(0.82, 8.05, -2.85, 8.42, 18.55, 11.5) + blok(53.37, 7.55, -2.85, 60.98, 18.05, 11.5)
    spoel = blok(21.37, 6.0, XL_T, 25.88, 20.5, 16.0)
    potmeters = blok(23.0, 0.98, XL_T, 32.5, 5.28, 13.75) + blok(33.25, 0.98, XL_T, 42.75, 5.28, 13.75)
    chip = blok(31.4, 14.35, XL_T, 41.56, 25.07, 6.33)
    return dict(print=print_, elco=elco, klemmen=klemmen, spoel=spoel, potmeters=potmeters, chip=chip)


def xl4015() -> Part:
    """De XL4015 als één deel (zie xl4015_stukken)."""
    p = Part()
    for s_ in xl4015_stukken().values():
        p += s_
    return benoem(p, "XL4015 5A", "blue")


# --- Relaismodule 1 kanaal (schatting) -------------------------------------
def relais() -> Part:
    """Relaismodule 1 kanaal: print, relais JQC-3FF, schroefklem, header (geschat)."""
    p = blok(0, 0, 0, 50, 26, 1.6)
    for x in (3, 47):
        for y in (3, 23):
            p -= gat(x, y, 3.1, 1.6)
    p += blok(20, 5.25, 1.6, 39, 20.75, 16.9)          # JQC-3FF
    p += blok(40.5, 5.5, 1.6, 48, 20.5, 11.6)          # schroefklem 3p
    p += header(3, 4, 13, 1.6, Axis.Y, onder=0)
    return benoem(p, "Relaismodule 1ch", "blue")


# --- Motorcontroller 10-55 V 60 A (AliExpress 1005009535322339) ------------
# Kale print, de metalen kap is eraf. Oorsprong linksvoor: klemmen en display
# aan de korte kant x = 0, relais langs de achterrand y = MC_B.
# Gemeten 13-10-2026 met het meetblad (letters A..I, G1..G4): print 119.3 x 95.3 (A, B), 1.6 dik (C),
# totaal 28.8 hoog (D), gaten Ø 3. G1 tot de klemkant en G3/G4 tot de voorrand: 3.0 gatrand tot printrand
# (schuifmaat, hart 4.5). De overige gaten opgemeten in een foto recht van boven (13-10-2026, schaal uit A en B,
# ±0.3): G2/G4 en G1/G2 liggen 4.4 (hart) van de rechter- en achterrand, G3 19.6 van de klemkant.
# Dat geeft hart op hart E 110.4, F 95.3, H = I 86.4. De tweede schuifmaatronde (E 114.0, F 99.2, H 90.7,
# I 91.1 buitenkant tot buitenkant) past daar niet bij: met B = 95.3 en 3.0 aan de voorrand zou G1 dan 1.2
# van de achterrand zitten, op de foto is dat 2.9.
# Proefplak gepast 13-10-2026: kant E klopt, G3 en G4 2 mm naar de voorrand en G3 2 mm naar de klemkant.
# De ligging van de onderdelen komt van een productfoto (schuin genomen): MEET DIT.
MC_L, MC_B, MC_H = 119.3, 95.3, 28.8
MC_T = 1.6                       # gemeten 13-10-2026
MC_GAT = 3.0                     # gemeten 13-10-2026
MC_GAT_RAND = 3.0 + MC_GAT / 2   # G1 tot de klemkant, G3 en G4 tot de voorrand: hart 4.5
MC_GAT_RAND_FOTO = 4.4           # G2/G4 tot de rechterrand, G1/G2 tot de achterrand (hart, foto 13-10-2026)
MC_G3_X = 17.6                   # G3 tot de klemkant (hart, foto 19.6, proefplak -2, 13-10-2026)
MC_F_Y = 2.5                     # G3 en G4 tot de voorrand (hart, proefplak 13-10-2026: 2 mm dichter dan 4.5)
_MC_XR, _MC_YA = MC_L - MC_GAT_RAND_FOTO, MC_B - MC_GAT_RAND_FOTO
MC_GATEN = [(MC_GAT_RAND, _MC_YA),            # G1, linksachter
            (_MC_XR, _MC_YA),                 # G2, rechtsachter
            (MC_G3_X, MC_F_Y),                # G3, voor bij het display
            (_MC_XR, MC_F_Y)]                 # G4, rechtsvoor
# Klemmen, gemeten 04-10-2026: vier stuks over 60 mm, de eerste 10.3 van de
# achterrand, 4.4 tussen twee klemmen. MOTOR-, MOTOR+, POWER+, POWER- (achter naar voor).
MC_KLEM_RAND, MC_KLEM_SPAN, MC_KLEM_TUSSEN = 10.3, 60.0, 4.4
MC_KLEM_B = (MC_KLEM_SPAN - 3 * MC_KLEM_TUSSEN) / 4             # 11.7 per klem
MC_KLEM_Y = [MC_B - MC_KLEM_RAND - MC_KLEM_B / 2 - i * (MC_KLEM_B + MC_KLEM_TUSSEN) for i in range(4)]
# Display, gemeten 04-10-2026: 22.9 langs de rand, 15.5 diep, 9.2 boven de onderkant print.
MC_DISP_L, MC_DISP_B, MC_DISP_H = 22.9, 15.5, 9.2
MC_DISP_Y = 0.0                  # in de hoek, tegen de voorrand
MC_DISP_X1 = MC_DISP_B            # binnenkant display; 13-10-2026: niets steekt over de printrand, ook het display niet
# Stekkers, gemeten 04-10-2026. Potmeter (4p) aan de voorrand: midden 9.3 van de rand,
# 67 van de linkerrand (klemmen) en 52.7 van het display. Wipschakelaar (3p) bij de
# elco's, dwars op de rechterrand: huis 6.8 dik en 10 lang langs de rand, 3.6 vrij tot
# de rechterrand en 10 vrij tot de achterrand.
MC_POT_STEKKER = (67.0, 9.3)
MC_SCHAK_L = 10.0
MC_SCHAK_HALF = 6.8 / 2                        # half huis in x
MC_SCHAK_STEKKER = (MC_L - 3.6 - MC_SCHAK_HALF, MC_B - 10.0 - MC_SCHAK_L / 2)
MC_KOEL_X = [24.0, 39.0, 56.0, 72.0, 90.0, 106.0]
MC_KOEL_Y = [59.0, 41.0]                       # twee rijen van zes MOSFETs


def _koelvin(x, y, z) -> Part:
    """Geklemd koelprofieltje van een TO-220 MOSFET, een kwartslag gedraaid: vinnen naar rechts."""
    k = blok(-6, -5.5, 0, 6, 5.5, 22)
    for dx in (-3.5, 0, 3.5):                  # drie sleuven tussen de vinnen
        k -= blok(dx - 1, -6, 2, dx + 1, 3.5, 23)
    return Pos(x, y, z) * Rot(0, 0, 90) * k


def motorcontroller_stukken() -> dict:
    """Print en onderdelen apart, voor de viewer."""
    p = blok(0, 0, 0, MC_L, MC_B, MC_T)
    for x, y in MC_GATEN:
        p -= gat(x, y, MC_GAT, MC_T)
    z = MC_T
    klemmen = Part()
    for y in MC_KLEM_Y:
        klemmen += blok(3, y - MC_KLEM_B / 2, z, 15, y + MC_KLEM_B / 2, z + 10)  # MEET DIT: diepte en hoogte
        klemmen += Pos(9, y, z + 11) * Cylinder(3, 2)            # schroefkop bovenop
    koel = Part()
    for x in MC_KOEL_X:
        for y in MC_KOEL_Y:
            koel += _koelvin(x, y, z)
    elco = Part()
    for x in (89, 101):
        for y in (MC_B - 19.3, MC_B - 6.3):                    # tegen de achterrand, niet erover
            elco += Pos(x, y, z + 10) * Cylinder(6.3, 20)
    regeling = (blok(25, 14, z, 35, 20, z + 1.8)                 # SOIC-chip
                + blok(75, 5, z, 83, 12, z + 3) + blok(90, 5, z, 98, 12, z + 3)  # DPAK's
                + Pos(108, 9, z + 2.5) * Cylinder(3, 5)          # spoeltje
                + Pos(68, 24, z + 4.5) * Cylinder(2.5, 9))       # kleine elco
    return {
        "print": p,
        "klemmen": klemmen,
        "display": blok(MC_DISP_X1 - MC_DISP_B, MC_DISP_Y, z, MC_DISP_X1, MC_DISP_Y + MC_DISP_L, MC_DISP_H),
        "relais": blok(19, MC_B - 27, z, 49, MC_B - 2, MC_H)
                  + blok(52, MC_B - 27, z, 82, MC_B - 2, MC_H),
        "koelvinnen": koel,
        "elco": elco,
        "regeling": regeling,
        "stekkers": Pos(*MC_POT_STEKKER, z) * blok(-6.2, -3, 0, 6.2, 3, 7)     # 4p JST-XH: potmeter
                    + Pos(*MC_SCHAK_STEKKER, z) * blok(-MC_SCHAK_HALF, -MC_SCHAK_L / 2, 0, MC_SCHAK_HALF, MC_SCHAK_L / 2, 7),  # 3p JST-XH: wipschakelaar
    }


def motorcontroller() -> Part:
    """De motorcontroller als één deel (zie motorcontroller_stukken)."""
    p = Part()
    for s in motorcontroller_stukken().values():
        p += s
    return benoem(p, "Motorcontroller 60A", "green")


# --- Carrier (V9) ----------------------------------------------------------
# Posities uit de KiCad-import van de EasyEDA-print: X = x - 93.467, Y = 132.047 - y.
CAR_L, CAR_B = 113.41, 55.12
PCA_POS = (36.05, 24.13)       # linksonder van de PCA-print
LS_POS = (19.81, 40.64)        # midden U5


def carrier() -> Part:
    """Draagprint V9 met headers, C1 en R1, en de headers waar de modules op staan."""
    t = CARRIER_T
    p = blok(0, 0, 0, CAR_L, CAR_B, t)
    p += header(5, 3.93, 38.36, t, Axis.Y)             # J2 naar de EE04
    p += header(3, 108.20, 15.12, t, Axis.X)           # J1 relais
    p += header(3, 26.16, 12.58, t, Axis.X)            # J9
    p += blok(29.37, 17.30, t, 33.87, 19.80, t + 5)    # C1
    p += Pos(20.19, 18.55, t + 1.2) * Rot(0, 90, 0) * Cylinder(1.25, 6.3)  # R1
    # headers waar de modules op staan, plastic tussen carrier en module
    for x in (1.92, 60.34):                            # zijheaders van de PCA
        p += header(6, PCA_POS[0] + x, PCA_POS[1] + 12.83, t, Axis.Y, boven=0, onder=0)
    for dx in (-5.08, 5.08):
        p += header(6, LS_POS[0] + dx, LS_POS[1], t, Axis.Y, boven=0, onder=0)
    return benoem(p, "Carrier V9", "darkgreen")


ONDERDELEN = {
    "pca9685": pca9685,
    "xiao_esp32s3_plus": xiao,
    "epaper_2in66": epaper,
    "levelshifter_4ch": levelshifter,
    "relais_1ch": relais,
    "xl4015": xl4015,
    "motorcontroller_60a": motorcontroller,
}


def exporteer(map_: Path = HIER / "koopdelen") -> None:
    """Schrijft elk koopdeel als STEP naar map_ (standaard koopdelen/)."""
    for naam, maak in ONDERDELEN.items():
        export_step(maak(), map_ / f"{naam}.step")
        print(naam)


if __name__ == "__main__":
    exporteer()
