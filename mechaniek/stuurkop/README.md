# Stuurkop

Een servo draait via een rondsel (26 tanden) en een tandwiel (30) de as van de trollingmotor
(RTR-Tech BF33). Klem A/B klemt om het zwarte kantelstuk van de motor; het tandwiel klemt in twee
helften om de as. Overzicht van alle modellen: [`docs/MODELLEN.md`](../../docs/MODELLEN.md).

| Map / bestand | Wat |
|---|---|
| `stuur_slinger.py` | het model: printdelen, samenstelling `delen(stand)`, botsingstest |
| `fluistermotor.py` | de bestaande motor (kop, as, beugel, kantelstuk) met bewegende delen |
| `print/` | STL's in printligging (+ `meenemer.3mf` met printpauze, `controle.json`) |
| `step/` | STEP per printdeel, `stuur_slinger.step` (samenstelling) en `fluistermotor.step` |
| `proef/` | proefplakken en paspoeven |
| `scan/` | omtrek van het kantelstuk uit een 3D-scan (`zwart_profiel.json`, gebruikt door het model) |
| `tests/` | snelle tests: maten die vastliggen omdat ze al geprint zijn |
| `viewer_export.py` + `viewer.html` | 3D-viewer met schuifjes (sturen, kantelen, diepte) |
| `klem_proef.py`, `meenemer_proef.py`, `pasring.py` | proefjes |
| `meenemer_3mf.py`, `merk_3mf.py` | 3MF's voor Bambu Studio (printpauze, tweekleurig merkteken) |
| `scan_zwart.py`, `animatie.py` | scan inlezen; video van de beweging (vraagt pillow/matplotlib/vtk) |

Draaien vanuit deze map (`../../py` haalt de vaste versies van build123d e.d. op):

| Wat | Commando | Uitvoer |
|---|---|---|
| Printdelen (B53DHS) | `../../py stuur_slinger.py` | `print/`, `step/` (~15 s) |
| Met botsingstest | `../../py stuur_slinger.py --controle` | plus `step/stuur_slinger.step` en `print/controle.json` (~10 min) |
| Met de kap | `FLSTR_KAP=1 ../../py stuur_slinger.py` | plus `kap.stl` |
| Oude servo (TK-20MG) | `FLSTR_SERVO=TK-20MG ../../py stuur_slinger.py` | `print_tk20mg/` |
| Paspoef klem A/B | `../../py klem_proef.py` | `proef/proef_klem_a/b.stl` |
| 3D-viewer | `../../py viewer_export.py UITMAP` | `parts.json`, `geo.txt`, `viewer.html`; bekijken met `python3 -m http.server` |
| Tests | `../../py -m pytest tests -q` | |

**Printen:** PETG (of ASA voor veel zon), 4–5 wanden, 15 % infill. Alle delen liggen al goed
op het bed; klem A/B en het tandwiel zonder support. De meenemer krijgt een printpauze voor de
ingesloten M6-moer (zie hieronder; `print/meenemer.3mf` heeft de pauze erin).

**Servo B53DHS en UBEC (22-11-2026).** De AGFRC B53DHS vervangt de TK-20MG (die liep vast bij snelle slagen, README §6 in de hoofdmap). Klem A met het servodeksel blijft zoals geprint: het deksel en de buitenmaat en boutgaten van de bak worden altijd uit de TK-20MG-maten gemaakt (`DEKSEL_SERVO`). De B53DHS is boven zijn flens 0,3 mm hoger dan de TK-20MG en hangt daarom 0,3 mm lager (de pakking van 1 mm vangt het op); de spline komt 0,3 mm lager uit, dus de servoschijf, meenemer en het rondsel blijven gelijk. Alleen het **servohuis** wordt opnieuw geprint: 22 mm dieper (de servo is 6,5 hoger) met onderin een laag van 17 mm voor de FEICHAO 8A UBEC (gemeten 66 × 22 × 12 met de pinheaders; headers ombuigen of eraf solderen tot **55 lang**, 66 past niet tussen de bouten), plat onder de servo, met 5 mm kabelruimte tussen UBEC en servo. De moeren van de 4× M3x40 zitten bovenin een zeskant koker van onderaf, op dezelfde hoogte als eerst: de M3x40 blijven passen. Door de wartel een kabel met 3 aders (12 V, GND, signaal). Maten uit de maattekening; de kabeltule en de krimpkous van de UBEC zijn MEET DIT. TK-20MG nog als variant: `FLSTR_SERVO=TK-20MG` (naar `poc_tk20mg/`).

**Servo's.** Klem A met het servodeksel is geprint voor de TK-20MG (12-10-2026); deksel, boutgaten en de buitenmaat van het servohuis komen daarom altijd uit de TK-20MG-maten (`DEKSEL_SERVO`). Beide servo's hebben een 25-tands Futaba-as, dus schijf, meenemer, rondsel en tandwiel zijn gelijk. Maten staan in `SERVOS` bovenin `stuur_slinger.py`. 180° over 500–2500 µs, dus `servo_uitslag_us` = 960 geeft ±87° aan de servo (±75° aan het roer).

**Kap.** Halve kap aan de servokant over rondsel, ingrijping en tandwiel. De kant van de sterknop is open (daar moet je bij kunnen), de onderkant ook (water loopt weg). Twee pootjes klikken over gespleten pennen op het servodeksel van klem A; die pennen zitten altijd op klem A, dus de kap kan later zonder nieuwe klem. De dop klikt met een kraag in het gat boven het rondsel. Beide klikken zijn aan twee kanten schuin: met de hand er weer af te trekken (de dop aan het greeplipje), om het rondsel los te trekken. Printen in PETG of ASA (UV), dak op het bed.

**Rondsel vast en los (ontkoppelen), 22-10-2026.** Het rondsel heeft een naaf van 18 mm bovenop en wordt omlaag geklemd door de rondselknop: een geprinte sterknop om een eigen M6-bout (draad 5,7, 28,5 lang met kop, ronde kop Ø 9,3 × 4): de kop verzonken bovenin de knop, een M6-moer in de zeskant uitsparing onderin, daartussen 3 mm filament; moer stevig aandraaien, dan zit de knop geklemd en kan hij niet om de bout draaien. De bout draait in een tweede M6-moer die ingesloten in het pennetje van de meenemer zit: bij het printen (pennetje op het bed, lagen van 0,2) in Bambu Studio een pauze zetten na de laag op 13,0 mm (rechtsklik op het plusje bij die laag in de laagschuif: "Add pause"; `meenemer_3mf.py` schrijft `poc/meenemer.3mf` met de pauze er al in), dan de moer in de zeskant kamer leggen (goed plat, niet uitsteken) en verder printen. De schijf hangt 15 mm uit boven het pennetje: tree-support vanaf het bed (~5 g) met een support blocker over het pennetje, anders groeit er support door het boutgat de moerkamer in (staat zo in `meenemer.3mf`). Rondsel en rondselknop printen zonder support (de knop: support uit laten, anders vult hij de moeruitsparing op het bed). Servo met de metalen schijf 25T (sinds 03-11-2026; schroefjes 06-11-2026): (1) meenemer op de schijf leggen (flens in de kamer) en vier zelftappers Ø 1,9 (13,4 lang met kop) van onderaf door de flens in de voorboorgaten Ø 1,6 draaien; ze tappen zich in de meenemer, niet te hard aandraaien; (2) schijf met meenemer op de servo-as; (3) middenschroef met een dunne schroevendraaier van bovenaf door het pennetje (door de moer, ~33 mm diep). De gaten staan 15° naast een hoek van het zeskant, zodat er overal vlees blijft; bolt het zeskant toch op, zaag de schroefjes dan af tot ~5 mm boven de flens. Ontkoppelen: knop eraf, rondsel eraf, omgekeerd terug (naaf onder; draai tot de sleuf over de nok valt), knop weer vast. De tanden staan dan 18 mm hoger, boven het tandwiel, en de motor draait vrij met de hand; er ligt niets los. Terug: servo in het midden, motor recht (pijl op het tandwiel naar de V-groef), rondsel met de tanden onder erop, knop vast. De dop over de kap past niet meer en is weg. Vroeger: een geprinte dwarspen met een klikje (brak af).

**Midden.** Er is geen slipkoppeling meer (04-10-2026): het rondsel zit op het zeskant van de meenemer en past door de nok maar op één manier. Bovenop de kraag van het tandwiel staat een pijl op de naad (A en B elk de helft), met de punt naar de helmstokkant; zet het tandwiel daarmee recht op de as. Staat de motor recht, dan wijst de pijl naar de V-groef op de kop van de brug van de klem. Kalibreren: motor recht, in de firmware het midden van de servo afstellen.

**Sturen.** ±75° roer = ±87° servo (tandwiel 30, rondsel 26). In de firmware: `servo_uitslag_us` 960 (afstellen op de boot). Tot 12-10-2026 was het ±60° (760); de botsingstest is voor ±75° niet gedraaid, op de werkbank gezien dat het vrij is.

**Glijheuvel.** Het tandwiel glijdt op een halve ring met afgeronde randen bovenop klem A en klem B (uit één stuk met de klem, geen losse delen). Naar de naad tussen A en B loopt hij geleidelijk af tot de klem, zodat daar niets kan haken; het hoogste punt ligt midden op elke helft. Wat (marine)vet ertussen. De tanden hebben 0,3 mm extra speling.
