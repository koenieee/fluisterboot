"""Maten van het bootkastje die de gebruiker heeft opgegeven (13-10-2026)."""
import sys
from pathlib import Path

import pytest
from build123d import Pos

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import boot as b  # noqa: E402
import motorkastje as m  # noqa: E402


def test_xt60_strak():
    # opening 0.1 per kant kleiner dan de panel-mount; het kapje ligt meteen op het huis en heeft 1.5 slag
    assert b.XT60_GROEI == pytest.approx(-0.1)
    assert b.XT60_KLEM == pytest.approx(1.5)
    k_ = b.xt60_kapje()
    assert k_.is_valid and len(k_.solids()) == 1
    assert (k_ & b.romp()).volume < 0.01


def test_schachtvloer_2_mm():
    assert m.SCH_Z0 - (m.Z2 + 0.3) == pytest.approx(2.0)
    p = b.kajuit_proef()
    assert p.is_valid and len(p.solids()) == 1
    assert p.bounding_box().min.Z == pytest.approx(b.Z2 + 0.3 + b.KAJUIT_HOOG)


def test_slede_neemt_ontvanger_mee():
    s, d = m.slede(), m.ontvanger()
    assert s.is_valid and len(s.solids()) == 1
    klem = (s & d).volume                       # ribbels drukken in de ontvanger
    assert klem > 1
    assert (Pos(0.5, 0, 0) * s & d).volume > klem + 0.3   # eruit: de lipjes grijpen achter de ontvanger
    assert (s & m.otg_kop()).volume < 0.01


def test_kajuit_een_stuk():
    kj = b.kajuit()
    assert kj.is_valid and len(kj.solids()) == 1


def test_kabelclips_vrij():
    cl = Pos(b.DX, b.DY, b.KAJUIT_HOOG) * b.kabelclips()
    assert (cl & b.dek()).volume < 0.01
    assert (cl & (b.KAJUIT_OP * m.slede())).volume < 0.01


def test_leds_vrij_van_het_dek():
    # dek v2 (19-10-2026): geen klemlijstjes meer, de WS2812D zit in zijn poortje
    d, l = b.dek(), b.leds()
    assert len(d.solids()) == 1
    assert (d & l).volume < 0.01


def test_patrijspoortje_past():
    # 13-10-2026: helder PETG per led; alleen de ribbeltjes klemmen in het gat. 19-10-2026: het kokertje erachter
    # blijft onder het lipje van de oude klemlijst (gat in het geprinte dek, poortje van buiten erin)
    d, pj = b.dek(), b.poortjes()
    assert b.poortje().is_valid and len(b.poortje().solids()) == 1
    for x, y, _ in b.led_plekken():
        een = pj & Pos(x, y, b.LED_Z) * b.blok(-12, -12, -12, 12, 12, 12)
        assert (een & d).volume < 1.2, (x, y)   # ribbeltjes 0.86; bij de boeg schampt het kokertje 0.09 de bolle wand


def test_ws2812d_klemt_in_het_poortje():
    # 19-10-2026: de led valt van binnen in het kokertje; alleen de drie ribbeltjes klemmen het lijf (Ø 4.9 om 5.0)
    p, led = b.poortje(), b.led_d()
    assert 0.1 < (p & led).volume < 1.0


def test_voordekleds_bereikbaar():
    # 20-10-2026: geen pilaartjes meer onder het voordek; de ventilator en zijn nokjes blijven 7.5 van elke led,
    # zodat je er met de kajuit eraf bij kunt
    vent = next(t[0] for t in b.binnenwerk() if t[1] == "bw_ventilator") + b.vent_nokjes()
    for x, y, h in b.led_plekken():
        assert vent.distance_to(Pos(x, y, b.LED_Z).position) > 7.5, (x, y)


def test_hoorn_hol_en_vast():
    # 20-10-2026: krulhoorn als greep en luchtschacht boven de ventilator: één stuk, hals open naar het dek
    h = b.hoorn()
    assert h.is_valid and len(h.solids()) == 1
    x, y = b.GREEP_XY
    assert not h.is_inside(Pos(x, y, b.Z2 + 10).position)          # hals hol
    assert (h & b.dek()).volume < 0.01


def test_opschriften_los_en_passend():
    # 14-10-2026: opschriften los in een eigen kleur: letters en bordjes liggen in hun kuil, raken niets
    r, kj = b.romp(), b.kajuit()
    assert len(r.solids()) == 1 and len(kj.solids()) == 1
    naam = b.romp_naam()
    assert (naam & r).volume < 0.01 and naam.distance_to(r) < 0.1
    for host, bordjes in ((r, b.spiegel_bordjes()), (kj, [[b.KAJUIT_OP * x for x in t] for t in b.kajuit_bordjes()])):
        for letters, plaat, _ in bordjes:
            assert letters.is_valid and plaat.is_valid and len(plaat.solids()) == 1
            assert letters.distance_to(plaat) < 0.01                       # letters staan op de plaat
            assert ((letters + plaat) & host).volume < 0.01 and plaat.distance_to(host) < 0.1
    for naam, (onder, boven) in b.tweekleurig().items():
        # één kleurwissel: onderkant tot de wisselhoogte, daarboven alleen de bovenkant
        assert onder.bounding_box().min.Z == pytest.approx(0, abs=0.01), naam
        assert boven.bounding_box().min.Z >= onder.bounding_box().max.Z - 0.02, naam
        assert (onder & boven).volume < 0.01, naam


def test_luchtroosters_door_en_door():
    # 14-10-2026: roosters i.p.v. raampjes, aan beide kanten; elk sleufje is open van buiten tot binnen
    from build123d import Vector
    kj = b.kajuit()
    n = 0
    for x0, x1 in b.rooster_sleufjes():
        for z in (b.Z2 + 4.5, b.Z2 + 7.5):
            for sgn, yw in ((1, m.BY0), (-1, m.BY1)):
                xm = (x0 + x1) / 2 + b.DX
                pad = [not kj.is_inside(Vector(xm, yw + sgn * t + b.DY, z + 2 + t)) for t in (-0.5, 0.5, 1.5, 2.5, 3.5, 4.5)]
                if all(pad):
                    n += 1
                else:
                    assert not pad[1] and not pad[2], (x0, z, sgn)   # bij het klikslot: wand dicht, geen half sleufje
    assert n >= 44                                       # 13 per kant x 2 rijen, min 3 bij het klikslot


def test_mesh_dicht_voor_de_slicer():
    # 14-10-2026: Bambu Studio meldde open randen en sliceerde letters weg; elke rand hoort bij precies 2 driehoeken
    from collections import Counter
    delen = [d for paar in b.tweekleurig().values() for d in paar] + [b.naam_print(), b.hoorn()]
    for d in delen:
        v, tri = b._mesh(d)
        randen = Counter(tuple(sorted((q[i], q[(i + 1) % 3]))) for q in tri for i in range(3))
        assert set(randen.values()) == {2}


def test_tussenvloer_open_en_stevig():
    # 15-10-2026: open vakken in de tussenvloer (klodder PETG op het dichte bovenvlak); onder alles wat op de
    # vloer staat blijft hij dicht, het dek blijft één stuk
    d = b.dek()
    assert d.is_valid and len(d.solids()) == 1
    vloer, op = b._doorsnede(d, b.Z_K - 0.3), b._doorsnede(d, b.Z_K + 0.3)
    assert vloer.area < 0.7 * b.vlak(0, b.DEK).area
    assert (op - vloer).area < 0.5
    assert len(b.vloer_vakken(d)) == 0          # al open: er past geen vak meer bij


def test_relaisheader_vrij_van_de_dekrand():
    # 15-10-2026: relais 8 naar het midden; boven de header (en de dupontstekker erop) zit geen dek
    l_, bb, _, t = b.k.RELAIS
    kolom = b.blok(l_ - 36.5 - 1.5, bb / 2 - 4, t, l_ - 36.5 + 1.5, bb / 2 + 4, b.Z2 - b.Z_K)
    assert (b.dek() & (Pos(b.DX, b.DY, b.RELAIS_Z + b.RELAIS_RIB_BOOT) * b.k.relais_plaats() * kolom)).volume < 0.01


def test_support_blockers_op_leds_en_klikpalen():
    # 20-10-2026: Bambu zette support in de ledgaten en onder de kegelkopjes van de klikpalen (23.0 -> 19.1 g)
    namen = [n for n, _ in b.dek_blokkers()]
    assert sum(n.startswith("blocker led") for n in namen) == len(b.led_plekken())
    assert namen.count("blocker klikpaal") == 8
    assert b.PRINT_3MF["hoorn"]["support_type"] == "tree(auto)"     # normal(auto) gaf 12.9 g, tree 4.3 g


def test_binnenwerk_vrij_van_het_dek():
    # 15-10-2026: een voordekrib die 2 verder naar achter liep raakte de XL4015 (logica)
    d = b.dek()
    for t in b.binnenwerk():
        assert (t[0] & d).volume < 0.01, t[1]


def test_3mf_als_bambu_project(tmp_path):
    # 15-10-2026: Bambu Studio gaf een fout bij openen; nu de opbouw van een eigen project (Application, printer-
    # profiel P1S/PETG/Textured PEI) en lijstwaarden (snelheid per extruder-variant) als lijst
    import json
    import zipfile
    pad = tmp_path / "t.3mf"
    b.schrijf_3mf(pad, [("blok", b.blok(0, 0, 0, 10, 10, 10)), ("blocker", b.blok(2, 2, 2, 8, 8, 8), "support_blocker")],
                  b.DEK_PRINT)
    z = zipfile.ZipFile(pad)
    assert "BambuStudio-" in z.read("3D/3dmodel.model").decode()
    proj = json.loads(z.read("Metadata/project_settings.config"))
    assert proj["printer_settings_id"] == "Bambu Lab P1S 0.4 nozzle" and proj["curr_bed_type"] == "Textured PEI Plate"
    assert proj["outer_wall_speed"] == ["60", "60"] and proj["wall_loops"] == "4"
    assert 'subtype="support_blocker"' in z.read("Metadata/model_settings.config").decode()
