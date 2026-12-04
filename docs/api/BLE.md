# Bluetooth-protocol (voor een app)

Alles wat een app (Android, iOS, pc) nodig heeft om de boot via Bluetooth LE te bedienen.
De inhoud van de verzoeken en antwoorden staat in [`openapi.yaml`](openapi.yaml): via BLE gaan
dezelfde paden met dezelfde JSON. Dit bestand beschrijft alleen het transport.

Bron in de firmware: `firmware/src/ble.rs` (GATT), `ble_kader.rs` (stukken, besturen, 409),
`ble_ota.rs` (firmware bijwerken). Werkende clients om af te kijken: `firmware/src/web/index.html`
(Web Bluetooth, zoek op `bleTransport`) en `tools/ble_ota.py` (Python, bleak).
Wijzig je iets aan het protocol, werk dan dit bestand en beide clients bij.

## Vinden en koppelen

- Reclame: naam `Fluisterboot`, dienst `1b50ca63-672c-40c2-a94c-0f46bcd15559`. Zoek op de dienst.
- Eén telefoon tegelijk. Na verbreken gaat de reclame vanzelf weer aan.
- Elk kenmerk eist een **versleutelde, geauthenticeerde** verbinding: LE Secure Connections
  met bonding. De ESP heeft IO-capability *DisplayOnly*: de app (of het OS) vraagt een
  pincode van 6 cijfers.
- De pincode staat alleen op het e-paper als de koppelmodus aan staat (KEY2 3 s, 60 s lang).
  Buiten de koppelmodus lukt koppelen niet. Just Works wordt verbroken en vergeten.
- Gekoppeld = ingelogd: `X-Password` is niet nodig.
- Vraag een MTU van minstens 185 aan. Een stuk is hoogstens 180 bytes, plus 3 bytes ATT.
  De ESP biedt 517 aan; een grotere MTU maakt alleen OTA sneller (zie onder).

## Kenmerken

Alle UUID's: `9a60ff5X-030a-4471-87e9-37afddc7d93d`, met X:

| X | Naam | Soort | Inhoud |
|---|---|---|---|
| `a` | `status` | read + notify, 2× per s | compacte status als JSON, in stukken |
| `b` | `antwoord` | notify | `{"code": 200, "json": {...}, "id": 7}` in stukken |
| `c` | `verzoek` | write | `{"m": "GET"\|"POST", "p": "/api/...", "b": {...}, "id": 7}` in stukken |
| `d` | `besturen` | write zonder antwoord | 2 bytes, zie onder |
| `e` | `ota` | write zonder antwoord + notify | firmware bijwerken, zie onder |

Zet notify aan op `antwoord` (en op `ota` voor firmware bijwerken) voordat je verzoeken stuurt.
Notify op `status` is alleen nodig als de app de status wil volgen.

`"id"` is optioneel (getal of tekst): de ESP zet het ongewijzigd in het antwoord. Koppel antwoorden
daarop, niet op de volgorde: een antwoord dat verloren gaat of te laat komt, verschuift anders alle
volgende.

## Stukken (`verzoek`, `antwoord`, `status`)

Een bericht gaat in stukken van hoogstens 180 bytes: `[vlag][data...]`. Vlag `1` = laatste
stuk, `0` = er komt meer. Een leeg bericht is `[1]`. Een heel bericht is hoogstens 4096 bytes.
Een fout (onbekende vlag, te lang) gooit weg wat de ESP al had. Een stuk `[2]` van de ESP
betekent: het halve bericht tot nu toe weggooien (zendbuffer bleef vol, het komt niet af).

Er staat geen id in een verzoek: stuur het volgende verzoek pas na het antwoord op het vorige.

Een onbekend pad geeft **404**. Een opdracht die niet doorkomt geeft **500**. Beide met
`{"fout": "..."}` in `json`.

## Meetlog

`GET /api/meetlog` geeft via BLE in `json` de CSV als tekst, met hoogstens 200 regels per
antwoord (`MEETLOG_MAX` in `api.rs`; met `?max=` kies je een ander aantal). Het zijn de
oudste regels vanaf `na`. Haal de rest op met `?na=<laatste nr + 1>`, tot er alleen de kop
terugkomt.

## Status

Velden: `gas`, `stap`, `roer`, `richting`, `bron`, `controller`, `profiel`, `accu`, `ram` (KB vrij).
De volledige status (`GET /api/status`) gaat via `verzoek`. De webpagina vraagt die elke 3 s op.

## Besturen (snel pad)

2 bytes: `[stap als i8, roer in % als i8 (−100 … 100)]`. Dit werkt zoals `POST /api/besturen`:
- alleen zonder USB-controller;
- stuur minstens elke seconde (de webpagina doet het elke 300 ms), anders gaat het gas naar 0 (deadman);
- valt de verbinding weg terwijl de app stuurde, dan volgt meteen STOP.

Stoppen gaat met `POST /api/stop` via `verzoek`.

## Instellingen: bevestigen

`POST /api/instellingen` met een geavanceerd veld (lijst `GEAVANCEERD` in `ble_kader.rs`) geeft
via BLE eerst **409** met een waarschuwing en de velden. Er wordt dan niets opgeslagen. Laat de
gebruiker bevestigen en stuur hetzelfde opnieuw met `"bevestigd": true` erbij.

## Firmware bijwerken

1. `verzoek` `POST /ota/begin` met `{"grootte": n, "sha256": "<64 hex>"}`. De ESP wist eerst
   het flashslot; het antwoord komt dus pas na enkele seconden (wacht tot 60 s). Het antwoord is
   `{"ok": true, "stuk": <databytes per pakket>, "venster": 16, "onderweg": 2}`.
   - `stuk` = MTU − 7 (3 bytes ATT, 4 bytes offset), minstens 16. Een pakket is hoogstens
     514 bytes (MTU 517 − 3); een groter pakket gooit de ESP weg.
   - **400**: kapotte body, `grootte` 0 of groter dan een slot (4 MB), sha256 geen 64 hextekens.
   - **409** `er loopt al een OTA`: via BLE of via WiFi (`/ota/upload`).
   - **500**: de lopende firmware is nog niet goedgekeurd (de eerste ~30 s na een start), of
     wissen mislukt.
2. Pakketten op `ota`: `[offset u32 LE][data]`, met hoogstens `stuk` databytes per pakket.
   Pakketten zonder lopende OTA negeert de ESP.
3. Na elke `venster` pakketten een notify op `ota`: `{"ontvangen": n}`. Stuur hoogstens
   `onderweg` vensters vooruit (voorbij `n`), dus `venster × onderweg × stuk` bytes.
   - Komt `{"ontvangen": n, "gat": true}`, stuur dan opnieuw vanaf `n`.
   - Komt er 3 s geen melding, stuur dan opnieuw vanaf de laatste `n`.
4. Na het laatste byte controleert de ESP de sha256 en het image. Klopt alles, dan komt
   `{"klaar": true}` en herstart de ESP na 2 s. Bij een fout komt `{"fout": "..."}` en draait de
   boot door. Na 15 s zonder data breekt de ESP zonder melding af.
5. Afbreken: `verzoek` `POST /ota/afbreken`. Antwoord altijd `{"ok": true}`; een lopende OTA
   stopt en de USB-host gaat weer aan.
6. Na de herstart moet de app opnieuw verbinden. De nieuwe firmware keurt zichzelf goed als hij
   ~30 s draait met Bluetooth of WiFi aan. Start hij 3 keer zonder goedkeuring (crash, of geen
   Bluetooth en geen WiFi), dan zet de firmware zelf de vorige terug (`net::proef_rollback`).

Het bestand is `flstrboot.bin`. Op de site staan sha256 en versie in `manifest.json`.
