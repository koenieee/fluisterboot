"""Paspoef van klem A en B met zo min mogelijk materiaal: alleen de plak om het
zwart stuk, van onder de dwarsbalk tot 3 mm boven het zwarte stuk (de onderkant
van de massieve koker). Met de onderste M5 door het oor, de verticale M5 in de
dwarsbalk, de bus om de vastzetschroef en de uitsparing voor de houder van de
rode hendel. Zonder servodeksel, kokertje en brug. Zelfde vorm als
klem_a/b in stuur_slinger.py (er wordt uit gesneden).

Met --boven de bovenkant (12-10-2026): van de onderkant van het servodeksel
tot de top van de glijheuvel. De brug met de overlapnaad en de verticale M5,
de glijbus om de as (0,3 speling) en de glijheuvel; zonder servodeksel (A
tot Y_MAX). Om de glijbus op de as te passen.

    ../../py klem_proef.py         # schrijft proef/proef_klem_a/b.stl
    ../../py klem_proef.py --boven # schrijft proef/proef_boven_a/b.stl

Printligging: onderkant op het bed.
"""
import sys
from pathlib import Path

from build123d import Pos, export_stl

import stuur_slinger as ss
from fluistermotor import blok

UIT = Path(__file__).parent / "proef"
Y_MAX = 35.0                          # klem A: de brug naar het servohuis alleen tot hier


def proef():
    k0, k1 = ss.KLEM
    z0, z1 = k0 + ss.BALK[2] - 1, k1 + 3.0
    a, b = ss.klem_helften()
    plak = blok(-200, -200, z0, 200, Y_MAX, z1)
    return a & plak, b & plak


def proef_boven():
    z0 = ss.DEKSEL_Z[0]
    a, b = ss.klem_helften()
    plak = blok(-200, -200, z0, 200, Y_MAX, ss.HEUVEL_TOP + 1)
    return a & plak, b & plak


if __name__ == "__main__":
    UIT.mkdir(exist_ok=True)
    boven = "--boven" in sys.argv
    namen = ("proef_boven_a", "proef_boven_b") if boven else ("proef_klem_a", "proef_klem_b")
    for p, n in zip(proef_boven() if boven else proef(), namen):
        bb = p.bounding_box()
        q = Pos(-bb.center().X, -bb.center().Y, -bb.min.Z) * p
        export_stl(q, UIT / f"{n}.stl")
        s = q.bounding_box().size
        print(f"{n:13s} {s.X:4.0f} x {s.Y:4.0f} x {s.Z:4.0f} mm  {q.volume / 1000:4.0f} cm3  "
              f"geldig: {q.is_valid}  stukken: {len(q.solids())}")
