# AGENTS.md — mechaniek/stuurkop/

Werkafspraken en valkuilen voor wie (mens of AI) aan het 3D-model van de stuurkop werkt. Hoe je
de delen genereert staat in `README.md`; de algemene afspraken in `../../AGENTS.md`.

## Python

- Draai alles met `../../py` (uv met vaste versies uit `../requirements.txt`: build123d 0.13.0,
  bd_warehouse 0.4.0, trimesh). Systeem-`python3` heeft geen build123d.
- `networkx` zit er niet in, dus `mesh.section(...)` werkt niet. Gebruik
  `trimesh.intersections.mesh_plane` voor doorsneden.

## Exporteren en de botsingstest

- `../../py stuur_slinger.py` schrijft de printdelen naar `print/` (STL) en `step/` (STEP), ~15 s.
  **Hij doet geen botsingstest** en zegt dat met een `LET OP`-regel.
- `../../py stuur_slinger.py --controle` doet de botsingstest (~15 standen × alle paren
  onderdelen, plus de motor los rondgedraaid) en schrijft `step/stuur_slinger.step` en
  `print/controle.json`. Duurt ~10 min: draai hem op de achtergrond.
- `controle.json` bevat een vingerafdruk van de modelbestanden (`stuur_slinger.py`,
  `fluistermotor.py`, `scan/zwart_profiel.json`). Verandert er iets, ook commentaar, dan geldt
  de test niet meer: de terminal en de 3D-viewer melden dan "niet gedraaid voor deze vorm".
  **Meld dat** als je bestanden geeft om te printen zonder dat de controle gedraaid heeft.
- Draai `--controle` na elke vormwijziging, alleen voor de servo die er echt in zit (B53DHS).
- Start geen tweede export terwijl er nog één loopt: ze schrijven naar dezelfde `print/`.
  Python laadt het model bij de start; een wijziging tijdens een run zit er niet in.

## Botsingstest: wat hij NIET ziet

- `botsingen()` slaat paren over die bewust tegen elkaar zitten (`negeer`: as/motor,
  rondsel/tandwiel, meenemer/rondsel, ...). Een overlap tússen die delen vindt hij dus niet. Na
  een wijziging aan zo'n paar: controleer `(a & b).volume` zelf.
- Hij kijkt naar vaste standen. Bij iets wat rond kan draaien (motor los met de hand) een sweep
  doen, zoals onderaan `stuur_slinger.py`.
- Kantelen (0–55°) raakt vooral de wang van de klembeugel; die maat is gemeten (17 mm onder
  klem A, `WANG_BOVEN` in `fluistermotor.py`).
- Bekende melding (22-11-2026): **klem_a × servoschijf 5 mm³** in alle standen. Dat zijn de koppen
  van de vier zelftappers onder de schijfflens die 0,3 mm in het deksel steken. In het echt draait
  de schijf vrij, dus `SCHIJF_Z` of de kophoogte `STIFT[3]` is ~0,3 mis geschat. Oplossen door te
  meten (onderkant schijfflens boven het deksel), niet door het deksel te wijzigen.

## Printdelen controleren

- Elk printdeel moet `is_valid` zijn én uit één stuk bestaan (`len(p.solids()) == 1`). De export
  meldt `LET OP: n losse stukken`. Losse stukken ontstonden al door een brug die net niet tot de
  wand liep, een kraag die niet aan de dop vastzat, en pootjes die door een later gat werden
  losgesneden. **Gaten pas uitsnijden nadat alles is toegevoegd.**
- Na het splitsen in helften (klem, tandwiel) pas boren waar een gat het deelvlak raakt; anders
  geeft OCC een micro-scherf en faalt de validatie (zie `tandwiel_helften`).
- Printligging (`PRINTLIGGING`): kamers met de open kant naar boven, geen plafond over een kamer.
- Speling die werkt: 0,3 mm om gekochte delen, 0,6 mm om het servo-armpje, 0,15 mm in
  overlapnaden, 1 mm om het obstakel.

## Maten en wat vastligt

- Gemeten maten gaan vóór de 3D-scan. De scan stond scheef en was 2 mm te groot; daarom is de
  ring van het zwarte stuk symmetrisch op `OVAAL` (40,2 × 50,2) en zit de vastzetschroef in het
  midden. Zet een datum bij een gemeten maat.
- **Klem A en B zijn geprint (12-10-2026).** Pas de servo aan in het servohuis
  (pakking, randje, wartelhoogte), niet in het deksel: `BOUTEN`, `FLENS_Z`, `SERVO_TOP` en
  `DEKSEL_Z` liggen vast in `tests/test_stuur_slinger.py`. `BAK_X` (en daarmee `BOUTEN`) hangt af
  van `KABEL` en de servomaten.
- `DEKSEL_SERVO = "TK-20MG"` (de servo waarvoor klem A geprint is; de B53DHS zit erin): deksel (`servodeksel_gaten`), `SERVO_TOP`, `FLENS_Z`, `DEKSEL_Z`,
  `BAK_X`/`BOUTEN` komen daaruit. De echte servo: `SERVO_BODEM`, `S_TOP`, `S_FLENS`. Gebruik voor
  de servo zelf `S_TOP`, niet `SERVO_TOP`.
- B53DHS boven de flens 11,6 tegen 11,3 ruimte in het deksel: hij zakt 0,3 (pakking onder de
  flens). `test_servo_past_in_het_geprinte_deksel` bewaakt dat de spline binnen 0,5 mm blijft.
- UBEC (FEICHAO 8A, gemeten 22-11-2026): 66 × 22 × 12 met de pinheaders; ingekort tot 55 lang,
  plat onder de servo in een laag van 17 mm. Moeren M3 bovenin een koker (`MOER_TOP`, test
  `test_m3x40_past_nog`). Alternatief (niet gekozen): UBEC rechtop aan de kabelkant, of buiten het
  servohuis met 6 V door de wartel.
- Open (MEET DIT): kabeltule B53DHS, `SCHIJF_Z`, kop van de middenschroef (`MIDDENSCHROEF`),
  kop Ø van de zelftappers (`STIFT`).

## Gekozen oplossingen en hun alternatief

- **Rondsel vastzetten (22-10-2026):** rondselknop (sterknop om een eigen M6-bout, moer ingesloten
  in het pennetje met een printpauze na de laag op 13,0 mm). Parkeren: rondsel omgekeerd erop.
  Uitwijkroutes: RVS-veerstekker of kogelborgpen Ø 5 dwars door het pennetje. Geen geprinte veer
  voor iets wat vaak los moet (de oude dwarspen met klikje brak af).
- **Servoschijf (03-11-2026):** metalen schijf 25T, vier zelftappers Ø 1,9 van onderaf door de
  flens in voorboorgaten Ø 1,6 in de meenemer; het gatenpatroon 15° naast een hoek van het zeskant
  (`SCHIJF_HOEK`). Afgevallen: M3x6 bolkop (kop raakte de naaf), bouten van bovenaf (vallen in het
  zeskant), M3x8 (liep het pennetje in). Rondsel, tandwiel, klem A/B en servohuis blijven zoals
  geprint.

## 3D-viewer

- `../../py viewer_export.py UITMAP` schrijft `parts.json`, `geo.txt` en `viewer.html`.
- Nieuw onderdeel? Toevoegen in `UITLEG`, `GROEP` en `KLEUR` in `viewer_export.py`, in de set
  `stuurdeel` in `viewer.html`, en in `KLEUR`/`GROEP` van `animatie.py`.

## Firmware

- De firmware (`../../firmware/src/`) stuurt de servo via de PCA9685 op 50 Hz. Na een wijziging
  aan de stuuruitslag: `servo_uitslag_us` in `instellingen.rs`, de README (§6) en
  `docs/INSTELLINGEN.md` meenemen. Tests: `cd ../../firmware && ./build.sh --test`.
