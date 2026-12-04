//! De laatste logregels in het geheugen, voor `GET /api/log` en de webpagina.
//! De logger schrijft ook gewoon naar de seriële poort, zoals `EspLogger`.
//! Alleen de Rust-logs (`log::info!` enz.); de C-logs van ESP-IDF gaan alleen
//! naar de seriële poort.

use std::collections::VecDeque;
use std::sync::Mutex;

/// Hoeveel regels er bewaard blijven, en hoe lang een regel mag zijn
const REGELS: usize = 150;
const LENGTE: usize = 200;

/// Ringbuffer met de laatste [`REGELS`] logregels, genummerd
pub struct Regels {
    regels: VecDeque<(u32, String)>,
    /// Nummer van de volgende regel; de webpagina vraagt alleen wat daarna kwam
    volgende: u32,
}

impl Regels {
    pub const fn new() -> Self {
        Self { regels: VecDeque::new(), volgende: 0 }
    }

    pub fn voeg_toe(&mut self, mut tekst: String) {
        if tekst.len() > LENGTE {
            let mut eind = LENGTE;
            while !tekst.is_char_boundary(eind) {
                eind -= 1;
            }
            tekst.truncate(eind);
            tekst.push('…');
        }
        if self.regels.len() == REGELS {
            self.regels.pop_front();
        }
        self.regels.push_back((self.volgende, tekst));
        self.volgende = self.volgende.wrapping_add(1);
    }

    /// De regels vanaf nummer `na`, en het nummer om de volgende keer mee te vragen
    pub fn sinds(&self, na: u32) -> (Vec<(u32, String)>, u32) {
        let nieuw = self.regels.iter().filter(|(nr, _)| *nr >= na).cloned().collect();
        (nieuw, self.volgende)
    }
}

/// Het logboek van de firmware; de logger schrijft hierin, `GET /api/log` leest het
pub static LOGBOEK: Mutex<Regels> = Mutex::new(Regels::new());

#[cfg(target_os = "espidf")]
mod logger {
    use esp_idf_svc::log::{EspIdfLogFilter, EspLogger};
    use log::{Level, Log, Metadata, Record};

    struct Logger(EspLogger);

    static LOGGER: Logger = Logger(EspLogger::new(EspIdfLogFilter::new()));

    impl Log for Logger {
        fn enabled(&self, metadata: &Metadata) -> bool {
            self.0.enabled(metadata)
        }

        fn log(&self, record: &Record) {
            self.0.log(record);
            if !self.enabled(record.metadata()) || record.level() > Level::Info {
                return;
            }
            let s = unsafe { esp_idf_svc::sys::esp_timer_get_time() } / 1_000_000;
            let niveau = &record.level().as_str()[..1];
            let tekst = format!("{s:>5} {niveau} {}: {}", record.target(), record.args());
            // try_lock: nooit blijven hangen als een log midden in een andere log valt
            if let Ok(mut l) = super::LOGBOEK.try_lock() {
                l.voeg_toe(tekst);
            }
        }

        fn flush(&self) {}
    }

    /// In plaats van `EspLogger::initialize_default()`
    pub fn start() {
        log::set_logger(&LOGGER).map(|()| LOGGER.0.filter().initialize()).unwrap();
        // Bij een volle NimBLE-zendbuffer maakt notify_with een leeg pakket; NimBLE leest dan
        // het kenmerk "zonder verbinding" en esp32-nimble meldt "the conn handle does not
        // exist", bij elke nieuwe poging van ble::stuur(). Onschuldig; blijft de buffer
        // echt vol, dan logt stuur() zelf een waarschuwing.
        let _ = LOGGER.0.filter().set_target_level("esp32_nimble::server::ble_characteristic", log::LevelFilter::Error);
    }
}

#[cfg(target_os = "espidf")]
pub use logger::start;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn alleen_nieuwe_regels() {
        let mut l = Regels::new();
        l.voeg_toe("a".into());
        l.voeg_toe("b".into());
        let (regels, volgende) = l.sinds(0);
        assert_eq!(regels, vec![(0, "a".into()), (1, "b".into())]);
        l.voeg_toe("c".into());
        assert_eq!(l.sinds(volgende), (vec![(2, "c".into())], 3));
    }

    #[test]
    fn oudste_regels_vallen_eraf() {
        let mut l = Regels::new();
        for i in 0..REGELS + 10 {
            l.voeg_toe(i.to_string());
        }
        let (regels, _) = l.sinds(0);
        assert_eq!(regels.len(), REGELS);
        assert_eq!(regels[0], (10, "10".into()));
    }

    #[test]
    fn lange_regel_afgekapt_op_tekengrens() {
        let mut l = Regels::new();
        l.voeg_toe("é".repeat(LENGTE));
        let (regels, _) = l.sinds(0);
        assert!(regels[0].1.len() <= LENGTE + '…'.len_utf8());
        assert!(regels[0].1.ends_with('…'));
    }
}
