# Fluisterboot

Stuur je trollingmotor met een gamepad of je telefoon. Een ESP32-S3 (Rust) regelt gas, richting
en een servo die met tandwielen de kop van de motor draait, in een geprint bootje met e-paper,
knoppen en een ledbumper.

Dit is een momentopname van een hobbyproject; documentatie en code zijn in het Nederlands.
STEP's van derden (GrabCAD, fabrikanten) staan niet in deze repo.

**Site: [koenieee.github.io/fluisterboot](https://koenieee.github.io/fluisterboot/)**: bedienen, handleiding en de 3D-modellen in de browser.

| Ik wil… | Hier |
|---|---|
| varen en de knoppen leren | [Handleiding](docs/HANDLEIDING.md) |
| de boot bedienen met de telefoon (Bluetooth) | [Bedienpagina](https://koenieee.github.io/fluisterboot/bedien.html) (Chrome, Edge, Samsung Internet) |
| gas, roer, servo, WiFi of profielen instellen | [Instellingen](docs/INSTELLINGEN.md) |
| de 3D-modellen bekijken of printen | [3D-viewers en printbestanden](https://koenieee.github.io/fluisterboot/3d.html), [uitleg per deel](docs/MODELLEN.md) |
| de onderdelen kopen | [Bestellijst](docs/BESTELLIJST.md) |
| de firmware bijwerken | [Nieuwste release](https://github.com/koenieee/fluisterboot/releases/latest), of via de bedienpagina ([handleiding §12](docs/HANDLEIDING.md#12-firmware-bijwerken)) |
| de firmware zelf bouwen | [Firmware](firmware/README.md), kort: `firmware/build.sh --test` en `firmware/build.sh -b` |
| een eigen app maken | [API (OpenAPI)](docs/api/openapi.yaml), [Bluetooth-protocol](docs/api/BLE.md) |
| weten hoe het in elkaar zit | dit document hieronder: pinnen, bedrading, PWM, USB-host, servo, leds |

Code: MIT. 3D-modellen: CC BY-SA 4.0 (zie [Licentie](#licentie)).

---

## Techniek

Besturing voor een elektrische buitenboordmotor (trollingmotor) met een USB-gamepad of de
telefoon. Een **Seeed XIAO ESP32-S3 Plus** op een **XIAO ePaper Display Board EE04** stuurt via
een **PCA9685** het gas (potmeter-emulatie naar de motorcontroller), een richtingsrelais en een
servo die met tandwielen de kop van de motor draait. Erbij: een e-paperscherm, een ledbumper
met 17 leds, accu- en stroommeting, een webpagina met API, bediening via Bluetooth en
firmware-updates via WiFi of Bluetooth.

```
firmware/            Rust-firmware (ESP-IDF) voor de XIAO ESP32-S3, §5
  src/               de modules; src/web/ de webpagina en handleiding op de ESP
  host-tests/        unit tests van dezelfde modules, op de pc
  build.sh           bouwen, flashen, OTA, tests (in een container)
mechaniek/           3D-modellen in build123d (Python), zie docs/MODELLEN.md
  stuurkop/          klem om de motor, servo, rondsel en tandwiel
  bootkastje/        behuizing in de vorm van een bootje, met ledbumper
  requirements.txt   vaste versies; ./py draait alles met uv
docs/
  HANDLEIDING.md     varen, knoppen, scherm, leds, WiFi, webpagina, problemen
  INSTELLINGEN.md    alle instellingen en hoe ze samenwerken
  MODELLEN.md        alle 3D-modellen: printdelen, koopdelen, STEP's, montage
  BESTELLIJST.md     koopdelen
  api/openapi.yaml   API-spec (OpenAPI 3.1)
  maak_pages.sh      bouwt de site (gh-pages): alle docs, API, bedienpagina, 3D-viewers, code-docs, firmware
  api/BLE.md         het Bluetooth-protocol, voor een app
  BLUETOOTH.md       ontwerp van Bluetooth, wachtwoorden in de NVS en OTA via Bluetooth
tools/ble_ota.py     firmware via Bluetooth vanaf de pc
gereedschap/         3D-viewer-export
AGENTS.md            werkafspraken voor AI-agents (en mensen)
```

**Status:** firmware, scherm, WiFi, Bluetooth, webpagina, API, OTA (WiFi en
Bluetooth), leds en metingen werken; relais, gas en servo (B53DHS) zitten in de boot. De
elektronica zit op een zelf gesoldeerde gaatjesprint met draadjes; er is geen printplaat.

---

## 1. Pinnen

### Wat het EE04 zelf bezet

Uit het schema van het EE04 (blad 5; [wiki](https://wiki.seeedstudio.com/epaper_ee04/)).

| XIAO-pin | GPIO | Functie op het EE04 |
|---|---|---|
| D0 | 1 | BAT_ADC |
| D1 / D2 / D4 | 2 / 3 / 5 | KEY0 / KEY1 / KEY2 (10k pull-up + 100 nF) |
| D3 | 4 | EPD_BUSY |
| D5 | 6 | ADC_EN |
| D6 | 43 | PWR_EN |
| D7 / D8 / D10 | 44 / 7 / 9 | e-paper SPI: CS / CLK / MOSI |
| — | 38 / 10 | EPD_RES / EPD_DC |
| — | 19 / 20 | USB D− / D+ |

**Vrij en in gebruik:**

| GPIO | Waar | Gebruik |
|---|---|---|
| 41 | J4 pin 1 (via R9, 0 Ω) | I²C **SDA** |
| 42 | J4 pin 2 (via R10, 0 Ω) | I²C **SCL** |
| 8 (D9) | XIAO pin 10, niet doorverbonden op het EE04 | data ledbumper (los draadje) |

J4 is een niet-bestukte footprint van 2 × 2,54 mm; soldeer er een pin-header in. GPIO41/42 zijn
geen strapping-pinnen en hun JTAG-functie staat standaard uit.

### ESP naar de gaatjesprint en de leds: 5 draden

| EE04 | Signaal | Naar |
|---|---|---|
| GPIO41 | `SDA_3V3` | level shifter (LV) → PCA9685 en ADS1115 aan de 5V-kant |
| GPIO42 | `SCL_3V3` | idem |
| GPIO8 (XIAO pin 10) | leddata | rechtstreeks naar DIN van led 0, niet via de level shifter (§7) |
| 3V3 | `+3V3` | referentie LV-kant van de level shifter |
| GND | `GND` | gemeenschappelijke massa |

**Geen 5V van de ESP naar de gaatjesprint.** De 5V op het EE04 is de VBUS van de USB-C. De
gaatjesprint krijgt een eigen 5V (XL4015, logica); alleen GND wordt gedeeld.

### PCA9685-kanalen

| Kanaal | Signaal |
|---|---|
| 11 | `SERVO` → roerservo (puls, 50 Hz) |
| 12 | `SPEED_PWM` → RC-filter → potmeteringang van de motorcontroller |
| 14 | `RELAIS` → relaismodule (actief-laag) |

Op de gaatjesprint zit de PCA ondersteboven (groene klem omlaag): pin *n*, geteld vanaf 0 aan de
kant waar je kijkt, is kanaal 15 − *n*. Kanalen veranderen is één regel in `firmware/src/kanalen.rs`.

**Relais → motorcontroller** (op de aansluiting voor de richtingsschakelaar, kabel zwart/rood/geel): **geel
op COM**, **rood op NC** (vooruit), **zwart op NO** (achteruit). Zonder voeding of na een storing
staat de controller dus op vooruit. Stoppen gaat met gas 0; de firmware wisselt de richting alleen
bij gas 0, met `relais_pauze_ms` ervoor en erna.

**Bekend:** de PCA-uitgangen staan na een reset laag, dus het actief-lage relais trekt aan tot de
firmware draait (een fractie van een seconde; het gas staat dan op 0).

---

## 2. PWM, gasfilter en I²C

**De PCA9685 heeft één frequentie voor alle 16 kanalen**, en die staat voor de servo op 50 Hz.
Het gas wordt met een RC-filter van **2k2 / 100 µF** een gelijkspanning: τ 0,22 s, rimpel
~0,14 V, het gas reageert in ~0,5 s. (10k / 100 µF geeft minder rimpel maar reageert pas na 2–3 s.)

**I²C:** op J4 zit 300 pF naar GND (C64/C65 op het EE04, rest van een NFC-filter). Daarom zit er
**2k2 naar 3V3 op SDA_3V3 en SCL_3V3** (stijgtijd ~0,5 µs; met alleen de 10k van de level shifter
~3 µs). De bus draait op 50 kHz voor extra marge.

---

## 3. USB-host en controllers

De USB-C van de XIAO is de ingebouwde USB van de ESP32-S3 en draait als host.

- **HID-gamepads** (D-input): de indeling komt uit de report descriptor. Een onbekende
  controller zet zijn descriptor in `/api/log`.
- **X-input** (Xbox 360-protocol, klasse 0xFF/0x5D/0x01): eigen kleine driver in
  `usb.rs`/`gamepad.rs`, inclusief het LED-commando (zonder stuurt de 8BitDo-dongle niets).
  Knopnummers en assen zijn gelijk aan D-input, dus profielen werken in beide modi.
- **8BitDo Ultimate 2.4G**: de dongle meldt zich eerst ~3 s als Switch Pro en valt dan terug op
  X-input. De eerste 200 ms na verbinden tellen niet mee (sticks in de uiterste stand).
- Niet ondersteund: Xbox One/Series (GIP) en Bluetooth (de S3 heeft alleen BLE, 8BitDo gebruikt
  Bluetooth Classic).
- **Voeding:** in host-modus geeft de ESP geen 5V op VBUS. Gebruik een OTG-Y-kabel met
  voedingsingang uit de 5V-rail, of een hub met eigen voeding (vanaf ESP-IDF 5.4).
- **Dongle en WiFi** zenden allebei op 2,4 GHz: houd de dongle uit de buurt van de antenne.
  Tijdens een OTA zet de firmware de USB-poort uit.
- Controleren op de pc: `lsusb -v -d <vid:pid>` moet `bInterfaceClass 3` (HID) of `255/93/1`
  (X-input) tonen.

### Flashen als de USB in host-modus staat

Na het opstarten blijft de USB-C eerst 5 s een seriële poort. Hangt er een pc aan (die stuurt
SOF-pakketten), dan blijft dat zo; anders wordt hij host.

| Situatie | Wat te doen |
|---|---|
| Normaal | `firmware/build.sh` met de USB-C aan de pc, `./build.sh --ota` via WiFi of `./build.sh --ble-ota` via Bluetooth |
| Host draait al | kabel naar de pc en **RESET**, of **KEY0** vasthouden bij het opstarten |
| Firmware hangt | **BOOT** vasthouden en **RESET** drukken: de ROM-bootloader komt altijd op USB |

---

## 4. E-paperscherm

Standaard een **Waveshare 2,66" zwart-wit** (SSD1680, 152 × 296, 24-pins FPC; jumper op 24),
met een eigen LUT voor snel gedeeltelijk verversen (~0,5 s). Alternatieven met een bouwvlag:
Seeeds 2,9" zwart-wit (`--zwartwit`) en vierkleuren (`--vierkleur`, JD79667, ~25 s per verversing).
Het scherm draait in een eigen thread en houdt de besturing nooit op. Volledig verversen alleen
als het beeld 10 s stilstaat.

---

## 5. Firmware

```
firmware/src/
  main.rs         opstarten, I²C, veilige stand, KEY0-check; start netwerk, USB en besturing
  besturing.rs    besturingslus (20 ms) met watchdog; kiest de bron: controller, WiFi, Bluetooth of niets
  rij.rs          alle meldingen per ronde in één keer verwerken
  bediening.rs    gasstappen, relaispauze, roercurves
  roer.rs         roerstand en servobegrenzer (slag, optrekken, rust)
  instellingen.rs instellingen en profielen in NVS (JSON)
  net.rs          WiFi (thuisnetwerk of eigen access point), webpagina, API, OTA
  web/            webpagina en handleiding, ingebakken in de firmware
  pca9685.rs      driver: frequentie, duty en servopuls per kanaal
  kanalen.rs      kanaaltoewijzing en veilige_stand()
  ads1115.rs      driver ADC (spanning, stroom, temperatuur)
  metingen.rs     omrekenen, laadtoestand en vaartijd
  meetlog.rs      10× per s meetwaarden (10 min) voor /api/meetlog
  api.rs          alle API-routes, zonder transport: dezelfde voor HTTP en Bluetooth
  ble.rs          Bluetooth: GATT-dienst, koppelen met pincode, OTA (feature ble)
  ble_kader.rs    Bluetooth-berichten in stukken, besturen, bevestigen van geavanceerde instellingen
  ble_ota.rs      firmware via Bluetooth: vensters, gaten, sha256
  stack.rs        stackgebruik per taak, voor /api/status
  logboek.rs      laatste 150 logregels voor /api/log
  lusduur.rs      duur van de besturingslus per deel, voor /api/status
  leds.rs         ledbumper (WS2812, RMT)
  usb.rs          USB-host-stack (feature usb-host)
  gamepad.rs      HID- en X-input-rapporten uitlezen
  scherm.rs       e-paperweergave met QR-code; epaper.rs, ssd1680.rs, jd79667.rs: drivers
  knoppen.rs      KEY0–KEY2 op het EE04
  koppeling.rs    tekst van de QR-code (WiFi of URL)
firmware/host-tests/  dezelfde modules zonder ESP-IDF, op de pc
```

Bij het opstarten zet de firmware eerst alles veilig: relais uit, gas 0, servo zonder puls.

### Bouwen en flashen

Geen lokale Xtensa-toolchain nodig: `build.sh` bouwt in de container
`docker.io/espressif/idf-rust:all_latest` (podman of docker); `espflash` op de host flasht.

```bash
cd firmware
cp .env.example .env          # alleen voor --ota: API-wachtwoord en adres van de boot
./build.sh                    # bouwen + via USB flashen + monitor
./build.sh --ota              # bouwen + via WiFi naar $FLSTR_HOST
./build.sh --ble-ota MAC      # bouwen + via Bluetooth (pc eerst gekoppeld, zie tools/ble_ota.py)
./build.sh --geen-ble         # zonder Bluetooth (standaard staat Bluetooth aan)
./build.sh --test             # unit tests op de pc
./build.sh --help             # alle vlaggen
```

De eerste keer moet via USB. WiFi-netwerk en wachtwoorden staan niet in de firmware maar in de
NVS van de ESP: koppel daarna via Bluetooth (knop 3 3 s, pincode op het scherm) en vul ze in op
de bedienpagina. Zo bevat `flstrboot.bin` geen geheimen. Alle vlaggen en `.env`-variabelen:
[`docs/INSTELLINGEN.md`](docs/INSTELLINGEN.md) §1.

**Unit tests** staan in de modules zelf (`mod tests`) en draaien via `host-tests/`: gasstappen,
relaispauze, roercurves en servobegrenzer, instellingen en profielen, HID-descriptors, knoppen,
QR-code, leds, metingen en accu.

### Watchdog en OTA

- De besturingslus hangt aan de task-watchdog: 2 s geen ronde = herstart, en `veilige_stand()`.
- `partitions.csv`: twee app-slots van 4 MB (image ~1,8 MB). Een nieuwe image keurt zichzelf pas
  goed als hij ~30 s draait met WiFi of Bluetooth. Start hij 3 keer zonder dat te halen (crash, watchdog),
  dan zet de firmware zelf het vorige slot terug (`net::proef_rollback`). Want op de boot staat de bootloader van espflash (zonder rollback; USB kan in de boot niet). `build.sh` geeft bij flashen via USB wel die van ESP-IDF mee, maar de rollback in de app werkt met beide.

### Webpagina en API

- `http://flstrboot.local/`: status, besturen via WiFi, instellingen, profielen, logboek,
  firmware uploaden. Op het eigen access point: `http://192.168.71.1/`.
- `http://flstrboot.local/handleiding`: handleiding voor op het water (werkt zonder internet).
- API: [`docs/api/openapi.yaml`](docs/api/openapi.yaml). Alles wat iets verandert vraagt de
  header `X-Password` (`api_wachtwoord`); `POST /api/stop` mag altijd.
- **Bluetooth:** dezelfde API via een eigen GATT-dienst; een gekoppelde telefoon hoeft geen
  wachtwoord. De bedienpagina (`firmware/src/web/index.html`, via https van de site) kiest zelf:
  op http `fetch`, op https Web Bluetooth. Protocol voor een eigen app: [`docs/api/BLE.md`](docs/api/BLE.md).

```bash
curl http://flstrboot.local/api/status
curl -H "X-Password: $FLSTR_OTA_PASSWORD" -d '{"stap":1,"roer":0}' http://flstrboot.local/api/besturen
```

Instellingen, profielen, knoppen en leds: [`docs/INSTELLINGEN.md`](docs/INSTELLINGEN.md).

---

## 6. Servo en stuurkop

Het roer wordt gedraaid door een **AGFRC B53DHS** (19 kg·cm bij 6 V, 25T-as) op het rondsel van
de stuurkop (`mechaniek/stuurkop/`). Overbrenging tandwiel 30 : rondsel 26, dus ±75° roer = ±87° servo
(`servo_uitslag_us` 960). De servo meldt zijn stand niet; de stand is wat hij gestuurd krijgt.

**Voeding: UBEC in het servohuis.** Een FEICHAO 8A UBEC (7–25,5 V in, 6 V uit) ligt plat onder de
servo. Door de wartel gaat een kabel met 3 aders: accu-12 V (achter een zekering van 5 A), GND en
het signaal van PCA-kanaal 11. De GND van de servo is via de UBEC-min en de accu-min ook de GND
van de PCA.

**Snelheid.** `servo_slag_ms` staat op 2000 ms per hele slag. De B53DHS kan sneller: verlaag in stappen naar ~1000 met een duurtest op de boot.

---

## 7. Ledbumper

17 losse **WS2812D-F5** (5 mm, diffuus) in de poortjes van de bumper van het bootkastje.
Pootjes (platte kant = 1): 1 DOUT, 2 5V, 3 GND, 4 DIN.

| Draad | Van | Naar |
|---|---|---|
| data | GPIO8 = XIAO pin 10 (rechtstreeks, niet via de level shifter) | DIN van led 0 |
| 5V | XL4015 (logica) | 5V van led 0 |
| GND | gedeelde GND | GND van led 0 |
| tussen led *n* en *n*+1 | DOUT → DIN, 5V → 5V, GND → GND | |

1000 µF over 5V/GND bij led 0. De data is 3,3 V zonder serieweerstand; dat werkt, maar is krap
voor een led op 5 V. Knippert de ketting, zet dan ~330 Ω in de datadraad bij led 0 of voed led 0
via een diode (~4,3 V).

Volgorde (bootje voor je, spiegel naar je toe): 0–1 boeg stuurboord, 2–6 stuurboord naar achter,
7–9 spiegel van rechts naar links, 10–14 bakboord naar voor, 15–16 boeg bakboord. Knipmaten:
`mechaniek/bootkastje/ledketting.py`. De posities horen bij `led_plekken()` in
`mechaniek/bootkastje/boot.py`.

Wat de leds laten zien: [`docs/INSTELLINGEN.md`](docs/INSTELLINGEN.md) §5. Ketting testen:
`firmware/build.sh --ledtest` (de eerste led die verkeerd doet wijst een slechte verbinding aan).

---

## 8. Metingen: accu, stroom, temperatuur

Een **ADS1115** (16 bit, adres 0x48) op dezelfde I²C-bus, aan de 5V-kant van de level shifter.
Zonder ADS1115 start alles gewoon; hij wordt elke 5 s opnieuw gezocht.

| Kanaal | Sensor | Omrekening |
|---|---|---|
| A0 | MCP9701 (bij de XL4015's) | 400 mV bij 0 °C, 19,5 mV/°C |
| A1 | stroomsensor, schakeluitgang | niet gebruikt |
| A2 | stroomsensor WCS1800 (Hall), accu-plus door het gat, pijl van accu naar controller | 2,5 V bij 0 A, 60 mV/A |
| A3 | spanningssensor (deler ÷5) | 0–25 V |

- MCP9701 (TO-92, platte kant naar je toe): 1 VDD 5V, 2 VOUT, 3 GND; 100 nF tussen VDD en GND.
- Het nulpunt van de stroom stelt zich langzaam bij zolang het gas op 0 staat.
- Boven ~35 A loopt de uitgang tegen 5 V: het scherm toont `>35A`.
- De besturingslus leest elke ronde één kanaal (128 SPS): elk kanaal 12× per seconde, gedempt.
- De stroomsensor zit op de accu-plus: de elektronica telt mee in het verbruik.

Laadtoestand en vaartijd: [`docs/INSTELLINGEN.md`](docs/INSTELLINGEN.md) §2.5.

**Ventilator** 30×30×10 (5 V) onder het voordek, direct op de 5V-rail: draait altijd zodra er
spanning is en blaast door de hoorn naar buiten. De firmware stuurt hem niet.

## Licentie

Firmware, scripts en documentatie: [MIT](LICENSE). 3D-modellen en printbestanden
in `mechaniek/`: [CC BY-SA 4.0](LICENSE-CAD.md).

Kant-en-klare firmware staat bij de [releases](../../releases);
een tag `v*` bouwt en publiceert hem via GitHub Actions (`.github/workflows/firmware.yml`) en zet
de site, met dezelfde `flstrboot.bin`, op gh-pages.
