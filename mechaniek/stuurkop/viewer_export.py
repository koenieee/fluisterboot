"""Exporteert de stuurkop (stuur_slinger.py) voor de 3D-viewer met schuifjes:
één geo.txt (base64) met alle driehoeken en parts.json met per deel naam, kleur,
groep (hoe het meebeweegt) en uitleg.

    ../../py viewer_export.py UITMAP

De viewer (viewer.html) zet de delen in groepen die draaien om dezelfde
assen als fluistermotor.delen(): kantelpen, as (sturen), rondsel.
"""
import base64
import json
import struct
import sys
from pathlib import Path

import fluistermotor as fm
import stuur_slinger as ss

HIER = Path(__file__).parent

UITLEG = {
    "as": ("As", "Composiet, Ø 28,6 geschat. Draait bij sturen, schuift bij diepte.", "motor"),
    "motor": ("Onderwatermotor", "Vorm van de Minn Kota, zonder vin.", "motor"),
    "schroef": ("Schroef", "2 bladen, Ø 240.", "motor"),
    "kop": ("Kop", "Nog de Minn Kota-vorm.", "motor"),
    "helmstok": ("Helmstok", "", "motor"),
    "sterknop": ("Sterknop", "Hergebruikt: de oude sterschroef (M6, 20 lang), met een M6-moer in de kraag van tandwiel B. Klemt de as op hoogte; "
                 "vervangt de originele hoogteklem.", "koop"),
    "klembeugel": ("Klembeugel", "Origineel, vast op de spiegel. Nagebouwd naar de foto's, maten geschat.", "motor"),
    "zwenkbus": ("Zwart kantelstuk", "Origineel. Ring en obstakel volgen de omtrek uit de 3D-scan (geschaald op de as). Met "
                 "de vastzetknop links in de punt. Schuine steun (41,5 breed) naast de as naar de kantelpen, half in "
                 "de druppel gegoten; onder de druppel is de as vrij. 22,5 dik; aan de hendelkant twee taps toelopende "
                 "punten (houder van de rode hendel, 41,5 breed, 14 hoog; vorm geschat). Draait niet mee met sturen, "
                 "kantelt wel mee.", "motor"),
    "kantelhendel": ("Rode hendel", "Origineel, halfrond lipje. Optillen = pal uit de getande boog om te kantelen; "
                     "opgeklapt staat hij tegen de as, 52,2 mm boven de onderkant van het zwarte stuk (schuifje "
                     "'Hendel'). Draaipunt, breedte en rusthoek geschat; het haakje naar de pal zit er niet in.", "motor"),
    "klem_a": ("Klem A", "Print, rechterhelft. Klem om het zwarte stuk met daarboven een kokertje: aan de hendelkant "
               "een raam waarin de rode hendel opklapt, erboven een brug met het rollenlager. Brug naar het deksel "
               "van het servohuis (4x M3x40 naar de bak). Naar klem B: 2x M5x35 dwars door het oor voor (onder en "
               "boven, moer in A) en verticaal aan de hendelkant een bout 3,8x13,8 met moer (onderin een dwarsbalk buiten de houder) en een M5 "
               "(in de brug); A is de onderste laag. Printen met support onder het servodeksel.", "print"),
    "klem_b": ("Klem B", "Print, linkerhelft. "
               "Zonder bus: de vastzetknop kan tot tegen de klem aandraaien, zodat de punt ook de as vastzet. Bij de "
               "verticale schroeven de bovenste laag met de verzonken kop.", "print"),
    "tandwiel_a": ("Tandwiel A", "Print. 30 tanden, module 2. Klemt met 2x M6x30 op de as, ligt met een "
                   "sluitring op het zwarte stuk. De naaf loopt 12 mm door als kraag (hoogteklem). Bovenop de kraag "
                   "een pijl op de naad (A en B elk de helft): motor recht = pijl wijst naar de V-groef van de klem.", "print"),
    "tandwiel_b": ("Tandwiel B", "Print. Andere helft van het tandwiel, met de sterknop door de kraag; de moer zit "
                   "in een sleuf aan de binnenkant, vlak bij de as. Hoogte "
                   "verstellen: bouten 1-2 slagen los en de knop los, schuiven, eerst de knop vast en dan de "
                   "bouten.", "print"),
    "rondsel": ("Rondsel", "Print, tanden op het bed. 26 tanden (30 : 26) met een naaf van 18 bovenop, met een sleuf "
                "voor de nok van de meenemer: past maar op één manier, dus het midden blijft het midden. Ontkoppelen "
                "(knop 'Rondsel los'): sterknop eraf, rondsel omgekeerd terug (naaf onder), knop weer vast: de tanden "
                "staan 18 mm hoger, uit het tandwiel. Terug: servo in het midden, motor recht, tanden onder. Bolle tanden (12-10-2026): elke flank "
                "loopt naar boven en onder 0,25 mm terug in een boog, zodat een iets scheve as niet op een hoekje "
                "van de tand drukt en het rondsel minder van het zeskant af loopt.", "print"),
    "kap": ("Kap (optioneel)", "Print, PETG of ASA. Halve kap aan de servokant over rondsel, ingrijping en tandwiel, "
            "3 mm vrij van de tanden. Kant van de sterknop open, onderkant open zodat water wegloopt. Twee pootjes "
            "klikken over de pennen op het servodeksel van klem A. Met de hand er weer "
            "af te trekken. Genereren: FLSTR_KAP=1.", "print"),
    "dop": ("Dop (optioneel)", "Print. Klikt met een kraag in het gat boven het rondsel; aan het greeplipje trek je "
            "hem eraf om het rondsel los te trekken.", "print"),
    "servohuis": ("Servohuis", "Print. Bak waar de servo in hangt, aan het deksel van klem A met 4x M3x40 (moeren "
                  "in de bodem). Pakking van binnenband over de rand, rubber ring om de as bovenop de servo, "
                  "kabelwartel M12 aan de kabelkant: zo waterdicht te maken. Servo met 2 schroeven door de oren "
                  "aan de overkant; aan de kabelkant een ruime gleuf (14 breed) zodat de kabeltule er recht "
                  "uit kan (03-11-2026). Sinds 22-11-2026 voor de B53DHS (22 mm dieper, de buitenkant en de "
                  "boutgaten gelijk aan het geprinte deksel), met onderin een laag van 17 mm voor de UBEC (12 dik + 5 "
                  "kabelruimte). Moeren van de M3x40 bovenin een zeskant koker van onderaf (zelfde hoogte als eerst). Door de "
                  "wartel komt nu een kabel met 3 aders: 12 V, GND en het signaal.", "print"),
    "ubec": ("UBEC 6 V", "Koopdeel, FEICHAO 8A UBEC (7-25,5 V in, 6 V uit; gemeten 66 x 22 x 12 met de pinheaders, "
             "ingekort tot 55 lang). Ligt plat onder de servo, 5 mm kabelruimte erboven "
             "in het servohuis: korte, dikke draden naar de servo, de 12 V komt door de wartel. Servokabel "
             "inkorten en solderen of met een korte stekker verbinden (22-11-2026).", "koop"),
    "servo": ("Servo B53DHS", "Koopdeel, AGFRC B53DHS (19 kg·cm bij 6 V, titanium tandwielen, alu huis, alleen "
              "spatdicht; sinds 22-11-2026, de TK-20MG liep vast bij snelle slagen). Hangt aan de flens in het "
              "servohuis; 0,3 lager dan de TK-20MG omdat hij boven de flens 0,3 hoger is (de pakking vangt het op). "
              "Maten uit de maattekening; kabeltule MEET DIT.", "koop"),
    "servoschijf": ("Servoschijf 25T (metaal)", "Koopdeel, TinyTronics: flens Ø 20, 4x M3 op steek Ø 14. Vier zelftappers "
                    "Ø 1,9 van onderaf door de flens tappen zich in de meenemer (steken 9,6 uit); de middenschroef gaat er "
                    "daarna met een dunne schroevendraaier door het pennetje in.", "koop"),
    "meenemer": ("Meenemer", "Print, met de kamer naar boven (geen support). Schijf op de metalen servoschijf "
                 "(4 zelftappers Ø 1,9 van onderaf, voorboorgaten Ø 1,6) met een zeskant pennetje (het draaimoment gaat over zes vlakken) met één nok op een hoek (het rondsel past er maar op één "
                 "manier op). In het pennetje een ingesloten moer M6 voor de rondselbout: pauze na de laag op 13,0 mm, moer erin, verder printen. Schijf tot de tandvoet: draagt het rondsel helemaal. Middenschroefje door het gat in het pennetje.", "print"),
    "rondselknop": ("Rondselknop", "Print, onderkant op het bed. Sterknop op de bout: de kop verzonken bovenin, een "
                    "moer in de zeskant uitsparing onderin, daartussen 3 mm filament dat geklemd wordt (de knop draait er niet om). Draait in de moer in het pennetje van de "
                    "meenemer en klemt het rondsel omlaag; aan en geparkeerd op dezelfde hoogte.", "print"),
    "rondselbout": ("Rondselbout", "Koopdeel: verzinkte M6-bout, 28,5 lang (met kop), ronde kop Ø 9,3 x 4, en 2 moeren "
                    "(9,8 sleutelmaat): één onderin de knop (klemt de knop tegen de kop), één ingesloten in het pennetje van de meenemer "
                    "(tijdens het printen erin gelegd). RVS gaat langer mee.", "koop"),
}
GROEP = {"as": "as", "motor": "as", "schroef": "as", "kop": "as", "helmstok": "as", "sterknop": "wiel_b",
         "klembeugel": "vast", "zwenkbus": "bus", "kantelhendel": "hendel",
         "klem_a": "klem_a", "klem_b": "klem_b", "tandwiel_a": "wiel_a", "tandwiel_b": "wiel_b",
         "rondsel": "rondsel", "meenemer": "rondsel", "rondselknop": "rondsel", "rondselbout": "rondsel", "servoschijf": "rondsel", "servohuis": "klem_a", "servo": "klem_a", "ubec": "klem_a", "kap": "klem_a", "dop": "klem_a"}
KLEUR = {
    "as": "#8c8f94", "motor": "#34363b", "schroef": "#4a4c52", "kop": "#34363b", "helmstok": "#55585e",
    "sterknop": "#3a3c42", "klembeugel": "#6f675d", "zwenkbus": "#e8892a", "kantelhendel": "#c8202c",
    "klem_a": "#3f7ee8", "klem_b": "#7fa9f0", "tandwiel_a": "#33b35a", "tandwiel_b": "#1f8a41",
    "rondsel": "#d9c531", "servohuis": "#2f5fc4", "servo": "#1d1e21", "ubec": "#2b6fd6", "servoschijf": "#3a3b40", "meenemer": "#f09a1a", "rondselknop": "#d6337f", "rondselbout": "#b4b8bf", "kap": "#8cbfcc", "dop": "#73a6b8",
}


# klem A en B in de viewer opgedeeld in gekleurde stukken (de printdelen blijven
# één stuk), zodat je kunt aanwijzen welk stuk je bedoelt. Volgorde = voorrang.
KLEM_STUKKEN = [
    # naam, titel, kleur in A, kleur in B
    ("bus", "glijbus om de as", "#4a4a4a", "#b5b5b5"),
    ("oor", "oor voor (M5's dwars)", "#e8452c", "#f59a8a"),
    ("deksel", "brug naar servohuis en deksel", "#8e5bd6", "#c7a8f0"),
    ("balk", "armen en dwarsbalk (bout+moer)", "#d99a12", "#f7d77a"),
    ("brug", "brug boven het raam (lager)", "#1f8f84", "#86ddd2"),
    ("koker", "koker boven het zwarte stuk", "#2a5fc4", "#8fb6f5"),
    ("rand", "klemrand om het zwarte stuk", "#4d7a2a", "#a9d88a"),
]


def klem_stukken(p, helft: str):
    """Deel een klemhelft op in de stukken van KLEM_STUKKEN (naam, vorm)."""
    from build123d import Cylinder, Pos
    from fluistermotor import blok
    k0, k1 = ss.KLEM
    hz = ss.HENDEL[1] + ss.HENDEL_VRIJ
    wand = fm.OVAAL[0] / 2 + ss.BAND + ss.WAND
    gebied = {
        "bus": Pos(0, 0, 1000) * Cylinder(fm.AS_D / 2 + ss.AS_VRIJ, 2000),
        "oor": blok(-200, -200, 0, -(wand - 2), 200, 2000),
        "deksel": blok(-200, 28.0, 0, 200, 200, 2000),
        "balk": blok(22.0, -200, 0, 200, 200, k0 + ss.BALK[3] + 0.01),
        "brug": blok(-200, -200, hz, 200, 200, 2000),
        "koker": blok(-200, -200, k1, 200, 200, hz),
        "rand": blok(-200, -200, 0, 200, 200, 2000),
    }
    rest, uit = p, []
    for naam, *_ in KLEM_STUKKEN:
        stuk = rest & gebied[naam]
        rest = rest - gebied[naam]
        if stuk.volume > 1:
            uit.append((stuk, f"{helft}_{naam}"))
    return uit


def main(uit: Path):
    uit.mkdir(parents=True, exist_ok=True)
    delen = ss.delen(0, 0, 0, met_kap=True)          # kap staat standaard uit
    # het geparkeerde rondsel (omgekeerd erop), voor de knop 'Rondsel los'
    delen += [(p, "rondsel_park") for p, n in ss.delen(0, 0, 0, los=True) if n == "rondsel"]
    UITLEG["rondsel_park"] = ("Rondsel geparkeerd", "Hetzelfde rondsel omgekeerd erop: naaf onder, tanden 18 mm boven "
                              "het tandwiel. Motor draait vrij met de hand, niets los.", "print")
    GROEP["rondsel_park"], KLEUR["rondsel_park"] = "rondsel", KLEUR["rondsel"]
    gedeeld = []
    for vorm, naam in delen:
        gedeeld += klem_stukken(vorm, naam) if naam in ("klem_a", "klem_b") else [(vorm, naam)]
    delen = gedeeld
    for helft, letter in (("klem_a", "A"), ("klem_b", "B")):
        for naam, titel, kleur_a, kleur_b in KLEM_STUKKEN:
            UITLEG[f"{helft}_{naam}"] = (f"Klem {letter}: {titel}", UITLEG[helft][1], "print")
            GROEP[f"{helft}_{naam}"] = helft
            KLEUR[f"{helft}_{naam}"] = kleur_a if letter == "A" else kleur_b
    data = bytearray()
    lijst = []
    for vorm, naam in delen:
        fijn = 0.15 if naam.startswith(("tandwiel", "rondsel")) else 0.4
        punten, driehoeken = vorm.tessellate(fijn, 0.25)
        pos = [c for v in punten for c in (v.X, v.Y, v.Z)]
        idx = [i for t in driehoeken for i in t]
        p0 = len(data)
        data += struct.pack(f"<{len(pos)}f", *pos)
        i0 = len(data)
        data += struct.pack(f"<{len(idx)}I", *idx)
        bb = vorm.bounding_box()
        titel, uitleg, soort = UITLEG[naam]
        lijst.append(dict(naam=naam, titel=titel, uitleg=uitleg, soort=soort, kleur=KLEUR[naam],
                          groep=GROEP[naam], pos=[p0, len(pos)], idx=[i0, len(idx)],
                          maat=[round(bb.size.X), round(bb.size.Y), round(bb.size.Z)],
                          standaard_uit=naam in ("kap", "rondsel_park")))
    # de 3D-scan van het zwarte stuk, om over het model te leggen (standaard uit)
    scan = HIER / "scan" / "zwart_scan_licht.stl"
    if scan.exists():
        import trimesh
        sm = trimesh.load(scan, process=False)
        pos = sm.vertices.astype("<f4").ravel().tolist()
        idx = sm.faces.astype("<u4").ravel().tolist()
        p0 = len(data)
        data += struct.pack(f"<{len(pos)}f", *pos)
        i0 = len(data)
        data += struct.pack(f"<{len(idx)}I", *idx)
        ext = sm.extents
        lijst.append(dict(naam="scan", titel="3D-scan zwart stuk",
                          uitleg="Jouw tweede scan (KIRI Engine), geijkt op de as (Ø 28,8) en de rode hendel (+x). De klem en het zwarte stuk in het "
                                 "model volgen de omtrek van deze scan. Zet hem aan om te vergelijken.",
                          soort="scan", kleur="#c9b8a6", groep="bus", standaard_uit=True,
                          pos=[p0, len(pos)], idx=[i0, len(idx)], maat=[round(e) for e in ext]))
    # base64 in een .txt: niet elke statische host serveert een .bin
    (uit / "geo.txt").write_text(base64.b64encode(bytes(data)).decode())
    meta = dict(
        delen=lijst,
        kantel_as=list(fm.KANTEL_AS), rondsel=[ss.RONDSEL_X, ss.RONDSEL_Y],
        tanden=[ss.TANDEN_AS, ss.TANDEN_MOTOR], deelhoek=ss.DEELHOEK, klemhoek=-90.0,
        grenzen=dict(sturen=ss.UITSLAG, kantel=55, diepte_min=-80, diepte_max=150),
        hendel=[ss.HENDEL[0], ss.HENDEL[1], ss.HENDEL[3] - fm.HENDEL_RUST],   # draaipunt x, z; hoe ver hij op kan
        controle=ss.controle_status(),
    )
    (uit / "parts.json").write_text(json.dumps(meta, ensure_ascii=False))
    import shutil
    shutil.copy(HIER / "viewer.html", uit / "viewer.html")
    print(f"{len(lijst)} delen, geo.txt {len(data) / 1e6:.1f} MB -> {uit} (bekijken: python3 -m http.server)")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
