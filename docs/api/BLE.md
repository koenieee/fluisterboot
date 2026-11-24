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

## Kenmerken

Alle UUID's: `9a60ff5X-030a-4471-87e9-37afddc7d93d`, met X:

| X | Naam | Soort | Inhoud |
|---|---|---|---|
| `a` | `status` | read + notify, 2× per s | compacte status als JSON, in stukken |
| `b` | `antwoord` | notify | `{"code": 200, "json": {...}}` in stukken |
| `c` | `verzoek` | write | `{"m": "GET"\|"POST", "p": "/api/...", "b": {...}}` in stukken |
| `d` | `besturen` | write zonder antwoord | 2 bytes, zie onder |
| `e` | `ota` | write zonder antwoord + notify | firmware bijwerken, zie onder |

Zet eerst notify aan op `status`, `antwoord` en `ota`, en stuur dan pas verzoeken.

## Stukken (`verzoek`, `antwoord`, `status`)

Een bericht gaat in stukken van hoogstens 180 bytes: `[vlag][data...]`. Vlag `1` = laatste
stuk, `0` = er komt meer. Een leeg bericht is `[1]`. Een heel bericht is hoogstens 4096 bytes.
Een fout (onbekende vlag, te lang) gooit weg wat de ESP al had.

Er staat geen id in een verzoek: stuur het volgende verzoek pas na het antwoord op het vorige.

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

1. `verzoek` `POST /ota/begin` met `{"grootte": n, "sha256": "<64 hex>"}`. Het antwoord is
   `{"ok": true, "stuk": <databytes per pakket>, "venster": 16}`.
2. Pakketten op `ota`: `[offset u32 LE][data]`, met hoogstens `stuk` databytes per pakket.
3. Na elke 16 pakketten een notify op `ota`: `{"ontvangen": n}`. Stuur hoogstens 2 vensters
   vooruit (voorbij `n`).
   - Komt `{"ontvangen": n, "gat": true}`, stuur dan opnieuw vanaf `n`.
   - Komt er 3 s geen melding, stuur dan opnieuw vanaf de laatste `n`.
4. Na het laatste byte komt `{"klaar": true}` en herstart de ESP. Bij een fout komt `{"fout": "..."}`.
   Na 15 s zonder data breekt de ESP af.
5. Na de herstart moet de app opnieuw verbinden. De nieuwe firmware keurt zichzelf pas goed na
   30 s met BLE en netwerk erbij. Gaat dat 3 starts mis, dan komt de vorige firmware terug.

Het bestand is `flstrboot.bin`. Op de site staan sha256 en versie in `manifest.json`.
