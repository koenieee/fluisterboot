"""Gemeten maten in de kajuit (13-10-2026)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import kastje as k  # noqa: E402
import motorkastje as m  # noqa: E402
import onderdelen as o  # noqa: E402


def test_usb_kabel_tot_de_bocht():
    # verre rand EE04 tot de bocht van de kabel: 70, plus 1 speling tot de wand
    assert k.EE_X + o.EE04_L - k.X0 == pytest.approx(71.0)


def test_scherm_naast_ee04():
    assert k.SCHERM_X - o.GL / 2 - (k.EE_X + o.EE04_L) == pytest.approx(11.6)


def test_controller_blijft_staan():
    # de langere kajuit schuift de controller in de romp niet mee
    # (de rechterrand van de print blijft op x = 140, ook nu de print 119.3 lang is gemeten)
    assert m.MC_X + o.MC_L == pytest.approx(140.0)


def test_usb_c_stekker_door_de_eindwand():
    # haakse USB-C-stekker van de OTG-kabel, 15.5 x 7.2 (gemeten 13-10-2026), moet door de eindwand
    # van de schacht naar de rest van de elektronica: 1 rondom
    assert m.USB_C_GAT[0] >= 15.5 + 2 and m.USB_C_GAT[1] >= 7.2 + 2
    # door de eindwand en door het kanaal in de dakplaat erachter
    d = m.deksel()
    stekker = o.blok(m.SCH_X0 - m.OTG_TREK - 3, m.Y_U - 15.5 / 2, m.Z_U - 7.2 / 2, m.SCH_X0 + 1, m.Y_U + 15.5 / 2,
                     m.Z_U + 7.2 / 2)
    assert (d & stekker).volume < 0.01


def test_ee04_zijklemmen_vrij():
    assert (k.deksel() & (k.ee04_positie() * o.ee04())).volume < 0.01


def test_gaatjesprint_gaten():
    # 0.8 van de printrand tot de gatrand (gemeten 13-10-2026), Ø 2.2 uit de STEP van het bord
    assert k.PERF_GAT - k.PERF_GAT_D / 2 == pytest.approx(0.8)


def test_relais_klemt_aan_vier_kanten():
    from build123d import Pos
    h = k.relais_houder()
    l_, b_, _, t = k.RELAIS
    z1 = k.RELAIS_RIB + t
    assert (h & (Pos(0, 0, k.RELAIS_RIB) * k.relais_plaats() * k.relais_model())).volume < 0.01
    # boven de print, net binnen elke rand, ligt een lip
    for x0, y0, x1, y1 in ((0, 0, 1, b_), (l_ - 0.4, 0, l_, b_), (0, 0, l_, 0.5), (0, b_ - 0.5, l_, b_)):
        assert (h & (k.relais_plaats() * o.blok(x0, y0, z1 + 0.1, x1, y1, z1 + 0.6))).volume > 0.5, (x0, y0)


def test_schachtkap_klemt():
    kap, d = m.schachtkap(), m.deksel()
    assert kap.is_valid and len(kap.solids()) == 1
    # alleen de ribbeltjes van de vier pennen overlappen met het dak
    assert 1.0 < (kap & d).volume < 5.0
    assert (kap & m.slede()).volume < 0.01


def _glas():
    return o.blok(k.SCHERM_X - o.GL / 2, k.SCHERM_Y - o.GB / 2, k.Z_GLAS, k.SCHERM_X + o.GL / 2,
                  k.SCHERM_Y + o.GB / 2, k.Z_GLAS + o.GT)


def test_klemraam_drukt_glas_omhoog_en_klikt():
    # 14-10-2026: zonder schuimtape zat het glas los en schoof het raampje eruit
    r, d = k.klemraam(), k.deksel()
    assert r.is_valid and len(r.solids()) == 1
    assert (r & d).volume < 0.01                      # het kliknokje zit in zijn kuiltje
    # vier nokjes steken TONG_VOOR in het glas: dat is de voorspanning van de tongetjes
    nok = (r & _glas()).volume
    assert nok == pytest.approx(4 * k.TONG_VOOR * 1.6 * (0.6 + 1.2 * k.TONG_VOOR / (k.RAAM_SPEL + k.TONG_VOOR)), rel=0.15)


def test_knopjes_drukken_tegen_de_knoppen():
    # 14-10-2026: de neusjes stonden 1.1 voor de knoppen; nu drukken ze er KNOP_KLEM in
    ee = k.ee04_positie() * o.ee04()
    for kn in k.knopjes_op_plek():
        assert 0.3 < (kn & ee).volume < 1.5
        assert (kn & k.deksel()).volume < 0.01


@pytest.mark.skipif(not o.EE04_STEP.exists(), reason="vraagt referentie/ee04_grabcad.step (GrabCAD, niet in git)")
def test_schuifje_om_het_knopje_van_sw1():
    # het knopje van SW1 staat in de STEP op +1.03 van het hart; de vork zit er dan omheen tot 0.3 voor het huisje
    from build123d import Pos
    ee = k.ee04_positie() * o.ee04()
    s = Pos(0, 1.03, 0) * k.schuifje_op_plek()
    assert (s & ee).volume < 0.01
    ys = k.EE_Y + o.EE04_SCHUIF_Y + 1.03
    zk = k.Z_EE + o.EE04_T + o.KNOP_Z
    rond_knop = o.blok(k.EE_X - o.SCHUIF_UIT, ys - 1.5, zk - 0.75, k.EE_X - 0.3, ys + 1.5, zk + 0.75)
    assert (s & rond_knop).volume > 4.0               # twee poten 0.6 x 2.3 x 1.5 langs het hele knopje


@pytest.mark.parametrize("gat, t, d", [(k.PERF_GAT_D, k.PERF[2], 5.0), (3.0, o.XL_T, 6.0), (o.MC_GAT, o.MC_T, 7.0)])
def test_klikpaal_past_door_het_gat(gat, t, d):
    # 14-10-2026: klikpaaltjes i.p.v. schroefjes; dicht gedrukt moet het kopje door het gat
    from build123d import Pos
    p = o.klikpaal(0, 0, 0, 4.0, d, gat, t)
    assert p.is_valid and len(p.solids()) == 1
    over = o.klik_over(gat)
    sp = 2 * over + 0.2
    assert sp > 2 * over                                       # spleet groot genoeg om het kopje door te laten
    printje = o.blok(-5, -5, 4.0, 5, 5, 4.0 + t) - Pos(0, 0, 4.0 + t / 2) * o.Cylinder(gat / 2, t + 1)
    assert (p & printje).volume < 0.01                         # de print ligt vrij tussen paaltje en kopje
    kop = o.blok(-gat, -gat, 4.0 + t + 0.1, gat, gat, 4.0 + t + 0.11)     # onderkant van het kopje
    assert (p & kop).bounding_box().size.X == pytest.approx(gat + 2 * over, abs=0.05)   # dwars op de spleet


def test_schuifdop_klemt_de_wand_tussen_vork_en_dop():
    from build123d import Pos
    # 17-10-2026: dop op het staafje, plat in de nagelkuil; raakt de kajuit niet, ook niet 1.3 opzij
    d, s = k.schuifdop(), k.schuifje()
    assert d.is_valid and len(d.solids()) == 1
    assert (d & s).volume < 0.01
    vloer = k.X0 - k.WAND + 1 - k.EE_X
    assert d.bounding_box().max.X == pytest.approx(vloer - k.DOP_SPEL)
    dk = k.deksel()
    for dy in (-1.3, 0.0, 1.3):
        assert (Pos(0, dy, 0) * k.schuifdop_op_plek() & dk).volume < 0.01, dy
