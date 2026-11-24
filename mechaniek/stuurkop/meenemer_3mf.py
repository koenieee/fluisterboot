"""Bambu Studio-project van de meenemer met een pauze voor de ingesloten moer
(22-10-2026): P1S, PETG Basic, Textured PEI, lagen van 0,2 (ook de eerste, zodat
de moerkamer op laaggrenzen ligt). De pauze staat vóór de eerste laag die de
kamer dichtmaakt; de printer stopt, moer M6 erin, op 'verder' drukken.

    ../../py meenemer_3mf.py      # schrijft print/meenemer.3mf
"""
import sys
from pathlib import Path
import zipfile

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER.parent / "bootkastje"))
import boot  # noqa: E402  (schrijf_3mf en het P1S/PETG-profiel)
import stuur_slinger as ss  # noqa: E402
from build123d import Align, Cylinder, Pos  # noqa: E402

LAAG = 0.2
# torsie over het zeskant: veel wanden en stevige vulling. De schijf (Ø 47) hangt 15 mm uit boven het
# pennetje: tree-support vanaf het bed (~5 g). Zonder blocker groeide er support door het boutgat de
# moerkamer in (22-10-2026); de blocker over het pennetje houdt kamer en gat leeg.
INSTELLINGEN = {"layer_height": "0.2", "initial_layer_print_height": "0.2", "wall_loops": "5",
                "top_shell_layers": "5", "bottom_shell_layers": "4", "sparse_infill_density": "40%",
                "sparse_infill_pattern": "gyroid", "enable_support": "1", "support_type": "tree(auto)",
                "support_on_build_plate_only": "1", "brim_type": "no_brim"}


def pauze_z() -> float:
    """Bovenkant van de eerste laag boven de moerkamer, in printligging (pennetje op het bed)."""
    boven = ss.PEN_TOP - ss.MOER_HUIS + ss.MOER_KAMER          # 14,2
    return round(boven / LAAG) * LAAG + LAAG


def schrijf(pad: Path):
    m = ss.PRINTLIGGING["meenemer"] * ss.meenemer()
    m = Pos(0, 0, -m.bounding_box().min.Z) * m
    pen = ss.PEN_TOP - ss.WIEL[0]                               # pennetje tot onder de schijf
    blok = Cylinder(ss.PEN_R / 0.866 + 0.3, pen - 0.3, align=(Align.CENTER, Align.CENTER, Align.MIN))
    blok = Pos(m.bounding_box().center().X, m.bounding_box().center().Y, 0) * blok
    boot.schrijf_3mf(pad, [("meenemer", m), ("blocker pennetje", blok, "support_blocker")], INSTELLINGEN)
    z = pauze_z()
    with zipfile.ZipFile(pad, "a", zipfile.ZIP_DEFLATED) as f:
        f.writestr("Metadata/custom_gcode_per_layer.xml",
                   '<?xml version="1.0" encoding="utf-8"?>\n<custom_gcodes_per_layer>\n<plate>\n<plate_info id="1"/>\n'
                   f'<layer top_z="{z:.2f}" type="1" extruder="1" color="" extra="moer M6 erin" gcode="M400 U1"/>\n'
                   '<mode value="SingleExtruder"/>\n</plate>\n</custom_gcodes_per_layer>\n')
    return z


if __name__ == "__main__":
    pad = ss.UIT / "meenemer.3mf"
    z = schrijf(pad)
    print(f"{pad}: pauze vóór de laag op {z:.1f} mm (moerkamer {ss.PEN_TOP - ss.MOER_HUIS:.1f}-"
          f"{ss.PEN_TOP - ss.MOER_HUIS + ss.MOER_KAMER:.1f})")
