"""Bambu Studio-project in twee kleuren (27-10-2026): tandwiel A, tandwiel B en het rondsel op één
plaat, het lijf in filament 1 (rood) en de verhoogde pijl met RICHTING / BOOT in filament 2 (geel).
P1S, PETG Basic, Textured PEI (profiel uit boot.py); de kleuren kies je in Bambu bij de AMS-sloten.

    ../../py merk_3mf.py      # schrijft print/tandwielen_kleur.3mf
"""
import sys
from pathlib import Path

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER.parent / "bootkastje"))
import boot  # noqa: E402  (schrijf_3mf en het P1S/PETG-profiel)
import stuur_slinger as ss  # noqa: E402
from build123d import Pos  # noqa: E402

LIJF, MERK = "#C12E1F", "#F4D000"     # rood tandwiel, gele letters (klem en servohuis geel)
TUSSEN = 8.0                          # ruimte tussen de delen op de plaat
# tanden: stevige wanden en vulling. Geen support: de delen liggen plat, de letters staan bovenop
INSTELLINGEN = {"wall_loops": "4", "top_shell_layers": "5", "bottom_shell_layers": "4",
                "sparse_infill_density": "40%", "sparse_infill_pattern": "gyroid", "enable_support": "0",
                "brim_type": "no_brim", "enable_prime_tower": "1",
                "filament_colour": [LIJF, MERK, "#D6001C", "#FF671F"]}


def delen():
    """(naam, lijf, merk) in printligging, naast elkaar op de plaat."""
    ta, tb = ss.tandwiel_helften()
    mt = ss.merk_tandwiel()
    uit, x = [], 0.0
    for naam, deel, merk in (("tandwiel_a", ta, mt), ("tandwiel_b", tb, mt), ("rondsel", ss.rondsel(), ss.merk_rondsel())):
        ligging = ss.PRINTLIGGING[naam]
        d, m = ligging * deel, ligging * merk
        bb = d.bounding_box()
        zet = Pos(x - bb.min.X, -bb.center().Y, -bb.min.Z)
        x += bb.size.X + TUSSEN
        uit.append((naam, zet * (d - m), zet * (d & m)))
    return uit


def schrijf(pad: Path):
    parts, fil = [], []
    for naam, lijf, merk in delen():
        for p, wat, f in ((lijf, "", 1), (merk, " letters", 2)):
            assert p.is_valid and len(p.solids()) >= 1, naam + wat
            parts.append((naam + wat, p))
            fil.append(f)
    boot.schrijf_3mf(pad, parts, INSTELLINGEN, fil)
    return parts


if __name__ == "__main__":
    pad = ss.UIT / "tandwielen_kleur.3mf"
    for naam, p in schrijf(pad):
        print(f"{naam:20s} {p.volume / 1000:6.1f} cm3  {len(p.solids())} stuk(ken)")
    print(pad)
