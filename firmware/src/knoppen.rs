//! De drie knoppen op het EE04 (actief laag, 10k pull-up en 100 nF op de print):
//! Op het kastje heten ze knop 1, 2, 3 (KEY0 = knop 1, KEY1 = knop 2, KEY2 = knop 3); het EE04
//! zelf drukt KEY1–KEY3. Teksten voor de gebruiker (scherm, handleiding) gebruiken 1, 2, 3.
//!
//! | Knop | GPIO | Kort                       | Lang (3 s)  | 10 s |
//! |------|------|----------------------------|-------------|------|
//! | KEY0 | 2    | QR-scherm aan/uit          | eigen hotspot | |
//! | KEY1 | 3    | volgend profiel, opgeslagen| spiekbriefje op het scherm | |
//! | KEY2 | 5    | STOP: gas meteen 0         | koppelmodus (Bluetooth) | herstarten |
//!
//! KEY0 en KEY1 samen 5 s vasthouden: fabrieksinstellingen. Gas uit, alles terug naar
//! de standaard behalve thuisnetwerk en wachtwoorden (`Instellingen::fabriek`), en
//! zodra beide knoppen los zijn een herstart (met KEY0 nog ingedrukt
//! zou hij in de flashmodus opstarten). De korte druk van die twee telt dan niet.
//!
//! Bij het opstarten gaat de ESP altijd eerst naar het thuisnetwerk; KEY0 lang zet
//! daarna het eigen access point aan (tot een herstart), met de QR om te verbinden.
//!
//! KEY0 ingedrukt bij het opstarten blijft de flashmodus (zie `main.rs`).
//! GPIO3 is een strapping-pin, maar alleen voor de JTAG-bron: indrukken bij
//! het opstarten kan geen kwaad.

use std::time::{Duration, Instant};

#[cfg(target_os = "espidf")]
use {
    crate::besturing::Melding,
    crate::instellingen::{self, Instellingen},
    anyhow::Result,
    esp_idf_svc::hal::gpio::{Gpio3, Gpio5, Input, PinDriver, Pull},
    esp_idf_svc::nvs::EspDefaultNvsPartition,
    std::sync::{mpsc::Sender, Arc, Mutex},
};

#[cfg(target_os = "espidf")]
const PERIODE: Duration = Duration::from_millis(20);
/// Zo lang moet een knop stabiel zijn voordat hij telt; de 100 nF doet de rest
const DENDER: Duration = Duration::from_millis(40);
const LANG: Duration = Duration::from_secs(3);
/// KEY2 zo lang: herstarten
const ZEER_LANG: Duration = Duration::from_secs(10);
/// KEY0 + KEY1 zo lang: fabrieksinstellingen
const FABRIEK: Duration = Duration::from_secs(5);

#[cfg(target_os = "espidf")]
pub struct Knoppen {
    pub key0: PinDriver<'static, Input>,
    pub key1: Gpio3<'static>,
    pub key2: Gpio5<'static>,
}

#[cfg(target_os = "espidf")]
/// Wat de knoppen-thread nodig heeft om een profiel op te slaan
pub struct Opslag {
    pub nvs: EspDefaultNvsPartition,
    pub inst: Arc<Mutex<Instellingen>>,
}

#[cfg(target_os = "espidf")]
pub fn start(k: Knoppen, tx: Sender<Melding>, opslag: Opslag) -> Result<()> {
    let key1 = PinDriver::input(k.key1, Pull::Floating)?;
    let key2 = PinDriver::input(k.key2, Pull::Floating)?;
    let key0 = k.key0;
    std::thread::Builder::new()
        .name("knoppen".into())
        .stack_size(5 * 1024) // gemeten 23-11-2026 (stackmeting, alles aangesloten): 1,8 KB; was 6 KB
        .spawn(move || {
            let _stack = crate::stack::meld("knoppen");
            let mut knoppen = [Knop::default(), Knop::default(), Knop::default()];
            let mut combi = Combi::default();
            loop {
                std::thread::sleep(PERIODE);
                let nu = Instant::now();
                let laag = [key0.is_low(), key1.is_low(), key2.is_low()];
                let drukken: Vec<_> = knoppen.iter_mut().zip(&laag).map(|(k, &l)| k.lees(l, nu)).collect();
                let (samen, fabriek) = combi.lees(knoppen[0].ingedrukt, knoppen[1].ingedrukt, nu);
                if fabriek {
                    log::warn!("KEY0 + KEY1: fabrieksinstellingen");
                    let _ = tx.send(Melding::Stop);
                    let nieuw = opslag.inst.lock().unwrap_or_else(|e| e.into_inner()).fabriek();
                    if let Err(e) = instellingen::opslaan(&opslag.nvs, &nieuw) {
                        log::warn!("Fabrieksinstellingen opslaan mislukt: {e:#}");
                    }
                    while key0.is_low() || key1.is_low() {
                        std::thread::sleep(PERIODE);
                    }
                    std::thread::sleep(Duration::from_millis(200));
                    unsafe { esp_idf_svc::sys::esp_restart() };
                }
                for (i, druk) in drukken.into_iter().enumerate() {
                    if samen && i < 2 {
                        continue;
                    }
                    match (i, druk) {
                        (0, Some(Druk::Kort)) => {
                            log::info!("KEY0: QR-scherm");
                            let _ = tx.send(Melding::Koppelscherm);
                        }
                        (0, Some(Druk::Lang)) => {
                            log::info!("KEY0 lang: eigen hotspot");
                            crate::net::hotspot();
                            let _ = tx.send(Melding::Hotspot);
                        }
                        (1, Some(Druk::Kort)) => volgend_profiel(&opslag, &tx),
                        (1, Some(Druk::Lang)) => {
                            log::info!("KEY1 lang: spiekbriefje");
                            let _ = tx.send(Melding::Handleiding);
                        }
                        (2, Some(Druk::Kort)) => {
                            log::info!("KEY2: STOP");
                            let _ = tx.send(Melding::Stop);
                        }
                        (2, Some(Druk::Lang)) => {
                            log::info!("KEY2 lang: koppelmodus");
                            let _ = tx.send(Melding::Koppelmodus);
                        }
                        (2, Some(Druk::ZeerLang)) => {
                            log::info!("KEY2 10 s: herstarten");
                            let _ = tx.send(Melding::Stop);
                            std::thread::sleep(Duration::from_millis(200));
                            unsafe { esp_idf_svc::sys::esp_restart() };
                        }
                        _ => {}
                    }
                }
            }
        })?;
    Ok(())
}

#[cfg(target_os = "espidf")]
fn volgend_profiel(opslag: &Opslag, tx: &Sender<Melding>) {
    let mut inst = opslag.inst.lock().unwrap();
    let nieuw = match inst.volgend_profiel() {
        Ok(n) => n,
        Err(e) => return log::warn!("KEY1: profiel wisselen mislukt: {e:#}"),
    };
    if let Err(e) = instellingen::opslaan(&opslag.nvs, &nieuw) {
        log::warn!("KEY1: profiel niet opgeslagen: {e:#}");
    }
    log::info!("KEY1: profiel {}", nieuw.profiel);
    *inst = nieuw.clone();
    let _ = tx.send(Melding::Instellingen(nieuw));
}

/// KEY0 en KEY1 tegelijk. Vanaf het moment dat ze samen ingedrukt zijn tot ze
/// allebei los zijn, telt hun eigen druk niet.
#[derive(Default)]
struct Combi {
    vanaf: Option<Instant>,
    samen: bool,
    gemeld: bool,
}

impl Combi {
    /// Ontdenderde standen in; uit: (eigen druk negeren, fabrieksinstellingen nu)
    fn lees(&mut self, key0: bool, key1: bool, nu: Instant) -> (bool, bool) {
        let mut fabriek = false;
        if key0 && key1 {
            self.samen = true;
            let t = *self.vanaf.get_or_insert(nu);
            if !self.gemeld && nu.duration_since(t) >= FABRIEK {
                self.gemeld = true;
                fabriek = true;
            }
        } else {
            self.vanaf = None;
        }
        let samen = self.samen;
        if !key0 && !key1 {
            self.samen = false;
            self.gemeld = false;
        }
        (samen, fabriek)
    }
}

#[derive(Debug, PartialEq)]
pub(crate) enum Druk {
    Kort,
    /// 3 s vastgehouden
    Lang,
    /// 10 s vastgehouden (na `Lang`)
    ZeerLang,
}

#[derive(Default)]
pub(crate) struct Knop {
    /// Ontdenderde stand
    ingedrukt: bool,
    /// Sinds wanneer de ruwe stand anders is dan `ingedrukt`
    anders_sinds: Option<Instant>,
    /// Sinds wanneer ingedrukt, en welke lange druk al gemeld is
    vanaf: Option<(Instant, Gemeld)>,
}

/// Welke lange druk al gemeld is sinds het indrukken
#[derive(Clone, Copy, PartialEq)]
enum Gemeld {
    Niets,
    Lang,
    ZeerLang,
}

impl Knop {
    /// Kort bij loslaten, lang zodra hij 3 s vastgehouden is, zeer lang na 10 s
    /// (loslaten telt na een lange druk niet meer)
    pub(crate) fn lees(&mut self, ruw: bool, nu: Instant) -> Option<Druk> {
        if ruw == self.ingedrukt {
            self.anders_sinds = None;
        } else if nu.duration_since(*self.anders_sinds.get_or_insert(nu)) >= DENDER {
            self.ingedrukt = ruw;
            self.anders_sinds = None;
            if ruw {
                self.vanaf = Some((nu, Gemeld::Niets));
            } else if let Some((_, gemeld)) = self.vanaf.take() {
                return (gemeld == Gemeld::Niets).then_some(Druk::Kort);
            }
        }
        let (t, gemeld) = self.vanaf.as_mut()?;
        let duur = nu.duration_since(*t);
        match gemeld {
            Gemeld::Niets if duur >= LANG => {
                *gemeld = Gemeld::Lang;
                Some(Druk::Lang)
            }
            Gemeld::Lang if duur >= ZEER_LANG => {
                *gemeld = Gemeld::ZeerLang;
                Some(Druk::ZeerLang)
            }
            _ => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Speelt een reeks (ms, ingedrukt) af met stappen van 20 ms, zoals de thread
    fn speel(stappen: &[(u64, bool)]) -> Vec<(u64, Druk)> {
        let t0 = Instant::now();
        let mut knop = Knop::default();
        let mut uit = Vec::new();
        let mut stand = false;
        for ms in (0..=stappen.last().unwrap().0).step_by(20) {
            if let Some(&(_, s)) = stappen.iter().find(|(t, _)| *t == ms) {
                stand = s;
            }
            if let Some(d) = knop.lees(stand, t0 + Duration::from_millis(ms)) {
                uit.push((ms, d));
            }
        }
        uit
    }

    #[test]
    fn kort_telt_bij_loslaten() {
        assert_eq!(speel(&[(100, true), (300, false), (500, false)]), vec![(340, Druk::Kort)]);
    }

    #[test]
    fn dender_telt_niet() {
        let dender = [(100, true), (120, false), (140, true), (160, false), (500, false)];
        assert_eq!(speel(&dender), vec![]);
    }

    /// (ms, key0, key1) in stappen van 20 ms → wanneer fabriek, en of de laatste
    /// stap nog genegeerd werd
    fn combi(stappen: &[(u64, bool, bool)]) -> (Vec<u64>, Vec<u64>) {
        let t0 = Instant::now();
        let mut c = Combi::default();
        let (mut fabriek, mut genegeerd) = (Vec::new(), Vec::new());
        let mut stand = (false, false);
        for ms in (0..=stappen.last().unwrap().0).step_by(20) {
            if let Some(&(_, a, b)) = stappen.iter().find(|(t, ..)| *t == ms) {
                stand = (a, b);
            }
            let (samen, f) = c.lees(stand.0, stand.1, t0 + Duration::from_millis(ms));
            if f {
                fabriek.push(ms);
            }
            if samen {
                genegeerd.push(ms);
            }
        }
        (fabriek, genegeerd)
    }

    #[test]
    fn fabriek_na_vijf_seconden_samen() {
        let (fabriek, _) = combi(&[(0, true, true), (7000, false, false)]);
        assert_eq!(fabriek, vec![5000]);
    }

    #[test]
    fn fabriek_niet_bij_kort_samen_of_een_knop() {
        assert!(combi(&[(0, true, true), (3000, false, false), (6000, false, false)]).0.is_empty());
        assert!(combi(&[(0, true, false), (7000, false, false)]).0.is_empty());
    }

    #[test]
    fn eigen_druk_negeren_tot_beide_los() {
        // KEY1 eerst los, KEY0 later: ook het loslaten van KEY0 telt niet
        let (_, genegeerd) = combi(&[(0, true, true), (1000, true, false), (1500, false, false), (1600, false, false)]);
        assert!(genegeerd.contains(&1480));
        assert!(genegeerd.contains(&1500));
        assert!(!genegeerd.contains(&1520));
    }

    #[test]
    fn lang_na_drie_seconden_en_geen_kort_erachteraan() {
        let uit = speel(&[(0, true), (5000, false), (5500, false)]);
        assert_eq!(uit, vec![(3040, Druk::Lang)]);
    }

    #[test]
    fn zeer_lang_na_tien_seconden_eenmalig() {
        let uit = speel(&[(0, true), (15_000, false), (15_500, false)]);
        assert_eq!(uit, vec![(3040, Druk::Lang), (10_040, Druk::ZeerLang)]);
    }
}
