//! Ledbumper: 17 losse WS2812D-F5 (5 mm) in de poortjes van de bumper van het bootkastje
//! (mechaniek/bootkastje, ketting en knipmaten: ledketting.py). Data rechtstreeks uit GPIO8
//! (XIAO pin 10, draadje) naar DIN van led 0; 5V en GND van de XL4015. Zie README §7.
//!
//! Het bootje staat voor je met de spiegel (stekkers) naar je toe. De ketting begint voor aan
//! stuurboord, loopt naar achter, over de spiegel en aan bakboord weer naar voren:
//!
//! Gelijk verdeeld over de omtrek (~35 mm, `led_plekken()` in boot.py); alleen bij de hoeken
//! achter is de stap groter, daar zit het klikslot.
//!
//! | led  | plek                             | `plek()` |
//! |------|----------------------------------|----------|
//! | 0–1  | boeg stuurboord, van voor af     | 8, 7     |
//! | 2–6  | stuurboord, van voor naar achter | 6 … 2    |
//! | 7–9  | spiegel, van rechts naar links   | 1 … −1   |
//! | 10–14| bakboord, van achter naar voor   | −2 … −6  |
//! | 15–16| boeg bakboord, tot voor          | −7, −8   |
//!
//! Roer: een balk vanuit het midden van de spiegel naar de kant van de uitslag; bij vol roer
//! loopt hij om de hoek door tot voor. Kleur: groen vooruit, rood achteruit, wit neutraal;
//! hoe meer gas, hoe feller. Zonder controller draait een komeet rond de boot (oranje kop,
//! rode staart, 2 s per rondje);
//! verbindt er een, dan draait er 2 s een regenboog rond de boot.
//! Storingen: paars ademen = knoppen toewijzen; middelste led knippert rood = PCA9685 weg
//! of net een I²C-fout; 3× rood flitsen bij het opstarten = herstart na crash, watchdog
//! of spanningsdip. OTA: een blauwe balk loopt rond de boot vol, groen bij klaar.
//! `led_omkeren` spiegelt links en rechts (ketting andersom gelegd).

use crate::bediening::Richting;

pub const AANTAL: usize = 17;
/// Leds aan één kant van het midden: 1 op de spiegel, 5 op de zijkant, 2 om de boeg
const HALF: i32 = 8;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Rgb(pub u8, pub u8, pub u8);

const UIT: Rgb = Rgb(0, 0, 0);
const GROEN: Rgb = Rgb(0, 255, 0);
const ROOD: Rgb = Rgb(255, 0, 0);
/// Neutraal is een aanwijzing, geen licht: een kwart
const WIT: Rgb = Rgb(64, 64, 64);
const ORANJE: Rgb = Rgb(255, 90, 0);
const PAARS: Rgb = Rgb(160, 0, 255);

/// Wat de leds laten zien; komt uit de besturing
#[derive(Clone, Debug, PartialEq)]
pub struct Toestand {
    pub gas: u8,
    pub richting: Richting,
    /// −100 (links) … 100 (rechts)
    pub roer: i8,
    /// Controller of WiFi stuurt; anders draait de oranje komeet
    pub bron: bool,
    /// 0–100 %; 0 = leds uit
    pub helderheid: u8,
    pub omkeren: bool,
    /// Knoppen toewijzen op de webpagina: paars ademen
    pub leren: bool,
    /// PCA9685 weg of net een I²C-fout: de middelste led knippert rood
    pub storing: bool,
    /// Intern RAM sinds het opstarten ooit onder 20 KB (`net::RAM_GRENS`): de middelste led
    /// knippert oranje tot een herstart. PCA-storing (rood) gaat voor.
    pub ram_krap: bool,
    /// Accu tonen (toetscombinatie): bruikbaar 0–100 %; gaat voor alles behalve toewijzen
    pub accu: Option<u8>,
}

/// Plek van led `i` langs de bumper: −8 (voor bakboord) … 0 (midden spiegel) … 8 (voor stuurboord)
pub fn plek(i: usize) -> i32 {
    HALF - i as i32
}

/// Eén keer in- en uitademen (paars, knoppen toewijzen)
pub const ADEM_MS: u32 = 2500;
/// Zonder bron: zo lang doet de komeet over één rondje om de boot
pub const KOMEET_MS: u32 = 2000;
/// Lengte van de staart in leds; loopt van oranje naar rood en dooft uit
const STAART: u32 = 9;
/// Zo lang draait de regenboog na het verbinden: twee rondjes
pub const REGENBOOG_MS: u32 = 2000;
const RONDJE_MS: u32 = 1000;
/// Zo lang mag de controller weg zijn zonder komeet en zonder nieuwe regenboog. De 8BitDo-ontvanger
/// meldt zich eerst als Switch-pad en ~3 s later opnieuw als X-input (17-10-2026).
pub const HAPERING_MS: u32 = 5000;

/// Verbinden en weggaan zoals de leds het tonen: een korte onderbreking telt niet.
/// Alleen voor de leds; de besturing zet het gas wel meteen uit.
#[derive(Default)]
pub struct Verbinding {
    getoond: bool,
    verbonden_op: Option<u32>,
    weg_sinds: Option<u32>,
}

impl Verbinding {
    /// Elk beeld met de echte bron. Geeft (bron zoals getoond, ms sinds verbinden).
    pub fn stap(&mut self, bron: bool, nu_ms: u32) -> (bool, Option<u32>) {
        if bron {
            if !self.getoond {
                self.verbonden_op = Some(nu_ms);
            }
            self.getoond = true;
            self.weg_sinds = None;
        } else if self.getoond {
            let weg = *self.weg_sinds.get_or_insert(nu_ms);
            if nu_ms.wrapping_sub(weg) >= HAPERING_MS {
                self.getoond = false;
                self.verbonden_op = None;
            }
        }
        (self.getoond, self.verbonden_op.map(|v| nu_ms.wrapping_sub(v)))
    }
}

/// 0–100 %: zacht in en uit, nooit helemaal uit (5 %). Smoothstep (geen knik bovenin en
/// onderin), dan kwadratisch, want lineair lijkt het oog vooral fel.
pub fn adem(tijd_ms: u32) -> u32 {
    let fase = tijd_ms % ADEM_MS;
    let x = 2 * fase.min(ADEM_MS - fase) * 1000 / ADEM_MS; // 0 → 1000 → 0
    let glad = x * x / 1000 * (3000 - 2 * x) / 1000; // 0 … 1000
    5 + 95 * glad * glad / 1_000_000
}

/// Komeet rond de boot: oranje kop, staart naar rood en uitdovend. De kop schuift tussen
/// twee leds over (in 1/256 led), zodat hij vloeiend loopt.
pub fn komeet(tijd_ms: u32) -> [Rgb; AANTAL] {
    const N: u32 = AANTAL as u32 * 256;
    let kop = (tijd_ms % KOMEET_MS) * N / KOMEET_MS;
    let mut leds = [UIT; AANTAL];
    for (i, led) in leds.iter_mut().enumerate() {
        // Hoe ver led i achter de kop zit, in 1/256 led (rond de omtrek)
        let d = (kop + N - i as u32 * 256) % N;
        let licht = if d > N - 256 {
            // de led net voor de kop gaat al aan
            d - (N - 256)
        } else if d < STAART * 256 {
            let f = 256 - d / STAART;
            f * f / 256
        } else {
            0
        };
        let mix = |a: u8, b: u8| (a as u32 * (STAART * 256 - d.min(STAART * 256)) + b as u32 * d.min(STAART * 256)) / (STAART * 256);
        let k = Rgb(mix(ORANJE.0, ROOD.0) as u8, mix(ORANJE.1, ROOD.1) as u8, mix(ORANJE.2, ROOD.2) as u8);
        *led = Rgb((k.0 as u32 * licht / 256) as u8, (k.1 as u32 * licht / 256) as u8, (k.2 as u32 * licht / 256) as u8);
    }
    leds
}

/// Kleurenwiel: 0–359° → vol verzadigd
pub fn kleur(hoek: u32) -> Rgb {
    let h = hoek % 360;
    let op = (h % 60 * 255 / 60) as u8;
    let af = 255 - op;
    match h / 60 {
        0 => Rgb(255, op, 0),
        1 => Rgb(af, 255, 0),
        2 => Rgb(0, 255, op),
        3 => Rgb(0, af, 255),
        4 => Rgb(op, 0, 255),
        _ => Rgb(255, 0, af),
    }
}

/// De kleuren in kettingvolgorde. `tijd_ms` loopt door (voor het ademen); `verbonden_ms`
/// is de tijd sinds de controller (of WiFi) verbond, voor de regenboog.
pub fn beeld(t: &Toestand, tijd_ms: u32, verbonden_ms: Option<u32>) -> [Rgb; AANTAL] {
    let mut leds = [UIT; AANTAL];
    // Gas: een kwart licht bij stilstand, vol bij vol gas
    let helderheid = t.helderheid.min(100) as u32;
    let mut sterkte = helderheid;
    if t.leren {
        leds = [PAARS; AANTAL];
        sterkte = sterkte * adem(tijd_ms) / 100;
    } else if let Some(pct) = t.accu {
        leds = accu_balk(pct, t.omkeren);
        sterkte = sterkte.max(30);
    } else if !t.bron {
        leds = komeet(tijd_ms);
    } else if let Some(v) = verbonden_ms.filter(|v| *v < REGENBOOG_MS) {
        // Rond de boot, de hele regenboog over de omtrek
        let draai = v * 360 / RONDJE_MS;
        for (i, led) in leds.iter_mut().enumerate() {
            *led = kleur(draai + i as u32 * 360 / AANTAL as u32);
        }
    } else {
        let kleur = match t.richting {
            Richting::Vooruit => GROEN,
            Richting::Achteruit => ROOD,
            Richting::Neutraal => WIT,
        };
        if t.richting != Richting::Neutraal {
            sterkte = sterkte * (25 + 75 * t.gas.min(100) as u32 / 100) / 100;
        }
        // Roer: tot hoeveel plekken naast het midden; naar boven afgerond, zodat een kleine
        // uitslag al te zien is
        let r = t.roer.clamp(-100, 100) as i32;
        let bereik = r.signum() * ((r.abs() * HALF + 99) / 100);
        for (i, led) in leds.iter_mut().enumerate() {
            let p = if t.omkeren { -plek(i) } else { plek(i) };
            if p == 0 || (p.signum() == bereik.signum() && p.abs() <= bereik.abs()) {
                *led = kleur;
            }
        }
    }
    let schaal = |Rgb(r, g, b): Rgb, s: u32| {
        let c = |c: u8| (c as u32 * s / 100) as u8;
        Rgb(c(r), c(g), c(b))
    };
    let mut leds = leds.map(|c| schaal(c, sterkte));
    // Storing over alles heen, zonder ademen of gas: 1 Hz
    if (t.storing || t.ram_krap) && !t.leren {
        let midden = (0..AANTAL).find(|i| plek(*i) == 0).unwrap();
        let k = if t.storing { ROOD } else { ORANJE };
        leds[midden] = if tijd_ms % 1000 < 500 { schaal(k, helderheid) } else { UIT };
    }
    leds
}

/// Accu als peilglas: vanaf het midden van de spiegel aan beide kanten naar voren gevuld,
/// vol = de hele boot. Groen boven 50 %, oranje tot 20 %, rood daaronder; leeg = alleen het
/// midden rood.
pub fn accu_balk(pct: u8, omkeren: bool) -> [Rgb; AANTAL] {
    let pct = pct.min(100) as i32;
    let kleur = match pct {
        51.. => GROEN,
        20..=50 => ORANJE,
        _ => ROOD,
    };
    // Naar boven afgerond: 1 % is al de eerste plek naast het midden
    let tot = (pct * HALF + 99) / 100;
    let mut leds = [UIT; AANTAL];
    for (i, led) in leds.iter_mut().enumerate() {
        let p = if omkeren { -plek(i) } else { plek(i) };
        if p.abs() <= tot {
            *led = kleur;
        }
    }
    leds
}

/// OTA-voortgang voor de leds: 0 = geen update, anders procent + 1 (1 … 101). Gezet door
/// `net.rs`; de strip leest hem elk beeld.
pub static OTA: std::sync::atomic::AtomicU8 = std::sync::atomic::AtomicU8::new(0);
const OTA_KLEUR: Rgb = Rgb(0, 120, 255);

/// Zet de OTA-voortgang (`None` = klaar of mislukt, gewone beeld terug)
pub fn ota_voortgang(procent: Option<u8>) {
    OTA.store(procent.map_or(0, |p| p.min(100) + 1), std::sync::atomic::Ordering::Relaxed);
}

/// OTA: een blauwe balk die rond de boot volloopt, in kettingvolgorde; de laatste led
/// gaat geleidelijk aan. De rest gloeit zwak blauw. Bij 100 % alles groen (herstart).
pub fn ota_beeld(procent: u8, helderheid: u8) -> [Rgb; AANTAL] {
    let s = helderheid.clamp(30, 100) as u32;
    let schaal = |Rgb(r, g, b): Rgb, f: u32| {
        let c = |c: u8| (c as u32 * f / 256 * s / 100) as u8;
        Rgb(c(r), c(g), c(b))
    };
    if procent >= 100 {
        return [schaal(GROEN, 256); AANTAL];
    }
    let vol = procent as u32 * AANTAL as u32 * 256 / 100;
    let mut leds = [UIT; AANTAL];
    for (i, led) in leds.iter_mut().enumerate() {
        let f = vol.saturating_sub(i as u32 * 256).min(256);
        *led = schaal(OTA_KLEUR, f.max(16));
    }
    leds
}

/// Herstart na een crash, watchdog of spanningsdip: zo vaak rood flitsen bij het opstarten
pub const CRASH_FLITSEN: u32 = 3;
pub const FLITS_MS: u32 = 300;

/// Rood flitsen na een crash: aan, uit, aan, ... (`CRASH_FLITSEN` keer), daarna `None`
pub fn crash_beeld(tijd_ms: u32, helderheid: u8) -> Option<[Rgb; AANTAL]> {
    let flits = tijd_ms / FLITS_MS;
    if flits >= 2 * CRASH_FLITSEN {
        return None;
    }
    let s = helderheid.clamp(30, 100) as u32;
    Some([if flits % 2 == 0 { Rgb((255 * s / 100) as u8, 0, 0) } else { UIT }; AANTAL])
}

#[cfg(target_os = "espidf")]
pub use strip::start;

#[cfg(target_os = "espidf")]
mod strip {
    use std::sync::mpsc::{channel, RecvTimeoutError, Sender};
    use std::time::{Duration, Instant};

    use anyhow::Result;
    use esp_idf_svc::sys;
    use esp_idf_svc::hal::{
        gpio::Gpio8,
        rmt::{
            config::{MemoryAccess, TransmitConfig, TxChannelConfig},
            encoder::{BytesEncoder, BytesEncoderConfig},
            PinState, Pulse, PulseTicks, Symbol, TxChannelDriver,
        },
        units::FromValueType,
    };

    use super::{beeld, crash_beeld, Rgb, Toestand, AANTAL};

    /// 50 beelden per seconde, voor het ademen, de komeet en de regenboog
    const STAP: Duration = Duration::from_millis(20);

    /// Start de strip-thread. Stuur een `Toestand` als er iets verandert.
    pub fn start(pin: Gpio8<'static>) -> Result<Sender<Toestand>> {
        // 10 MHz: 1 tick = 0,1 µs. WS2812B: 0 = 0,3 hoog + 0,9 laag, 1 = 0,9 + 0,3
        // 17-10-2026: al het RMT-geheugen (4 x 48 bits) voor dit kanaal. Met 48 vulde een interrupt de 408 bits
        // per beeld in 8 keer bij; kwam die te laat (USB-host, WiFi), dan hield de lijn > 50 µs laag, de leds
        // sloten het beeld halverwege af en de rest van de bytes kwam bij de eerste leds: random blinkjes.
        // DMA zou het hele beeld in één keer klaarzetten, maar dan vond de USB-host geen interrupt meer
        // (ESP_ERR_NOT_FOUND).
        let mut kanaal = TxChannelDriver::new(
            pin,
            &TxChannelConfig {
                resolution: 10.MHz().into(),
                memory_access: MemoryAccess::Indirect { memory_block_symbols: 192 },
                ..Default::default()
            },
        )?;
        let (tx, rx) = channel::<Toestand>();
        std::thread::Builder::new()
            .name("leds".into())
            .stack_size(4 * 1024)
            .spawn(move || {
            let _stack = crate::stack::meld("leds");
                let puls = |stand, ticks| Pulse::new(stand, PulseTicks::new(ticks).unwrap());
                let config = BytesEncoderConfig {
                    bit0: Symbol::new(puls(PinState::High, 3), puls(PinState::Low, 9)),
                    bit1: Symbol::new(puls(PinState::High, 9), puls(PinState::Low, 3)),
                    msb_first: true,
                    ..Default::default()
                };
                let mut encoder = match BytesEncoder::with_config(&config) {
                    Ok(e) => e,
                    Err(e) => return log::warn!("Leds: encoder: {e}"),
                };
                let stuur = |kanaal: &mut TxChannelDriver, encoder: &mut BytesEncoder, leds: [Rgb; AANTAL]| {
                    // GRB, zoals de WS2812D (en WS2812B) ze verwacht
                    let mut bytes = [0u8; AANTAL * 3];
                    for (b, rgb) in bytes.chunks_exact_mut(3).zip(leds) {
                        b.copy_from_slice(&[rgb.1, rgb.0, rgb.2]);
                    }
                    if let Err(e) = kanaal.send_and_wait(encoder, &bytes, &TransmitConfig::default()) {
                        log::warn!("Leds: {e}");
                    }
                };
                // Test (feature ledtest): 10 s alles vol wit (zakt de 5V ergens weg?), dan één
                // lopend wit lichtje, 2 s per led (tot welke led komt de data goed aan?), en
                // weer opnieuw. Gewone beeldjes van 17 leds; een lange trein (1000 leds,
                // 30 ms van de 40) hield de RMT-interrupt zo bezig dat de WiFi wegviel.
                #[cfg(feature = "ledtest")]
                {
                    const WIT_MS: u128 = 10_000;
                    const LED_MS: u128 = 2000;
                    let begin = Instant::now();
                    let mut vorige = usize::MAX;
                    loop {
                        let t = begin.elapsed().as_millis() % (WIT_MS + LED_MS * AANTAL as u128);
                        // AANTAL = alles wit, anders de led van het lopende lichtje
                        let i = if t < WIT_MS { AANTAL } else { ((t - WIT_MS) / LED_MS) as usize };
                        if i != vorige {
                            if i == AANTAL {
                                log::info!("Ledtest: alles wit");
                            } else {
                                log::info!("Ledtest: led {}", i + 1);
                            }
                            vorige = i;
                        }
                        let mut leds = [Rgb(0, 0, 0); AANTAL];
                        if i == AANTAL {
                            leds = [Rgb(255, 255, 255); AANTAL];
                        } else {
                            leds[i] = Rgb(128, 128, 128);
                        }
                        stuur(&mut kanaal, &mut encoder, leds);
                        std::thread::sleep(STAP);
                    }
                }
                // Herstart na een crash, watchdog of spanningsdip: eerst rood flitsen
                let reden = unsafe { sys::esp_reset_reason() };
                if [
                    sys::esp_reset_reason_t_ESP_RST_PANIC,
                    sys::esp_reset_reason_t_ESP_RST_INT_WDT,
                    sys::esp_reset_reason_t_ESP_RST_TASK_WDT,
                    sys::esp_reset_reason_t_ESP_RST_WDT,
                    sys::esp_reset_reason_t_ESP_RST_BROWNOUT,
                ]
                .contains(&reden)
                {
                    log::warn!("Leds: herstart na crash of spanningsdip (reden {reden}), rood flitsen");
                    let begin = Instant::now();
                    while let Some(leds) = crash_beeld(begin.elapsed().as_millis() as u32, 50) {
                        stuur(&mut kanaal, &mut encoder, leds);
                        std::thread::sleep(STAP);
                    }
                }
                // Tot de eerste toestand: uit
                let mut toestand = Toestand {
                    gas: 0,
                    richting: crate::bediening::Richting::Neutraal,
                    roer: 0,
                    bron: false,
                    helderheid: 0,
                    omkeren: false,
                    leren: false,
                    storing: false,
                    ram_krap: false,
                    accu: None,
                };
                let begin = Instant::now();
                let mut verbinding = super::Verbinding::default();
                loop {
                    match rx.recv_timeout(STAP) {
                        Ok(t) => toestand = t,
                        Err(RecvTimeoutError::Timeout) => {}
                        Err(RecvTimeoutError::Disconnected) => return,
                    }
                    // Alleen de nieuwste toestand tekenen: anders loopt er bij veel roerstappen een
                    // wachtrij op en lopen de leds seconden achter
                    while let Ok(t) = rx.try_recv() {
                        toestand = t;
                    }
                    let nu = begin.elapsed().as_millis() as u32;
                    let (bron, verbonden) = verbinding.stap(toestand.bron, nu);
                    let leds = match super::OTA.load(std::sync::atomic::Ordering::Relaxed) {
                        0 => beeld(&Toestand { bron, ..toestand }, nu, verbonden),
                        p => super::ota_beeld(p - 1, toestand.helderheid),
                    };
                    stuur(&mut kanaal, &mut encoder, leds);
                }
            })?;
        Ok(tx)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn toestand(gas: u8, richting: Richting, roer: i8) -> Toestand {
        Toestand { gas, richting, roer, bron: true, helderheid: 100, omkeren: false, leren: false, storing: false, ram_krap: false, accu: None }
    }

    fn aan(leds: &[Rgb]) -> Vec<i32> {
        let mut p: Vec<i32> = leds.iter().enumerate().filter(|(_, c)| **c != UIT).map(|(i, _)| plek(i)).collect();
        p.sort();
        p
    }

    #[test]
    fn plekken_lopen_van_stuurboord_naar_bakboord() {
        assert_eq!(plek(0), 8);
        assert_eq!(plek(8), 0);
        assert_eq!(plek(AANTAL - 1), -8);
    }

    #[test]
    fn roer_recht_alleen_midden() {
        let l = beeld(&toestand(0, Richting::Neutraal, 0), 0, None);
        assert_eq!(aan(&l), vec![0]);
        assert_eq!(l[8], WIT);
    }

    #[test]
    fn roer_links_en_rechts() {
        // vol links: de hele bakboordkant, om de hoek tot voor
        let l = beeld(&toestand(100, Richting::Vooruit, -100), 0, None);
        assert_eq!(aan(&l), (-8..=0).collect::<Vec<_>>());
        // half rechts: de spiegel en de eerste drie op de zijkant
        let l = beeld(&toestand(100, Richting::Achteruit, 50), 0, None);
        assert_eq!(aan(&l), vec![0, 1, 2, 3, 4]);
        assert_eq!(l[4], ROOD);
        // kleine uitslag laat al één led zien
        let l = beeld(&toestand(0, Richting::Neutraal, -10), 0, None);
        assert_eq!(aan(&l), vec![-1, 0]);
    }

    #[test]
    fn omkeren_spiegelt() {
        let mut t = toestand(100, Richting::Vooruit, -100);
        t.omkeren = true;
        assert_eq!(aan(&beeld(&t, 0, None)), (0..=8).collect::<Vec<_>>());
    }

    #[test]
    fn gas_maakt_feller() {
        let groen = |gas| beeld(&toestand(gas, Richting::Vooruit, 0), 0, None)[8].1;
        assert_eq!(groen(0), 63);
        assert_eq!(groen(100), 255);
        assert!(groen(50) > groen(20));
    }

    #[test]
    fn ademen_zacht_in_en_uit() {
        assert_eq!(adem(0), 5);
        assert_eq!(adem(ADEM_MS / 2), 100);
        // stijgt elke stap, zonder sprongen
        let mut vorige = adem(0);
        for t in (0..=ADEM_MS / 2).step_by(20) {
            let a = adem(t);
            assert!(a >= vorige && a - vorige <= 5, "{t}: {vorige} → {a}");
            vorige = a;
        }
    }

    #[test]
    fn zonder_bron_komeet_draait_rond() {
        let mut t = toestand(60, Richting::Vooruit, 30);
        t.bron = false;
        let kop = |l: [Rgb; AANTAL]| (0..AANTAL).max_by_key(|i| l[*i].0 as u32 + l[*i].1 as u32).unwrap();
        let l = beeld(&t, 0, None);
        assert_eq!(kop(l), 0);
        // kop oranje, staart roder, ver erachter uit
        assert_eq!(l[0], ORANJE);
        assert!(l[AANTAL - 4].1 * 3 < l[AANTAL - 4].0, "{:?}", l[AANTAL - 4]);
        assert_eq!(l[AANTAL - STAART as usize], UIT);
        assert_eq!(l[8], UIT);
        // na een kwart rondje een kwart verder, na een rondje terug
        assert_eq!(kop(beeld(&t, KOMEET_MS * 4 / AANTAL as u32 + 1, None)), 4);
        assert_eq!(beeld(&t, KOMEET_MS, None), l);
    }

    #[test]
    fn regenboog_na_verbinden() {
        let t = toestand(0, Richting::Neutraal, 0);
        let l = beeld(&t, 0, Some(0));
        assert_eq!(aan(&l).len(), AANTAL);
        assert_eq!(l[0], Rgb(255, 0, 0));
        assert!(l[0] != l[AANTAL / 2]);
        // draait rond: na een kwart rondje is led 0 niet meer rood
        assert!(beeld(&t, 0, Some(250))[0] != l[0]);
        // daarna gewoon het roer
        assert_eq!(aan(&beeld(&t, 0, Some(REGENBOOG_MS))), vec![0]);
    }

    #[test]
    fn korte_onderbreking_geen_nieuwe_regenboog() {
        let mut v = Verbinding::default();
        assert_eq!(v.stap(false, 0), (false, None));
        assert_eq!(v.stap(true, 1000), (true, Some(0)));
        // 8BitDo: Switch-pad weg, 3 s later terug als X-input: geen komeet, regenboog loopt door
        assert_eq!(v.stap(false, 4000), (true, Some(3000)));
        assert_eq!(v.stap(false, 6999), (true, Some(5999)));
        assert_eq!(v.stap(true, 7000), (true, Some(6000)));
        // echt weg: na HAPERING_MS de komeet, en bij terugkomst een nieuwe regenboog
        v.stap(false, 10_000);
        assert_eq!(v.stap(false, 10_000 + HAPERING_MS), (false, None));
        assert_eq!(v.stap(true, 20_000), (true, Some(0)));
    }

    #[test]
    fn toewijzen_paars_ademen() {
        let mut t = toestand(0, Richting::Neutraal, 0);
        t.bron = false;
        t.leren = true;
        t.storing = true;
        // paars over de hele omtrek, ook de middelste (storing telt niet tijdens toewijzen)
        assert!(beeld(&t, ADEM_MS / 2, None).iter().all(|c| *c == PAARS));
        assert!(beeld(&t, 0, None)[0].0 < PAARS.0 / 10);
    }

    #[test]
    fn storing_knippert_middelste_rood() {
        let mut t = toestand(100, Richting::Vooruit, 100);
        t.storing = true;
        let aan = beeld(&t, 0, None);
        assert_eq!(aan[8], ROOD);
        assert_eq!(aan[7], GROEN);
        assert_eq!(beeld(&t, 500, None)[8], UIT);
        // ook zonder bron, op volle helderheid i.p.v. mee te ademen
        t.bron = false;
        assert_eq!(beeld(&t, 0, None)[8], ROOD);
    }

    #[test]
    fn ram_krap_knippert_middelste_oranje_storing_gaat_voor() {
        let mut t = toestand(100, Richting::Vooruit, 100);
        t.ram_krap = true;
        assert_eq!(beeld(&t, 0, None)[8], ORANJE);
        assert_eq!(beeld(&t, 500, None)[8], UIT);
        t.storing = true;
        assert_eq!(beeld(&t, 0, None)[8], ROOD);
    }

    #[test]
    fn crash_drie_keer_rood() {
        let aan: Vec<bool> = (0..2 * CRASH_FLITSEN)
            .map(|f| crash_beeld(f * FLITS_MS + 10, 100).unwrap()[0] != UIT)
            .collect();
        assert_eq!(aan, [true, false, true, false, true, false]);
        assert_eq!(crash_beeld(0, 100).unwrap()[5], ROOD);
        assert!(crash_beeld(2 * CRASH_FLITSEN * FLITS_MS, 100).is_none());
        // helderheid 0 of laag: toch te zien
        assert!(crash_beeld(0, 0).unwrap()[0].0 > 0);
    }

    #[test]
    fn ota_balk_loopt_rond_vol() {
        let zwak = ota_beeld(0, 100)[0];
        assert!(ota_beeld(0, 100).iter().all(|c| *c == zwak) && zwak != UIT);
        let half = ota_beeld(50, 100);
        assert_eq!(half[0], Rgb(0, 120, 255));
        assert_eq!(half[7], Rgb(0, 120, 255));
        assert!(half[8].2 > zwak.2 && half[8].2 < 255, "{:?}", half[8]);
        assert_eq!(half[9], zwak);
        assert!(ota_beeld(100, 100).iter().all(|c| *c == GROEN));
        // helderheid 0: toch te zien
        assert!(ota_beeld(50, 0)[0] != UIT);
    }

    #[test]
    fn kleurenwiel() {
        assert_eq!(kleur(0), Rgb(255, 0, 0));
        assert_eq!(kleur(120), Rgb(0, 255, 0));
        assert_eq!(kleur(240), Rgb(0, 0, 255));
        assert_eq!(kleur(360), kleur(0));
    }

    #[test]
    fn helderheid_schaalt_en_nul_is_uit() {
        let mut t = toestand(100, Richting::Vooruit, 0);
        t.helderheid = 20;
        assert_eq!(beeld(&t, 0, None)[8], Rgb(0, 51, 0));
        t.helderheid = 0;
        assert!(beeld(&t, 0, None).iter().all(|c| *c == UIT));
    }

    #[test]
    fn accu_als_peilglas() {
        let aan = |l: &[Rgb; AANTAL]| l.iter().filter(|c| **c != UIT).count();
        assert_eq!(aan(&accu_balk(100, false)), AANTAL);
        assert_eq!(aan(&accu_balk(0, false)), 1);
        assert_eq!(accu_balk(0, false).iter().find(|c| **c != UIT), Some(&ROOD));
        assert_eq!(aan(&accu_balk(50, false)), 9);
        assert!(accu_balk(50, false).contains(&ORANJE));
        assert!(accu_balk(80, false).contains(&GROEN));
        // Gaat voor het gewone beeld, ook zonder bron
        let mut t = toestand(0, Richting::Neutraal, 0);
        t.bron = false;
        t.accu = Some(100);
        assert!(beeld(&t, 0, None).iter().all(|c| c.1 > 0));
    }
}
