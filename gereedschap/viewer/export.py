"""Exporteert build123d-delen voor een 3D-viewer in de browser (three.js, werkt op de telefoon).

    from export import exporteer
    exporteer([(shape, "klem_a", "#3f7ee8", "Klem A", "Uitleg...", "print"), ...],
              "/pad/naar/scratchpad/viewer", titel="Naam", sub="Eén zin")

Schrijft in de uitmap: geo.txt (base64 van alle driehoeken, zodat elke statische host
het serveert), parts.json en een kopie van viewer.html (de algemene viewer; een model
met schuifjes kopieert daarna zijn eigen viewer.html). Bekijken: python3 -m http.server in de uitmap.

Elk deel: (shape, naam, kleur, titel, uitleg, soort). soort is vrij (bv. print,
koop, origineel) en komt als label in de lijst. Model is z-omhoog (build123d).
"""
import base64
import json
import shutil
import struct
from pathlib import Path

HIER = Path(__file__).parent


def exporteer(delen, uitmap, titel="Model", sub="", fijn=0.4, fijn_klein=0.15):
    uit = Path(uitmap)
    uit.mkdir(parents=True, exist_ok=True)
    data = bytearray()
    lijst = []
    for shape, naam, kleur, t, uitleg, soort in delen:
        bb = shape.bounding_box()
        tol = fijn_klein if max(bb.size.X, bb.size.Y, bb.size.Z) < 100 else fijn
        punten, driehoeken = shape.tessellate(tol, 0.25)
        pos = [c for v in punten for c in (v.X, v.Y, v.Z)]
        idx = [i for d in driehoeken for i in d]
        p0 = len(data)
        data += struct.pack(f"<{len(pos)}f", *pos)
        i0 = len(data)
        data += struct.pack(f"<{len(idx)}I", *idx)
        lijst.append(dict(naam=naam, titel=t, uitleg=uitleg, soort=soort, kleur=kleur,
                          pos=[p0, len(pos)], idx=[i0, len(idx)],
                          maat=[round(bb.size.X, 1), round(bb.size.Y, 1), round(bb.size.Z, 1)],
                          midden=[round(bb.center().X, 1), round(bb.center().Y, 1), round(bb.center().Z, 1)]))
    (uit / "geo.txt").write_text(base64.b64encode(bytes(data)).decode())
    (uit / "parts.json").write_text(json.dumps(dict(titel=titel, sub=sub, delen=lijst), ensure_ascii=False))
    shutil.copy(HIER / "viewer.html", uit / "viewer.html")
    print(f"{len(lijst)} delen, {len(data) / 1e6:.1f} MB geometrie -> {uit}")
    return uit
