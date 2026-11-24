"""Proefje van de voet van de meenemer (03-11-2026): alleen de schijf onder het
pennetje, tot r 14. Met de kamer voor de flens van de metalen servoschijf, de
4 voorboorgaten Ø 1,6 voor de zelftappers (06-11-2026, was M3x6 bolkop) en de ruimte voor de kop van de
middenschroef. Om te passen: valt de flens erin, pakken de zelftappers in de gaten (Ø 1,6),
en ligt de meenemer op de flens en niet op de kop van de middenschroef?
Zelfde vorm als meenemer() in stuur_slinger.py (er wordt uit gesneden).

    ../../py meenemer_proef.py   # schrijft proef/proef_meenemer_voet.stl

Printligging: bovenkant van de schijf op het bed, de kamer open naar boven.
"""
from pathlib import Path

from build123d import Cylinder, Pos, Rot, export_stl

import stuur_slinger as ss

UIT = Path(__file__).parent / "proef"
STRAAL = 14.0


def proef():
    h = ss.WIEL[0] - ss.MEE_ONDER
    plak = Pos(ss.RONDSEL_X, ss.RONDSEL_Y, ss.MEE_ONDER + h / 2) * Cylinder(STRAAL, h)
    return ss.meenemer() & plak


if __name__ == "__main__":
    UIT.mkdir(exist_ok=True)
    p = Rot(180, 0, 0) * proef()
    bb = p.bounding_box()
    q = Pos(-bb.center().X, -bb.center().Y, -bb.min.Z) * p
    export_stl(q, UIT / "proef_meenemer_voet.stl")
    s = q.bounding_box().size
    print(f"proef_meenemer_voet {s.X:4.0f} x {s.Y:4.0f} x {s.Z:4.1f} mm  {q.volume / 1000:4.1f} cm3  "
          f"geldig: {q.is_valid}  stukken: {len(q.solids())}")
