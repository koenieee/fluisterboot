# Plan: de boot besturen via Bluetooth vanaf een statische webpagina

Opgesteld op 23-11-2026. Status (24-11-2026): fasen 0–4 gebouwd, BLE zit standaard in `./build.sh`; OTA via BLE werkt vanaf de pc. Open: fase 5 op de telefoon testen, fase 7 (GitHub Action), kenmerk `log`.

## Keuzes (23-11-2026)

| Vraag | Gekozen | Alternatief (terugvalroute) |
|---|---|---|
| Telefoons | Alleen Android (Chrome) | iPhone via Bluefy: niet testen, niet ondersteunen |
| Firmware op gh-pages | Ja, openbaar, **zonder ingebakken wachtwoorden** | Alleen "lokaal bestand kiezen" |
| Wachtwoorden | Alleen in de NVS van de ESP, in te stellen via de pagina | Via de `.env` in de build zetten (zoals nu; dan geen openbare bin) |
| Pincode bij koppelen | Op het e-paper | Vaste pincode (onveiliger) |
| WiFi | Blijft aan als terugval, **naast** BLE | Lukt dat niet (RAM, haperingen): **wisselen**, BLE standaard en WiFi via een knop of instelling |
| Knop voor koppelmodus | KEY2 3 s (taak 2a); KEY2 10 s = herstarten | |
| Rechten van een gekoppelde telefoon (24-11-2026) | Gekoppeld = API-wachtwoord: mag ook instellingen wijzigen, maar bij de **geavanceerde** velden (WiFi, wachtwoorden, servo, relais; `ble_kader::GEAVANCEERD`) eerst 409 + waarschuwing, opslaan pas met `"bevestigd": true` | Instellingen via BLE alleen met het API-wachtwoord erbij |
| Kenmerk `log` (24-11-2026) | Nog niet gebouwd | Logregels als notify-stroom |

## Doel

- De telefoon blijft op 4G. De webpagina komt van GitHub Pages (https) en praat via
  **Web Bluetooth (BLE)** met de ESP32-S3.
- Alles wat nu via WiFi kan, moet ook via BLE werken: status, besturen, stop, centreren,
  leren, instellingen, log, meetlog, herstart, **firmware flashen**.
- **WiFi blijft de terugvaloptie**: de ESP serveert zijn eigen pagina zoals nu
  (`http://flstrboot.local`, thuisnetwerk of hotspot).

## Haalbaarheid: ja, met vier kanttekeningen

| Punt | Oordeel |
|---|---|
| Hardware | De ESP32-S3 heeft BLE 5 (geen klassieke Bluetooth, die is niet nodig). WiFi en BLE kunnen samen draaien (coexistence in ESP-IDF). |
| Geheugen | NimBLE kost ongeveer 50–80 KB intern RAM. Met de USB-host, WiFi en e-paper erbij is dat het grootste risico (PSRAM helpt maar niet voor alles). Flash is geen probleem: het image is 1,5 MB in een slot van 4 MB. |
| Rust | Kies `esp32-nimble`, met een eigen NimBLE-laag via `esp-idf-sys` als terugvaloptie. Of de crate werkt met onze `esp-idf-svc 0.52`, moet een spike uitwijzen (fase 0). |
| Browser | Web Bluetooth werkt in **Chrome/Edge op Android** en in Chrome op de desktop. **Niet in Safari op de iPhone**; daar werkt alleen een aparte browser zoals Bluefy. Firefox ondersteunt het ook niet. De pagina moet https zijn; GitHub Pages is dat. |
| Bereik | BLE haalt 10–30 m. Op de boot is dat ruim genoeg, vanaf de wal soms niet. |
| Flashen via BLE | Dat lukt. Chrome op Android haalt met MTU 517 en write-without-response ongeveer 20–50 KB/s, dus 1,5 MB duurt 30–75 s. Rollback staat al aan (`CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`). |

**Kanttekening 1, geheimen in de firmware.** De WiFi-, AP- en OTA-wachtwoorden worden nu
tijdens het bouwen in de firmware gezet (`option_env!` in `instellingen.rs` en `net.rs`).
Een `firmware.bin` die openbaar op GitHub Pages staat, lekt die wachtwoorden. Ze moeten
dus eerst uit de build (fase 4, uitgewerkt hieronder).

**Kanttekening 2, WiFi-terugval vanaf de https-pagina werkt niet.** Een https-pagina mag
geen `http://flstrboot.local` aanroepen; de browser blokkeert dat als mixed content. De
terugvaloptie is daarom: **dezelfde pagina, ingebakken in de firmware**, die je via WiFi
opent. Er komt één bron met twee builds; alleen de transportlaag verschilt.

**Kanttekening 3, iedereen in de buurt ziet de boot.** BLE is zonder beveiliging open voor
elke Chrome-telefoon binnen 30 m, en dit apparaat stuurt een motor. Koppelen met een
pincode is daarom verplicht (fase 3).

**Kanttekening 4, verbinden kost een tik.** Web Bluetooth vraagt bij elk bezoek een tik op
"Verbind" en een keuze uit de lijst. Automatisch opnieuw verbinden na het verversen van de
pagina werkt in Chrome nog niet zonder vlag. Valt de verbinding weg, dan verbindt de
pagina zelf opnieuw zolang hij open staat.

## Ontwerp

### Eén API, twee transporten

De HTTP-handlers in `src/net.rs` worden een transportvrije functie:

```rust
// src/api.rs: geen ESP-IDF, dus host-testbaar
pub fn verwerk(methode: Methode, pad: &str, body: &[u8], ctx: &Ctx) -> Antwoord // (code, json)
```

`net.rs` (HTTP) en `ble.rs` (GATT) roepen allebei `api::verwerk` aan. Dan gedragen beide
paden zich gegarandeerd gelijk. De OpenAPI-spec (`docs/api/openapi.yaml`) blijft de
bron en geldt voor beide.

In de pagina zit nu al één wrapper, `api(pad, body)` (`src/web/index.html:168`). Die
krijgt twee varianten:

```js
const transport = location.protocol === "https:" ? bleTransport : fetchTransport;
async function api(pad, body) { return transport.call(pad, body); }
```

### GATT-dienst (één eigen service-UUID)

| Kenmerk | Soort | Inhoud |
|---|---|---|
| `verzoek` | write | gekaderd verzoek: `id, methode, pad, json` (in stukken als het groter is dan de MTU) |
| `antwoord` | notify | gekaderd antwoord: `id, code, json` |
| `status` | notify (2–5 Hz) | compacte status, zodat de pagina niet hoeft te pollen |
| `besturen` | write without response | 4 bytes: stap, roer. Snel pad, geen JSON. |
| `log` | notify | logregels als stroom (vervangt het pollen van `/api/log`) |
| `ota` | write without response + notify | flashen, zie hieronder |

Kaderformaat: `[id u8][volgnr u8][laatste-vlag][data]`. Het samenvoegen staat in
`api.rs`/`ble_kader.rs` en krijgt host-tests (stukken in verkeerde volgorde, een
afgebroken kader, een maximale lengte).

### Veiligheid bij het varen

- **Deadman blijft**: `API_DEADMAN` (1 s, `besturing.rs:47`) geldt ook voor BLE-besturen.
  Bij het verbreken van de verbinding (`on_disconnect`) gaat het gas meteen naar 0, zonder
  op de deadman te wachten.
- Er stuurt één bron tegelijk, zoals nu. Een tweede BLE-verbinding mag meekijken maar niet
  sturen.

### Beveiliging

1. **LE Secure Connections + bonding met pincode.** De ESP toont een 6-cijferige code op
   het **e-paper**; Android vraagt die code bij het koppelen. Alle kenmerken eisen een
   versleutelde verbinding, dus zonder koppeling kan niemand iets lezen of schrijven.
2. **Koppelmodus** alleen na een knopdruk op de boot (bv. de stopknop 3 s ingedrukt) en
   2 minuten lang. Daarbuiten weigert de ESP nieuwe koppelingen. Hij onthoudt hooguit 4
   telefoons, en via de pagina kun je ze wissen.
3. Het **wachtwoord** (`X-Password`, straks `api_wachtwoord` in de NVS) blijft voor schrijven, instellingen en OTA. Je vult
   het op de pagina in en het blijft in `localStorage`; het staat nooit in de repo of de
   site.

### Wachtwoorden alleen in de ESP (fase 4)

Hoe het nu zit:
- `wifi_ssid`, `wifi_wachtwoord` en `ap_wachtwoord` staan al in de NVS (`instellingen.rs`).
- `aangevuld()` vult lege velden bij het opstarten aan met de `.env`-waarde uit de build.
  Daardoor kan de NVS leeg zijn terwijl de boot toch werkt, alleen dankzij de build.
- Het OTA-/API-wachtwoord (`FLSTR_OTA_PASSWORD`, `net.rs:42`) staat alleen in de build,
  niet in de NVS. Zonder dat wachtwoord is de API nu open (`wachtwoord()` geeft `None`).

Zo wordt het:
1. **Overgangsversie** (nog met `.env`): bij het opstarten schrijft die de aangevulde
   waarden één keer naar de NVS, plus een nieuw veld `api_wachtwoord`. Daarna staat alles
   op de ESP zelf. Deze versie flash je via OTA zoals nu, en je controleert via
   `/api/status` (een vlag `geheimen_in_nvs: true`) dat het gelukt is.
2. **Daarna**: `option_env!` voor wachtwoorden en de SSID verdwijnen uit de code.
   `aangevuld()` vervalt. `api_wachtwoord` komt in `GEHEIM`, zodat het nooit in een
   GET-antwoord staat. Wijzigen gaat via `POST /api/instellingen` met het oude
   wachtwoord. Een test controleert met `strings` dat de bin geen wachtwoord uit `.env` bevat.
3. **Lege ESP** (nieuw bordje of na wissen), zonder wachtwoorden:
   - de hotspot krijgt een willekeurig wachtwoord, dat op het e-paper verschijnt;
   - schrijven, sturen en flashen mag dan alleen via gekoppelde BLE of via die hotspot,
     nooit via een thuisnetwerk zonder wachtwoord;
   - de pagina zegt "stel een wachtwoord in" totdat dat gebeurd is.
4. Dezelfde openbare bin werkt zo op elke boot; de eigen gegevens staan in de NVS en
   blijven staan bij een OTA-update.

### WiFi en BLE tegelijk, of wisselen

Het uitgangspunt is beide tegelijk (ESP-IDF coexistence). In fase 0 meet ik of de
besturing dan hapert (`lusduur.rs`) en of er genoeg RAM over is. Lukt dat niet, dan wordt
het wisselen:
- BLE staat standaard aan;
- WiFi gaat aan met een instelling of een knop, en ook vanzelf als er na het opstarten
  2 minuten geen BLE-verbinding is geweest;
- het e-paper toont welke van de twee actief is.

### Firmware flashen via BLE

1. De pagina haalt `firmware.bin` + `manifest.json` (versie, grootte, sha256) van dezelfde
   GitHub Pages-site, of je kiest een lokaal bestand.
2. Daarna `ota/begin {grootte, sha256}`, gevolgd door stukken van ~500 B. Na elke 16
   stukken stuurt de ESP een notify met de ontvangen offset. Dat is de flow control: bij
   een gat stuurt de pagina vanaf die offset opnieuw.
3. Aan het eind controleert de ESP de sha256, roept dan pas `esp_ota_set_boot_partition`
   aan en herstart. De ledring toont de voortgang (`leds::ota_voortgang` bestaat al).
4. Na de herstart: pas `esp_ota_mark_app_valid` als de besturing draait en BLE adverteert,
   anders rolt de bootloader terug.
5. Tijdens het flashen pauzeert de besturing zoals nu bij OTA via WiFi, en gaat de
   USB-host uit.

De pagina vergelijkt `manifest.version` met de versie in `/api/status` en toont "update
beschikbaar".

### Statische site

- `docs/maak_site.py` maakt al een site (handleiding, instellingen, API). Daar komt de
  bedienpagina bij (`bedien.html`), gemaakt uit `firmware/src/web/index.html`.
- **PWA met service worker**: de pagina en de laatste firmware staan in de cache, zodat
  hij ook werkt met slecht 4G op het water. Op Android kun je hem op het beginscherm zetten.
- Een **GitHub Action** in de publieke repo bouwt de firmware in de
  `espressif/idf-rust`-container, zonder geheimen, en zet de site, `firmware.bin` en
  `manifest.json` op `gh-pages`. Dat gaat via `gereedschap/maak_publiek.py` → `~/fluisterboot`.

## Fasen

| # | Wat | Klaar als |
|---|---|---|
| 0 | **Spike** (go/no-go): `esp32-nimble` naast WiFi + USB-host bouwen, één kenmerk `status` met notify, een testpagina in Chrome op Android. Het vrije interne RAM meten (`heap_caps_get_free_size(MALLOC_CAP_INTERNAL)`). | De status komt binnen op de telefoon, er blijft > 40 KB intern RAM vrij en de besturing hapert niet (lusduur) |
| 1 | `api.rs`: handlers uit `net.rs` naar een transportvrije functie, met host-tests | HTTP werkt precies als nu, `./build.sh --test` is groen |
| 2 | `ble.rs`: GATT-dienst, kaders, `besturen` en het gas naar 0 bij verbreken | Besturen en status via BLE werken op de werkbank; de deadman is getest |
| 3 | Beveiliging: bonding, pincode op het e-paper, koppelmodus via een knop | Een ongekoppelde telefoon kan niets; een nieuwe koppeling kan alleen na de knopdruk |
| 4 | Geheimen uit de build naar NVS: eerst de overgangsversie, dan zonder `.env`-wachtwoorden | `/api/status` meldt `geheimen_in_nvs`; `strings firmware.bin` bevat geen wachtwoord; de boot verbindt na de update nog steeds met WiFi |
| 5 | Pagina: transportlaag (BLE/fetch), verbindknop, automatisch opnieuw verbinden, PWA | Dezelfde pagina werkt via gh-pages (BLE) en via `flstrboot.local` (WiFi) |
| 6 | OTA via BLE met sha256, flow control en mark-valid | Lokaal en vanaf de site flashen; een kapotte bin (verkeerde sha) wordt geweigerd; rollback getest |
| 7 | GitHub Action: firmware + site + manifest naar gh-pages | Een push naar main geeft binnen ~15 min een nieuwe bin op de site |

Fase 0 is klein (een middag) en beslist of de rest zinvol is. Faalt hij op RAM, dan zijn
dit de uitwijkroutes, in volgorde:

1. Minder WiFi-buffers en de USB-hostbuffers naar PSRAM.
2. BLE alleen aanzetten als WiFi uit staat (een schakelaar in de instellingen).
3. Een aparte kleine BLE-brug (een tweede ESP32-C3 via UART). Dat is meer hardware, maar
   de hoofdfirmware blijft dan zoals hij is.

## Fase 0: uitkomst (23-11-2026)

Gemeten op de boot met `./build.sh --ble-proef` (esp32-nimble 0.12, één kenmerk `status` met notify):
- Intern RAM bij het opstarten: 264 KB → scherm/leds/NVS/knoppen 218 → **USB-host −63** → WiFi + HTTP −31 → **NimBLE −42** → ~60 KB vrij.
- Met `SPIRAM_MALLOC_ALWAYSINTERNAL=16384` zakte het tot **13 KB** door tijdelijke JSON-buffers in de HTTP-handlers
  (om de 3 s `/api/log` + `/api/status`). Met **4096**: 62 KB vrij, laagste 40 KB onder dezelfde belasting, 52 KB zonder.
- Besturingslus: gemiddeld 30 ms, langste 45–121 ms, zoals zonder BLE.
- OTA vanaf de BLE-versie: 3× gelukt (1742 KB). De lessen uit de toverstok (WiFi/lwIP naar PSRAM, AMPDU uit) gaven
  geen winst en één OTA liep vast op de task-watchdog: weggehaald.
- Verbinden en notify werken (pc met bleak). Telefoon: Web Bluetooth werkt **niet in Firefox en Brave**; wel in Chrome,
  Edge en Samsung Internet (toestemming "Apparaten in de buurt" nodig).

**Go**, met als voorwaarde dat `SPIRAM_MALLOC_ALWAYSINTERNAL=4096` ook in de gewone build komt zodra BLE erin zit.
Taak-stacks blijven intern: in PSRAM crashen ze tijdens het schrijven naar flash (OTA, NVS).

## Fase 6: proeven (24-11-2026)

Vanaf de pc met `tools/ble_ota.py` (boot op de werkbank, gekoppeld):

| Proef | Uitkomst |
|---|---|
| `--test-sha`: verkeerde sha256 gemeld | geweigerd na het laatste byte ("sha256 klopt niet"), USB-poort weer aan, boot draait door |
| `--test-kapot`: één byte omgedraaid, sha klopt | geweigerd door `esp_ota_set_boot_partition` (`ESP_ERR_OTA_VALIDATE_FAILED`), boot draait door |
| `./build.sh --rollback-proef`: keurt zichzelf niet goed, herstart na 10 s | **geen rollback**: bleef herstarten in de proefversie. Hersteld via WiFi-OTA (16 s) binnen het venster van ~40 s |

Oorzaak: `build.sh` gaf `espflash flash` niet de bootloader van ESP-IDF mee, dus staat de
standaardbootloader van espflash erop, en die kent geen rollback (`CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`
geldt alleen voor de bootloader die ESP-IDF bouwt). Nu geeft `build.sh` `--bootloader` mee.
Een bootloader gaat niet via OTA, en USB kan niet meer (kastje dicht). Een nieuwe bootloader via
OTA schrijven kan technisch wel, maar valt dan de stroom weg, dan is de boot dood: niet gedaan.

**Rollback in de app zelf** (`net::proef_rollback`, als eerste in `main`): een teller in het
RTC-geheugen telt de starts van een nog niet goedgekeurde firmware (stand NEW of PENDING_VERIFY).
Bij de 3e start zet de firmware het andere slot als opstartslot en herstart. Die teller overleeft
een herstart, crash of watchdog-reset, maar niet het uitzetten.
Proef 24-11-2026 (`--rollback-proef` via WiFi): start 1, start 2, bij start 3 terug naar de
vorige firmware, die daarna gewoon goedgekeurd werd. Duurt ~1,5 min.
Niet gedekt: een firmware die al crasht vóór `main` (in de opstart van ESP-IDF).

## Fase 5: gebouwd (24-11-2026)

- `firmware/src/web/index.html` is één pagina voor beide: op http (van de ESP) gaat alles via
  `fetch`, op https (`window.isSecureContext`) via Web Bluetooth. Verbindknop bovenaan; Chrome
  onthoudt de boot (`getDevices`) en verbindt dan zelf, ook na verbreken, een OTA-herstart
  (~2 min proberen) of als de pagina weer vooraan staat.
- Via BLE: gas/roer/bron 2× per s uit het kenmerk `status`, de rest elke 3 s; besturen via het
  kenmerk `besturen` (2 bytes); geavanceerde instellingen met bevestigvraag (409 → `bevestigd`);
  meetlog als download; OTA uit een bestand of `flstrboot.bin` + `manifest.json` van de site.
  Het wachtwoordveld verdwijnt via BLE (gekoppeld = vertrouwd).
- `docs/maak_site.py` maakt `bedien.html` + `manifest.webmanifest`, iconen en `sw.js`
  (net eerst, na 4 s of offline de cache).
- Getest: headless met een nep-`navigator.bluetooth` (echte antwoorden van de boot): verbinden,
  status, instellingen, log, besturen, 409-bevestiging, opnieuw verbinden; via WiFi op de ESP
  zelf. **Nog niet op een telefoon.**

## Open vraag

- ~~Welke knop zet de koppelmodus aan?~~ KEY2 (stop) 3 s; herstarten wordt KEY2 10 s (keuze 23-11-2026, optie b; a was KEY1+KEY2 samen 3 s).

Fase 4 (wachtwoorden naar de NVS) staat los van BLE en kan ook eerst. Daarmee is de
openbare firmware meteen veilig, ook als BLE niet doorgaat.





