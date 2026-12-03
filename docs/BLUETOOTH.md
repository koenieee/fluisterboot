# Bluetooth: ontwerp

Hoe de boot via Bluetooth LE werkt en waarom het zo gebouwd is. Het protocol zelf (UUID's,
berichten, OTA-stappen) staat in [`api/BLE.md`](api/BLE.md), de inhoud van de verzoeken in
[`api/openapi.yaml`](api/openapi.yaml), het gebruik in de [handleiding](HANDLEIDING.md) §7.

## Wat het doet

- De telefoon blijft op 4G. De bedienpagina komt van de site (https) en praat via
  **Web Bluetooth** met de ESP32-S3.
- Alles wat via WiFi kan, kan ook via Bluetooth: status, besturen, stop, centreren, toetsen
  leren, kanaal testen, instellingen, log, meetlog, herstarten en firmware bijwerken.
- **WiFi blijft er ook**, tegelijk met Bluetooth: de ESP serveert dezelfde pagina zelf op
  `http://flstrboot.local` (thuisnetwerk) of `http://192.168.71.1` (eigen hotspot).

| | Hoe |
|---|---|
| Telefoons | Android: Chrome, Edge, Samsung Internet. iPhone wordt niet ondersteund. |
| Firmware op de site | openbaar, **zonder wachtwoorden** erin |
| Wachtwoorden | alleen in de NVS van de ESP, in te stellen via de pagina |
| Pincode bij koppelen | op het e-paper, alleen in de koppelmodus |
| WiFi en Bluetooth | tegelijk |
| Rechten van een gekoppelde telefoon | alles wat het API-wachtwoord mag; geavanceerde instellingen pas na een bevestiging (409) |

## Eén API, twee transporten

`api.rs` bevat alle routes zonder transport (`api::verwerk`, host-getest). `net.rs` (HTTP) en
`ble.rs` (GATT) roepen hem allebei aan, dus beide paden gedragen zich gelijk.

De bedienpagina (`firmware/src/web/index.html`) is één bestand voor beide. Op http (van de ESP)
gaat alles via `fetch`, op https (`window.isSecureContext`) via Web Bluetooth. Een https-pagina mag
`http://flstrboot.local` niet aanroepen (mixed content); daarom staat dezelfde pagina ook in de
firmware.

`docs/maak_site.py` maakt er `bedien.html` van, met een manifest en een service worker: de pagina
staat op het beginscherm en opent ook zonder bereik (eerst het net, na 4 s de kopie uit de cache).

## Veiligheid bij het varen

- De deadman (1 s, `besturing.rs`) geldt ook voor het kenmerk `besturen`.
- Valt de verbinding weg terwijl de telefoon stuurde, dan volgt meteen STOP.
- Er is één verbinding tegelijk, en één bron stuurt: de USB-controller gaat altijd voor.

## Beveiliging

1. **LE Secure Connections met bonding.** De ESP heeft IO-capability *DisplayOnly* en toont een
   pincode van 6 cijfers op het e-paper. Elk kenmerk eist een versleutelde, geauthenticeerde
   verbinding: zonder koppeling kan niemand iets lezen of schrijven.
2. **Koppelmodus** alleen na KEY2 3 s, 60 s lang. Daarbuiten krijgt een koppelpoging een
   pincode die nergens staat. Een koppeling zonder pincode (Just Works) wordt verbroken en vergeten.
3. **Gekoppeld = ingelogd.** Wie gekoppeld is, heeft de pincode op de boot gezien. Via WiFi blijft
   het API-wachtwoord (`X-Password`) nodig.

## Wachtwoorden alleen in de ESP

- `wifi_ssid`, `wifi_wachtwoord`, `ap_wachtwoord` en `api_wachtwoord` staan in de NVS
  (`instellingen.rs`) en nooit in een GET-antwoord. De firmware bevat geen wachtwoord, dus
  dezelfde openbare `flstrboot.bin` werkt op elke boot.
- `/api/status` meldt `geheimen_in_nvs`.
- Een OTA-update en de fabrieksinstellingen laten ze staan.
- Een lege ESP heeft geen WiFi en, zonder AP-wachtwoord van minstens 8 tekens, geen hotspot.
  Instellen gaat dan via Bluetooth.

## Geheugen

Gemeten met WiFi, HTTP, USB-host, e-paper en leds erbij: NimBLE kost ~42 KB intern RAM, en er
blijft ~60 KB vrij (laagste 40 KB onder belasting). Daarvoor staat
`SPIRAM_MALLOC_ALWAYSINTERNAL=4096` in `sdkconfig.ble`; met 16384 zakte het tot 13 KB door
tijdelijke JSON-buffers. Taak-stacks blijven intern: in PSRAM crashen ze bij het schrijven naar
flash (OTA, NVS). De besturingslus blijft gemiddeld 30 ms, zoals zonder Bluetooth. Het vrije
RAM staat als `ram` in de Bluetooth-status.

## Firmware bijwerken via Bluetooth

- De pagina neemt een lokaal bestand of `flstrboot.bin` + `manifest.json` van de site. Vanaf de
  pc: `tools/ble_ota.py` of `./build.sh --ble-ota`.
- Pakketten met een offset, bevestiging per 16, twee vensters vooruit, opnieuw vanaf een gat:
  1,8 MB in 35–64 s.
- Een tweede OTA tegelijk (via Bluetooth of WiFi) krijgt 409. De eerste ~30 s na een start
  weigert de ESP een OTA (500), tot de lopende firmware is goedgekeurd.
- De ESP controleert de sha256 en daarna het image (`esp_ota_set_boot_partition`), pas dan
  herstart hij. Een verkeerde sha of een kapot image wordt geweigerd; de boot draait door.
- Tijdens het bijwerken gaat de USB-host uit.
- **Terug naar de vorige firmware:** een nieuwe firmware keurt zichzelf goed als hij na de start
  ~30 s draait met Bluetooth of WiFi aan (`main.rs`, `net::boot_goedkeuren`). Zonder Bluetooth
  én zonder WiFi herstart hij zonder goed te keuren. Een teller in het RTC-geheugen telt de
  starts zonder goedkeuring; bij de 3e zet de firmware zelf het vorige slot terug
  (`net::proef_rollback`, ~1,5 min). Dat doet de app, niet de bootloader:
  op de boot staat de bootloader van espflash (zonder rollback; USB kan in de boot niet). `build.sh` geeft bij flashen via USB wel die van ESP-IDF mee, maar de rollback in de app werkt met beide; een bootloader gaat niet via OTA. Niet gedekt: een firmware die al crasht vóór
  `main`, en uitzetten tussen de starts (dan begint de teller opnieuw).
