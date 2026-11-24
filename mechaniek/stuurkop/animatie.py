"""Animatie van de fluistermotor met de tandwielbesturing: sturen, diepte en
kantelen, met de draaiassen erin getekend.

    ../../py animatie.py            # servo, proof of concept (stuur_slinger.py)

schrijft stuur_<variant>_animatie.mp4 (en .gif) en animatie_<variant>_*.png
naast dit bestand. Links de hele motor, rechts ingezoomd op zwenkblok,
motorplaat en kantelarm. De slingerversie begint met het monteren: de
helften van klem en tandwiel komen van opzij om de koker en de as.

De delen worden één keer gebouwd in de middenstand en per beeld verplaatst,
op dezelfde manier als fluistermotor.delen() en stuur_slinger.delen():
- sturen: om de as (z door x=y=0); ook het tandwiel, het rondsel draait 2x
  terug;
- diepte: as en alles eraan schuift door de zwenkbus, het tandwiel niet
  (in het echt: klembout van het tandwiel los, schuiven, vast);
- kantelen: alles behalve de klembeugel om de kantelpen.
"""
import subprocess
import sys
import tempfile
from math import cos, pi, sin
from pathlib import Path

import vtk

import fluistermotor as fm
import stuur_slinger as ss

HIER = Path(__file__).parent
FPS = 20
B, H = 1600, 900

KLEUR = {
    "as": (0.55, 0.55, 0.55), "motor": (0.2, 0.2, 0.22), "schroef": (0.3, 0.3, 0.32),
    "kop": (0.2, 0.2, 0.22), "helmstok": (0.35, 0.35, 0.37),
    "klembeugel": (0.45, 0.42, 0.38), "zwenkbus": (0.95, 0.55, 0.1),
    "motorplaat": (0.25, 0.5, 0.95), "wormmotor": (0.55, 0.75, 1.0),
    "tandwiel": (0.2, 0.8, 0.3), "rondsel": (0.85, 0.85, 0.2),
    "kantelhendel": (0.8, 0.1, 0.15), "dieptekraag": (0.3, 0.3, 0.33),
    "tandwiel_a": (0.2, 0.8, 0.3), "tandwiel_b": (0.1, 0.6, 0.2), "sterknop": (0.25, 0.25, 0.28),
    "klem_a": (0.25, 0.5, 0.95), "klem_b": (0.45, 0.65, 1.0),
    "handwiel": (0.95, 0.35, 0.6), "draadeind": (0.7, 0.7, 0.7),
    "servohuis": (0.18, 0.37, 0.77), "servo": (0.11, 0.12, 0.13), "ubec": (0.17, 0.44, 0.84), "servoschijf": (0.23, 0.23, 0.25), "meenemer": (0.94, 0.6, 0.1), "rondselknop": (0.85, 0.2, 0.5), "rondselbout": (0.7, 0.72, 0.75),
}
# groep bepaalt hoe een deel meebeweegt
GROEP = {"as": "as", "motor": "as", "schroef": "as", "kop": "as", "helmstok": "as",
         "tandwiel": "wiel", "rondsel": "rondsel", "zwenkbus": "bus", "motorplaat": "bus",
         "wormmotor": "bus", "kantelhendel": "bus", "klembeugel": "vast",
         "tandwiel_a": "wiel_a", "tandwiel_b": "wiel_b", "sterknop": "wiel_b", "klem_a": "bus_a", "klem_b": "bus_b", "dieptekraag": "as",
         "handwiel": "rondsel", "draadeind": "rondsel", "servoschijf": "rondsel", "meenemer": "rondsel", "rondselknop": "rondsel", "rondselbout": "rondsel", "servohuis": "bus_a",
         "servo": "bus_a", "ubec": "bus_a"}
UIT_ELKAAR = 70.0                     # mm dat de helften uit elkaar staan bij monteren

VARIANTEN = {
    "slinger": dict(delen=ss.delen, diepte=-60, aandrijving="servo",
                    tanden=(ss.TANDEN_AS, ss.TANDEN_MOTOR), rondsel_x=ss.RONDSEL_X, deelhoek=ss.DEELHOEK,
                    legenda="oranje = koker (draait niet mee)   blauw = klem + plaat (2 helften)   groen = tandwiel (2 helften)"
                            "   geel = rondsel   zwart = servo   rood = kantelhendel"),
}


def polydata(shape) -> vtk.vtkPolyData:
    punten, driehoeken = shape.tessellate(0.3, 0.3)
    p = vtk.vtkPoints()
    for v in punten:
        p.InsertNextPoint(v.X, v.Y, v.Z)
    c = vtk.vtkCellArray()
    for t in driehoeken:
        c.InsertNextCell(3, t)
    pd = vtk.vtkPolyData()
    pd.SetPoints(p)
    pd.SetPolys(c)
    n = vtk.vtkPolyDataNormals()
    n.SetInputData(pd)
    n.SetFeatureAngle(35)
    n.Update()
    return n.GetOutput()


def lijn(p0, p1, kleur, dik=2.5) -> vtk.vtkActor:
    bron = vtk.vtkLineSource()
    bron.SetPoint1(*p0)
    bron.SetPoint2(*p1)
    buis = vtk.vtkTubeFilter()
    buis.SetInputConnection(bron.GetOutputPort())
    buis.SetRadius(dik)
    buis.SetNumberOfSides(12)
    m = vtk.vtkPolyDataMapper()
    m.SetInputConnection(buis.GetOutputPort())
    a = vtk.vtkActor()
    a.SetMapper(m)
    a.GetProperty().SetColor(*kleur)
    return a


def transformaties(v, kantel, sturen, diepte, uit=0.0) -> dict[str, vtk.vtkTransform]:
    kx, kz = fm.KANTEL_AS

    def k() -> vtk.vtkTransform:
        t = vtk.vtkTransform()
        t.PostMultiply()
        t.Translate(-kx, 0, -kz)
        t.RotateY(kantel)
        t.Translate(kx, 0, kz)
        return t

    def met(*stappen) -> vtk.vtkTransform:
        t = vtk.vtkTransform()
        t.PostMultiply()
        for soort, w in stappen:
            if soort == "rz":
                t.RotateZ(w)
            else:
                t.Translate(*w)
        t.Concatenate(k())
        return t

    ta, tm = v["tanden"]
    rx = v["rondsel_x"]
    draai = -sturen * ta / tm
    d = uit * UIT_ELKAAR
    ny = (-sin(v["deelhoek"] * pi / 180) * d, cos(v["deelhoek"] * pi / 180) * d, 0)
    nk = (-sin(ss.KLEMHOEK * pi / 180) * d, cos(ss.KLEMHOEK * pi / 180) * d, 0)
    return {
        "as": met(("rz", sturen), ("t", (0, 0, diepte))),
        "wiel": met(("rz", sturen)),
        "wiel_a": met(("t", ny), ("rz", sturen)),
        "wiel_b": met(("t", tuple(-v for v in ny)), ("rz", sturen)),
        "bus_a": met(("t", nk)),
        "bus_b": met(("t", tuple(-c for c in nk))),
        "rondsel": met(("t", (-rx, 0, 0)), ("rz", draai), ("t", (rx, 0, 0))),
        "bus": k(),
        "vast": vtk.vtkTransform(),
        "kantel": k(),
    }


def verloop(a, b, n):
    return [a + (b - a) * (1 - cos(pi * i / (n - 1))) / 2 for i in range(n)]


def script(v: dict, monteren: bool) -> list[tuple[float, float, float, float, str]]:
    """(kantel, sturen, diepte, uit elkaar, tekst) per beeld."""
    s = []
    n = FPS

    def stuk(vk, nk, vs, ns, vd, nd, sec, tekst, vu=0.0, nu=0.0):
        m = int(sec * n)
        for k, r, d, u in zip(verloop(vk, nk, m), verloop(vs, ns, m), verloop(vd, nd, m), verloop(vu, nu, m)):
            s.append((k, r, d, u, tekst))

    if monteren:
        t = "0. monteren: klem om de koker, tandwiel om de as, met M5-bouten (sterknopblok omhoog)"
        stuk(0, 0, 0, 0, 0, 0, 1, t, 1, 1)
        stuk(0, 0, 0, 0, 0, 0, 2.5, t, 1, 0)
        stuk(0, 0, 0, 0, 0, 0, 0.5, t)
    t = f"1. sturen: {v['aandrijving']} draait rondsel, tandwiel draait de as (rode as)"
    stuk(0, 0, 0, -45, 0, 0, 1.5, t)
    stuk(0, 0, -45, 45, 0, 0, 2.5, t)
    stuk(0, 0, 45, 0, 0, 0, 1.5, t)
    t = "2. diepte: klembout tandwiel los, as schuift door de zwenkbus, bout vast"
    stuk(0, 0, 0, 0, 0, v["diepte"], 1.5, t)
    stuk(0, 0, 0, 0, v["diepte"], 100, 2.5, t)
    stuk(0, 0, 0, 0, 100, 0, 1.5, t)
    t = "3. kantelen: alles boven de kantelpen (paarse as) klapt mee, ook de stuurmotor"
    stuk(0, 72, 0, 0, 0, 0, 3, t)
    stuk(72, 72, 0, 0, 0, 0, 1, t)
    stuk(72, 0, 0, 0, 0, 0, 3, t)
    t = "4. gekanteld sturen kan ook: tandwielen blijven in elkaar"
    stuk(40, 40, 0, 30, 0, 0, 1.5, t)
    return s


def main(variant: str):
    v = VARIANTEN[variant]
    print(f"delen bouwen ({variant})...")
    delen = v["delen"](0, 0, 0)
    actoren = []
    for vorm, naam in delen:
        m = vtk.vtkPolyDataMapper()
        m.SetInputData(polydata(vorm))
        a = vtk.vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(*KLEUR[naam])
        a.GetProperty().SetSpecular(0.3)
        actoren.append((a, GROEP[naam]))

    kx, kz = fm.KANTEL_AS
    assen = [
        (lijn((0, 0, 700), (0, 0, 1000), (0.9, 0.1, 0.1)), "as_lijn"),
        (lijn((kx, -110, kz), (kx, 110, kz), (0.8, 0.1, 0.8)), "kantel"),
        (lijn((v["rondsel_x"], 0, 740), (v["rondsel_x"], 0, 870), (0.95, 0.85, 0.1), 2), "bus"),
    ]

    venster = vtk.vtkRenderWindow()
    venster.SetOffScreenRendering(1)
    venster.SetSize(B, H)
    tekst = vtk.vtkTextActor()
    tekst.GetTextProperty().SetFontSize(26)
    tekst.GetTextProperty().SetColor(0.1, 0.1, 0.1)
    tekst.SetPosition(20, H - 45)
    stand = vtk.vtkTextActor()
    stand.GetTextProperty().SetFontSize(22)
    stand.GetTextProperty().SetColor(0.2, 0.2, 0.2)
    stand.SetPosition(20, 20)
    legenda = vtk.vtkTextActor()
    legenda.SetInput(v["legenda"])
    legenda.GetTextProperty().SetFontSize(18)
    legenda.GetTextProperty().SetColor(0.25, 0.25, 0.25)
    legenda.SetPosition(20, H - 80)

    renderers = []
    for vp, (focus, richting, schaal) in zip(
            ((0, 0, 0.45, 1), (0.45, 0, 1, 1)),
            (((-150, 0, 560), (-0.35, -1, 0.25), 720),
             ((10, 0, 780), (-0.9, -1, 0.7), 175))):
        r = vtk.vtkRenderer()
        r.SetViewport(*vp)
        r.SetBackground(1, 1, 1)
        for a, _ in actoren + assen:
            r.AddActor(a)
        cam = r.GetActiveCamera()
        cam.ParallelProjectionOn()
        cam.SetFocalPoint(*focus)
        cam.SetPosition(*(f + 3000 * d for f, d in zip(focus, richting)))
        cam.SetViewUp(0, 0, 1)
        cam.SetParallelScale(schaal)
        r.ResetCameraClippingRange()
        venster.AddRenderer(r)
        renderers.append(r)
    boven = vtk.vtkRenderer()                     # tekst over de hele breedte
    boven.SetLayer(1)
    boven.InteractiveOff()
    for a in (tekst, legenda, stand):
        boven.AddViewProp(a)
    venster.SetNumberOfLayers(2)
    venster.AddRenderer(boven)
    for r in renderers:
        r.SetUseDepthPeeling(0)

    monteren = variant == "slinger"
    beelden = script(v, monteren)
    with tempfile.TemporaryDirectory() as tmp:
        for i, (k, s, d, u, t) in enumerate(beelden):
            tr = transformaties(v, k, s, d, u)
            for a, g in actoren + assen:
                a.SetUserTransform(tr[{"as_lijn": "wiel"}.get(g, g)])
            tekst.SetInput(t)
            stand.SetInput(f"kantelen {k:5.1f} gr    sturen {s:+5.1f} gr    diepte {d:+5.0f} mm")
            for r in renderers:
                r.ResetCameraClippingRange()
            venster.Render()
            w2i = vtk.vtkWindowToImageFilter()
            w2i.SetInput(venster)
            w2i.Update()
            png = vtk.vtkPNGWriter()
            png.SetFileName(f"{tmp}/b{i:04d}.png")
            png.SetInputConnection(w2i.GetOutputPort())
            png.Write()
        print(f"{len(beelden)} beelden")
        mp4 = HIER / f"stuur_{variant}_animatie.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{tmp}/b%04d.png",
                        "-pix_fmt", "yuv420p", "-vcodec", "libx264", "-crf", "23", str(mp4)], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vf",
                        "fps=10,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse",
                        str(mp4.with_suffix(".gif"))], check=True)
        eerst = 80 if monteren else 0
        for naam, tijd in (("monteren", 20), ("sturen", 40), ("diepte", 170), ("gekanteld", 250)):
            if naam == "monteren" and not monteren:
                continue
            tijd = tijd if naam == "monteren" else tijd + eerst
            subprocess.run(["cp", f"{tmp}/b{tijd:04d}.png", str(HIER / f"animatie_{variant}_{naam}.png")])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "slinger")
