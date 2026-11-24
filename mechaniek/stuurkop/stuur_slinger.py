"""Stuurkop van de Fluisterboot: een servo (AGFRC B53DHS, sinds 22-11-2026) draait via een
rondsel (26) en een tandwiel (30) de as van een trollingmotor (RTR-Tech BF33, model in
fluistermotor.py). Alles om de as en om de koker is in twee helften gedeeld die je er omheen zet
en met bouten aan elkaar zet: over de as schuiven kan niet (kop en motor zitten ervoor).

    ../../py stuur_slinger.py              # printdelen: print/*.stl en step/*.step (~1 min)
    ../../py stuur_slinger.py --controle   # plus botsingstest en step/stuur_slinger.step (~10 min)
    FLSTR_KAP=1 ../../py stuur_slinger.py  # met de kap (optioneel)

Zie README.md voor de varianten, de montage en het printen.

Waar het aan vast zit: het zwarte ovale stuk waar de as vrij doorheen draait.
Dat hangt aan de kantelpen (rode hendel), kantelt mee en draait niet mee met
sturen. De naaf van het tandwiel loopt door als kraag met een sterknop: dat
vervangt de bestaande hoogteklem. Kantelen gaat tot ~55 graden; daarna komt
klem B op de rand van de bak (het zwarte stuk zelf raakt de beugel rond 75).

Printdelen (print/ en step/, al in printligging):
- tandwiel_a/b: 30 tanden (Ø 64, past binnen de bak bij kantelen), gedeeld door twee tandholtes. Twee M6-bouten dwars
  door de naaf trekken de helften om de as; tussen de helften blijft 1 mm
  spleet, zodat ze klemmen (de bore heeft 0,4 mm speling). Boven de naaf een
  kraag van 12 mm met de oude sterschroef (M6) radiaal erdoor (helft b, -y, recht
  tegenover het rondsel). De moer zit in een sleuf aan de binnenkant, vlak
  bij de as (van boven in te schuiven): aandraaien trekt de moer tegen 7 mm
  kraagwand in plaats van hem eruit te trekken. Hoogte
  verstellen: bouten 1-2 slagen los en de knop los, schuiven, eerst de knop
  vast en dan de bouten. Het tandwiel rust op de glijheuvel en draagt zo de
  as, zoals het sterknopblok nu. Bovenop de kraag een pijl op de naad,
  naar de helmstokkant: elke helft de helft ervan. Met de motor recht wijst
  hij naar het merkteken op de klem (van boven te zien);
- glijheuvel onder het tandwiel (04-10-2026, in plaats van een
  rollenlager of losse ring): bovenop klem A en B elk een halve ring
  (halve maan) met afgeronde randen, uit één stuk met de klem; naar de
  naad loopt hij geleidelijk af tot de klem, het hoogste punt ligt midden
  op elke helft. Het tandwiel
  glijdt erover met wat vet, zoals vroeger op het sterknopblok;
- klem_a/b: ovale klem om het zwarte stuk, zie klem_helften() voor hoe hij
  vastzit (M5-bouten, de bestaande vastzetschroef door een lip, parkers).
  Binnenin 1,5 mm fietsbinnenband. Merkteken (V-groef) op de kop van de
  brug aan de hendelkant: daar wijst de pijl op het tandwiel naar als
  de motor recht staat. Aan klem_a het deksel van het servohuis;
- servohuis: bak onder het deksel aan klem_a, zie servohuis() voor het
  afdichten. Printen met de open kant boven;
- meenemer: schijf met onderin een kamer voor de metalen servoschijf 25T en
  4 voorboorgaten voor zelftappers Ø 1,9 (van onder door de schijf, 06-11-2026), bovenop een
  zeskant pennetje met één nok op een hoek. Het geheel op de as van de servo
  met het middenschroefje, door het gat in het pennetje. Van onderen een
  ingesloten moer M6 in het pennetje voor de rondselbout (printpauze);
- rondsel: 26 tanden (30 : 26) met een naaf van 18 bovenop, schuift over het
  zeskant (het draaimoment gaat over zes vlakken) en past door de nok maar op
  één manier;
- rondselknop: sterknop op een M6-bout (28,5 lang), geklemd tussen de kop
  (verzonken bovenin) en een moer (onderin); de bout draait in de moer die
  ingesloten in het pennetje zit (pauze tijdens het printen) en klemt het
  rondsel omlaag (22-10-2026, was een geprinte dwarspen met een klikje: dat
  brak af). Ontkoppelen: knop eraf, rondsel omgekeerd terug (naaf onder),
  knop weer vast: de tanden staan 18 hoger, uit het tandwiel, en de motor
  draait vrij met de hand. Niets los. Terug: servo in het midden, motor recht
  (pijl naar het merkteken), rondsel met de tanden onder erop.
Sturen: ±75 graden (servo ±87); de servo begrenst de slag zelf, er zijn geen
aanslagen.

Koopdelen: servo B53DHS (25T) met een FEICHAO 8A UBEC, metalen servoschijf 25T + 4 zelftappers Ø 1,9 x 11,6 (13,4 met kop), 2 schroeven Ø 3,7 x 13,8,
M6-bout 28,5 lang met bolle kop + 2 moeren M6 (rondselknop), 2x M6x30 + moer
(tandwiel), moer M6 (kraag; de sterschroef wordt hergebruikt), 2x M5x35 + moer en 1x M5x10 + moer (klem), 1x bout 3,8x13,8 + moer (dwarsbalk), 4x parker
3,5x16, 4x M3x40 + moer (servohuis), kabelwartel M12 (PG7), strook fietsbinnenband.

Koker, wangen en as zijn geschat (fluistermotor.py, MEET DIT), en van de
servo's komen de maten uit de maattekening (± 0,2).

De servo houdt het roer op zijn plek (hij stuurt actief bij). Een analoge
servo meldt zijn stand niet terug: de stand is wat je hem stuurt. Echte
terugkoppeling krijg je met een draadje aan de loper van de potmeter in de
servo naar een ADC.
"""
import os
import sys
from math import cos, radians, sin, tan
from pathlib import Path

from bd_warehouse.gear import SpurGear
from build123d import (Align, Axis, Box, Circle, Color, Cone, Cylinder, FontStyle, Kind, Part, Plane, Polygon, Pos,
                       RegularPolygon, Rot, Text, Solid, Wire, export_step, export_stl, extrude, fillet, offset)

import fluistermotor as fm
from fluistermotor import blok, langs_x, langs_y

HIER = Path(__file__).parent

SPLEET = 0.5                          # halve spleet tussen de helften
# kleiner dan de wormwielversie: past binnen de bak (72 mm) als hij kantelt
# rondsel 26 tanden: het servo-armpje (Ø 38) past er binnen de tandvoet (Ø 47),
# en het servohuis komt ver genoeg naar buiten om naast de wang van de beugel
# te hangen (die gaat tot y = 41, het huis begint op 42)
MODULE = 2.0
TANDEN_AS, TANDEN_MOTOR = 30, 26      # module 2: tandwiel Ø 64, rondsel Ø 56, 30 : 26
HART = MODULE * (TANDEN_AS + TANDEN_MOTOR) / 2 + 0.3   # 56 + 0,3 tandspeling (geprinte tanden)
# bolle tanden op het rondsel (12-10-2026): elke flank loopt naar boven en onder
# in een boog (parabool) 0,25 mm terug. Kantelt de as door speling (tot ~2,4
# graden), dan raken de tanden nog in het midden in plaats van op een hoekje,
# en duwt de scheve ingrijping het rondsel minder van het zeskant af
BOLLING = 0.25
RONDSEL_HOEK = 90.0                   # rondsel en servo opzij, recht naast de as
RONDSEL_X = HART * cos(radians(RONDSEL_HOEK))        # 0
RONDSEL_Y = HART * sin(radians(RONDSEL_HOEK))        # 56
UITSLAG = 75.0                        # roer ±75 graden: servo ±87 (30 : 26); was ±60 tot 12-10-2026
DEELHOEK = 180 / TANDEN_AS            # 6 graden: deelvlak door twee tandholtes
M5, M5_KOP, M5_MOER = 2.75, 5.0, 4.7  # gat, verzinking kop, zeskant moer (hoekmaat)
M6, M6_KOP, M6_MOER = 3.2, 5.5, 5.8   # tandwielbouten: draad 5,8 gemeten, moer 9,8 sleutelmaat
M6_GREEP = 16.0                       # tussen kop en moer: M6x25 steekt 4 mm, M6x30 9 mm door de moer
M3, M3_KOP, M3_MOER = 1.65, 3.2, 3.3  # gat, verzinking kop, zeskant moer (hoekmaat)
NAAF_R = 27.0                         # 1 mm vrij van de tandkoppen van het rondsel
BAND = 1.0                            # ruimte voor rubber (fietsbinnenband) in de klem: 1,5 dik, dus
                                      # 0,5 voorgespannen (04-10-2026: was 2,0, klemde te weinig)
WAND = 6.0                            # buitenmaat gelijk gebleven (BAND + WAND = 7)
KLEM = (fm.ZWENKBUS[0] + 0.5, fm.ZWENKBUS[1])           # om het ovaal, 22 hoog
# boven het zwarte stuk een kokertje met een raam aan de hendelkant: daarin
# klapt de rode hendel op tot tegen de as (52,2 boven de onderkant). Boven het
# raam een dichte brug met het rollenlager; tandwiel en servo staan daarboven.
HENDEL = fm.hendel_maat()             # draaipunt x, z, lengte, hoek opgeklapt
HENDEL_VRIJ = HENDEL[2] + 1.5         # straal van het raam om het draaipunt
BRUG_DIK = 12.0                       # brug boven het raam: twee lagen van 6 (overlapnaad, verticale M5)
KOKER = (7.0, 0.0, 7.0)               # wand, vloer op het zwarte stuk, wangen naast het raam (03-10-2026: dikker, er is 6-8 mm plek;
                                      # massief: rust rondom op het zwarte stuk, 03-10-2026)
RAAM_B = fm.HENDEL_B + 3.0            # breedte van het raam boven het zwarte stuk (alleen waar de hendel gaat)
RING_H = max(fm.obstakel_hoogte() + 3.5, HENDEL[1] + HENDEL_VRIJ + BRUG_DIK - fm.ZWENKBUS[1])
# glijheuvel bovenop de klem, onder het tandwiel: straal binnen (= asgat)/buiten,
# hoogte, afronding van de randen bovenop (het tandwiel staat even hoog als
# met het rollenlager)
# glijbus om de as in de brug en de glijheuvel (12-10-2026: de bovenkant van
# klem A/B wiebelde bij sturen, want hij hing los om de as). Van de onderkant van
# de brug tot de bovenkant van de heuvel 0,3 ruimer dan de as (straal); daaronder
# blijft het asgat AS_VRIJ ruim. Geen kogellager: dat moet in één stuk over de as,
# en de as draait maar ±60 graden en schuift voor de diepte. Met vet.
# 13-10-2026: de geprinte bus (0,3) had merkbaar speling; de gebruiker vraagt de wand 0,5 naar binnen.
# In het model is de bus nu 0,2 krapper dan de as (Ø 28,4 om Ø 28,8): de print valt ruimer uit en de
# as is glad. Pas dit terug aan als hij te strak zit.
BUS_SPEL = -0.2
HEUVEL = (fm.AS_D / 2 + BUS_SPEL, 25.2, 5.0, 2.0)
# naar de naad tussen klem A en B loopt de heuvel geleidelijk af tot de
# bovenkant van de klem (daar haakte het eerder): over zoveel mm vanaf de naad,
# als een S-bocht. Het hoogste punt ligt midden op elke klemhelft (04-10-2026)
HEUVEL_HELLING = 18.0
# merktekens voor het midden: verhoogde pijl bovenop de kraag van het tandwiel,
# op de naad (DEELHOEK, de naad gaat door tandholtes), met de punt naar de
# helmstokkant; van boven te zien (04-10-2026, was een ribbel langs de zijkant).
# Breedte steel, breedte en lengte kop, hoogte. Op de kop van de brug van de
# klem een V-groef in dezelfde richting: diepte
MERK_PIJL = (3.0, 10.0, 7.0, 1.2)
MERK = 0.8
# pijl bovenop de tanden van het rondsel (rond de naaf), wijst naar voren (zoals de pijl op het
# tandwiel) als de servo in het midden staat (in het model: haaks op de nok). Na het verdraaien van
# de servo zonder rondsel: centreren, kop met de pijl naar de V-groef, rondsel erop met deze pijl
# dezelfde kant op (27-10-2026).
# Steel, breedte en lengte kop, hoogte; van de naaf tot 1 mm binnen de tandvoet
RONDSEL_PIJL = (3.0, 8.0, 5.0, 1.2)
# 27-10-2026: die pijl wijst toch naar voren, net als die op het tandwiel; ernaast in een boog
# "NAAR" en "VOREN" (pijl ertussen), verhoogd als de pijl; zelfde dag "RICHTING" en "BOOT". Letterhoogte (font), voet op straal
# (tandwiel, rondsel); letters 0,25 dikker (AGENTS §8). Koppen naar binnen: leesbaar als je er
# van voren naar kijkt (was eerst andersom, 27-10-2026)
TEKST = ((4.2, 24.0), (5.0, 19.5))   # (letterhoogte, voet) tandwiel; rondsel. Tandwiel 4,2 en verder
# naar buiten: RICHTING liep anders tot in de moersleuf van de sterknop
# uitsparing aan de hendelkant voor de houder van de rode hendel: breedte, hoogte (0,5 ruimte)
HOUDER_VRIJ = (fm.STEUN_B + 1.0, fm.HOUDER_H + 0.5)
# oor aan de voorkant (-x) met de M5: zoveel vlees om de moer naar buiten en
# tussen moer en deelvlak (03-10-2026 trok de moer door de wand: was 0,3 en 3,5)
OOR = (8.0, 6.0)
# onderste verbinding aan de hendelkant: dwarsbalk buiten de houder en de
# hendel, met een verticale M5 door een overlapnaad (A onder, B boven): x van/tot,
# onder/boven k0. Na de paspoeven van 03-10-2026: eerst 35 mm korter, toen
# weer 8 langer; 12,5 hoog: de bout steekt net door de moer. 26-10-2026: armen en balk 5 verder
# naar buiten (was 30,5), de rode klip van de hendel had te weinig speling
BALK = (fm.AS_D / 2 + 35.5, fm.AS_D / 2 + 35.5 + 12.0, -6.0, 6.5)
# bout door de dwarsbalk: draad Ø, lengte, moer sleutelmaat, moer dikte (03-10-2026)
BALK_BOUT = (3.8, 13.8, 6.8, 3.2)
# onderkant van klem A en B: alles loopt door tot de onderkant van de dwarsbalk,
# dan ligt de klem plat op het bed zonder support (03-10-2026)
ONDER = KLEM[0] + BALK[2]
# kuiltje in de klemwand waar de naaf van de draaiknop van de vastzetschroef in zakt: Ø, diep.
# 26-10-2026: de knop stond tegen de klem voordat de punt de motor stevig vastzette, "een paar mm"
# erbij. Naaf Ø ~14 (geschat uit de knop Ø 32), dus Ø 20; de wand is 7 dik (1 rubber + 6 wand), 3 wand blijft
KNOP_KUIL = (20.0, 3.0)
AS_VRIJ = 2.5                         # asgat in de ring van de klem: zoveel ruimer dan de as (straal)
HEUVEL_TOP = KLEM[1] + RING_H + HEUVEL[2]                    # bovenkant van de glijheuvel
WIEL = (HEUVEL_TOP, HEUVEL_TOP + 12)                         # tandwiel op de glijheuvel
NAAF = (WIEL[1], WIEL[1] + 18)
KRAAG = (NAAF[1], NAAF[1] + 12)       # hoogteklem: kraag op de naaf met de sterknop erdoor
SPEL = 0.4                            # speling van de bore om de as
KNOP_Z = (KRAAG[0] + KRAAG[1]) / 2    # hoogte van de sterknop-as
# de sterschroef van de oude hoogteklem wordt hergebruikt: draad Ø 5,8 (M6),
# 20 lang onder de knop, moer 9,8 sleutelmaat (gemeten 02-10-2026)
KNOP_DRAAD, KNOP_LENGTE = 5.8, 20.0
KNOP_GAT = 3.15                       # radiaal schroefgat Ø 6,3
MOER = (9.8, 5.0)                     # sleutelmaat, dikte (dikte is de M6-norm: MEET DIT)
MOER_SLEUF = (MOER[0] + 0.3, MOER[1] + 0.3, 2.0)   # breedte, dikte, afstand tot de bore
KNOP_D, KNOP_DIK = 22.0, 12.0

# Servo; tekening in de lengte langs x, as op x = 0, het huis naar -x (de as
# zit aan de kabelkant). De B53DHS zit erin; de TK-20MG blijft nodig omdat klem A
# met het servodeksel voor zijn maten geprint is (DEKSEL_SERVO). Beide hebben een
# 25-tands Futaba-as, dus schijf, meenemer en rondsel zijn gelijk.
# naaf: hoogste ronde verhoging om de as (straal, hoogte boven het huis).
# kabel: dikte (in y en z) en lengte (in x) van de kabeltule, onderkant en
# hart van de wartel boven de onderkant van de servo.
SERVOS = {
    # TK-20MG (TianKongRC, IP66): 20 kg·cm bij 6 V, metalen tandwielen, 2,8-3,6 A
    # blokkeerstroom, 180 graden over 500-2500 µs. Maten uit de maattekening van de
    # datasheet (± 0,2): huis 40 x 20,5 x 35,8, oren 54 lang, onderkant flens op
    # 25,5, gaten Ø 4,3 op 48 x 10, as 10 van de kopse kant. Bovenop een ring Ø 14
    # (1 hoog) en Ø 10,5 tot 2 boven het huis: hier als één ring Ø 14 x 2. Spline
    # Ø 5,9 tot 6,5 boven het huis. Kabeltule: hart 25 onder de bovenkant van het
    # huis, dus 10,8 boven de onderkant; rond, Ø 7 en 2 uit het huis (gemeten
    # 12-10-2026).
    "TK-20MG": dict(huis=(40.0, 20.5, 35.8), as_=10.0, flens=(54.0, 2.5, 25.5),
                    oren_gat=(48.0, 10.0, 2.15), naaf=(7.0, 2.0), spie=(2.95, 6.5),
                    kabel=(7.0, 2.0, 7.3, 10.8)),
    # AGFRC B53DHS (sinds 22-11-2026; de TK-20MG latchte bij snelle slagen): 19 kg·cm bij 6 V,
    # titanium tandwielen, alu huis, alleen spatdicht, 180 graden over 500-2500 µs. Maten uit de
    # maattekening (scan 22-11-2026): huis 40 x 20 x 42,3, oren 54 lang, onderkant flens 30,7 boven
    # de onderkant, flens 2,5, gaten Ø 4,5 op 48 x 10, as 10,2 van de kopse kant (9,8 uit het midden).
    # Verhoging om de as tot 43,6 (1,3 boven het huis), Ø ~11,6 (afgelezen); spline Ø 5,92, 4,1
    # daarboven. Kabeltule onderaan de kopse kant aan de askant, afgelezen uit de tekening: hart ~4,8
    # boven de onderkant, ~5,5 uit het huis, Ø ~6 (MEET DIT). Wartel op de hoogte van de onderkant
    # van de servo: daaronder ligt de UBEC (UBEC hieronder).
    "B53DHS": dict(huis=(40.0, 20.0, 42.3), as_=9.8, flens=(54.0, 2.5, 30.7),
                   oren_gat=(48.0, 10.0, 2.25), naaf=(5.8, 1.3), spie=(2.96, 5.4),
                   kabel=(6.0, 5.5, 1.8, 0.0)),
}
# klem A met het servodeksel is geprint voor de TK-20MG (12-10-2026): deksel, boutgaten en de
# buitenmaat van de bak komen altijd uit die maten; alleen de servo zelf en de binnenkant van de bak
# volgen SERVO_TYPE (FLSTR_SERVO=TK-20MG geeft de oude servo, naar print_tk20mg/)
DEKSEL_SERVO = "TK-20MG"
STANDAARD_SERVO = "B53DHS"
SERVO_TYPE = os.environ.get("FLSTR_SERVO", STANDAARD_SERVO)
UIT = HIER / ("print" if SERVO_TYPE == STANDAARD_SERVO else "print_" + SERVO_TYPE.lower().replace("-", ""))
STEP_UIT = HIER / "step"              # STEP per printdeel en de samenstelling, voor andere CAD-programma's
MET_KAP = os.environ.get("FLSTR_KAP") == "1"         # kap meenemen (optioneel)
STEMPEL = UIT / "controle.json"       # uitslag van de laatste --controle, met de vingerafdruk van het model


def vingerafdruk() -> str:
    """Hash van alles waar de vorm van afhangt: als die verandert, geldt een
    eerdere botsingstest niet meer."""
    import hashlib
    h = hashlib.sha256()
    for f in ("stuur_slinger.py", "fluistermotor.py", "scan/zwart_profiel.json"):
        if (HIER / f).exists():
            h.update((HIER / f).read_bytes())
    h.update(f"{SERVO_TYPE} {MET_KAP}".encode())
    return h.hexdigest()[:16]


def controle_status() -> dict:
    """Of de botsingstest voor dit model gedraaid heeft: status ok, botsingen,
    verouderd of nooit."""
    import json
    if not STEMPEL.exists():
        return dict(status="nooit")
    st = json.loads(STEMPEL.read_text())
    if st.get("model") != vingerafdruk():
        return dict(st, status="verouderd")
    return st
_s = SERVOS[SERVO_TYPE]
SERVO = _s["huis"]                    # lengte, breedte, hoogte van het huis (zonder as)
SERVO_AS = _s["as_"]                  # as uit het midden van het huis
FLENS = _s["flens"]                   # lengte over de oren, dikte, hoogte van de onderkant
OREN_GAT = _s["oren_gat"]             # gatafstand langs, dwars, Ø/2 (voor de meegeleverde schroefjes)
SERVO_NAAF = _s["naaf"]               # ronde verhoging om de as: straal, hoogte
SPIE = _s["spie"]                     # 25T Futaba-as: straal, hoogte boven het huis
# zesarmig armpje (Futaba-maat, uit de doos; sinds 03-11-2026 vervangen door de servoschijf, maar
# ARM_NAAF/ARM_DIK bepalen nog SERVO_TOP en de hoogte van het geprinte deksel): MEET DIT
ARM_R, ARM_B, ARM_DIK = 19.0, (6.5, 4.5), 2.2          # tot de punt, breedte voet/punt, dikte
ARM_NAAF = (5.75, 4.3, 2.0)           # naaf: straal, onder de armen, boven de armen
ARM_GATEN = (7.4, 10.4, 13.4)          # gaatjes per arm: buitenste gemeten 04-10-2026, de andere twee MEET DIT
ARM_SCHROEF = 13.4                    # 3 schroefjes door het buitenste gaatje in de meenemer (gemeten 04-10-2026, was 16,5)
# meenemer onder het rondsel: schijf met de kamer voor het armpje, vierkant pennetje
MEE_R, MEE_H = 23.5, ARM_DIK + 3.5    # straal (tot de tandvoet van het rondsel: draagt het helemaal,
                                      # 04-10-2026, was 20,5), dikte van de schijf (3,5 vlees voor de schroefjes)
PEN_R = 8.0                           # zeskant pennetje door het rondsel: halve sleutelmaat (gat 0,25 ruimer)
PEN_HOEK = PEN_R / cos(radians(30))   # tot de hoek van het zeskant (9,2)
# nok op een hoek van het zeskant, in een sleuf in het rondsel: het rondsel past
# er maar op één manier op, dus het midden van de servo blijft het midden van het
# roer; het draaimoment gaat over de zes vlakken (04-10-2026, was een rond pennetje
# met alleen de nok): breedte, hoe ver hij voorbij de hoek uitsteekt, speling
PEN_NOK = (4.0, 2.0, 0.25)
# rondsel vast met een sterknop op een eigen bout (22-10-2026; de geprinte
# dwarspen met een klikje brak af). Verzinkte bout, ronde kop. De knop zit
# geklemd tussen de kop (verzonken bovenin) en een moer (zeskant onderin): de
# knop draait er niet om. Een tweede moer zit ingesloten in het pennetje: de
# print pauzeert boven de kamer, moer erin, verder printen (22-10-2026; uitwijk
# zonder pauze in AGENTS.md)
BOUT = (5.7, 28.5, 9.3, 4.0)          # M6: draad Ø, lengte met kop, kop Ø, kophoogte (gemeten 22-10-2026)
BOUT_MOER = (9.8, 3.7)                # M6-moer: sleutelmaat, dikte (gemeten 22-10-2026; dunner dan de norm)
# naaf bovenop het rondsel: omgekeerd erop (naaf onder) staan de tanden zo veel
# hoger, uit het tandwiel; de knop klemt dan op dezelfde hoogte. Bij 17 raakte
# het geparkeerde rondsel bij 55 graden kantelen nog net het tandwiel
RONDSEL_NAAF = (13.5, 18.0)           # straal, hoogte
STAPEL_TOP = WIEL[1] + RONDSEL_NAAF[1]   # bovenkant van het rondsel = onderkant van de knop
PEN_TOP = STAPEL_TOP - 0.5            # de knop drukt op het rondsel, niet op het pennetje
KNOP_R = (13.0, 3.0)                  # rondselknop: straal, filament tussen moer en kop (wordt geklemd)
MOER_HUIS = PEN_TOP - 9.0             # bovenkant van de moerkamer: 9 mm vlees boven de moer
MOER_KAMER = -(-(BOUT_MOER[1] + 0.2) // 0.2) * 0.2   # kamer, naar boven afgerond op lagen van 0,2: 9,0 tot 13,0 in printligging
# hoogtes: armpje in de meenemer, naaf 0,5 boven de verhoging van de servo
ARM_Z = WIEL[0] - MEE_H               # onderkant van het armpje
_d = SERVOS[DEKSEL_SERVO]             # maten waarmee het deksel van klem A geprint is
SERVO_TOP = ARM_Z - ARM_NAAF[1] - _d["naaf"][1] - 0.5           # bovenkant van de TK-20MG = plafond van het deksel - 1
D_BODEM = SERVO_TOP - _d["huis"][2]   # onderkant van de TK-20MG (deksel en bak zijn daarop gemaakt)
# de echte servo hangt aan zijn flens in dezelfde kamer van het deksel; is hij boven de flens hoger
# dan het deksel toelaat (plafond = SERVO_TOP + 1), dan zakt hij zoveel: de pakking onder de flens
# vangt dat op. B53DHS: flens tot bovenkant 11,6 tegen 11,3 ruimte, dus 0,3 lager (22-11-2026)
SERVO_BODEM = min(D_BODEM + _d["flens"][2] - FLENS[2], SERVO_TOP + 1.0 - SERVO[2])
S_TOP = SERVO_BODEM + SERVO[2]        # bovenkant van het huis van de echte servo
# metalen servoschijf 25T (TinyTronics, maattekening 03-11-2026) i.p.v. het armpje: naaf Ø 9 x 2,5 op de
# servo, flens Ø 20 x 2 erboven, 4x M3 met draad op steek Ø 14. Vier zelftappers Ø 1,9 van onderaf door de
# flens (los door de M3-draad) tappen zich in de meenemer (06-11-2026, was 4x M3x6 bolkop als stiften, maar
# de kop Ø 5,7 op r 7 raakte de naaf Ø 9). Volgorde: meenemer op de schijf schroeven, samen op de as, de
# middenschroef met een dunne schroevendraaier door het pennetje. Rondsel en tandwiel blijven zoals geprint.
# De armpjesmaten (ARM_*) blijven: daar hangt SERVO_TOP van af (deksel geprint).
SCHIJF = (10.0, 2.0, 4.5, 2.5)        # flens straal, dikte; naaf straal, hoogte
SCHIJF_STEEK = 7.0                    # gaten M3 op deze straal, 4 stuks, 90 graden
# draaistand van de 4 gaten t.o.v. het zeskant pennetje: 15° naast een hoek, dan blijft er bij alle vier
# zoveel mogelijk vlees tot de zijvlakken (de schroefpunten zitten 4 mm in het pennetje). De schijf gaat
# toch per 14,4° op de spline; het midden zet je met de servo in het midden, net als eerst.
SCHIJF_HOEK = RONDSEL_HOEK - 180 / TANDEN_MOTOR - 15.0
SCHIJF_Z = SERVO_TOP + 2.5            # onderkant van de naaf: rust op de verhoging (2) + 0,5. MEET DIT
SCHIJF_TOP = SCHIJF_Z + SCHIJF[3] + SCHIJF[1]
# zelftapper (gemeten 06-11-2026): 13,4 lang met kop, Ø 1,9, steekt 9,6 boven de flens uit, dus 11,6 onder
# de kop en een kop van 1,8. Kop Ø: MEET DIT. Te lang? Afzagen kan; het gat blijft dan gewoon dieper.
STIFT = (1.9, 11.6, 3.8, 1.8)         # draad Ø, lengte onder de kop, kop Ø (MEET DIT), kophoogte
STIFT_GAT = 1.6                       # voorboorgat in de meenemer: de zelftapper snijdt zijn eigen draad
SCHIJF_SPEL = 0.3                     # speling om de flens en om de kop van de middenschroef
MIDDENSCHROEF = (6.0, 2.5)            # kop van de servoschroef: Ø, hoogte. MEET DIT
MEE_ONDER = SERVO_TOP + 4.8           # onderkant van de meenemer (was de rand onder het armpje): 1,3 boven het deksel
FLENS_Z = (D_BODEM + _d["flens"][2], D_BODEM + _d["flens"][2] + _d["flens"][1])   # kamer in het deksel
S_FLENS = SERVO_BODEM + FLENS[2]      # onderkant van de flens van de echte servo
PAKKING = 1.0                         # binnenband tussen bak, flens en deksel
SPEL_S = 0.6                          # speling om het servohuis (0,3 was erg strak, 03-10-2026)
# de kabel komt onderaan uit de kopse kant (aan de askant), met een stekkertje
# of tule (SERVOS); de wartel zit er recht achter
STEKKER = _s["kabel"][:2]             # dikte (in y en z), lengte (in x)
STEKKER_Z = _s["kabel"][2]            # onderkant boven de onderkant van de servo
WARTEL_Z = _s["kabel"][3]             # hart van de wartel boven de onderkant van de servo
KABEL = max(STEKKER[1], 6.0) + 6.0 + 5.0   # ruimte aan de kabelkant: stekker (min. 6) plus wartelmoer, plus 5 mm
                                      # (03-10-2026: het huis mag aan de bootkant 5 mm verder uitsteken)
WAND_S = 3.0
# buitenmaat van de bak volgt het deksel (TK-20MG-maten, geprint)
_D_KABEL = max(_d["kabel"][1], 6.0) + 6.0 + 5.0
BAK_X = (-_d["as_"] - _d["flens"][0] / 2 - 8.5, _d["huis"][0] / 2 - _d["as_"] + SPEL_S + _D_KABEL + 8.5)
KABEL_EIND = BAK_X[1] - 8.5           # einde van de kamer aan de kabelkant (wartelwand 8,5 met de boutgaten)
BAK_Y = 14.0                          # halve breedte: blijft naast de wang van de beugel
# UBEC (FEICHAO 8A, 6 V, 7-25,5 V in; 22-11-2026): plat onder de servo in een eigen laag van de bak, de
# draden langs de kabelkant omhoog. Gemeten 22-11-2026: 66 lang met de uitstekende pinheaders, 22 breed,
# 12 dik; de gebruiker buigt/soldeert de headers zodat hij 55 lang wordt (66 past niet tussen de bouten).
# Laag: UBEC + 5 mm kabelruimte tussen UBEC en servo (gebruiker 22-11-2026), 0,5 vrij per kant.
UBEC = (55.0, 22.0, 12.0)
UBEC_KABEL = 5.0                      # ruimte voor draden boven de UBEC, onder de servo
UBEC_LAAG = UBEC[2] + UBEC_KABEL
UBEC_Y = UBEC[1] / 2 + 0.5            # halve breedte van de UBEC-laag (wand blijft 2,5)
BAK_Z = (SERVO_BODEM - 0.5 - UBEC_LAAG - 4, FLENS_Z[0] - PAKKING)                        # bodem 4 dik
# de bak is dieper dan met de TK-20MG: de moeren van de M3x40 zitten in een zeskant koker van onderaf,
# op dezelfde hoogte als in het oude huis (moer bovenaan de koker), zodat de M3x40 blijven passen
DEKSEL_Z = (FLENS_Z[0], SERVO_TOP + 3.5)
MOER_TOP = D_BODEM - 2.0              # bovenkant moerkoker: zoals in het huis voor de TK-20MG (bodem D_BODEM - 5, kamer 3 hoog)
BOUTEN = [(x, y) for x in (BAK_X[0] + 4.25, BAK_X[1] - 4.25) for y in (-10.0, 10.0)]
# servo met zijn eigen schroeven vast door de oren in de bak: schroef Ø 3,7 x 13,8
# (met kop), zonder punt; de schroef snijdt zelf draad in het voorgat
OOR_SCHROEF = (3.7, 13.8, 3.2, 10.0, 3.9)   # draad Ø, lengte, voorgat Ø, diepte, kop straal (+ruimte)
OREN = [(-SERVO_AS + x * OREN_GAT[0] / 2, y * OREN_GAT[1] / 2) for x in (-1, 1) for y in (-1, 1)]
D_OREN = [(-_d["as_"] + x * _d["oren_gat"][0] / 2, y * _d["oren_gat"][1] / 2) for x in (-1, 1) for y in (-1, 1)]
# 03-11-2026 (optie a): alleen de oren aan de overkant worden geschroefd. Aan de kabelkant zat de tule
# 1,5 mm naast de oorgaten; de randjes ertussen lieten 0,3 per kant over en de servo kwam er slecht uit.
# Daar nu alleen smalle stroken langs de wand onder de punten van de oren; het deksel klemt de flens.
# Uitwijkroute (optie b): ook daar schroeven, in een los zadeltje dat je na de servo erin legt.
OREN_VAST = [(x, y) for x, y in OREN if x < -SERVO_AS]
TULE_GLEUF = 7.0                      # halve breedte van de gleuf voor de tule: Ø 7 + 3,5 per kant (MEET DIT: blob)
# kap over rondsel en tandwiel (servokant, y > 0): binnenmaat 3 mm vrij van de tandkoppen
KAP_WAND = 2.0
KAP_R = (MODULE * (TANDEN_AS + 2) / 2 + 3, MODULE * (TANDEN_MOTOR + 2) / 2 + 3)   # om as, om rondsel
KAP_Z = (KLEM[1] + RING_H + 0.3, WIEL[1] + 3)        # onderkant rok (net boven het oor), onderkant dak
KAP_GAT = (NAAF_R + 2, MODULE * (TANDEN_MOTOR + 2) / 2 + 1.5)   # gaten in het dak: naaf, rondsel
# pootjes (x, y, onderkant): twee klikken op een pen op het servodeksel, de
# kap rust verder op de rok (het oor aan de hendelkant is er niet meer)
KAP_POTEN = [(-34.0, RONDSEL_Y - 10, None), (-34.0, RONDSEL_Y + 10, None)]
# klikpen op het servodeksel: straal, hoogte, bult, breedte van de sleuf
KLIK = (2.9, 8.0, 0.3, 1.4)


def zeskant(r, lengte) -> Part:
    return extrude(RegularPolygon(r, 6), lengte / 2, both=True)


def helft(p: Part, kant: int, hoek=0.0, as_="y") -> Part:
    """Deel p door het vlak door de z-as; kant +1 of -1. as_ = de richting
    loodrecht op het deelvlak, voor hoek = 0."""
    if as_ == "y":
        mes = blok(-300, SPLEET, 0, 300, 300, 2000) if kant > 0 else blok(-300, -300, 0, 300, -SPLEET, 2000)
    else:
        mes = blok(SPLEET, -300, 0, 300, 300, 2000) if kant > 0 else blok(-300, -300, 0, -SPLEET, 300, 2000)
    return p & Rot(0, 0, hoek) * mes


def merk_tandwiel() -> Part:
    """Pijl en RICHTING / BOOT bovenop de kraag van het tandwiel (verhoogd); los, voor de tweede kleur
    in de 3MF (merk_3mf.py)."""
    # pijl op de naad, punt naar de helmstokkant (voren)
    # (wordt mee gedeeld: A en B elk de helft)
    steel, kb, kl, hoog = MERK_PIJL
    r0, r1 = fm.AS_D / 2 + SPEL + 1.0, NAAF_R - 1.0       # van de bore tot de rand
    pijl = Polygon((r0, -steel / 2), (r1 - kl, -steel / 2), (r1 - kl, -kb / 2), (r1, 0),
                   (r1 - kl, kb / 2), (r1 - kl, steel / 2), (r0, steel / 2), align=None)
    merk = Rot(0, 0, DEELHOEK) * pijl
    (g, rt), _ = TEKST                                    # RICHTING op de ene helft, BOOT op de andere
    for woord, kant in (("RICHTING", -1), ("BOOT", 1)):
        merk += boogtekst(woord, rt, DEELHOEK + kant * (kb / 2 + 1.5) / rt * 57.2958, kant, g)
    return Pos(0, 0, KRAAG[1] - 0.01) * extrude(merk, hoog + 0.01)


def tandwiel_helften() -> tuple[Part, Part]:
    z0, z1 = WIEL
    n0, n1 = NAAF
    w = Pos(0, 0, (z0 + z1) / 2) * SpurGear(module=MODULE, tooth_count=TANDEN_AS,
                                             pressure_angle=20, thickness=z1 - z0)
    w += Pos(0, 0, (n0 + KRAAG[1]) / 2) * Cylinder(NAAF_R, KRAAG[1] - n0)
    w -= Pos(0, 0, (z0 + KRAAG[1]) / 2) * Cylinder(fm.AS_D / 2 + SPEL, KRAAG[1] - z0 + 2)
    # bouten dwars op het deelvlak, kop verzonken aan +y, moer aan -y
    zb = (n0 + n1) / 2
    gaten = Part()
    for xb in (-20.0, 20.0):
        gaten += Pos(xb, 0, zb) * langs_y(Cylinder(M6, 80))
        gaten += Pos(xb, M6_GREEP / 2 + 12, zb) * langs_y(Cylinder(M6_KOP, 24))
        gaten += Pos(xb, -M6_GREEP / 2 - 12, zb) * Rot(90, 0, 0) * zeskant(M6_MOER, 24)
    w -= Rot(0, 0, DEELHOEK) * gaten
    w += merk_tandwiel()
    # sterknopgat en moersleuf pas NA het splitsen boren: in het hele wiel geeft
    # het raakpunt van bore en schroefgat een micro-scherf en faalt helft b.
    # De moer staat aan de binnenkant, vlak bij de as, in een sleuf vanaf de
    # bovenkant van de kraag: de knop trekt hem bij aandraaien tegen de wand
    knop = Pos(0, -NAAF_R, KNOP_Z) * langs_y(Cylinder(KNOP_GAT, 60))
    breed, dik, afstand = MOER_SLEUF
    y0 = fm.AS_D / 2 + SPEL + afstand
    hoekmaat = MOER[0] / 3 ** 0.5 + 0.15                 # halve hoogte van de staande moer
    knop += blok(-breed / 2, -(y0 + dik), KNOP_Z - hoekmaat, breed / 2, -y0, KRAAG[1] + 1)
    return helft(w, 1, DEELHOEK), helft(w, -1, DEELHOEK) - knop


def heuvel() -> Part:
    """Glijheuvel bovenop de klem: ring om het asgat met afgeronde randen
    bovenop; wordt met de klem gedeeld, dus elke helft een halve maan. Bij de
    naad (y = 0) loopt hij in een S-bocht af tot de bovenkant van de klem,
    zodat A en B daar op gelijke hoogte uitkomen."""
    from math import cos, pi
    r0, r1, hoog, rond = HEUVEL
    z0 = HEUVEL_TOP - hoog
    h = Pos(0, 0, HEUVEL_TOP - (hoog + 1) / 2) * (Cylinder(r1, hoog + 1) - Cylinder(r0, hoog + 1))
    h = fillet(h.edges().group_by(Axis.Z)[-1], rond)
    lang, n = HEUVEL_HELLING, 24
    bocht = [(lang * i / n, z0 + hoog * (1 - cos(pi * i / n)) / 2) for i in range(n + 1)]
    punten = [(-y, z) for y, z in reversed(bocht[1:])] + bocht
    vorm = Plane.YZ * Polygon(*punten, (lang, HEUVEL_TOP + 2), (-lang, HEUVEL_TOP + 2), align=None)
    return h - extrude(vorm, r1 + 2, both=True)


def boogtekst(woord: str, r: float, hoek: float, kant: int, grootte: float):
    """Woord in een boog op z = 0, voet op straal r, de koppen naar binnen: te lezen van buitenaf,
    voor de pijl staand (tegen de klok in). Begint bij `hoek` en loopt tegen de klok in (kant = +1,
    het woord erna) of eindigt daar (kant = -1, het woord ervoor). Plat (Sketch): samen met de pijl
    in één keer extruderen, letter voor letter erbij tellen gaf een ongeldig deel."""
    breed = [grootte * {" ": 0.45, "I": 0.5}.get(c, 0.8) for c in woord]
    stap = [b / (r - grootte * 0.35) * 57.2958 for b in breed]     # gemeten halverwege de letters
    a = hoek if kant > 0 else hoek - sum(stap)                     # hoek waar de eerste letter begint
    uit = None
    for c, st in zip(woord, stap):
        a += st / 2
        if c != " ":
            letter = offset(Text(c, font_size=grootte, font_style=FontStyle.BOLD,
                                 align=(Align.CENTER, Align.MIN)), 0.25)
            l = Rot(0, 0, a) * Pos(r, 0, 0) * Rot(0, 0, 90) * letter
            uit = l if uit is None else uit + l
        a += st / 2
    return uit


def sterknop() -> Part:
    """Oude sterschroef (M6, 20 lang) door de kraag van helft b, aangedraaid:
    de punt tegen de as, de knop staat dan 6 mm van de kraag af."""
    y_knop = fm.AS_D / 2 + KNOP_LENGTE
    schacht = Pos(0, -(fm.AS_D / 2 + y_knop) / 2, KNOP_Z) * langs_y(Cylinder(KNOP_DRAAD / 2, KNOP_LENGTE))
    return schacht + Pos(0, -y_knop, KNOP_Z) * Rot(90, 0, 0) * fm.sterknop(KNOP_D, KNOP_DIK)


def _omhulsel(punten):
    """Convex omhulsel (monotone chain), tegen de klok in."""
    punten = sorted(set((round(x, 3), round(y, 3)) for x, y in punten))
    def kruis(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    onder, boven = [], []
    for q in punten:
        while len(onder) >= 2 and kruis(onder[-2], onder[-1], q) <= 0:
            onder.pop()
        onder.append(q)
    for q in reversed(punten):
        while len(boven) >= 2 and kruis(boven[-2], boven[-1], q) <= 0:
            boven.pop()
        boven.append(q)
    return onder[:-1] + boven[:-1]


def brug() -> Part:
    """Vloeiende overgang van de ronde klem naar het servodeksel: omhulsel van
    de buitenkant van de klem (+y) en het deksel. Onder het deksel alleen tot
    de bak, zodat die er los onder past."""
    from math import cos, pi, sin
    x, y, r = fm.GLAD["rond"]
    r += BAND + WAND
    klem = [(x + r * cos(pi * i / 90), y + r * sin(pi * i / 90)) for i in range(0, 91)]
    hoeken = [(RONDSEL_X + bx, RONDSEL_Y + by) for bx in BAK_X for by in (-BAK_Y, BAK_Y)]
    vorm = Polygon(*_omhulsel(klem + hoeken), align=None)
    hoog = Pos(0, 0, DEKSEL_Z[0]) * extrude(vorm, DEKSEL_Z[1] - DEKSEL_Z[0])
    laag = Pos(0, 0, ONDER) * extrude(vorm, DEKSEL_Z[0] - ONDER)
    laag &= blok(-200, SPLEET, ONDER - 1, 200, RONDSEL_Y - BAK_Y - 0.5, DEKSEL_Z[0] + 1)
    # hoek aan de bootkant onderaan weg: daar komt bij 55 graden kantelen de wang
    laag -= blok(18, 33, KLEM[0], 60, 60, KLEM[1] + 3)
    laag -= blok(12, 33, ONDER - 1, 60, 60, KLEM[0])     # onder het zwarte stuk nog iets verder
    # en het stuk brug naast de wang naar het (5 mm langere) huis: alleen het deksel gaat erlangs
    hoog -= blok(30, 30, DEKSEL_Z[0] - 1, 80, RONDSEL_Y - BAK_Y - 0.5, DEKSEL_Z[1] + 1)
    return (hoog + laag) & blok(-200, SPLEET, 0, 200, 200, 2000)


def raam() -> Part:
    """Ruimte voor de rode hendel: de taartpunt die hij beschrijft van iets
    onder de rust tot 1 graad voorbij opgeklapt (lengte + 1,5), 2 mm rondom groter
    voor de dikte, zo breed als het lipje + 3, met de naaf om de pen."""
    px, pz, lengte, op = HENDEL
    boog = [(px, pz)] + [(px + HENDEL_VRIJ * cos(radians(h)), pz + HENDEL_VRIJ * sin(radians(h)))
                         for h in range(0, int(op) + 2)]
    breed = RAAM_B
    vorm = offset(Polygon(*boog, align=None), 2.0)                      # 2 mm rondom: de dikte van het lipje
    return extrude(Plane.XZ * vorm, breed / 2, both=True) + Pos(px, 0, pz) * langs_y(Cylinder(5.5, breed))


def _overlap(p: Part, a: Part, b: Part, zone: tuple, zm: float) -> tuple[Part, Part]:
    """Overlapnaad over het deelvlak (y = 0) in zone (x0, y, z0, x1, z1) van
    het ongedeelde stuk p: a
    houdt daar de laag onder zm over de hele breedte -y..y, b de laag erboven.
    0,15 ruimte tussen de lagen en aan de randen."""
    x0, y, z0, x1, z1 = zone
    sp = 0.15
    blokje = blok(x0, -y, z0, x1, y, z1)
    heel = p & blokje
    a = (a - blokje) + (heel & blok(x0, -y + sp, z0 - 1, x1, y + 1, zm - sp / 2))
    b = (b - blokje) + (heel & blok(x0, -y - 1, zm + sp / 2, x1, y - sp, z1 + 1))
    a -= blok(x0 - 1, y, zm - sp / 2, x1 + 1, y + sp, z1 + 1)     # ruimte tegen de rest van de andere helft
    b -= blok(x0 - 1, -y - sp, z0 - 1, x1 + 1, -y, zm + sp / 2)
    return a, b


def klem_helften() -> tuple[Part, Part]:
    """Klem om het ovaal, gedeeld door y = 0: helft a (+y) met het deksel van
    het servohuis, helft b (-y) met de lip voor de vastzetschroef.

    Boven het zwarte stuk een massieve koker die er rondom op rust
    met aan de hendelkant (+x) een raam waarin de rode hendel opklapt tot
    tegen de as; daarboven een dichte brug met het rollenlager.

    Vast op het zwarte stuk:
    - aan de hendelkant onderin een uitsparing van 42,5 breed en 14,5 hoog
      (vanaf de onderkant van het zwarte stuk) voor de houder van de rode hendel;
    - aan de hendelkant twee verticale schroeven door een overlapnaad (A
      onder, B boven): onderin een bout 3,8 x 13,8 door een dwarsbalk
      buiten de houder en onder het lipje (kop boven op B, moer onder in een
      zeskant in A), boven een M5 in de brug boven het raam (idem);
    - aan de voorkant (-x) twee M5's dwars door het oor, onder en boven (moer
      in klem A met 6 mm muur naar het deelvlak en 3 mm naar buiten);
    - de bestaande vastzetschroef gaat door een bus in de wand, die half zo ver
      uitsteekt als de ruimte tussen knop en punt: de knop klemt de bus tegen
      de punt, maar kan 5,75 mm verder aandraaien dan eerst. Bij het vastzetten
      opletten dat de schroefpunt de as niet raakt (die moet vrij blijven);
    De ongelijke vorm en de kamer over het obstakel houden de klem ook tegen
    verdraaien."""
    k0, k1 = KLEM
    dx, dy, _ = fm.OVAAL
    top = k1 + RING_H
    wand = dx / 2 + BAND + WAND                         # buitenkant op y = 0
    p = fm.ovaal(dx, dy, ONDER, k1, BAND + WAND)
    # deksel van het servohuis (+y). De brug ernaartoe loopt over de hele
    # breedte van de klem vanaf het deelvlak: zo is het deksel over de volle
    # wand met de klem verbonden (de binnenkant wordt er hieronder weer uit gesneden)
    p += servodeksel()
    p += brug()
    # klikpennen voor de kap: altijd, zodat de kap later zonder nieuwe klem kan
    for x, y, onder in KAP_POTEN:
        if onder is None:
            p += klikpen(x, y, DEKSEL_Z[1])
    # oor aan de voorkant (-x), over de hele hoogte, met twee M5 langs y door het
    # deelvlak. Aan de kant van klem A loopt de brug naar het servohuis achter
    # het oor: daar zit de moer vast in een zeskant (aandraaien aan de kop bij
    # klem B), muur dik tussen deelvlak en moer, met een uitsparing erachter om
    # de moer erin te leggen en voor de bout
    gaten = Part()
    buiten, muur = OOR
    xm = -(wand + 4)                                     # hart van de M5
    p += blok(xm - buiten, -(muur + 5), ONDER, -(wand - 2), muur + 5, top)
    # de moer schuift van onder (onderste bout) of van boven (bovenste) in een
    # staande sleuf; geen tunnel erachter meer, dat gaf overhang (03-10-2026).
    # Het einde van de M5x35 gaat in een smal gat
    for zm, kant in ((k0 + 9, -1), (top - 9, 1)):
        gaten += Pos(xm, 0, zm) * langs_y(Cylinder(M5, 2 * (muur + 20)))
        gaten += Pos(xm, muur + 2.3, zm) * Rot(90, 0, 0) * zeskant(M5_MOER + 0.2, 4.6)
        rand = ONDER - 1 if kant < 0 else top + 1
        gaten += blok(xm - M5_MOER - 0.2, muur, min(zm, rand), xm + M5_MOER + 0.2, muur + 4.6, max(zm, rand))
    # bus om de vastzetschroef: steekt half zo ver uit de klem (5,75 i.p.v.
    # 11,5 mm). Einde halverwege de weg naar de knop; de knop klemt hem nog
    # tegen de wand/punt, maar kan 5,75 mm verder aandraaien dan de oude stand
    py = fm.punt_y()
    sx, zb = fm.schroef_xz()
    # geen bus meer buiten de klem (03-10-2026): de knop kan tot tegen de klem
    # aandraaien, zodat de punt ook de as kan vastzetten
    bus0, bus1 = py - (BAND + WAND), py - BAND - 1
    p += Pos(sx, (bus0 + bus1) / 2, zb) * langs_y(Cylinder(6.5, bus1 - bus0))
    # koker boven het zwarte stuk
    wand_k, vloer, wang = KOKER
    p += fm.ovaal(dx, dy, k1, top, BAND + WAND)
    hz = HENDEL[1] + HENDEL_VRIJ                         # onderkant van de brug
    # massief van het zwarte stuk tot de brug: rust er rondom op (stevig)
    # wangen naast het raam: de koker steekt daar wang mm verder uit, voor de stevigheid
    rb = RAAM_B / 2                                      # halve breedte van het raam
    for y in (-1, 1):
        y0, y1 = sorted((y * (rb - 1), y * wand))
        p += blok(0, y0, k1, wand + wang, y1, top)
        # en ook eronder, langs de houder, tot de onderkant: de zijkant in één
        # vlak, zonder de ronde klemwand die er een stapje in maakte (04-10-2026)
        y0, y1 = sorted((y * (HOUDER_VRIJ[0] / 2 + 0.5), y * wand))
        p += blok(0, y0, ONDER, wand + wang, y1, k1)
    # onderste verbinding aan de hendelkant: twee armen langs de houder naar
    # een dwarsbalk buiten de houder
    hb, hh = HOUDER_VRIJ
    bx0, bx1, bz0, bz1 = BALK
    # 26-10-2026: aan de buitenkant 1,4 smaller (arm 5,35 -> 3,95 dik), de klem steekt daar minder uit
    ab = wand - 1.4
    p += blok(5, -ab, k0 + bz0, bx1, -hb / 2 - 0.5, k0 + bz1) + blok(5, hb / 2 + 0.5, k0 + bz0, bx1, ab, k0 + bz1)
    p += blok(bx0, -ab, k0 + bz0, bx1, ab, k0 + bz1)
    # buitenste onderrand schuin af: daar komt bij 55 graden kantelen de beugel
    p -= fm.zijprofiel([(bx1 - 4, k0 + bz0 - 1), (bx1 + 1, k0 + bz0 - 1), (bx1 + 1, k0 + bz0 + 5)], 60)
    # bovenste verbinding: de brug loopt over de hele breedte van de wangen
    # door tot buiten de verticale M5 (buiten de glijheuvel)
    xt = HEUVEL[1] + 0.3 + M5_KOP + 1
    p += blok(10, -wand, hz, xt + 7, wand, top)
    p -= Pos(0, 0, (k1 + top) / 2) * Cylinder(fm.AS_D / 2 + AS_VRIJ, top - k1 + 2)
    p -= fm.obstakel(k1, 1.0, 2.0)     # kamer over het obstakel: 1 mm speling rondom, 2 mm erboven
                                       # (was 0,5; 01-10-2026 paste de proefprint bijna;
                                       # 03-10-2026 lelijk randje erboven)
    p -= fm.ovaal(dx, dy, ONDER - 1, k1, BAND)
    # uitsparing voor de houder van de rode hendel (taps toelopende punten
    # aan weerszijden), van de onderkant van het zwarte stuk tot HOUDER_H
    p -= blok(dx / 2 - 1, -hb / 2, ONDER - 1, bx0, hb / 2, fm.ZWENKBUS[0] + hh)
    # en daarboven tot de vloer van de koker: geen randjes naast de hendel bij de as
    p -= blok(0.0, -hb / 2, ONDER - 1, bx0, hb / 2, k1 + vloer)    # halve maan tot x = 0, daarna recht (04-10-2026)
    # onder het zwarte stuk: vrij van de schuine steun naar de kantelpen
    p -= blok(0, -hb / 2 - 0.5, ONDER - 1, bx0, hb / 2 + 0.5, k0)
    # raam: alles wat de hendel raakt tussen rust (horizontaal) en opgeklapt (+4 graden)
    p -= raam()
    # en recht omhoog tot de brug: een plat plafond, dat print zonder support
    # (vanaf het asgat naar buiten; boven het zwarte stuk)
    p -= blok(fm.AS_D / 2 + AS_VRIJ - 1, -RAAM_B / 2, k1, 200, RAAM_B / 2, hz)
    p += heuvel()
    bus = Cylinder(fm.AS_D / 2 + AS_VRIJ + 0.5, top - hz) - Cylinder(fm.AS_D / 2 + BUS_SPEL, top - hz)
    p += Pos(0, 0, (hz + top) / 2) * bus                 # glijbus in de brug (de heuvel heeft hem al)
    p -= Pos(sx, (bus0 + py) / 2, zb) * langs_y(Cylinder(fm.KNOP[0] / 2 + 0.5, py - bus0 + 8))
    kd, kdiep = KNOP_KUIL
    p -= Pos(sx, bus0 + kdiep - 10, zb) * langs_y(Cylinder(kd / 2, 20))
    p -= gaten
    p -= servodeksel_gaten()
    a, b = helft(p, 1), helft(p, -1)
    # verticale schroeven aan de hendelkant, elk door een overlapnaad (A onder, B boven)
    xb = (bx0 + bx1) / 2
    zm = k0 + (bz0 + bz1) / 2
    a, b = _overlap(p, a, b, (bx0, 8.0, k0 + bz0, bx1, k0 + bz1), zm)
    draad, lengte, sleutel, moer_dik = BALK_BOUT                         # onderin: bout met moer
    z0, z1 = k0 + bz0, k0 + bz1
    bout = Pos(xb, 0, (z0 + z1) / 2) * Cylinder(draad / 2 + 0.2, z1 - z0 + 2)
    bout += Pos(xb, 0, z0) * zeskant((sleutel + 0.3) / 3 ** 0.5, 2 * (moer_dik + 0.3))
    a, b = a - bout, b - bout
    a, b = _overlap(p, a, b, (fm.AS_D / 2 + AS_VRIJ, 8.0, hz - 2, xt + 7, top), hz + BRUG_DIK / 2)
    z0, z1 = hz, top                                                     # boven: M5
    bout = Pos(xt, 0, (z0 + z1) / 2) * Cylinder(M5, z1 - z0 + 2)
    bout += Pos(xt, 0, z1) * Cylinder(M5_KOP, 5)                         # kop 2,5 diep verzonken
    bout += Pos(xt, 0, z0) * zeskant(M5_MOER, 8.6)                       # moer 4,3 diep
    # merkteken: V-groef over de kop van de brug, in de richting van de pijl op
    # het tandwiel als de motor recht staat
    v = MERK * 2 ** 0.5 * 1.5
    merk = Pos(xt + 7, (xt + 7) * tan(radians(DEELHOEK)), (hz + top) / 2) * Rot(0, 0, 45) * Box(v, v, top - hz + 2)
    return a - bout - merk, b - bout - merk


def servo() -> Part:
    """De servo (koopdeel, SERVO_TYPE), as op de plek van het rondsel."""
    lengte, breedte, hoogte = SERVO
    z0, z1 = S_FLENS, S_FLENS + FLENS[1]
    s = blok(-SERVO_AS - lengte / 2, -breedte / 2, SERVO_BODEM, -SERVO_AS + lengte / 2, breedte / 2, S_TOP)
    oren = blok(-SERVO_AS - FLENS[0] / 2, -breedte / 2, z0, -SERVO_AS + FLENS[0] / 2, breedte / 2, z1)
    for x in (-1, 1):
        for y in (-1, 1):
            oren -= Pos(-SERVO_AS + x * OREN_GAT[0] / 2, y * OREN_GAT[1] / 2, 0) * Cylinder(OREN_GAT[2], 2000)
    s += oren
    s += Pos(0, 0, S_TOP + SERVO_NAAF[1] / 2) * Cylinder(SERVO_NAAF[0], SERVO_NAAF[1])
    s += Pos(0, 0, S_TOP + SPIE[1] / 2) * Cylinder(SPIE[0], SPIE[1])
    dik, lang = STEKKER                                                                 # kabelstekker
    s += blok(-SERVO_AS + lengte / 2, -dik / 2, SERVO_BODEM + STEKKER_Z, -SERVO_AS + lengte / 2 + lang, dik / 2,
              SERVO_BODEM + STEKKER_Z + dik)
    return Pos(RONDSEL_X, RONDSEL_Y, 0) * s


def servoschijf() -> Part:
    """Metalen servoschijf 25T (koopdeel) met vier zelftappers Ø 1,9 van onderaf
    naar boven in de meenemer; de koppen zitten onder de flens naast de naaf."""
    fr, fd, nr, nh = SCHIJF
    s = Pos(0, 0, SCHIJF_Z + nh / 2) * Cylinder(nr, nh)
    s += Pos(0, 0, SCHIJF_Z + nh + fd / 2) * Cylinder(fr, fd)
    s -= Pos(0, 0, S_TOP) * Cylinder(SPIE[0], 2 * SPIE[1])
    d, lang, kd, kh = STIFT
    flens_onder = SCHIJF_Z + nh
    for i in range(4):
        st = Pos(SCHIJF_STEEK, 0, flens_onder + lang / 2) * Cylinder(d / 2, lang)
        st += Pos(SCHIJF_STEEK, 0, flens_onder - kh / 2) * Cylinder(kd / 2, kh)
        s += Rot(0, 0, 90 * i + SCHIJF_HOEK) * st
    kop_d, kop_h = MIDDENSCHROEF
    s += Pos(0, 0, SCHIJF_TOP + kop_h / 2) * Cylinder(kop_d / 2, kop_h)
    return Pos(RONDSEL_X, RONDSEL_Y, 0) * s


def zeskant_pen(speling: float, hoog: float) -> Part:
    """Zeskant van het pennetje, met een hoek waar de nok zit."""
    return Rot(0, 0, RONDSEL_HOEK - 180 / TANDEN_MOTOR) * extrude(
        RegularPolygon(PEN_R + speling, 6, major_radius=False), hoog)


def pen_nok(speling=0.0) -> Part:
    """Nok langs het pennetje van de meenemer, van de schijf tot de bovenkant
    van het rondsel; wijst dezelfde kant op als de vingerring."""
    breed, uit, _ = PEN_NOK
    z0, z1 = WIEL
    n = Pos(PEN_HOEK + uit / 2 - 0.5 + speling / 2, 0, (z0 + z1) / 2 + speling / 2) * Box(
        uit + 1 + speling, breed + 2 * speling, z1 - z0 + speling)
    return Rot(0, 0, RONDSEL_HOEK - 180 / TANDEN_MOTOR) * n


def meenemer() -> Part:
    """Schijf op de metalen servoschijf met een zeskant pennetje door het rondsel:
    onderaan een kamer voor de flens (0,3 speling), 4 voorboorgaten Ø 1,6 voor
    de zelftappers (Ø 1,9, van onderaf door de servoschijf, 06-11-2026; was M3x6 bolkop) en ruimte voor de kop
    van de middenschroef (03-11-2026, was een kamer voor het armpje met 3
    schroefjes van onderaf); eerst de meenemer op de schijf schroeven, dan samen op de as. Op een hoek van het zeskant een nok, zodat het
    rondsel er maar op één manier op past. In het pennetje een ingesloten
    zeskant kamer voor de moer van de rondselbout: printen met het pennetje op
    het bed, tree-support onder de schijf en een blocker over het pennetje
    (meenemer_3mf.py), pauze na de laag op de kamer, moer erin, verder. Gat door het midden voor
    de bout en de schroevendraaier (door de moer: een PH1 past)."""
    z0 = WIEL[0]
    m = Pos(0, 0, (MEE_ONDER + z0) / 2) * Cylinder(MEE_R, z0 - MEE_ONDER)
    top = PEN_TOP
    m += Pos(0, 0, z0) * zeskant_pen(0.0, top - z0)
    m += pen_nok()
    m -= Pos(0, 0, MOER_HUIS - MOER_KAMER) * zeskant_pen(BOUT_MOER[0] / 2 + 0.1 - PEN_R, MOER_KAMER)
    fr, _, _, _ = SCHIJF                                                    # kamer voor de flens
    m -= Pos(0, 0, (MEE_ONDER - 1 + SCHIJF_TOP) / 2) * Cylinder(fr + SCHIJF_SPEL, SCHIJF_TOP - MEE_ONDER + 1)
    kop_d, kop_h = MIDDENSCHROEF                                            # kop van de middenschroef
    m -= Pos(0, 0, SCHIJF_TOP + (kop_h + 0.5) / 2) * Cylinder(kop_d / 2 + SCHIJF_SPEL, kop_h + 0.5)
    m -= Cylinder(3.25, 2000)
    stift_top = SCHIJF_TOP + STIFT[1] - SCHIJF[1]
    for i in range(4):                                                      # voorboorgaten, 1 mm dieper dan de punt
        m -= Rot(0, 0, 90 * i + SCHIJF_HOEK) * Pos(SCHIJF_STEEK, 0, (SCHIJF_TOP + stift_top + 1) / 2) * Cylinder(
            STIFT_GAT / 2, stift_top + 1 - SCHIJF_TOP)
    return Pos(RONDSEL_X, RONDSEL_Y, 0) * m


def rondselknop() -> Part:
    """Sterknop op de rondselbout: bovenin verzonken de kop, onderin een
    zeskant uitsparing voor de moer, daartussen 3 mm filament dat tussen kop
    en moer geklemd wordt. Printen met de onderkant op het bed (de brug boven
    de moer is kort)."""
    r, vlees = KNOP_R
    draad, _, kop_d, kop_h = BOUT
    sleutel, moer_dik = BOUT_MOER
    onder, boven = moer_dik + 0.2, kop_h + 0.2
    hoog = onder + vlees + boven
    k = Cylinder(r - 4, hoog, align=None)
    for i in range(6):
        k += Rot(0, 0, 60 * i + 30) * Pos(r - 4, 0, 0) * Cylinder(4, hoog, align=None)
    k -= Pos(0, 0, -1) * Cylinder(draad / 2 + 0.3, hoog + 2, align=None)
    k -= Pos(0, 0, -1) * extrude(RegularPolygon(sleutel / 2 + 0.08, 6, major_radius=False), onder + 1)
    k -= Pos(0, 0, onder + vlees) * Cylinder(kop_d / 2 + 0.3, boven + 1, align=None)
    return Pos(RONDSEL_X, RONDSEL_Y, STAPEL_TOP) * k


def _knop_kop_z() -> float:
    """Onderkant van de boutkop (verzonken in de knop)."""
    return STAPEL_TOP + BOUT_MOER[1] + 0.2 + KNOP_R[1]


def rondselbout() -> Part:
    """Koopdeel: de bout met de moer onderin de knop en de moer in het
    pennetje van de meenemer."""
    draad, lengte, kop_d, kop_h = BOUT
    sleutel, moer_dik = BOUT_MOER
    z = _knop_kop_z()
    b = Pos(0, 0, z) * Cylinder(kop_d / 2, kop_h, align=None)
    b += Pos(0, 0, z - (lengte - kop_h)) * Cylinder(draad / 2, lengte - kop_h, align=None)
    moer = extrude(RegularPolygon(sleutel / 2, 6, major_radius=False), moer_dik) - Pos(0, 0, -1) * Cylinder(
        draad / 2, moer_dik + 2, align=None)
    b += Pos(0, 0, STAPEL_TOP + 0.2) * moer
    b += Pos(0, 0, MOER_HUIS - moer_dik) * Rot(0, 0, RONDSEL_HOEK - 180 / TANDEN_MOTOR) * moer
    return Pos(RONDSEL_X, RONDSEL_Y, 0) * b


def bol_tandwiel(tanden: int, dik: float, bolling: float = BOLLING) -> Part:
    """Recht tandwiel met bolle tanden, gecentreerd op z = 0: het profiel loopt
    in een boog (parabool) `bolling` mm naar binnen naar beide zijvlakken.
    Een loft door vijf verschoven profielen, dus gladde flanken, geen trapjes."""
    recht = SpurGear(module=MODULE, tooth_count=tanden, pressure_angle=20, thickness=dik)
    if bolling <= 0:
        return recht
    profiel = recht.faces().sort_by(Axis.Z)[0].outer_wire()
    secties = []
    for f in (-1.0, -0.5, 0.0, 0.5, 1.0):
        d = bolling * f * f
        w = profiel.offset_2d(-d, kind=Kind.INTERSECTION) if d > 0 else profiel
        secties.append(Wire((Pos(0, 0, (f + 1) * dik / 2) * w).edges()))
    return Part([Solid.make_loft(secties)])


def merk_rondsel() -> Part:
    """Pijl en RICHTING / BOOT bovenop de tanden van het rondsel (verhoogd), op de plek van het rondsel;
    los, voor de tweede kleur in de 3MF (merk_3mf.py)."""
    z1 = WIEL[1]
    steel, kb, kl, hoog = RONDSEL_PIJL
    p0, p1 = RONDSEL_NAAF[0] - 0.5, MODULE * (TANDEN_MOTOR / 2 - 1.25) - 1.0
    pijl = Polygon((p0, -steel / 2), (p1 - kl, -steel / 2), (p1 - kl, -kb / 2), (p1, 0),
                   (p1 - kl, kb / 2), (p1 - kl, steel / 2), (p0, steel / 2), align=None)
    vooruit = RONDSEL_HOEK - 180 / TANDEN_MOTOR - 90       # in het midden: naar +x, zoals de pijl op het tandwiel
    merk = Rot(0, 0, vooruit) * pijl
    _, (g, rt) = TEKST
    for woord, kant in (("RICHTING", -1), ("BOOT", 1)):
        merk += boogtekst(woord, rt, vooruit + kant * (kb / 2 + 1.0) / rt * 57.2958, kant, g)
    return Pos(RONDSEL_X, RONDSEL_Y, z1 - 0.01) * extrude(merk, hoog + 0.01)


def rondsel(geparkeerd=False) -> Part:
    """Rondsel met een naaf bovenop en een zeskant gat over het pennetje van de
    meenemer, met een sleuf voor de nok over de hele hoogte (past maar op één
    manier). geparkeerd: omgekeerd erop, de naaf onder en de tanden boven het
    tandwiel (gedraaid om de lijn naar de nok, dan past de sleuf weer)."""
    z0, z1 = WIEL
    r = Pos(0, 0, (z0 + z1) / 2) * bol_tandwiel(TANDEN_MOTOR, z1 - z0)
    r += Pos(0, 0, z1 - 0.01) * Cylinder(RONDSEL_NAAF[0], RONDSEL_NAAF[1] + 0.01, align=None)
    r -= Pos(0, 0, -1000) * zeskant_pen(0.25, 2000)
    r += Pos(-RONDSEL_X, -RONDSEL_Y, 0) * merk_rondsel()
    for dz in (0, z1 - z0, STAPEL_TOP - z1 + 1):                        # sleuf over de hele hoogte
        r -= Pos(0, 0, dz) * pen_nok(PEN_NOK[2])
    if geparkeerd:
        a, zm = RONDSEL_HOEK - 180 / TANDEN_MOTOR, (z0 + STAPEL_TOP) / 2
        r = Pos(0, 0, zm) * Rot(0, 0, a) * Rot(180, 0, 0) * Rot(0, 0, -a) * Pos(0, 0, -zm) * r
    return Pos(RONDSEL_X, RONDSEL_Y, 0) * r


def _omtrek(extra: float, z0: float, z1: float) -> Part:
    """Omhullende van de cirkels om as en rondsel (+extra), van z0 tot z1, alleen y > 0."""
    punten = []
    for (cx, cy), r in (((0.0, 0.0), KAP_R[0] + extra), ((RONDSEL_X, RONDSEL_Y), KAP_R[1] + extra)):
        punten += [(cx + r * cos(radians(a)), cy + r * sin(radians(a))) for a in range(0, 360, 4)]
    # convex omhulsel (monotone chain)
    punten = sorted(set((round(x, 4), round(y, 4)) for x, y in punten))
    def kruis(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    onder, boven = [], []
    for q in punten:
        while len(onder) >= 2 and kruis(onder[-2], onder[-1], q) <= 0:
            onder.pop()
        onder.append(q)
    for q in reversed(punten):
        while len(boven) >= 2 and kruis(boven[-2], boven[-1], q) <= 0:
            boven.pop()
        boven.append(q)
    vorm = Pos(0, 0, z0) * extrude(Polygon(*(onder[:-1] + boven[:-1]), align=None), z1 - z0)
    return vorm & blok(-200, 0, z0 - 1, 200, 200, z1 + 1)


def klikpen(x, y, z) -> Part:
    """Gespleten pen met een bultje bovenaan: de pootjes van de kap klikken
    erover. Het bultje is aan beide kanten schuin, zodat de kap er met de hand
    ook weer af te trekken is. Staat op klem A (printen met de pen omhoog)."""
    r, h, bult, sleuf = KLIK
    pen = Pos(x, y, z + h / 2) * Cylinder(r, h)
    pen += Pos(x, y, z + h - 2.7) * Cone(r, r + bult, 1.0)
    pen += Pos(x, y, z + h - 2.0) * Cylinder(r + bult, 0.4)
    pen += Pos(x, y, z + h - 1.1) * Cone(r + bult, r - 0.3, 1.4)
    pen -= Pos(x, y, z + h - 6 / 2 + 0.01) * Box(2 * r + 2, sleuf, 6)
    return pen


def kap() -> Part:
    """Halve kap aan de servokant: rok om tandwiel en rondsel en een dak 3 mm
    boven de tanden, met een gat voor de naaf en een gat over het rondsel (daar
    gaat het rondsel er doorheen omhoog als je ontkoppelt).
    Aan de kant van de sterknop (y < 0) open: daar moet je bij de knop kunnen,
    en zo gaat hij er ook van boven op, langs de as en de naaf. Onderaan open,
    zodat water wegloopt. Twee pootjes klikken over de pennen op het
    servodeksel van klem A (een gat met een groefje voor het bultje); het
    kap steunt verder niet: daar is het oor aan de hendelkant weg. Printen met het dak op het bed."""
    z0, z1 = KAP_Z
    w = KAP_WAND
    r_pen, h_pen, bult, _ = KLIK
    k = _omtrek(w, z0, z1 + w) - _omtrek(0, z0 - 1, z1)
    from math import atan2, degrees
    for x, y, onder in KAP_POTEN:
        klikt = onder is None
        onder = DEKSEL_Z[1] if klikt else onder
        poot = Pos(x, y, (onder + z1 + w) / 2) * Cylinder(4.0, z1 + w - onder)
        k += poot - _omtrek(0, onder - 1, z1)
        # lipje op dakhoogte van het pootje naar het dak
        cx, cy = (0.0, 0.0) if y < RONDSEL_Y / 2 else (RONDSEL_X, RONDSEL_Y)
        hoek = degrees(atan2(cy - y, cx - x))
        k += Pos(x, y, z1 + w / 2) * Rot(0, 0, hoek) * Pos(6, 0, 0) * Box(12, 8, w)
        if klikt:
            k -= Pos(x, y, onder + (h_pen + 0.3) / 2 - 0.5) * Cylinder(r_pen + 0.15, h_pen + 1.3)
            k -= Pos(x, y, onder + h_pen - 3.3) * extrude(Circle(r_pen + bult + 0.15), 3.3)
    # gaten pas na de pootjes: de lipjes mogen er niet in steken
    k -= Pos(0, 0, z1) * Cylinder(KAP_GAT[0], 20)
    k -= Pos(RONDSEL_X, RONDSEL_Y, z1) * Cylinder(KAP_GAT[1], 20)
    # uitsparing onderaan de rok waar bij 55 graden kantelen de wang van de beugel komt
    k -= blok(25, 33, z0 - 1, 45, 44, z0 + 4)
    return k


def servodeksel() -> Part:
    """Deksel van het servohuis, aan klem_a; zelfde omtrek als de bak."""
    return Pos(RONDSEL_X, RONDSEL_Y, 0) * blok(BAK_X[0], -BAK_Y, DEKSEL_Z[0], BAK_X[1], BAK_Y, DEKSEL_Z[1])


def servodeksel_gaten() -> Part:
    """Kamers in het deksel: flens (even diep als hij dik is: deksel en flens
    drukken samen de binnenband aan), bovenkant van de servo met 1 mm ruimte
    voor een rubber ring om de verhoging, gat voor de as en de M3-bouten met
    verzonken kop, en kamertjes voor de koppen van de schroeven door de oren.
    Geprint voor de TK-20MG (12-10-2026): altijd uit DEKSEL_SERVO, niet uit SERVO_TYPE."""
    lengte, breedte, _ = _d["huis"]
    d_as, d_flens = _d["as_"], _d["flens"]
    z0 = FLENS_Z[0]
    g = blok(-d_as - d_flens[0] / 2 - SPEL_S, -breedte / 2 - SPEL_S, z0 - 1,
             -d_as + d_flens[0] / 2 + SPEL_S, breedte / 2 + SPEL_S, z0 + d_flens[1])
    g += blok(-d_as - lengte / 2 - SPEL_S, -breedte / 2 - SPEL_S, z0 - 1,
              -d_as + lengte / 2 + SPEL_S, breedte / 2 + SPEL_S, SERVO_TOP + 1)
    g += Cylinder(max(7.0, _d["naaf"][0] + 0.5), 2000)
    for x, y in BOUTEN:
        g += Pos(x, y, 0) * Cylinder(M3, 2000)
        g += Pos(x, y, DEKSEL_Z[1]) * Cylinder(M3_KOP, 6)
    for x, y in D_OREN:
        g += Pos(x, y, FLENS_Z[1] + 2) * Cylinder(OOR_SCHROEF[4], 4)
    return Pos(RONDSEL_X, RONDSEL_Y, 0) * g


def servohuis() -> Part:
    """Bak onder het deksel aan klem_a waar de servo in hangt. Waterdicht maken:
    - één pakking van binnenband (1 mm) over de hele rand, met een gat zo groot
      als het servohuis; de flens ligt erop en het deksel drukt de flens en de
      rest van de rand aan met 4x M3x40 (moeren in de bodem);
    - een rubber ring (1 mm) om de ronde verhoging bovenop de servo, tussen
      servo en deksel: daar komt alleen de as nog door, en het rondsel hangt er
      als een paraplu boven;
    - de kabel door een wartel M12 (PG7) in de kopse kant aan de kabelkant;
    - een likje vet om de as van de servo.
    De servo zit met zijn eigen schroeven (Ø 3,7 x 13,8) door de twee oren aan
    de overkant vast in de bak: voorgaten Ø 3,2, 10 diep. Aan de kabelkant geen
    schroeven (03-11-2026), daar klemt het deksel de flens. Een tap is niet nodig: de schroef snijdt
    zijn eigen draad in de print (eerste keer gerust zwaar, of de schroef even
    opwarmen). Geprinte draad van deze maat wordt slechter.
    Aan de kabelkant is KABEL mm ruimte: de kabel komt onderaan uit de servo met
    een stekkertje of tule (STEKKER) en gaat recht door de wartel in de kopse wand. Twee
    smalle stroken langs de zijwanden, boven de stekker, dragen de punten van de
    oren; de laatste 6 mm voor de wand blijft vrij voor de wartelmoer. Tussen de
    stroken is een gleuf van 2 x TULE_GLEUF: de tule schuift er ruim langs bij
    het erin en eruit halen.
    Onder de servo ligt de UBEC plat in een eigen laag (UBEC_LAAG), even lang als
    de hele kamer; aan de kabelkant lopen de draden omhoog naar de wartel en de
    tule. De bak is op de buitenmaat van de geprinte deksel gemaakt (BAK_X,
    BOUTEN); de binnenkant volgt de echte servo (22-11-2026: B53DHS)."""
    lengte, breedte, _ = SERVO
    z0, z1 = BAK_Z
    x_bin = (-SERVO_AS - lengte / 2 - SPEL_S, -SERVO_AS + lengte / 2 + SPEL_S)
    y_bin = breedte / 2 + SPEL_S
    vloer = z0 + 4
    b = blok(BAK_X[0], -BAK_Y, z0, BAK_X[1], BAK_Y, z1)
    b -= blok(x_bin[0], -y_bin, vloer, KABEL_EIND, y_bin, z1 + 1)
    b -= blok(x_bin[0], -UBEC_Y, vloer, KABEL_EIND, UBEC_Y, vloer + UBEC_LAAG)   # laag voor de UBEC
    for y in (-1, 1):                                               # smalle stroken onder de punten van de oren
        y0, y1 = sorted((y * y_bin, y * TULE_GLEUF))                # de tule gaat er ruim tussendoor
        b += blok(x_bin[1], y0, z1 - OOR_SCHROEF[3] - 1, KABEL_EIND - 6, y1, z1)
    b -= Pos(BAK_X[1] - 4, 0, SERVO_BODEM + WARTEL_Z) * langs_x(Cylinder(6.25, 8.5))   # wartel M12
    for x, y in BOUTEN:
        b -= Pos(x, y, 0) * Cylinder(M3, 2000)
        b -= Pos(x, y, (z0 + MOER_TOP) / 2 - 0.5) * zeskant(M3_MOER, MOER_TOP - z0 + 1)
    for x, y in OREN_VAST:
        b -= Pos(x, y, z1) * Cylinder(OOR_SCHROEF[2] / 2, 2 * OOR_SCHROEF[3])
    return Pos(RONDSEL_X, RONDSEL_Y, 0) * b


def ubec() -> Part:
    """UBEC (koopdeel, FEICHAO 8A, 6 V) plat onder de servo, tegen de overkant van de kamer;
    de draden gaan aan de kabelkant omhoog."""
    x0 = -SERVO_AS - SERVO[0] / 2 - SPEL_S + 0.5
    z0 = BAK_Z[0] + 4
    return Pos(RONDSEL_X, RONDSEL_Y, 0) * blok(x0, -UBEC[1] / 2, z0, x0 + UBEC[0], UBEC[1] / 2, z0 + UBEC[2])


def delen(kantelen=0.0, sturen=0.0, diepte=0.0, los=False, met_kap=None, hendel=None) -> list[tuple[Part, str]]:
    """los: rondsel omgekeerd erop (geparkeerd, ontkoppeld). hendel: hoek van
    de rode hendel (standaard in rust; HENDEL[3] = opgeklapt tegen de as).
    met_kap: kap erbij; standaard volgens FLSTR_KAP."""
    met_kap = MET_KAP if met_kap is None else met_kap
    uit = fm.delen(kantelen, sturen, diepte, met_kraag=False, hendel=hendel)
    ta, tb = tandwiel_helften()
    pa, pb = klem_helften()
    draai = -sturen * TANDEN_AS / TANDEN_MOTOR + 180 / TANDEN_MOTOR
    om_rondsel = Pos(RONDSEL_X, RONDSEL_Y, 0) * Rot(0, 0, draai) * Pos(-RONDSEL_X, -RONDSEL_Y, 0)
    nieuw = [(Rot(0, 0, sturen) * ta, "tandwiel_a"), (Rot(0, 0, sturen) * tb, "tandwiel_b"),
             (Rot(0, 0, sturen) * sterknop(), "sterknop"),
             (pa, "klem_a"), (pb, "klem_b"),
             (servohuis(), "servohuis"), (servo(), "servo"), (ubec(), "ubec"),
             (om_rondsel * meenemer(), "meenemer"), (om_rondsel * servoschijf(), "servoschijf"),
             (om_rondsel * rondsel(los), "rondsel"),
             (om_rondsel * rondselknop(), "rondselknop"), (om_rondsel * rondselbout(), "rondselbout")]
    if met_kap:                       # de dop past niet meer over de naaf en de knop
        nieuw.append((kap(), "kap"))
    return uit + [(fm.kantel(p, kantelen), n) for p, n in nieuw]


def botsingen(onderdelen) -> list[str]:
    negeer = [{"as", "motor"}, {"motor", "schroef"}, {"tandwiel_a", "rondsel"}, {"tandwiel_b", "rondsel"},
              {"servo", "servoschijf"}, {"servoschijf", "meenemer"}, {"meenemer", "rondsel"}]
    # bedoelde perspassing: de glijbus (BUS_SPEL -0,2) knelt om de as, ~7 hoog per klem: 127 mm3.
    # Meer dan dat is een echte botsing; verandert BUS_SPEL, dan meldt de test het ook
    verwacht = {frozenset({"as", "klem_a"}): 127, frozenset({"as", "klem_b"}): 127}
    uit = []
    for i, (a, na) in enumerate(onderdelen):
        for b, nb in onderdelen[i + 1:]:
            if {na, nb} in negeer:
                continue
            v = (a & b).volume
            w = verwacht.get(frozenset({na, nb}))
            if (v > 1) if w is None else abs(v - w) > 3:
                uit.append(f"{na} x {nb}: {v:.0f} mm3")
    return uit


PRINTLIGGING = {                      # deelvlak of platte kant op het bed
    "tandwiel_a": Rot(0, 0, 0), "tandwiel_b": Rot(0, 0, 0),
    "klem_a": Rot(0, 0, 0), "klem_b": Rot(0, 0, 0),
    "servohuis": Rot(0, 0, 0), "rondsel": Rot(0, 0, 0), "rondselknop": Rot(0, 0, 0), "meenemer": Rot(180, 0, 0),
    "kap": Rot(180, 0, 0), "dop": Rot(180, 0, 0),             # dak op het bed
}

fm.KLEUREN.update({
    "tandwiel_a": Color(0.2, 0.8, 0.3), "tandwiel_b": Color(0.1, 0.6, 0.2),
    "klem_a": Color(0.25, 0.5, 0.95), "klem_b": Color(0.45, 0.65, 1.0),
    "sterknop": Color(0.25, 0.25, 0.28),
    "rondsel": Color(0.85, 0.85, 0.2), "servohuis": Color(0.15, 0.35, 0.8),
    "servo": Color(0.1, 0.1, 0.1), "ubec": Color(0.2, 0.4, 0.9), "servoschijf": Color(0.2, 0.2, 0.2), "meenemer": Color(0.95, 0.6, 0.1), "rondselknop": Color(0.9, 0.2, 0.6),
    "rondselbout": Color(0.7, 0.72, 0.75),
    "kap": Color(0.55, 0.75, 0.8), "dop": Color(0.45, 0.65, 0.72),
})

if __name__ == "__main__":
    controle = "--controle" in sys.argv
    gevonden = []
    if controle:
        for stand in ((0, -UITSLAG, 0), (0, 0, 0), (0, UITSLAG, 0), (0, 0, -60), (0, 0, -80), (0, 0, 150),
                      (45, 0, 0), (55, 0, 0), (55, 30, -40)):
            b = botsingen(delen(*stand))
            gevonden += [f"kantel {stand[0]}, stuur {stand[1]:+.0f}, diepte {stand[2]:+.0f}: {x}" for x in b]
            print(f"kantel {stand[0]:>3}, stuur {stand[1]:+4.0f}, diepte {stand[2]:+4.0f}: {', '.join(b) or 'vrij'}")
        for stand in ((0, -UITSLAG, 0), (0, UITSLAG, 0), (0, 0, -80), (55, 30, -40), (55, -UITSLAG, 0)):
            b = botsingen(delen(*stand, los=True))
            gevonden += [f"los, kantel {stand[0]}, stuur {stand[1]:+.0f}: {x}" for x in b]
            print(f"los: kantel {stand[0]:>3}, stuur {stand[1]:+4.0f}, diepte {stand[2]:+4.0f}: {', '.join(b) or 'vrij'}")
        # rode hendel opgetild (om te kantelen) tot hij tegen de as staat
        for stand, hoek in (((0, 0, 0), 50.0), ((0, 0, 0), HENDEL[3]), ((30, 0, 0), HENDEL[3]), ((55, 0, 0), HENDEL[3])):
            b = botsingen(delen(*stand, hendel=hoek))
            gevonden += [f"hendel {hoek:.0f} graden, kantel {stand[0]}: {x}" for x in b]
            print(f"hendel {hoek:3.0f}: kantel {stand[0]:>3}: {', '.join(b) or 'vrij'}")
        # los: rondsel eraf, de motor met de hand helemaal rond; de sterknop mag
        # het pennetje van de meenemer niet raken
        raak = [k for k in range(0, 360, 10) if (Rot(0, 0, k) * sterknop() & meenemer()).volume > 1]
        print(f"los, motor rond: {raak or 'vrij'}")
        gevonden += [f"los, motor rond: knop op {k} graden raakt de meenemer" for k in raak]
    UIT.mkdir(exist_ok=True)
    ta, tb = tandwiel_helften()
    pa, pb = klem_helften()
    printdelen = [(ta, "tandwiel_a"), (tb, "tandwiel_b"), (pa, "klem_a"), (pb, "klem_b"),
                  (servohuis(), "servohuis"), (rondsel(), "rondsel"), (meenemer(), "meenemer"), (rondselknop(), "rondselknop"),
                 
                  ]
    if MET_KAP:
        printdelen += [(kap(), "kap")]
    for p, n in printdelen:
        q = PRINTLIGGING[n] * p
        bb = q.bounding_box()
        q = Pos(-bb.center().X, -bb.center().Y, -bb.min.Z) * q
        export_stl(q, UIT / f"{n}.stl")
        if SERVO_TYPE == STANDAARD_SERVO:
            STEP_UIT.mkdir(exist_ok=True)
            export_step(q, STEP_UIT / f"{n}.step")
        s = q.bounding_box().size
        stukken = len(q.solids())
        print(f"{n:11s} {s.X:5.0f} x {s.Y:4.0f} x {s.Z:4.0f} mm  {q.volume / 1000:5.0f} cm3  geldig: {q.is_valid}"
              + ("" if stukken == 1 else f"  LET OP: {stukken} losse stukken"))
    if controle:                      # de STEP van de hele samenstelling duurt ook lang
        export_step(fm.samenstelling(delen()), (STEP_UIT if SERVO_TYPE == STANDAARD_SERVO else UIT) / "stuur_slinger.step")
        import json
        from datetime import datetime
        STEMPEL.write_text(json.dumps(dict(status="botsingen" if gevonden else "ok", model=vingerafdruk(),
                                           tijd=datetime.now().strftime("%Y-%m-%d %H:%M"), botsingen=gevonden),
                                      ensure_ascii=False, indent=1))
        print(f"botsingstest: {'BOTSINGEN, zie hierboven' if gevonden else 'alles vrij'} (vastgelegd in {STEMPEL.name})")
    else:
        st = controle_status()
        print({"ok": f"LET OP: botsingstest niet gedraaid; de laatste ({st.get('tijd')}) was voor dit model en vond niets",
               "botsingen": f"LET OP: de laatste botsingstest ({st.get('tijd')}) vond botsingen voor dit model",
               "verouderd": f"LET OP: botsingstest NIET gedraaid voor dit model (laatste {st.get('tijd')} was voor een oudere vorm)",
               "nooit": "LET OP: botsingstest nog nooit gedraaid"}[st["status"]]
              + ": ../../py stuur_slinger.py --controle")
