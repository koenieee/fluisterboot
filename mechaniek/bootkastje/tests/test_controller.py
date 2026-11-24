"""Gemeten maten van de motorcontroller (meetblad 13-10-2026), zodat een latere wijziging ze niet stil verschuift."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import onderdelen as o  # noqa: E402


def test_print():
    assert (o.MC_L, o.MC_B, o.MC_H, o.MC_T, o.MC_GAT) == (119.3, 95.3, 28.8, 1.6, 3.0)   # A, B, D, C


def test_gaten_foto():
    # 13-10-2026: foto recht van boven, daarna proefplak gepast; hart op hart
    (g1x, g1y), (g2x, g2y), (g3x, g3y), (g4x, g4y) = o.MC_GATEN
    assert g1y == g2y and g3y == g4y and g2x == g4x
    assert g2x - g1x == pytest.approx(110.4)        # E, relaiskant
    assert g4x - g3x == pytest.approx(97.3)         # F, displaykant
    assert g2y - g4y == pytest.approx(88.4)         # H = I


def test_gaten_tot_de_rand():
    (g1x, _), _, (_, g3y), (_, g4y) = o.MC_GATEN
    assert g1x == pytest.approx(4.5)                                     # 3.0 gatrand tot de klemkant
    assert g3y == g4y == pytest.approx(2.5)                              # proefplak: 1.0 gatrand tot de voorrand


def test_niets_steekt_over_de_rand():
    # 13-10-2026: alle onderdelen zitten op de print, ook het display
    bb = o.motorcontroller().bounding_box()
    assert bb.min.X >= -0.01 and bb.min.Y >= -0.01
    assert bb.max.X <= o.MC_L + 0.01 and bb.max.Y <= o.MC_B + 0.01
