"""Haalt de vorm van het zwarte stuk (kantelstuk) uit de 3D-scan van de
gebruiker (KIRI Engine, tweede scan 01-10-2026) en schrijft hem naar scan/.

    ../../py scan_zwart.py <map met de scan>/3DModel.obj

IJkpunten:
- de as (Ø 28,8): cirkelfit over het rechte stuk as boven het zwarte stuk geeft
  richting en schaal; de as wordt z;
- de rode hendel (rode pixels in de textuur): draait de scan om z zodat de
  hendel naar +x wijst, zoals in fluistermotor.py. De vastzetschroef (zilver)
  komt dan vanzelf aan -y uit;
- z zo dat de bovenkant van de ring op ZWENKBUS[1] valt.

Controle met de gemeten maten (scan is ~1 mm per kant te dik door ruis):
ring 42 x 51,5 x 19 in de scan, gemeten 40,2 x 50,2 x 17,5; obstakel 7 boven de
ring, gemeten ~7. fluistermotor.SCAN_KRIMP trekt die 1 mm eraf.

Schrijft:
- scan/zwart_profiel.json: omtrek ring en obstakel (mm, modelassen), hoogtes,
  plek van de schroef en een gladde vorm (twee cirkels) gepast op de ring;
- scan/zwart_scan.stl: uitsnede van de scan in modelassen (voor de viewer).
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from matplotlib.path import Path as MPath
from PIL import Image

HIER = Path(__file__).parent
UIT = HIER / "scan"
AS_R = 28.8 / 2
RING_BOVEN_MODEL = 778.0              # fluistermotor.ZWENKBUS[1]
AS_VENSTER = (1.22, 1.52)             # scan-y van het rechte stuk as boven het zwarte stuk

# afgelezen uit de doorsneden (scan-z na uitlijnen, mm)
RING = (-97.0, -78.0)                 # onder- en bovenkant ring
RING_VLAK = (-93.0, -82.0)            # hier de omtrek nemen (randen zijn wazig)
OBSTAKEL = (-77.0, -71.0)             # obstakel + binnenrand boven de ring
PUNT_Y = -29.5                        # alles verder naar -y is schroef en knop


def kleuren(m, obj):
    img = np.asarray(Image.open(Path(obj).with_suffix(".jpg")).convert("RGB"))
    uv = m.visual.uv
    return img[np.clip(((1 - uv[:, 1]) * (img.shape[0] - 1)).astype(int), 0, img.shape[0] - 1),
               np.clip((uv[:, 0] * (img.shape[1] - 1)).astype(int), 0, img.shape[1] - 1)].astype(int)


def uitlijnen(m, obj):
    """Scan naar mm in modelassen: as = z, rode hendel = +x."""
    v = m.vertices
    sel = v[(v[:, 1] > AS_VENSTER[0]) & (v[:, 1] < AS_VENSTER[1])]
    c = sel.mean(0)
    a = np.linalg.svd(sel - c)[2][0]
    a = a if a[1] > 0 else -a
    e1 = np.cross(a, [1, 0, 0]); e1 /= np.linalg.norm(e1)
    e2 = np.cross(a, e1)
    t = (sel - c) @ a
    stralen = []
    for t0 in np.linspace(t.min() + 0.02, t.max() - 0.02, 10):
        s_ = sel[np.abs(t - t0) < 0.008] - c
        x, y = s_ @ e1, s_ @ e2
        sol = np.linalg.lstsq(np.c_[2 * x, 2 * y, np.ones(len(x))], x**2 + y**2, rcond=None)[0]
        stralen.append(np.sqrt(sol[2] + sol[0]**2 + sol[1]**2))
    s = AS_R / float(np.median(stralen))
    w = (v - c) @ np.vstack([e1, e2, a]).T * s
    kl = kleuren(m, obj)
    rood = (kl[:, 0] > 140) & (kl[:, 1] < 70) & (kl[:, 2] < 80)
    h = np.arctan2(w[rood, 1].mean(), w[rood, 0].mean())
    w = w @ np.array([[np.cos(-h), -np.sin(-h), 0], [np.sin(-h), np.cos(-h), 0], [0, 0, 1]]).T
    r = w[rood]
    print(f"schaal {s:.1f} mm/eenheid; rode hendel op x {r[:,0].mean():.0f}, y {r[:,1].mean():.0f}")
    return w, s


def lussen(m, z):
    """Doorsnede op hoogte z als lijst van gesloten lussen (N x 2)."""
    seg = trimesh.intersections.mesh_plane(m, [0, 0, 1], [0, 0, z])[:, :, :2]
    sleutel = lambda p: (round(p[0], 3), round(p[1], 3))
    buren = {}
    for a, b in seg:
        ka, kb = sleutel(a), sleutel(b)
        if ka != kb:
            buren.setdefault(ka, []).append(kb)
            buren.setdefault(kb, []).append(ka)
    gezien, uit = set(), []
    for start in buren:
        if start in gezien:
            continue
        lus, vorige, nu = [start], None, start
        gezien.add(start)
        while True:
            volgende = [k for k in buren[nu] if k != vorige and k not in gezien]
            if not volgende:
                break
            vorige, nu = nu, volgende[0]
            gezien.add(nu)
            lus.append(nu)
        if len(lus) > 10:
            uit.append(np.array(lus))
    return uit


def omhullende(m, zs, raster=0.25, grens=60, y_min=-1e9):
    """Vereniging van de lussen om de as over meerdere hoogtes, als buitenomtrek
    van een rasterbeeld; y < y_min (schroef, knop) valt weg."""
    n = int(2 * grens / raster)
    g = np.linspace(-grens, grens, n)
    xx, yy = np.meshgrid(g, g)
    pts = np.c_[xx.ravel(), yy.ravel()]
    vol = np.zeros(len(pts), bool)
    for z in zs:
        om = [l for l in lussen(m, z) if MPath(l).contains_point((0, 0))]
        if om:
            vol |= MPath(max(om, key=len)).contains_points(pts)
    vol &= pts[:, 1] >= y_min
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cs = plt.contour(g, g, vol.reshape(n, n).astype(float), levels=[0.5])
    rand = max(cs.allsegs[0], key=len)
    plt.close("all")
    return rand


def dun_uit(p, stap=1.0):
    uit = [p[0]]
    for q in p[1:]:
        if np.hypot(*(q - uit[-1])) >= stap:
            uit.append(q)
    return np.array(uit)


def cirkel(q):
    A = np.c_[2 * q[:, 0], 2 * q[:, 1], np.ones(len(q))]
    s = np.linalg.lstsq(A, (q**2).sum(1), rcond=None)[0]
    return [round(s[0], 2), round(s[1], 2), round(float(np.sqrt(s[2] + s[0]**2 + s[1]**2)), 2)]


def schroef(scan):
    """x en z van de schroefdraad tussen punt en knop (smalste doorsnede daar)."""
    best = None
    for z in np.arange(RING_VLAK[0], RING_VLAK[1], 1.0):
        for l in lussen(scan, z):
            hals = l[(l[:, 1] < PUNT_Y - 1) & (l[:, 1] > PUNT_Y - 6)]
            if len(hals) > 4:
                b = hals[:, 0].max() - hals[:, 0].min()
                if best is None or b < best[0]:
                    best = (b, float(hals[:, 0].mean()), float(z))
    return best


def main(obj):
    m = trimesh.load(obj, force="mesh", process=False)
    w, s = uitlijnen(m, obj)
    scan = trimesh.Trimesh(w, m.faces, process=False)
    ring = dun_uit(omhullende(scan, np.arange(*RING_VLAK, 1.0), y_min=PUNT_Y))
    obst = dun_uit(omhullende(scan, np.arange(OBSTAKEL[0], OBSTAKEL[1], 0.5)))
    hals = schroef(scan)
    knop = min((l[:, 1].max() for z in np.arange(*RING_VLAK, 2.0) for l in lussen(scan, z)
                if l[:, 1].max() < PUNT_Y - 4 and l[:, 1].min() < -40), default=PUNT_Y - 10)
    dz = RING_BOVEN_MODEL - RING[1]
    glad = dict(rond=cirkel(ring[ring[:, 1] > -5]), punt=cirkel(ring[ring[:, 1] < PUNT_Y + 6]))
    data = dict(
        bron=str(obj), schaal_mm_per_eenheid=s,
        ring_onder=RING[0] + dz, ring_boven=RING[1] + dz, obstakel_boven=OBSTAKEL[1] + dz,
        ring=ring.round(2).tolist(), obstakel=obst.round(2).tolist(), glad=glad,
        punt_y=PUNT_Y, schroef_x=round(hals[1], 1) if hals else 0.0,
        schroef_z=round((hals[2] if hals else -88.0) + dz, 1),
        knop_afstand=round(float(PUNT_Y - knop), 1),
    )
    UIT.mkdir(exist_ok=True)
    (UIT / "zwart_profiel.json").write_text(json.dumps(data))
    for naam, p in (("ring", ring), ("obstakel", obst)):
        print(f"{naam}: x {p[:,0].min():.1f}..{p[:,0].max():.1f}  y {p[:,1].min():.1f}..{p[:,1].max():.1f}")
    print(f"glad: {glad}; schroef x {data['schroef_x']}, z {data['schroef_z']}; knop {data['knop_afstand']} mm na de punt")
    hart = w[m.faces].mean(1)
    hou = (np.hypot(hart[:, 0], hart[:, 1]) < 75) & (hart[:, 2] > RING[0] - 60) & (hart[:, 2] < RING[1] + 40)
    stuk = trimesh.Trimesh(np.c_[w[:, :2], w[:, 2] + dz], m.faces[hou], process=False)
    stuk.remove_unreferenced_vertices()
    stuk.export(UIT / "zwart_scan.stl")
    print(f"zwart_scan.stl: {len(stuk.faces)} driehoeken")


if __name__ == "__main__":
    main(Path(sys.argv[1]).expanduser())
