# Handleiding Fluisterboot

Hoe je met de Fluisterboot vaart: aanzetten, de controller, de knoppen op het kastje, het
scherm, de leds, WiFi, Bluetooth en de webpagina, en wat te doen als iets niet werkt.

De details van elke instelling staan in de [handleiding instellingen](INSTELLINGEN.md); de API in
de [API-spec](api/openapi.yaml). Op de boot zelf staat een korte versie op
`http://flstrboot.local/handleiding` (werkt zonder internet).

---

## 1. Het kastje

Het besturingskastje is een bootje. Vanaf de spiegel (achterkant) gezien:

| Wat | Waar |
|---|---|
| **ACCU** (XT60, stekker) | spiegel: naar de accu |
| **MOTOR** (XT60, bus) | spiegel: naar de motor. Niet te verwisselen met ACCU |
| **STUUR** | kabel naar het servohuis op de motor (12 V, GND, signaal) |
| **Scherm** (e-paper) | op de kajuit |
| Knopjes **1, 2, 3**, **RST** en de schuif **1/0** | op het dak van de kajuit. in deze handleiding knop 1, 2 en 3, zoals op het kastje (het EE04 zelf noemt ze KEY1–KEY3, de firmware KEY0–KEY2); 1/0 is aan/uit van het EE04 |
| **Dongle van de controller** | in de slede bovenop; de knop schuift hem erin of eruit |
| **Leds** | 17 stuks rondom in de bumper |

---

## 2. Aanzetten

1. Accu en motor aansluiten. Het kastje start meteen.
2. Bij het opstarten (schuif 1/0 op 1) staat alles veilig: gas 0, relais op vooruit, servo zonder kracht.
3. Na een crash, watchdog-herstart of spanningsdip flitsen de leds **3× rood**.
4. Zonder controller draait er een **oranje komeet** rond de boot.
5. Zet de controller aan (8BitDo: schuif op **2.4G**). Verbindt hij, dan draait er 2 s een
   **regenboog** rond en verschijnt het profiel linksonder op het scherm.

Het roer beweegt pas bij het eerste stuurcommando. Daarvoor weet de firmware niet waar de servo
staat, dus de eerste beweging kan een kleine sprong zijn.

---

## 3. Varen met de controller

Standaardprofiel (8BitDo Ultimate 2.4G). De controller is gespiegeld: met alleen de linker- of
alleen de rechterhelft kun je alles.

| Functie | Links | Rechts |
|---|---|---|
| **Roer** | linkerstick ↔ | rechterstick ↔ |
| **Gas een stap op** | D-pad ↑ | Y |
| **Gas een stap neer** | D-pad ↓ | A |
| **STOP: gas meteen 0** | L | R |
| **Roer naar het midden** | − | |
| **Accu tonen** (8 s) | − en + samen | |

Heb je een eigen profiel, dan kunnen de toetsen anders zijn. `/handleiding` op de boot laat
altijd de toetsen van het actieve profiel zien.

**Gas** gaat in stappen. Standaard 5 stappen vooruit (20–40–60–80–100 %) en 3 achteruit
(20–40–60 %).
- Elke druk is één stap; vasthouden telt als één.
- Onder stap 0 is achteruit. Van vooruit naar achteruit kost dus altijd een extra druk bij 0.
- Bij een wissel van richting gaat het gas eerst naar 0. Het relais klikt pas na een halve
  seconde om, en na nog een halve seconde komt het gas terug. Dat is zo bedoeld.

**Roer.** Het roer draait tot ±75°. Er zijn twee roermodi (per profiel in te stellen):
- **Snelheid** (standaard): de stick *verschuift* het roer; loslaten = het roer blijft staan.
  Een kleine uitslag stuurt fijn, volle uitslag gaat in 2 s van links naar rechts.
- **Terugveer**: de stick *is* de roerstand; loslaten = terug naar het midden.

De servo draait nooit met een ruk. Hij trekt geleidelijk op en remt af, en doet hooguit één
hele slag in 2 s.

**Controller weg** (batterij leeg, buiten bereik): het gas gaat meteen naar 0 en het scherm
toont CONTROLLER WEG / GAS UIT. Het roer blijft staan waar het stond.

---

## 4. Knoppen op het kastje

| Knop | Kort drukken | 3 s vasthouden |
|---|---|---|
| **knop 1** | QR-code op het scherm aan/uit (gaat na 2 min vanzelf weg) | eigen hotspot **Fluisterboot** aan (tot een herstart), met QR om te verbinden |
| **knop 2** | volgend profiel (wordt onthouden) | spiekbriefje op het scherm, met een QR naar de handleiding |
| **knop 3** | **STOP**: gas meteen 0 | Bluetooth-koppelmodus (60 s); **10 s** vasthouden: herstarten |

| Combinatie | Wat |
|---|---|
| **knop 1 + knop 2** samen 5 s | **fabrieksinstellingen**: gas uit, alle instellingen en profielen terug naar de standaard. Thuisnetwerk en wachtwoorden blijven staan. Na het loslaten herstart de boot |
| **knop 1** vasthouden bij het aanzetten | flashmodus: de USB-C blijft een seriële poort voor de pc. De controller werkt dan niet |
| **RST** | herstart |
| **BOOT** (op de XIAO zelf) vasthouden + **RST** | noodflashmodus, als de firmware helemaal niet meer reageert; kastje open |

---

## 5. Het scherm

```
┌──────────────────────────────────┐
│ ▲ VOORUIT          GAS      60 % │
│                                  │
│ ROER ├─────────┼███──────────┤   │
│ 75%      15 % rechts        8A   │
├──────────────────────────────────┤
│ ● Standaard ● PCA ● 192.168.1.50 │
└──────────────────────────────────┘
```

- **Bovenaan:** richting (VOORUIT / NEUTRAAL / ACHTERUIT) en het gas in %. Met de toets
  *accu tonen*: **ACCU 75 %** en **nog 1u40 varen**.
- **Roerbalk** vanuit het midden, met de roerstand in % (100 % = ±75°).
- **Linksonder** de laadtoestand van de accu (stappen van 5 %), of de spanning als er nog geen schatting is; **rechtsonder** de
  motorstroom (`>35A` = boven het meetbereik).
- **Statusregel:** een dicht bolletje is in orde, een open bolletje niet. Van links naar rechts:
  controller (met de naam van het profiel), PCA9685 (de print die gas, relais en servo aanstuurt),
  en WiFi met het IP-adres.
- **Zonder controller** staat rechts een QR-code (zie §7).

Het 2,66"-scherm ververst in ~0,5 s; staat het beeld 10 s stil, dan ververst het één keer
helemaal (even knipperen) tegen inbranden.

---

## 6. De leds

| Wat je ziet | Betekenis |
|---|---|
| balk vanuit het midden van de spiegel naar één kant | roerstand; bij vol roer loopt hij om de hoek door naar voren |
| **groen** / **rood** / zwak **wit** | vooruit / achteruit / neutraal; feller = meer gas |
| **oranje komeet** rond de boot | geen controller en geen besturing via WiFi |
| **regenboog** rond (2 s) | controller verbonden |
| **peilglas** vanaf de spiegel naar voren (8 s) | accu: hoe verder naar voren, hoe voller. Groen > 50 %, oranje 20–50 %, rood eronder; alleen de middelste rood = leeg |
| **paars ademen** | toetsen toewijzen op de webpagina; de controller stuurt dan niet |
| middelste led op de spiegel **knippert rood** | PCA9685 weg of net een I²C-fout (10 s) |
| middelste led op de spiegel **knippert oranje** | het werkgeheugen (intern RAM) is onder 20 KB geweest; gaat weg na een herstart |
| **3× rood** bij het opstarten | herstart na een crash, watchdog of spanningsdip |
| **blauwe balk** loopt rond vol, dan **groen** | firmware-update bezig / klaar, herstart volgt |

De helderheid stel je in op de webpagina (standaard 30 %, 0 = uit).

---

## 7. WiFi

De boot kent twee manieren van verbinden:

| | Thuisnetwerk | Eigen hotspot "Fluisterboot" |
|---|---|---|
| Wanneer | bij het opstarten, als het netwerk er is | als het thuisnetwerk niet lukt, of na **knop 1 3 s** |
| Adres | `http://flstrboot.local/` of het IP-adres op het scherm | `http://192.168.71.1/` |
| Wachtwoord | van je thuisnetwerk | het AP-wachtwoord (minstens 8 tekens) |

Zonder AP-wachtwoord van minstens 8 tekens komt er geen hotspot: een open netwerk waarmee
iedereen de boot kan besturen is niet de bedoeling. De boot vaart ook zonder WiFi gewoon: de
besturing wacht nooit op het netwerk.

**Op het water verbinden met de telefoon:**
1. Houd **knop 1 3 s** vast. De hotspot gaat aan en het scherm toont een QR-code met de
   WiFi-gegevens; het wachtwoord staat er ook als tekst naast.
2. Scan de QR: de telefoon verbindt met "Fluisterboot".
3. De QR verandert in een link: scan hem opnieuw en de webpagina opent.

De hotspot blijft aan tot een herstart; daarna probeert de boot eerst weer het thuisnetwerk.

**Thuis:** druk knop 1 kort. De QR met de link naar de webpagina verschijnt, met het adres eronder.

**WiFi-gegevens wijzigen:** op de webpagina onder *Instellingen*. Ze gelden na een herstart.
Laat je het wachtwoordveld leeg, dan blijft het oude staan.

**Tip:** de dongle van de controller zendt ook op 2,4 GHz. Haperende WiFi of een mislukte update?
Houd de dongle uit de buurt van de antenne.

### Bluetooth

Zonder WiFi kan de telefoon ook via Bluetooth bij de boot. Dat gaat met de bedienpagina
(`bedien.html` op de site van het project, via https) in **Chrome, Edge of Samsung Internet** op
Android. Firefox en Brave kennen geen Web Bluetooth. Je kunt de pagina op het beginscherm zetten;
hij werkt dan ook zonder internet.

**De eerste keer koppelen:**
1. Houd **knop 3 3 s** vast. De koppelmodus staat 60 s aan en het scherm toont een pincode van
   6 cijfers.
2. Druk op de pagina op **Verbinden** en kies *Fluisterboot*.
3. Tik de pincode in als de telefoon erom vraagt.

Daarna verbindt de pagina zelf, ook na verbreken of een firmware-update. Zonder koppelmodus kan
geen nieuwe telefoon koppelen. Er is één verbinding tegelijk.

Via Bluetooth werkt alles van de webpagina (§8), zonder wachtwoord: wie gekoppeld is, heeft de
pincode op het scherm gezien. Bij de geavanceerde instellingen (WiFi, wachtwoorden, servo) vraagt
de pagina eerst of je het zeker weet. Valt de verbinding weg terwijl de telefoon stuurt, dan gaat
het gas meteen naar 0.

---

## 8. De webpagina

Open `http://flstrboot.local/` (thuis) of `http://192.168.71.1/` (hotspot).

| Deel | Wat |
|---|---|
| **Status** | bron (controller, WiFi, Bluetooth of geen), gas, roer, servo, profiel, PCA, accu, stroom, temperatuur, WiFi, versie |
| **Besturen via WiFi** | − en + voor de gasstap, een schuif voor het roer, STOP en Roer midden |
| **Instellingen** | WiFi, gasstappen, relaispauze, roer en servo, leds, accu |
| **Profielen** | toetsen van de controller toewijzen |
| **Logboek** | de laatste meldingen van de firmware |
| **Beheer** | wachtwoord, firmware bijwerken, herstarten |

**Wachtwoord.** Via WiFi vraagt alles wat iets verandert het API-wachtwoord (`api_wachtwoord`
onder *Instellingen*; het staat alleen in de boot). Vul het één keer in onder *Beheer*; de browser
onthoudt het. STOP werkt altijd, ook zonder wachtwoord. Via Bluetooth is geen wachtwoord nodig.

**Besturen met de telefoon** werkt alleen als er geen controller verbonden is: de controller gaat
altijd voor. De pagina stuurt elke 0,3 s een commando. Valt de verbinding meer dan 1 s weg
(telefoon op slot, buiten bereik), dan gaat het gas naar 0; het roer blijft staan. De roerschuif
is altijd de roerstand, ook in de snelheidsmodus. Loslaten = midden.

**Toetsen toewijzen** (*Profielen*):
1. kies een profiel, of maak een kopie en geef die een naam;
2. druk **+ toewijzen** bij een functie en daarna de knop op de controller;
3. kies de roerassen, eventueel *omkeren*, en de roermodus;
4. **opslaan**.

Zolang je toewijst ademen de leds paars, staat het gas uit en stuurt de controller niet. De
pagina laat live zien welke knoppen je indrukt en hoe ver de assen uitslaan.

**Accu kiezen:** onder *Instellingen* staat een lijstje accu's (naam, soort lood of LiFePO4,
capaciteit). Kies welke er in de boot zit; de laadtoestand wordt dan opnieuw uit de rustspanning
bepaald.

**Meetlog:** `http://flstrboot.local/api/meetlog` geeft de laatste 10 minuten spanning, stroom,
gas en roer als CSV, 10 metingen per seconde. Handig om achteraf te zien wat de accu deed.
Op de bedienpagina staat onder *Logboek* een knop voor de meetlog en een voor het **logboek**
(tekstbestand met alle regels die de boot nog bewaart); beide werken via WiFi en via Bluetooth.

---

## 9. Accu en vaartijd

Vraagt de meetprint (ADS1115 met spannings- en stroomsensor).
- De **laadtoestand** komt uit de spanning als de accu rust: bij het aanzetten, en telkens na
  2 minuten zonder gas. Tijdens het varen telt de boot het verbruik (Ah) bij.
- **Lood**accu's (auto, vrachtwagen) tellen als leeg bij 50 %: dieper ontladen kost levensduur.
  LiFePO4 mag tot 10 %.
- De **vaartijd** rekent met de gemiddelde stroom van de laatste minuten. Die verschijnt pas na
  een stukje varen.
- **Opvragen:** − en + samen op de controller. Dan 8 s een peilglas op de leds en de % en
  vaartijd op het scherm. Ook op de webpagina en in `/api/status`.

---

## 10. Veiligheid

- **Stoppen kan altijd:** STOP op de controller (L of R), **knop 3** op het kastje, of STOP op de
  webpagina (zonder wachtwoord). Het gas gaat meteen naar 0.
- Het **relais schakelt nooit onder gas**. Zonder stroom of na een storing staat de motor op
  vooruit, maar met gas 0.
- Valt de **controller of de WiFi** weg: gas 0.
- Loopt de **firmware vast**: de watchdog herstart binnen 2 s en zet alles eerst veilig.
- Is de **PCA9685** onbereikbaar (losse draad, storing), dan knippert de middelste led op de
  spiegel rood en probeert de firmware elke seconde opnieuw.
- **Ontkoppelen van het roer:** rondselknop eraf, rondsel omgekeerd terugzetten. De motor draait
  dan vrij met de hand (zie `mechaniek/stuurkop/README.md`).

---

## 11. Problemen oplossen

| Probleem | Wat te doen |
|---|---|
| Controller doet niets | Kwam de regenboog? Nee: controller aan en op 2.4G? Dongle eruit en erin, of knop 3 10 s (herstart) |
| Controller verbindt, maar knoppen doen iets anders | ander profiel actief (knop 2, naam linksonder), of opnieuw toewijzen op de webpagina |
| Roer staat scheef | druk − (roer midden). Blijft het scheef: `servo_midden_us` afstellen (INSTELLINGEN §2.3) |
| Roer draait de verkeerde kant op | `servo_omkeren` op de webpagina, of *omkeren* in het profiel |
| Relais klikt, motor hapert | Logboek op de webpagina: PCA-fouten wijzen op een storing op I²C (draadjes, voeding) |
| Middelste spiegelled knippert rood | PCA9685 niet bereikbaar: de I²C-draadjes en de 5 V op de gaatjesprint controleren |
| Geen hotspot na knop 1 3 s | er is geen AP-wachtwoord van minstens 8 tekens ingesteld |
| `flstrboot.local` werkt niet | gebruik het IP-adres rechtsonder op het scherm (sommige Android-telefoons kennen `.local` niet) |
| Webpagina zegt "X-Password" | wachtwoord invullen onder *Beheer* |
| Leds knipperen willekeurig | slechte verbinding in de ketting: `firmware/build.sh --ledtest` en kijk welke led als eerste verkeerd doet |
| Alles hangt | knop 3 10 s, RESET, of de stroom eraf |
| Instellingen helemaal verknoeid | knop 1 + knop 2 5 s: fabrieksinstellingen (WiFi en wachtwoorden blijven) |
| Wachtwoord of WiFi kwijt | via Bluetooth koppelen (§7) en onder *Instellingen* opnieuw invullen |
| Bluetooth: "Verbinden" vindt niets | Chrome, Edge of Samsung Internet gebruiken, Bluetooth en *Apparaten in de buurt* toestaan; is er al een andere telefoon verbonden? |
| Bluetooth: koppelen lukt niet | eerst knop 3 3 s (koppelmodus, 60 s); de pincode staat dan op het scherm |

---

## 12. Firmware bijwerken

- **Via WiFi:** op de webpagina onder *Beheer* het bestand `flstrboot.bin` kiezen, of
  `firmware/build.sh --ota` op de pc. De leds lopen blauw vol, daarna groen en een herstart.
- **Via Bluetooth:** op de bedienpagina onder *Beheer* een bestand kiezen of de nieuwste van de
  site nemen (~1 min), of `firmware/build.sh --ble-ota` op de pc.
- Een nieuwe firmware keurt zichzelf pas goed als hij ~30 s draait met WiFi of Bluetooth. Lukt dat
  3 starts achter elkaar niet, dan start de boot weer de vorige.
- **Via USB** (de eerste keer, of als WiFi niet werkt): USB-C naar de pc, knop 1 vasthouden en
  RESET, dan `firmware/build.sh`. Bouwen en flashen: zie de README.
