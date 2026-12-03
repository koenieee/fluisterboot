# AGENTS.md — werkafspraken voor AI-agents (en mensen)

Dit project combineert firmware (Rust, ESP32-S3) en geprinte mechaniek (build123d). De
elektronica zit op een zelf gesoldeerde gaatjesprint met draadjes; de bedrading staat in de
README (§1, §7, §8). Lees dit voordat je iets verandert. Een map kan een eigen `AGENTS.md`
hebben met specifieke maten en valkuilen; die gaat voor dit bestand.

## Kaart

| Map | Wat | Begin bij |
|---|---|---|
| `firmware/` | Rust-firmware (ESP-IDF) + host-tests | `firmware/src/main.rs` (overzicht in de moduledoc) |
| `mechaniek/stuurkop/` | klem om de motor, servo, rondsel, tandwiel | `stuur_slinger.py`, `README.md`, `AGENTS.md` |
| `mechaniek/bootkastje/` | behuizing als bootje, met ledbumper | `boot.py`, `README.md` |
| `docs/` | handleiding, instellingen, API-spec, Bluetooth-protocol, modellen | `HANDLEIDING.md`, `INSTELLINGEN.md`, `api/openapi.yaml`, `api/BLE.md`, `MODELLEN.md` |
| `tools/` | `ble_ota.py`: firmware via Bluetooth vanaf de pc | |
| `gereedschap/` | 3D-viewer-export | |

## Taal en stijl

- Alles is **Nederlands**: code-namen, commentaar, docs, commitboodschappen. Houd dat zo.
- Kort en concreet. Zeg in commentaar *waarom*, met de datum als het een keuze of meting is
  (`# gemeten 03-10-2026`, `# 0,3 was te strak, nu 0,6`).
- Een geschatte maat krijgt `MEET DIT`. Een gemeten maat gaat altijd vóór een schatting, een
  STEP van een leverancier of een 3D-scan.

## Commando's

```bash
# firmware (container met espressif/idf-rust; podman of docker)
cd firmware && ./build.sh --test        # host-tests op de pc, snel; draai na elke wijziging
cd firmware && ./build.sh --build-only  # volledige build (eerste keer lang)

# mechaniek (uv haalt vaste versies van build123d e.d.)
./py -m pytest mechaniek/stuurkop/tests mechaniek/bootkastje/tests -q   # snelle tests, ~2 min
cd mechaniek/stuurkop && ../../py stuur_slinger.py              # print/*.stl + step/*.step
cd mechaniek/stuurkop && ../../py stuur_slinger.py --controle   # botsingstest, ~10 min
cd mechaniek/bootkastje && ../../py boot.py                     # print/*.stl, *.3mf, step/

# site voor gh-pages: docs, API, bedienpagina, 3D-viewers, printbestanden, code-docs, firmware
docs/maak_pages.sh /tmp/site                     # --zonder-firmware: geen ESP-build; --firmware PAD.bin: bestaande bin (CI doet dit bij een tag)
```

## Firmware

- **Veiligheid eerst.** Bij opstarten, een watchdog-reset of het wegvallen van een bron:
  gas 0, relais niet onder gas omzetten, servo zonder ruk. Raak `veilige_stand()`,
  `relais_pauze_ms`, de deadman (1 s) en de servobegrenzer niet aan zonder test.
- **Logica zonder ESP-IDF** (bediening, roer, instellingen, leds, metingen, ...) hoort in
  modules die ook in `host-tests/lib.rs` staan, met tests in `mod tests`. Hardware-code
  (`net.rs`, `usb.rs`, drivers) blijft dun.
- **Getallen:** reken duty-cycles in `u32` (een `u16` liep ooit over bij 16 % gas). Test de
  grenzen.
- **Instellingen:** een nieuw veld krijgt een standaardwaarde (`#[serde(default)]`), grenzen in
  `controleer()`, een test, en komt in `docs/INSTELLINGEN.md`, `docs/api/openapi.yaml` en de
  webpagina (`src/web/index.html`). Een oude opslag moet blijven laden.
- **API:** alle routes staan in `api.rs` en gelden voor HTTP én Bluetooth. Een route erbij of
  anders → `docs/api/openapi.yaml` bijwerken.
- **Bluetooth** (`ble.rs`, `ble_kader.rs`, `ble_ota.rs`): elk kenmerk eist een gekoppelde,
  versleutelde verbinding; koppelen alleen in de koppelmodus (knop 3 3 s) met de pincode op het
  scherm. Verbinding weg tijdens het sturen = STOP. Verander je het protocol (UUID's, stukken,
  OTA), werk dan `docs/api/BLE.md`, `src/web/index.html` (`bleTransport`) en `tools/ble_ota.py` mee bij.
- **RAM:** met WiFi, USB-host en NimBLE blijft er ~60 KB intern RAM over. Taak-stacks blijven
  intern (in PSRAM crashen ze bij het schrijven naar flash); houd `SPIRAM_MALLOC_ALWAYSINTERNAL`
  op 4096 (`sdkconfig.ble`). Kijk na een wijziging naar `ram` in de Bluetooth-status.
- **Knoppen, leds, scherm:** gedrag ook in `docs/HANDLEIDING.md` en `src/web/handleiding.html`.
- **Pinnen en kanalen** staan op één plek (`src/kanalen.rs`, `src/main.rs`) en in de README.
- **Ledvolgorde** in `src/leds.rs` hoort bij `led_plekken()` in `mechaniek/bootkastje/boot.py`.
- **Geheimen** (WiFi, AP- en API-wachtwoord) staan alleen in de NVS van de ESP, nooit in de
  firmware of in git: `flstrboot.bin` is openbaar. Fabrieksinstellingen laten ze staan
  (`Instellingen::fabriek`). `firmware/.env` (niet in git) heeft alleen het wachtwoord voor `--ota`.
- **Een nieuwe firmware** keurt zichzelf pas goed als hij ~30 s draait met WiFi of Bluetooth; na 3 starts
  zonder dat gaat hij terug naar het vorige slot (`net::proef_rollback`). USB is in de boot niet
  bereikbaar: een firmware die WiFi én Bluetooth kapotmaakt, krijg je alleen zo terug.

## Mechaniek (build123d)

- **Opbouw per model:** maten als constanten bovenaan (gemeten, met datum), een functie per
  printdeel, `printdelen()` / `delen(stand)` voor de samenstelling, `PRINTLIGGING` per deel.
  `__main__` schrijft `print/` (STL/3MF) en `step/` (STEP per printdeel).
- **Elk printdeel is `is_valid` en één stuk** (`len(p.solids()) == 1`). Snijd gaten pas als
  alles is toegevoegd; bij helften eerst delen, dan boren.
- **Wat al geprint is ligt vast** en heeft een test (boutposities, het servodeksel van klem A,
  het dek). Pas het andere deel aan, niet het geprinte.
- **Botsingstest:** `--controle` doorloopt alle standen (sturen, kantelen, diepte, los) en
  schrijft een vingerafdruk van het model in `print/controle.json`. Verandert de vorm, dan geldt
  de test niet meer: meld dat als je printbestanden levert. Hij duurt ~10 min: draai hem op de
  achtergrond, nooit twee tegelijk. Hij ziet geen paren op de negeerlijst en niets tussen de
  vaste standen.
- **Speling die werkte:** 0,3 mm om gekochte delen, 0,6 mm om het servohuis en -armpje, 0,15 mm
  in overlapnaden, 1 mm rond een stekker. Moeren: ≥ 3 mm wand naar buiten, ≥ 6 mm tot het deelvlak.
- **Printbaar:** platte onderkant, geen tunnels, plafonds plat (bruggen ≤ ~26 mm), letters
  ≥ 3,5 mm hoog en 0,25 mm dikker. PETG, 4–5 wanden. Proefplakken (`--proef`) worden uit het echte
  deel gesneden, zodat de maten exact kloppen.
- **STL/3MF** met gedeelde hoekpunten (`schrijf_stl`/`schrijf_3mf` in `boot.py`): anders meldt de
  slicer open randen.
- **Nieuw onderdeel in de viewer:** kleur, titel, uitleg en groep in de viewer-export, en in de
  sets van `viewer.html`.
- **Koopdelen:** vereenvoudigde modellen in `mechaniek/bootkastje/onderdelen.py`, STEP's in
  `koopdelen/`. Originele STEP's van derden horen in `referentie/` (staat in `.gitignore`): de
  licentie staat verspreiden niet altijd toe. Waar ze vandaan komen staat in
  `mechaniek/bootkastje/README.md`.

## Werkwijze

1. Lees eerst de relevante README en `AGENTS.md`; vraag maten die je niet zeker weet in plaats
   van te gokken. Een verkeerde aanname kost een proefprint.
2. Kleine stappen; draai de snelle tests na elke stap.
3. Commit per afgeronde stap, met de reden en de maat in de boodschap. Alleen je eigen bestanden.
4. Docs bijwerken in dezelfde commit als de code (zie de lijstjes hierboven).
5. Docs beschrijven hoe het **nu** is. Wat vroeger anders was hoort in de commitgeschiedenis,
   niet in README of handleiding; alleen een keuze met een reden (met datum) mag in commentaar.
