# Bootkastje: de behuizing van de Fluisterboot

Het besturingskastje in de vorm van een bootje (sinds 13-10-2026). Romp met de motorcontroller en
de stekkers in de spiegel; dek met gaatjesprint, relais, XL4015 en een bumper met 17 leds;
kajuit met het e-paper, de knoppen en de dongleschacht; een hoorn als luchtuitlaat. Het dek schuift
naar voren van de romp af, de kajuit naar achter van het dek. Past op een Bambu Lab P1S.
Overzicht van alle modellen: [`docs/MODELLEN.md`](../../docs/MODELLEN.md).

| Map / bestand | Wat |
|---|---|
| `boot.py` | het model: printdelen, proefplakken, 3MF-projecten, viewer-export, botsingstest |
| `motorkastje.py` | bouwstenen: zwaluwstaart, klikslot, dongleschacht met slede, stekkeropeningen |
| `kastje.py` | binnenwerk-indeling (gaatjesprint, relais, XL4015's) en het kajuitdeksel (EE04, e-paper, knoppen, klemraam) |
| `onderdelen.py` | vereenvoudigde modellen van de koopdelen, met hun maten |
| `ledketting.py` | knipmaten van de draadjes tussen de leds |
| `print/` | STL's en 3MF's in printligging; `print/teksten/` de opschriften |
| `step/` | STEP per printdeel |
| `koopdelen/` | STEP's van de koopdelen (uit `onderdelen.py`) |
| `proef/` | proefplakken |
| `referentie/` | originele STEP's van leveranciers (niet in git: zie hieronder) |
| `bambu_p1s_petg.json` | printerprofiel P1S + PETG + Textured PEI, voor de 3MF's |
| `viewer.html` | 3D-viewer met schuifjes (dek en kajuit eraf, kleursets) |
| `tests/` | snelle tests |

## Draaien

Vanuit deze map (`../../py` haalt de vaste versies van build123d e.d. op):

    ../../py boot.py                 # print/ en step/ (~45 s)
    ../../py boot.py UITMAP          # plus de 3D-viewer in UITMAP (bekijken: python3 -m http.server)
    ../../py boot.py --proef [namen] # proefplakken naar proef/
    ../../py boot.py --controle      # botsingstest, schrijft print/controle.json
    ../../py onderdelen.py           # koopdelen/*.step
    ../../py -m pytest tests -q

## Koopdelen (`onderdelen.py`)

Vereenvoudigde modellen: de print plus blokken voor alles wat ruimte inneemt. Genoeg om een kastje
omheen te ontwerpen. Elk model staat met de onderkant van zijn eigen print op z = 0.

| bestand | wat | oorsprong |
|---|---|---|
| `carrier.step` | gaatjesprint/draagprint V9, 113,41 × 55,12 × 3,2, met headers | linksonder |
| `pca9685.step` | Adafruit 815, 62,23 × 25,4 | linksonder, servoheaders langs y = 0 |
| `levelshifter_4ch.step` | 13,2 × 15,75, BSS138 | midden |
| `relais_1ch.step` | relaismodule 50 × 26, JQC-3FF | linksonder |
| `xl4015.step` | XL4015 5A met stroombegrenzer, 61,75 × 26,1 × 16 | linksonder |
| `motorcontroller_60a.step` | motorcontroller 10–55 V 60 A, kale print 121 × 97 × 30 | linksvoor, klemmen aan x = 0 |
| `xiao_esp32s3_plus.step` | 21,14 × 17,78, USB-C aan +x | linksonder |
| `epaper_2in66.step` | Waveshare 2,66": glas, zichtbaar vlak en flex | midden van het glas |

**Gemeten:** PCA9685 en XIAO uit de STEP's van de fabrikant; EE04 uit de KiCad-print van Seeed;
motorcontroller met de schuifmaat (13-10-2026); de draagprint uit EasyEDA. **Geschat (MEET DIT):**
relaismodule, de hoogte van de onderdelen op het EE04, de flexbreedte van het e-paper.

`referentie/` staat niet in git. Wie het model wil draaien met de gedetailleerde EE04 legt daar:

- `ee04_grabcad.step`: "XIAO ePaper Display Board EE04 v2" van GrabCAD (zonder dit bestand
  gebruikt `ee04()` blokken op de KiCad-posities);
- optioneel ter controle: `pca9685_adafruit815.step` uit
  <https://github.com/adafruit/Adafruit_CAD_Parts>, het XIAO-model van Seeed, en de KiCad-print van
  het EE04 (<https://files.seeedstudio.com/wiki/Epaper/EE04/XIAO_ePaper_Display_Board_EE04_V1.2_SCH&PCB.zip>).

## E-paper inbouwen

- Het venster in de kajuit volgt het zichtbare vlak (66,9 × 29,05), met ~0,5 mm extra rondom.
- Het glas (79,0 × 36,7 × 1,0) ligt in een kamer van 79,4 × 37,1 × 1,2 en wordt door het klemraam
  met schuimtape tegen het venster gedrukt.
- De flex gaat onder het glas door naar J2 (24 pins) op het EE04: buigstraal ≥ 2 mm, niet knikken.

## Proefplakken (`--proef`)

Recht uit de echte delen gesneden (maten exact), met weinig filament:

| proef | wat je test |
|---|---|
| `kajuit` | bovenste 13 mm van de kajuit: glas, klemraam, EE04-klemmen, knopjes, schacht |
| `spiegel` | achterwand romp: XT60-kragen, LD16-gat en M3-gaten, teksten |
| `controller` | bodemraam met de vier klikpaaltjes van de motorcontroller |
| `dek` | tussenvloer onder gaatjesprint, relais en XL4015's |
| `leds`, `led` | stuk achterbumper met drie ledgaatjes; één ledgaatje |
| `xt60` | één XT60U-opening met de kraag en de M3-gaten (plus `boot_xt60kapje.stl`) |
| `usbgat` | eind van de dongleschacht met het USB-gat |
| `klik_perf`, `klik_xl`, `klik_mc` | één klikpaaltje (gat Ø 2,2 / Ø 3 / Ø 3): druk de echte print erop |
| `bordje`, `letters` | kuiltjes van het ACCU-bordje en van de letters EVERGIVEN |

## Printen

Alle delen in PETG Basic op een P1S, Textured PEI. Open de **3MF** in Bambu Studio waar die er is:
die bevat het printerprofiel en de instellingen per object.

| Deel | Bestand | Instellingen | Tijd / gewicht (CLI) |
|---|---|---|---|
| dek | `print/boot_dek.3mf` | 4 wanden, 5 top/4 bodem, 15 % gyroid, brim buiten 6 mm, support normal(auto) alleen op de plaat, support blockers in de zwaluwstaartgroeven en het klikslot | 7,2 h / 193 g |
| romp (zwart) | `print/boot_romp.3mf` | zelfde, zonder support | 6,6 h / 185 g |
| kajuit (wit) | `print/boot_kajuit.3mf` | zelfde, zonder support, dak op het bed | 3,6 h / 104 g |
| hoorn | `print/boot_hoorn.3mf` | rechtop, tree(auto) (~4 g support) | |
| kleine delen | `print/boot_*.stl` | plat, zonder support | |
| opschriften | `print/teksten/*.3mf` / `.stl` | tweekleurig: wissel op 0,6 mm (3MF: twee parts voor de AMS; STL: kleurwissel op die laag) | |

PETG droog (65 °C, 6–8 uur), z-hop 0,4, deur dicht.

## Dongle en voeding

De 8BitDo-ontvanger zit in een slede in de dongleschacht, in de USB-A-bus van een korte OTG-kabel
met een haakse USB-C-stekker in de XIAO. In host-modus geeft de XIAO geen 5 V op VBUS: sluit de 5V
van de logica-XL4015 (via een schottkydiode) aan op VBUS, bv. met een Y-OTG-kabel met
voedingsingang.

## Geschiedenis

Het oude losse kastje (met AQMH en buck) en het vierkante motorkastje in drie verdiepingen staan in
de git-geschiedenis (vóór 23-11-2026). `motorkastje.py` en `kastje.py` leveren alleen nog
bouwstenen aan het bootje.
