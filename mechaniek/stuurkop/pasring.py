"""Pasringen om de vorm van het zwarte stuk te testen voordat je de klem print.
Elk 3 mm hoog, in twee helften (gedeeld door y = 0, net als de klem), zodat ze
om de as passen.

    ../../py pasring.py

De vorm is de gladde ring uit fluistermotor.glad_vlak(): twee cirkels met rechte
raaklijnen, gepast op de 3D-scan (ronde kant Ø 40,1 om de as, punt R 12).

- pasring_glad_<speling>_a/b: reeks van ruim naar krap (speling in mm, negatief
  = kleiner dan de gemeten vorm). Het aantal inkepingen aan de buitenkant is het
  nummer in de reeks (1 = ruimst). Kijk welke net past: die speling gaat in de klem.
- pasring_klem_a/b: de speling van de klem zelf (stuur_slinger.BAND, ruimte voor rubber).
"""
from pathlib import Path

from build123d import Pos, export_stl

import fluistermotor as fm
import stuur_slinger as ss
from fluistermotor import blok

HIER = Path(__file__).parent
HOOG, WAND = 3.0, 2.4
REEKS = (0.5, 0.0, -0.5, -1.0, -1.5)


def ring(speling, inkepingen=0):
    dx, dy, _ = fm.OVAAL
    r = fm.ovaal(dx, dy, 0, HOOG, speling + WAND) - fm.ovaal(dx, dy, -1, HOOG + 1, speling)
    x1, y1, r1 = fm.GLAD["rond"]
    for i in range(inkepingen):                           # op de ronde kant, naar +y
        r -= Pos(x1 - 6 + i * 4, y1 + r1 + speling + WAND, HOOG / 2) * blok(-1, -1.2, -2, 1, 1.2, 2)
    return r


if __name__ == "__main__":
    for oud in (HIER / "proef").glob("pasring_*.stl"):
        oud.unlink()
    for nr, speling in enumerate(REEKS, 1):
        r = ring(speling, nr)
        for kant, letter in ((1, "a"), (-1, "b")):
            export_stl(ss.helft(r, kant), HIER / "proef" / f"pasring_{nr}_{speling:+.1f}_{letter}.stl")
        b = r.bounding_box()
        print(f"pasring {nr} (speling {speling:+.1f}): binnen ~{40.1 + 2 * speling:.1f} breed, buiten "
              f"{b.size.X:.1f} x {b.size.Y:.1f}, geldig {r.is_valid}")
    r = ring(ss.BAND)
    for kant, letter in ((1, "a"), (-1, "b")):
        export_stl(ss.helft(r, kant), HIER / "proef" / f"pasring_klem_{letter}.stl")
    print(f"pasring_klem: speling {ss.BAND}")
