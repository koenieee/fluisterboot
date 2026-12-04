# Instellingen: wat er in te stellen is en hoe het samenwerkt

Deze handleiding beschrijft alles wat je aan de Fluisterboot kunt instellen, van bouwen tot
op het water. Er zijn drie lagen:

| Laag | Waar | Wanneer het geldt |
|---|---|---|
| **Bouwen** | `firmware/.env` en vlaggen van `firmware/build.sh` | na flashen (USB of OTA) |
| **Instellingen** | webpagina → *Instellingen* / *Profielen*, of `POST /api/instellingen` | meteen (WiFi pas na een herstart); bewaard in NVS |
| **Knoppen en controller** | knop 1–knop 3 op het EE04, toetsen in het profiel | meteen |

De API zelf staat in [`api/openapi.yaml`](api/openapi.yaml) (OpenAPI 3.1).

---

## 1. Bouwen: `.env` en `build.sh`

In `firmware/`: kopieer `.env.example` naar `.env` en vul in:

| Variabele | Wat | Let op |
|---|---|---|
| `FLSTR_OTA_PASSWORD` | alleen voor `./build.sh --ota` (header `X-Password`) | hetzelfde als `api_wachtwoord` op de boot; dat staat in de NVS en wijzig je via de webpagina. Niet ingebakken in de firmware |
| `FLSTR_HOST` | adres voor `./build.sh --ota` | standaard `flstrboot.local` |
| `FLSTR_BLE_MAC` | MAC-adres van de boot voor `./build.sh --ble-ota` | `bluetoothctl devices`; of als `--ble-ota AA:BB:…` meegeven |

WiFi-naam en wachtwoorden staan alleen in de NVS van de ESP. Een update (OTA) laat ze staan.
Wijzigen gaat via de webpagina of `POST /api/instellingen`, met het huidige `X-Password`.

Vlaggen van `build.sh`:

| Vlag | Wat |
|---|---|
| *(geen)* | bouwen, via USB flashen en de seriële monitor openen |
| `--build-only`, `-b` | alleen bouwen: ELF + `.bin` voor OTA |
| `--ota [host]` | bouwen en via WiFi uploaden |
| `--ble-ota [MAC]` | bouwen en via Bluetooth flashen (`tools/ble_ota.py`, pc eerst gekoppeld; MAC of `FLSTR_BLE_MAC`) |
| `--monitor` | alleen de seriële monitor |
| `--test` | unit tests op de pc (`firmware/host-tests/`, geen container nodig) |
| `--geen-usb-host` | USB-C blijft een seriële poort (geen controllers) |
| `--zwartwit` | Seeeds 2,9" zwart-witscherm (SSD1680) in plaats van het standaard Waveshare 2,66" |
| `--vierkleur` | Seeeds 2,9" vierkleurenscherm (JD79667, ~25 s per verversing) |
| `--ledtest` | 10 s alle leds vol wit, dan een lopend lichtje (2 s per led) om de ketting te controleren |
| `--geen-ble` | zonder Bluetooth (bouwt in `target/` in plaats van `target-ble/`) |
| `--help`, `-h` | alle vlaggen |
| `--rollback-proef` | firmware die zichzelf nooit goedkeurt: test of de app na 3 starts teruggaat naar de vorige |

---

## 2. Instellingen

Op de webpagina (`http://flstrboot.local/`) onder *Instellingen*, of met de API:

```bash
curl -H "X-Password: $FLSTR_OTA_PASSWORD" -d '{"vooruit":[15,30,50,75,100]}' \
     http://flstrboot.local/api/instellingen
```

Je stuurt alleen wat verandert. Een onbekend veld of een waarde buiten de grenzen wordt
geweigerd (400) en dan verandert er niets. Lijsten vervang je in hun geheel.

### 2.1 WiFi

| Veld | Standaard | Grenzen | Wat |
|---|---|---|---|
| `wifi_ssid` | leeg | ≤ 32 tekens | thuisnetwerk; leeg = meteen het eigen access point |
| `wifi_wachtwoord` | leeg | ≤ 64 tekens | wordt nooit teruggegeven door `GET` |
| `ap_wachtwoord` | leeg | ≤ 64; < 8 = geen AP | eigen access point "Fluisterboot" |
| `api_wachtwoord` | leeg | ≤ 64 tekens | wachtwoord voor `X-Password`; wordt nooit teruggegeven door `GET` |

**Zo verbindt de boot:** bij het opstarten eerst het thuisnetwerk. Lukt dat niet (of is er geen
SSID), dan het eigen access point op `http://192.168.71.1/`. **knop 1 3 s** zet het access point ook
aan als het thuisnetwerk werkt, tot een herstart. Een wijziging van deze velden geldt pas na een
herstart (het antwoord meldt `herstart_nodig`). Zonder WiFi vaart de boot gewoon: de besturing
wacht nooit op het netwerk.

### 2.2 Gas en richting

| Veld | Standaard | Grenzen | Wat |
|---|---|---|---|
| `vooruit` | `[20,40,60,80,100]` | 1–8 stappen, elk 1–100 % | gas per stap vooruit |
| `achteruit` | `[20,40,60]` | 0–8 stappen, elk 1–100 % | gas per stap achteruit; leeg = geen achteruit |
| `relais_pauze_ms` | 500 | 100–5000 | wachttijd rond het omzetten van het richtingsrelais |

**Gas gaat in stappen.** Elke druk op *gas op* of *gas neer* is één stap; vasthouden telt als één.
Onder stap 0 is achteruit. Van vooruit naar achteruit kost daardoor altijd een extra druk bij 0.

**Het relais schakelt nooit onder gas.** Bij een wissel van richting gaat het gas eerst naar 0,
dan `relais_pauze_ms` wachten, relais om, nog eens `relais_pauze_ms`, en pas dan gas. Dat geldt
voor elke bron (controller, WiFi, Bluetooth). Zonder voeding of na een storing staat het relais op vooruit.

Minder stappen instellen terwijl je vaart? Dan wordt de huidige stap meteen begrensd.

### 2.3 Roer en servo

Het roer wordt gedraaid door een servo op het rondsel van de stuurkop (tandwiel 30, rondsel 26).
De firmware rekent met een **roerstand** van −1 (helemaal links) tot 1 (helemaal rechts) en
maakt daar een servopuls van.

| Veld | Standaard | Grenzen | Wat |
|---|---|---|---|
| `dode_zone` | 0,12 | 0–0,5 | stick-uitslag waaronder het roer niets doet |
| `roer_snelheid_ms` | 2000 | 300–30000 | **snelheidsmodus**: tijd voor de hele slag (links → rechts) bij volle uitslag |
| `servo_midden_us` | 1500 | 1000–2000 | puls voor het roer recht; afstellen tot het roer recht staat |
| `servo_uitslag_us` | 960 | 100–1000 | zoveel µs naast het midden is helemaal links/rechts; 960 ≈ ±87° servo = ±75° roer |
| `servo_omkeren` | uit | | links en rechts wisselen (servo andersom gemonteerd) |
| `servo_slag_ms` | 2000 | 300–30000 | **snelste** hele slag van de servo, voor elke bron |
| `servo_optrek_ms` | 500 | 0–5000 | zo lang over optrekken tot die snelheid, en net zo geleidelijk afremmen; 0 = meteen vol |
| `servo_rust_ms` | 0 | 0 of 200–60000 | puls uit als de stand zo lang niet verandert; 0 = altijd vasthouden |

Grens: `servo_midden_us ± servo_uitslag_us` moet binnen 500–2500 µs blijven.

**Hoe een stick-uitslag een servopuls wordt:**

```
stick ──► dode zone ──► roermodus ──► roerstand ──► begrenzer ──► rust ──► puls
          (dode_zone)   (profiel)     −1 … 1        (slag_ms,     (rust_ms)  midden ± stand × uitslag
                                                     optrek_ms)               (omkeren)
```

1. **Dode zone:** onder `dode_zone` telt de stick als los.
2. **Roermodus** (per profiel, zie §3):
   - `snelheid` (standaard): de stick *verschuift* de stand; los = blijven staan. De curve is
     kwadratisch: een kleine uitslag stuurt fijn, volle uitslag doet de hele slag in
     `roer_snelheid_ms`.
   - `terugveer`: de stick *is* de stand (lineair); los = terug naar het midden.
   - Via WiFi (`/api/besturen`, de schuif op de webpagina) is de waarde altijd de stand, los van de
     modus.
3. **Begrenzer:** de servo volgt de stand nooit sneller dan één hele slag per `servo_slag_ms`, met
   optrekken en afremmen over `servo_optrek_ms`, ook bij omkeren, terugveren en centreren. Zo
   draait hij nooit met een ruk. Alleen de allereerste puls na het opstarten is een sprong: niemand
   weet dan waar de servo staat.
4. **Rust:** staat de stand `servo_rust_ms` stil, dan gaat de puls uit (servo slap, geen piep).
   Met de huidige servo (B53DHS) staat dit op 0: altijd vasthouden, anders kan het roer wegdraaien.
5. **Puls:** `servo_midden_us + stand × servo_uitslag_us`, eventueel omgekeerd.

Na het opstarten krijgt de servo geen puls tot het eerste commando. Daarna houdt hij zijn stand,
ook als de bron wegvalt. **Centreren** (toets in het profiel, knop op de webpagina of
`POST /api/centreren`) zet de stand op 0.

**Afstellen op de boot:** motor recht zetten (pijl op het tandwiel naar de V-groef), dan
`servo_midden_us` verschuiven tot de servo daar zonder kracht staat. Draait het roer de verkeerde
kant op: `servo_omkeren`. Komt hij niet tot de eindstand of loopt hij tegen iets aan:
`servo_uitslag_us`. Wil je sneller sturen, verlaag `servo_slag_ms` in stappen en vaar een tijdje.

### 2.4 Leds

| Veld | Standaard | Grenzen | Wat |
|---|---|---|---|
| `led_helderheid` | 30 | 0–100 % | 0 = uit. 17 leds vol wit ≈ 1 A; 30 % is in de zon goed te zien |
| `led_omkeren` | uit | | links en rechts wisselen, als de ketting aan bakboord begint |

Wat de leds laten zien: zie §5.

### 2.5 Accu

| Veld | Standaard | Grenzen | Wat |
|---|---|---|---|
| `accus` | Vrachtwagen (lood, 180 Ah), Auto (lood, 60 Ah) | 1–8 stuks; naam 1–20 tekens, uniek; 1–1000 Ah | keuzelijstje |
| `accu` | `Vrachtwagen` | naam uit `accus` | de accu die nu in de boot zit |

Soorten: `lood` (bruikbaar tot 50 %, dieper kost levensduur) en `lifepo4` (tot 10 %).

**Hoe de laadtoestand werkt** (vraagt de ADS1115 met spannings- en stroomsensor):
- bij het opstarten, en na **2 min rust** (stroom onder 1 A), uit de rustspanning (tabel per soort);
- tijdens het varen: de rustmeting min het verbruik (Ah) sindsdien;
- **vaartijd** = bruikbare Ah ÷ de gemiddelde vaarstroom (tijdconstante 3 min); pas na een stuk varen.

Een andere accu kiezen ijkt opnieuw uit de rustspanning.

### 2.6 Profiel kiezen

| Veld | Standaard | Wat |
|---|---|---|
| `profielen` | één: `Standaard` | 1–8 knopindelingen, zie §3 |
| `profiel` | `Standaard` | naam van het actieve profiel |

Alles (met acht profielen) moet in één NVS-string van 4 KB passen; dat past ruim.

---

## 3. Profielen: welke toets wat doet

Een profiel koppelt toetsen en assen van een USB-controller aan functies. Elke functie heeft 1–4
toetsen; één ervan is genoeg (behalve bij `accu`: daar allemaal tegelijk).

| Veld | Wat | Standaardprofiel (8BitDo Ultimate 2.4G) |
|---|---|---|
| `naam` | 1–24 tekens, uniek | `Standaard` |
| `gas_op` | gas een stap op | D-pad ↑, Y |
| `gas_neer` | gas een stap neer | D-pad ↓, A |
| `stop` | gas meteen 0 | LB, RB |
| `roer` | roerassen (HID-usage 0x30 X … 0x35 Rz), grootste uitslag wint; 0–6 | linkerstick X, rechterstick X |
| `roer_omkeren` | stick links stuurt rechts | uit |
| `roer_modus` | `snelheid` of `terugveer` (§2.3) | `snelheid` |
| `centreren` | roer naar het midden; mag leeg | − |
| `accu` | accu tonen, **alle toetsen tegelijk**; mag leeg | − en + samen |

Het standaardprofiel is gespiegeld: met alleen de linker- of alleen de rechterhelft kun je alles.

Een toets is `{"knop": n}` (HID-knop 1–32) of `{"hat": n}` (D-pad, 0 = boven, met de klok mee tot 7).

**Toewijzen op de webpagina** (*Profielen*): kies een profiel, maak eventueel een kopie en
hernoem die, druk **+ toewijzen** en daarna de knop op de controller. Zolang je toewijst staat het
gas uit en stuurt de controller niet; de pagina laat live zien welke knoppen en assen bewegen.

**Wisselen op de boot:** knop 2 kort = volgend profiel (wordt bewaard); de naam staat linksonder op
het scherm.

---

## 4. Wie bestuurt

| Bron | Wanneer | Wat als hij wegvalt |
|---|---|---|
| **USB-controller** | gaat altijd voor | gas 0, roer blijft staan |
| **WiFi** (`/api/besturen`, de webpagina) | alleen zonder controller, en alleen zolang er elke seconde een commando komt | na 1 s: gas 0, roer blijft staan |
| **Stop** (knop 3, `/api/stop`, stoptoets) | altijd, ook zonder wachtwoord | — |

De besturingslus draait elke 20 ms en hangt aan een watchdog: loopt hij 2 s niet rond, dan
herstart de ESP en zet hij alles eerst veilig (relais uit, gas 0, servo zonder puls).

Een controller die zich maar een paar seconden meldt (de 8BitDo-dongle meldt zich eerst als
Switch-pad) telt niet mee; de eerste 200 ms na verbinden worden genegeerd.

---

## 5. Knoppen, scherm en leds

**Knoppen op het EE04:**

| Knop | Kort | 3 s vasthouden |
|---|---|---|
| knop 1 | QR-scherm aan/uit (na 2 min vanzelf weg) | eigen access point aan (tot herstart) + QR om te verbinden |
| knop 2 | volgend profiel | spiekbriefje op het scherm, met QR naar `/handleiding` |
| knop 3 | STOP: gas meteen 0 | Bluetooth-koppelmodus (60 s); 10 s: herstarten |
| knop 1 + knop 2, 5 s | **fabrieksinstellingen**: alles terug naar de standaard behalve `wifi_ssid`, `wifi_wachtwoord`, `ap_wachtwoord` en `api_wachtwoord`; herstart na loslaten | |
| knop 1 bij het opstarten | flashmodus: USB-C blijft serieel, geen USB-host | |

**QR-code op het scherm** (zonder controller, met netwerk): op het eigen access point zonder
verbonden telefoon de WiFi-gegevens (scannen = verbinden); anders een link naar
`http://<ip>/#instellingen`.

**Leds in de bumper:**

| Beeld | Betekenis |
|---|---|
| balk vanuit het midden van de spiegel naar de kant van het roer | roerstand |
| groen / rood / zwak wit, feller bij meer gas | vooruit / achteruit / neutraal |
| oranje komeet rond de boot | geen controller en geen WiFi-besturing |
| regenboog rond de boot (2 s) | controller verbonden |
| peilglas vanaf de spiegel (8 s): groen > 50 %, oranje 20–50 %, rood | accu (toets `accu`) |
| paars ademen | toetsen toewijzen |
| middelste spiegelled knippert rood | PCA9685 weg of net een I²C-fout |
| middelste spiegelled knippert oranje | intern RAM is onder 20 KB geweest (tot een herstart) |
| 3× rood bij het opstarten | herstart na een crash, watchdog of spanningsdip |
| blauwe balk loopt vol, dan groen | OTA bezig / klaar |

---

## 6. Vaste waarden (niet instelbaar)

Deze staan in de code; aanpassen vraagt opnieuw bouwen.

| Wat | Waarde | Waar |
|---|---|---|
| PCA9685-frequentie | 50 Hz (servo) | `firmware/src/kanalen.rs` |
| PCA-kanalen | 11 servo, 12 gas, 14 relais | `firmware/src/kanalen.rs` |
| I²C | 50 kHz, GPIO41 = SDA, GPIO42 = SCL | `firmware/src/main.rs` |
| Besturingslus / watchdog | 20 ms / 2 s | `firmware/src/besturing.rs` |
| WiFi-deadman | 1 s | `firmware/src/besturing.rs` |
| Accu tonen | 8 s | `firmware/src/besturing.rs` |
| Hostnaam / AP-naam / AP-adres | `flstrboot.local` / `Fluisterboot` / 192.168.71.1 | `firmware/src/net.rs` |
| Logboek / meetlog | 150 regels / 10 min × 10 per s | `firmware/src/logboek.rs`, `src/meetlog.rs` |
