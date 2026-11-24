# 3D-modellen

Alle mechaniek is code in [build123d](https://github.com/gumyr/build123d) (Python). Het model is
de bron; STL, 3MF en STEP worden eruit gegenereerd en staan voor het gemak in de repo.

| Map | Wat |
|---|---|
| [`mechaniek/stuurkop/`](../mechaniek/stuurkop/) | stuurkop op de trollingmotor: klem, servo, rondsel, tandwiel |
| [`mechaniek/bootkastje/`](../mechaniek/bootkastje/) | besturingskastje als bootje, met ledbumper en koopdeelmodellen |

## Bestandssoorten

| Map | Formaat | Voor |
|---|---|---|
| `print/` | STL, 3MF | direct printen. Al in printligging (plat op het bed). De 3MF's zijn Bambu Studio-projecten met de instellingen per object |
| `step/` | STEP | **aanpassen in je eigen CAD** (FreeCAD, Fusion, Onshape, SolidWorks, ...): elk printdeel als echte vaste vorm, in printligging |
| `mechaniek/bootkastje/koopdelen/` | STEP | vereenvoudigde modellen van de elektronica, om een eigen kastje omheen te ontwerpen |
| `proef/` | STL | proefplakken: een dunne plak uit het echte deel, om de passing te testen voor je het hele deel print |

Maten in mm. In de modellen is z omhoog.

## Opnieuw genereren

Alleen [uv](https://docs.astral.sh/uv/) nodig; `./py` in de hoofdmap haalt de vaste versies uit
[`mechaniek/requirements.txt`](../mechaniek/requirements.txt) (build123d 0.13.0, bd_warehouse 0.4.0).

```bash
./py -m pytest mechaniek/stuurkop/tests mechaniek/bootkastje/tests -q   # ~5 min
cd mechaniek/stuurkop && ../../py stuur_slinger.py          # print/ + step/
cd mechaniek/bootkastje && ../../py boot.py                  # print/ + step/
cd mechaniek/bootkastje && ../../py onderdelen.py            # koopdelen/
```

Met `--controle` draait een botsingstest over alle standen (sturen, kantelen, diepte, dek eraf);
de uitslag staat met een vingerafdruk van het model in `print/controle.json`. De 3D-viewer
(`viewer.html`, met schuifjes) laat zien of die test voor de huidige vorm gedraaid heeft.

---

## Stuurkop (`mechaniek/stuurkop/`)

Een servo draait via een rondsel (26 tanden, module 2) en een tandwiel (30) de as van een
**RTR-Tech BF33** trollingmotor (±75° roer = ±87° servo). Alles om de as is in twee helften
gedeeld, omdat de kop en de motor het erover schuiven verhinderen.

| Printdeel | Wat | Materiaal |
|---|---|---|
| `klem_a`, `klem_b` | ovale klem om het zwarte kantelstuk van de motor, met glijheuvel bovenop; aan A het deksel van het servohuis | PETG/ASA, 5 wanden |
| `tandwiel_a`, `tandwiel_b` | tandwiel 30 in twee helften, klemt met 2× M6 om de as; kraag met de oude sterschroef als hoogteklem | PETG |
| `servohuis` | bak onder het deksel, met de servo en de UBEC; kabel door een PG7-wartel | PETG |
| `meenemer` | op de metalen servoschijf; zeskant pennetje met een ingesloten M6-moer (printpauze) | PETG |
| `rondsel` | 26 tanden met bolle flanken; omgekeerd erop = ontkoppeld | PETG |
| `rondselknop` | sterknop op een M6-bout die het rondsel vastzet | PETG |
| `kap` (optioneel, `FLSTR_KAP=1`) | halve kap over de tandwielen | PETG/ASA |

**Koopdelen:** servo AGFRC B53DHS (25T), FEICHAO 8A UBEC, metalen servoschijf 25T, RVS-bouten
(zie [`BESTELLIJST.md`](BESTELLIJST.md)), strook fietsbinnenband in de klem.

**Montage in het kort:** binnenband in klem A/B, klem om het kantelstuk (M5-bouten, de bestaande
vastzetschroef door de lip); servo + UBEC in het servohuis, huis onder klem A (4× M3x40);
tandwiel-helften om de as op de glijheuvel; meenemer op de servoschijf; rondsel en knop erop.
Midden zetten: motor recht (pijl op het tandwiel naar de V-groef op de klem), servo in het
midden. Details en ontkoppelen: [`mechaniek/stuurkop/README.md`](../mechaniek/stuurkop/README.md).

**Ook bruikbaar voor anderen:**
- `step/fluistermotor.step`: de kop van de BF33 (as Ø 28,8, kantelstuk, beugel, helmstok) met
  benoemde delen. Handig voor wie iets op dezelfde motor wil bouwen.
- `step/stuur_slinger.step`: de hele stuurkop op de motor, met benoemde delen.
- De tandwielen (module 2, 30 : 26, bolle flanken) en de klem-in-twee-helften als voorbeeld.

**Let op:** de kop, de koker en de wangen van de motor zijn deels geschat (`MEET DIT` in
`fluistermotor.py`). Meet je eigen motor na voor je print; begin met de proefplak
(`klem_proef.py`).

---

## Bootkastje (`mechaniek/bootkastje/`)

Een bootje van ~23 × 14 cm dat de motorcontroller, de gaatjesprint, de voedingen en de ESP bevat.

| Printdeel | Wat |
|---|---|
| `romp` | onderste deel, met de motorcontroller op klikpaaltjes, XT60's en de STUUR-stekker in de spiegel, luchtsleuven |
| `dek` | tussenvloer met gaatjesprint, relais en XL4015 op klikpaaltjes; bumper met 17 ledpoortjes; schuift met zwaluwstaarten op de romp |
| `kajuit` | dak met e-paper, knopjes en dongleschacht; schuift van achter op het dek |
| `hoorn` | luchtuitlaat voor de ventilator |
| `klemraam` | drukt het e-paperglas tegen het venster |
| `knopje`, `schuifje`, `schuifdop` | knopjes over de EE04-knoppen en de aan/uit-schuif |
| `slede`, `schachtkap` | slede voor de USB-dongle in de schacht |
| `poortje` | ledpoortje (tweekleurig) |
| `xt60kapje` | klemkapje achter een XT60 |
| `print/teksten/` | opschriften EVERGIVEN, ACCU, MOTOR, STUUR, knopnamen (tweekleurig) |

**Bevestiging zonder schroeven:** klikpaaltjes (gespleten pen met kegelkopje) voor de printplaten,
zwaluwstaarten + klikslot tussen romp, dek en kajuit, een klemraam voor het scherm.

**Ook bruikbaar voor anderen** (`koopdelen/`): vereenvoudigde STEP's van PCA9685 (Adafruit 815),
4-kanaals level shifter, relaismodule, XL4015, motorcontroller 10–55 V 60 A, XIAO ESP32-S3 Plus
en Waveshare 2,66" e-paper. Gaten en printmaten kloppen; onderdelen zijn blokken op de goede plek.

Printinstellingen en de proefplakken: [`mechaniek/bootkastje/README.md`](../mechaniek/bootkastje/README.md).
