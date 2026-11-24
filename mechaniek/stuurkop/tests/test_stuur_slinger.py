"""Snelle tests voor stuur_slinger.py: printdelen geldig en uit één stuk, en
maten die de gebruiker heeft opgegeven blijven staan.

    ./py -m pytest mechaniek/stuurkop/tests
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import stuur_slinger as ss  # noqa: E402
from build123d import Box, Pos  # noqa: E402


@pytest.mark.parametrize("naam, deel", [("meenemer", ss.meenemer()), ("rondsel", ss.rondsel()),
                                        ("rondselknop", ss.rondselknop())])
def test_printdeel_geldig_en_een_stuk(naam, deel):
    assert deel.is_valid, naam
    assert len(deel.solids()) == 1, naam
    deel.tessellate(0.4, 0.25)


def test_servoschijf_zoals_tekening():
    """03-11-2026: metalen servoschijf 25T (maattekening TinyTronics): flens Ø 20 x 2, naaf Ø 9 x 2,5,
    4x M3 op steek Ø 14. 06-11-2026: vier zelftappers Ø 1,9, 9,6 boven de flens, van onderaf in de meenemer."""
    from math import cos, radians
    assert ss.SCHIJF == pytest.approx((10.0, 2.0, 4.5, 2.5))
    assert ss.SCHIJF_STEEK == pytest.approx(7.0)
    assert ss.SCHIJF_TOP + ss.STIFT[1] - ss.SCHIJF[1] == pytest.approx(ss.SCHIJF_TOP + 9.6), "gemeten 06-11-2026"
    schijf, mee = ss.servoschijf(), ss.meenemer()
    # bedoelde klem: de zelftappers (Ø 1,9) in de voorboorgaten (Ø 1,6), verder niets
    klem = 4 * 3.14159 * ((ss.STIFT[0] / 2) ** 2 - (ss.STIFT_GAT / 2) ** 2) * (ss.STIFT[1] - ss.SCHIJF[1])
    assert (schijf & mee).volume == pytest.approx(klem, rel=0.1)
    assert (schijf & ss.servo()).volume < 0.01
    assert ss.MEE_ONDER > ss.DEKSEL_Z[1] + 1, "meenemer vrij boven het servodeksel"
    kop_r = ss.STIFT[2] / 2
    assert ss.SCHIJF_STEEK - kop_r > ss.SCHIJF[2] + 0.2, "kop van de zelftapper vrij van de naaf (M3-bolkop raakte)"
    # vlees tussen voorboorgat en zijvlak van het zeskant pennetje (rondsel ongewijzigd)
    vlak = ss.RONDSEL_HOEK - 180 / ss.TANDEN_MOTOR + 30          # normaal van een zijvlak
    for i in range(4):
        d = (ss.SCHIJF_HOEK + 90 * i - vlak) % 60
        afstand = ss.SCHIJF_STEEK * cos(radians(min(d, 60 - d)))
        assert ss.PEN_R - afstand - ss.STIFT_GAT / 2 > 0.4, i


def test_rondsel_los_van_meenemer():
    assert (ss.rondsel() & ss.meenemer()).volume < 0.01
    assert (ss.rondsel(geparkeerd=True) & ss.meenemer()).volume < 0.01, "omgekeerd past de sleuf ook over de nok"


def test_rondselbout_zoals_gemeten():
    # gemeten 22-10-2026: draad Ø 5,7 (M6), 28,5 lang met de kop, kop Ø 9,3 x 4, moer 9,8 sleutelmaat
    assert ss.BOUT == pytest.approx((5.7, 28.5, 9.3, 4.0))
    assert ss.BOUT_MOER[0] == pytest.approx(9.8)


def test_rondselbout_door_de_moer_en_vrij():
    punt = ss._knop_kop_z() - (ss.BOUT[1] - ss.BOUT[3])
    assert punt < ss.MOER_HUIS - ss.BOUT_MOER[1] - 1, "bout steekt minstens 1 mm door de moer"
    assert ss.PEN_TOP - ss.MOER_HUIS >= 9, "9 mm vlees boven de moer"
    b = ss.rondselbout()
    for deel in (ss.meenemer(), ss.rondsel(), ss.rondsel(geparkeerd=True), ss.rondselknop(), ss.servoschijf()):
        assert (b & deel).volume < 0.01


def test_geparkeerd_rondsel_boven_het_tandwiel():
    # 22-10-2026: omgekeerd erop staan de tanden 18 hoger (17 raakte bij 55 graden kantelen)
    assert ss.RONDSEL_NAAF[1] >= 18
    bb = ss.rondsel(geparkeerd=True).bounding_box()
    assert bb.max.Z == pytest.approx(ss.STAPEL_TOP)


def test_deksel_klem_a_zoals_geprint():
    # klem A is geprint op 12-10-2026 (TK-20MG-versie, commit 84ac26f): de
    # boutgaten en de kamer in het deksel liggen vast. Een aanpassing voor de
    # servo gaat in het servohuis (pakking, randje, wartel), niet hier.
    # Geldt voor elke servo (22-11-2026: de B53DHS past in hetzelfde deksel).
    assert [c for xy in ss.BOUTEN for c in xy] == pytest.approx(
        [-41.25, -10.0, -41.25, 10.0, 31.85, -10.0, 31.85, 10.0], abs=0.01)
    assert ss.FLENS_Z == pytest.approx((803.44, 805.94), abs=0.01)
    assert ss.SERVO_TOP == pytest.approx(813.74, abs=0.01)
    assert ss.DEKSEL_Z == pytest.approx((803.44, 817.24), abs=0.01)


def test_servo_eruit_langs_de_tule():
    """03-11-2026 (optie a): de servo kwam slecht uit het huis, de tule bleef haken tussen de
    randjes (0,3 per kant). Nu geen oorschroeven aan de kabelkant en een gleuf van 14 breed."""
    assert ss.TULE_GLEUF >= ss.STEKKER[0] / 2 + 3
    assert all(x < -ss.SERVO_AS for x, _ in ss.OREN_VAST) and len(ss.OREN_VAST) == 2
    huis, servo = ss.servohuis(), ss.servo()
    for dz in range(0, 40, 2):                       # recht omhoog trekken: nergens haken
        assert (Pos(0, 0, dz) * servo & huis).volume < 0.01, dz


def test_rondsel_bolle_tanden():
    # afgesproken 12-10-2026: flanken lopen naar de zijvlakken 0,25 mm terug, in een boog
    assert ss.BOLLING == pytest.approx(0.25)
    g = ss.bol_tandwiel(ss.TANDEN_MOTOR, 12)
    assert g.is_valid and len(g.solids()) == 1
    plak = lambda z: (g & Pos(0, 0, z) * Box(100, 100, 0.2)).volume / 0.2  # noqa: E731
    midden, half, rand = plak(0), plak(3), plak(5.8)
    # omtrek van het profiel ~350 mm: 0,23 mm terug aan de rand scheelt ~80 mm²
    assert midden - rand > 50, (midden, rand)
    assert midden - half < (midden - rand) / 2, "boog, geen rechte schuinte"



def test_moer_ingesloten_op_een_laaggrens():
    # 22-10-2026: moer M6 ingesloten in het pennetje (pauze tijdens het printen). In printligging (pennetje op
    # het bed) begint en eindigt de kamer op een laaggrens van 0,2, en de moer (3,7) blijft minstens 0,2 onder de nozzle
    onder = ss.PEN_TOP - ss.MOER_HUIS
    boven = onder + ss.MOER_KAMER
    for z in (onder, boven):
        assert abs(z / 0.2 - round(z / 0.2)) < 1e-6, z
    assert ss.MOER_KAMER - ss.BOUT_MOER[1] >= 0.2
    assert ss.KNOP_R[1] >= 2.5, "filament tussen moer en kop in de knop, wordt geklemd"


def test_b53dhs_zoals_tekening():
    """22-11-2026: AGFRC B53DHS, maattekening van de gebruiker (scan): huis 40 x 20 x 42,3, flens 2,5 dik
    met de onderkant op 30,7, oren 54 met gaten Ø 4,5 op 48 x 10, as 10,2 van de kopse kant, verhoging
    tot 43,6 en spline 4,1 daarboven (47,7 totaal)."""
    b = ss.SERVOS["B53DHS"]
    assert b["huis"] == pytest.approx((40.0, 20.0, 42.3))
    assert b["flens"] == pytest.approx((54.0, 2.5, 30.7))
    assert b["oren_gat"] == pytest.approx((48.0, 10.0, 2.25))
    assert b["huis"][0] / 2 - b["as_"] == pytest.approx(10.2)
    assert b["flens"][2] + 12.9 == pytest.approx(b["huis"][2] + b["naaf"][1])
    assert b["huis"][2] + b["spie"][1] == pytest.approx(47.7)


def test_servo_past_in_het_geprinte_deksel():
    """De echte servo raakt het deksel van klem A niet en de spline zit binnen 0,5 mm van waar hij bij de
    TK-20MG zat: de servoschijf, meenemer en het rondsel blijven zoals geprint."""
    servo = ss.servo()
    assert (servo & ss.klem_helften()[0]).volume < 0.01
    assert ss.S_FLENS <= ss.FLENS_Z[0] + 0.01, "flens niet boven de kamer in het deksel"
    assert ss.FLENS_Z[0] - ss.S_FLENS <= ss.PAKKING / 2, "de pakking onder de flens vangt het verschil op"
    tk = ss.SERVOS["TK-20MG"]
    spline_tk = ss.SERVO_TOP + tk["spie"][1]
    assert abs(ss.S_TOP + ss.SPIE[1] - spline_tk) < 0.5
    assert (ss.servoschijf() & servo).volume < 0.01


def test_ubec_in_het_servohuis():
    """22-11-2026: FEICHAO 8A UBEC plat onder de servo, gemeten 66 x 22 x 12 met de pinheaders; de
    gebruiker maakt hem 55 lang. 5 mm kabelruimte tussen UBEC en servo."""
    assert ss.UBEC == pytest.approx((55.0, 22.0, 12.0))
    huis, ubec, servo = ss.servohuis(), ss.ubec(), ss.servo()
    assert huis.is_valid and len(huis.solids()) == 1
    assert (huis & ubec).volume < 0.01
    assert (servo & ubec).volume < 0.01
    assert ss.SERVO_BODEM - ubec.bounding_box().max.Z >= 5, "kabelruimte tussen UBEC en servo"
    assert ss.BAK_Y - ss.UBEC_Y >= 2.5, "zijwand naast de UBEC"


def test_m3x40_past_nog():
    """Het servohuis is dieper geworden (22-11-2026): de moeren zitten bovenin een zeskant koker van
    onderaf, op dezelfde hoogte als in het eerste huis, zodat de 4x M3x40 blijven passen."""
    tk_bodem = ss.D_BODEM - 5
    assert ss.MOER_TOP == pytest.approx(tk_bodem + 3)
    huis = ss.servohuis()
    from build123d import Vector
    for x, y in ss.BOUTEN:
        p = (x + ss.RONDSEL_X, y + ss.RONDSEL_Y)
        assert not huis.is_inside(Vector(p[0] + 1.2, p[1], ss.BAK_Z[0] + 1)), "koker open van onderaf"
        assert huis.is_inside(Vector(p[0] + 2.5, p[1], ss.MOER_TOP + 1)), "vlees boven de moer"
