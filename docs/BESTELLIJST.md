# Bestellijst en koopdelen

Stand 23-11-2026. [x] = binnen of in gebruik, [ ] = nog nodig.

## Elektronica

- [x] Seeed **XIAO ESP32-S3 Plus** + **XIAO ePaper Display Board EE04**, met U.FL-antenne
- [x] **Waveshare 2,66"** zwart-wit e-paper (SSD1680, 152 × 296, 24-pins)
- [x] **PCA9685** 16 kanalen (Adafruit 815 of kloon), **level shifter** 4 kanalen (BSS138)
- [x] **relaismodule** 1 kanaal (JQC-3FF, actief-laag)
- [x] 2× **XL4015 5A** step-down met stroombegrenzer (logica 5,1 V; reserve)
- [x] **motorcontroller** 10–55 V 60 A (kale print, potmeteringang)
- [x] **ADS1115** 4 kanalen 16 bit — [Bens Electronics](https://www.benselectronics.nl/products/ads1115-analoge-uitbreiding-4-kanaals-16bit)
- [x] **stroomsensor** DC 35 A (WCS1800, kabel door het gat) — [Bens Electronics](https://www.benselectronics.nl/products/stroomsensor-ac-25a-dc-35a)
- [x] **spanningssensor** 0–25 V, **MCP9701** temperatuursensor
- [x] 17× **WS2812D-F5** diffuus 5 mm (+ reserve) — [Bens Electronics](https://www.benselectronics.nl/products/ws2812d-rgb-5mm-led-diffuus); lintkabel AWG28
- [x] **ventilator** 30×30×10, 5 V, tweedraads
- [ ] **logic-level N-MOSFET** voor de ventilator (AO3400 of AOD4184-moduletje; geen IRF520), als hij schakelbaar moet
- [ ] **2k2** + **100 µF** (gasfilter), 2× **2k2** (I²C-pull-ups), elco's 1000 µF (leds, ingang)
- [x] **8BitDo Ultimate 2.4G** met dongle, korte **OTG-kabel** (haakse USB-C → USB-A-bus)

## Servo en stuurkop

- [x] **AGFRC B53DHS** servo, 19 kg·cm bij 6 V, 25T
- [x] **FEICHAO 8A UBEC** 6 V (7–25,5 V in)
- [x] metalen **servoschijf 25T** (Ø 20, 4× M3 op steek Ø 14) + 4 zelftappers Ø 1,9
- [ ] kabel 3 × 0,75 mm², rond Ø 4–6,5 (past in de PG7-wartel): 12 V, GND, signaal
- [ ] **zekering 5 A** in de 12 V naar de UBEC, met waterdichte houder
- [x] **kabelwartel PG7**
- [ ] RVS (A2/A4): 4× M3×40 + moer (servohuis), 2× M5×35 + 1× M5×10 + moeren (klem),
      M6-bout + 2 moeren (rondselknop); zie de koopdelen in `mechaniek/stuurkop/stuur_slinger.py`
- [ ] strook fietsbinnenband (pakking)

## Behuizing (bootkastje)

- [x] 2× **XT60U** (accu → kastje, kastje → motor)
- [ ] **2K-lijm**, schuimtape ~0,8 mm (onder het e-paperglas), M3 zelftappend
- [x] **PETG** (Bambu Lab); zie `mechaniek/bootkastje/README.md` voor printinstellingen

## Instellen

XL4015 voor de logica zonder last instellen met de multimeter: 5,1 V, stroomgrens ~2,4 A
(ingang accu 11,5–13,5 V).
