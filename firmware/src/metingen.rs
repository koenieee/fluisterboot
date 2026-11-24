//! Accuspanning, motorstroom en temperatuur, gemeten door een ADS1115 op de I²C-bus van de PCA
//! (README §8). Hier alleen het rekenwerk, zonder ESP-IDF: de driver staat in `ads1115.rs`.
//!
//! Kanalen (enkelzijdig, tegen GND; de ADS1115 krijgt 5 V, bereik ±6,144 V):
//! (zoals aangesloten, 25-10-2026; eerst A0 accu, A1 stroom, A2 temperatuur, A3 schakeluitgang)
//! - A0 MCP9701: 400 mV bij 0 °C, 19,5 mV/°C
//! - A1 WCS1800, schakeluitgang (DOUT): laag als de stroom boven de grens van het potmetertje komt
//! - A2 WCS1800-stroomsensor, analoge uitgang (AOUT): 2,5 V bij 0 A, 60 mV/A, achteruit eronder
//! - A3 spanningssensor (deler 30k/7k5, ÷5): accuspanning

use serde::{Deserialize, Serialize};

/// ADS1115-kanalen; de indexen hieronder zijn de ingangen A0–A3 (README §8)
pub const KANALEN: usize = 4;
pub const TEMP: usize = 0;
pub const OVERSTROOM: usize = 1;
pub const STROOM: usize = 2;
pub const ACCU: usize = 3;

/// ±6,144 V over 16 bits
pub const VOLT_PER_TEL: f32 = 6.144 / 32768.0;
/// Spanningssensor: 30k boven, 7k5 onder
/// 25-10-2026 geijkt met de multimeter: 13,5 V op de klemmen gaf 2,73 V op S (de ADS las 2,724 V), dus 13,5 / 2,73.
/// Eerst 4,89 uit het schermpje van de voeding, en dat zat ernaast.
pub const ACCU_DELER: f32 = 4.945;
/// WCS1800 (IR65), 60 mV/A; nulpunt is VCC/2 en wordt bijgesteld als het gas uit staat
pub const STROOM_V_PER_A: f32 = 0.060;
pub const STROOM_NUL_V: f32 = 2.5;
/// Buiten dit venster loopt de uitgang tegen de voeding aan (~±40 A): de waarde klopt niet meer
pub const STROOM_VOL: (f32, f32) = (0.2, 4.8);
pub const MCP9701_NUL_V: f32 = 0.400;
pub const MCP9701_V_PER_C: f32 = 0.0195;
/// Schakeluitgang laag = overstroom
pub const OVERSTROOM_V: f32 = 1.0;
/// 25-10-2026 uit (gebruiker): de melding deed niets behalve tonen en het potmetertje stond niet ingesteld. A1 wordt
/// dan niet gelezen en `overstroom` blijft false; DOUT mag aan A1 blijven of los. Terug: true en het potmetertje
/// instellen (nulpunt + grens × 60 mV op de referentiepin van de LM393).
pub const OVERSTROOM_AAN: bool = false;

/// Het kanaal na `kanaal` in de meetvolgorde; zonder overstroommelding wordt A1 overgeslagen.
pub fn volgend_kanaal(kanaal: usize) -> usize {
    let k = (kanaal + 1) % KANALEN;
    if k == OVERSTROOM && !OVERSTROOM_AAN { (k + 1) % KANALEN } else { k }
}
/// Gewicht van een nieuwe meting (eenvoudig voortschrijdend gemiddelde)
const DEMPING: f32 = 0.2;
/// Nulpunt bijstellen: zo langzaam, en alleen binnen ±0,3 V van 2,5 V (een losse draad geeft 0 V)
const NUL_DEMPING: f32 = 0.02;
const NUL_MARGE: f32 = 0.3;

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize)]
pub struct Metingen {
    /// Accuspanning in V
    pub accu_v: f32,
    /// Motorstroom in A; negatief = achteruit
    pub stroom_a: f32,
    /// De stroom is buiten het meetbereik: `stroom_a` is dan de grens, de echte stroom is groter
    pub stroom_vol: bool,
    /// Vermogen uit de accu in W
    pub vermogen_w: f32,
    /// Verbruikt sinds het opstarten, in Ah (achteruit telt ook als verbruik)
    pub verbruik_ah: f32,
    pub temp_c: f32,
    /// Schakeluitgang van de stroomsensor
    pub overstroom: bool,
}

/// Houdt het gemiddelde per kanaal en het nulpunt van de stroomsensor bij.
pub struct Meter {
    volt: [Option<f32>; KANALEN],
    /// Laatste losse meting per kanaal, ongedempt (voor het meetlog)
    ruw: [Option<f32>; KANALEN],
    stroom_nul_v: f32,
    verbruik_ah: f32,
}

impl Default for Meter {
    fn default() -> Self {
        Self::new()
    }
}

impl Meter {
    pub fn new() -> Self {
        Self { volt: [None; KANALEN], ruw: [None; KANALEN], stroom_nul_v: STROOM_NUL_V, verbruik_ah: 0.0 }
    }

    /// Nieuwe ruwe waarde van de ADS1115 voor `kanaal`. `gas_uit`: de motor staat stil, dus de stroom
    /// is 0 en het nulpunt mag bijgesteld worden.
    pub fn meet(&mut self, kanaal: usize, tellen: i16, gas_uit: bool) {
        let v = tellen as f32 * VOLT_PER_TEL;
        let oud = self.volt[kanaal];
        self.ruw[kanaal] = Some(v);
        // De schakeluitgang niet dempen: die moet meteen zichtbaar zijn
        self.volt[kanaal] = Some(match oud {
            Some(o) if kanaal != OVERSTROOM => o + DEMPING * (v - o),
            _ => v,
        });
        if kanaal == STROOM && gas_uit && (v - STROOM_NUL_V).abs() < NUL_MARGE {
            self.stroom_nul_v += NUL_DEMPING * (v - self.stroom_nul_v);
        }
    }

    /// Telt het verbruik op over `seconden` met de huidige stroom.
    pub fn tel_verbruik(&mut self, seconden: f32) {
        if let Some(a) = self.stroom() {
            self.verbruik_ah += a.abs() * seconden / 3600.0;
        }
    }

    fn stroom(&self) -> Option<f32> {
        self.volt[STROOM].map(|v| (v - self.stroom_nul_v) / STROOM_V_PER_A)
    }

    /// (accu V, stroom A) uit de laatste losse metingen, ongedempt
    pub fn ruw(&self) -> Option<(f32, f32)> {
        Some((self.ruw[ACCU]? * ACCU_DELER, (self.ruw[STROOM]? - self.stroom_nul_v) / STROOM_V_PER_A))
    }

    /// `None` tot elk kanaal minstens één keer gemeten is.
    pub fn metingen(&self) -> Option<Metingen> {
        let v = |k: usize| self.volt[k];
        let (accu, stroom, temp, over) = (v(ACCU)?, v(STROOM)?, v(TEMP)?, if OVERSTROOM_AAN { v(OVERSTROOM)? } else { 5.0 });
        let accu_v = accu * ACCU_DELER;
        let stroom_a = (stroom - self.stroom_nul_v) / STROOM_V_PER_A;
        Some(Metingen {
            accu_v,
            stroom_a,
            stroom_vol: !(STROOM_VOL.0..=STROOM_VOL.1).contains(&stroom),
            vermogen_w: accu_v * stroom_a.abs(),
            verbruik_ah: self.verbruik_ah,
            temp_c: (temp - MCP9701_NUL_V) / MCP9701_V_PER_C,
            overstroom: over < OVERSTROOM_V,
        })
    }
}

/// Soort accu, voor de rustspanning bij een laadtoestand en hoe diep hij leeg mag
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum AccuSoort {
    /// Loodaccu (AGM, gel, nat): niet verder dan half leeg, anders gaat hij hard achteruit
    #[default]
    Lood,
    /// LiFePO4: tot 10 % mag
    Lifepo4,
}

impl AccuSoort {
    /// (rustspanning V, laadtoestand %) van leeg naar vol, 12 V-accu, 25 °C
    fn rustspanning(self) -> &'static [(f32, f32)] {
        match self {
            AccuSoort::Lood => &[
                (10.50, 0.0), (11.51, 10.0), (11.66, 20.0), (11.81, 30.0), (11.96, 40.0), (12.10, 50.0),
                (12.24, 60.0), (12.37, 70.0), (12.50, 80.0), (12.62, 90.0), (12.73, 100.0),
            ],
            AccuSoort::Lifepo4 => &[
                (10.0, 0.0), (12.0, 9.0), (12.5, 14.0), (12.8, 17.0), (12.9, 20.0), (13.0, 30.0),
                (13.1, 40.0), (13.2, 70.0), (13.3, 90.0), (13.4, 99.0), (13.6, 100.0),
            ],
        }
    }

    /// Onder deze laadtoestand is de accu "leeg" voor het varen
    pub fn leeg_pct(self) -> f32 {
        match self {
            AccuSoort::Lood => 50.0,
            AccuSoort::Lifepo4 => 10.0,
        }
    }

    /// Laadtoestand uit de rustspanning (lineair tussen de punten van de tabel)
    pub fn pct_bij(self, volt: f32) -> f32 {
        let t = self.rustspanning();
        if volt <= t[0].0 {
            return 0.0;
        }
        for w in t.windows(2) {
            let ((v0, p0), (v1, p1)) = (w[0], w[1]);
            if volt <= v1 {
                return p0 + (p1 - p0) * (volt - v0) / (v1 - v0);
            }
        }
        100.0
    }
}

/// Hoe vol de accu is en hoe lang je nog kunt varen; voor het scherm, de leds en `/api/status`
#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct AccuStand {
    /// Laadtoestand 0–100 %
    pub pct: f32,
    /// Bruikbaar 0–100 %: 0 = op de grens van de soort (lood half leeg), voor de ledbalk
    pub bruikbaar_pct: f32,
    /// Nog te gebruiken tot die grens, in Ah
    pub over_ah: f32,
    /// Gemiddelde stroom tijdens het varen (laatste minuten), in A
    pub gem_stroom_a: f32,
    /// Nog zo lang varen bij die stroom; `None` zolang er nog niet gevaren is
    pub vaartijd_min: Option<u32>,
}

/// Onder deze stroom (elektronica, leds, servo in rust) staat de accu "in rust"
pub const RUST_A: f32 = 1.0;
/// Zo lang in rust voor de spanning weer iets zegt over de laadtoestand
pub const RUST_S: f32 = 120.0;
/// Tijdconstante van de gemiddelde vaarstroom
const VAAR_TAU_S: f32 = 180.0;

/// Laadtoestand: bij het opstarten en na elke rustpauze uit de spanning, daartussen
/// het verbruik (Ah) eraf. De spanning onder stroom zakt in en zegt dan niets.
#[derive(Default)]
pub struct Accu {
    /// (laadtoestand %, verbruik_ah op dat moment) bij de laatste rustmeting
    ijk: Option<(f32, f32)>,
    rust_s: f32,
    gem_a: Option<f32>,
}

impl Accu {
    pub fn new() -> Self {
        Self::default()
    }

    /// Elke ronde: de metingen en de tijd sinds de vorige ronde
    pub fn bij(&mut self, m: &Metingen, seconden: f32, soort: AccuSoort, capaciteit_ah: f32) -> Option<AccuStand> {
        let a = m.stroom_a.abs();
        if a < RUST_A && !m.stroom_vol {
            self.rust_s += seconden;
            // Meteen bij het opstarten (er heeft nog niets gelopen), daarna pas na een rustpauze
            if self.ijk.is_none() || self.rust_s >= RUST_S {
                self.ijk = Some((soort.pct_bij(m.accu_v), m.verbruik_ah));
            }
        } else {
            self.rust_s = 0.0;
            let f = (seconden / VAAR_TAU_S).min(1.0);
            self.gem_a = Some(self.gem_a.map_or(a, |g| g + f * (a - g)));
        }
        let (pct0, ah0) = self.ijk?;
        if capaciteit_ah <= 0.0 {
            return None;
        }
        let pct = (pct0 - (m.verbruik_ah - ah0) / capaciteit_ah * 100.0).clamp(0.0, 100.0);
        let leeg = soort.leeg_pct();
        let over_ah = ((pct - leeg) / 100.0 * capaciteit_ah).max(0.0);
        let gem = self.gem_a.unwrap_or(0.0);
        Some(AccuStand {
            pct,
            bruikbaar_pct: ((pct - leeg) / (100.0 - leeg) * 100.0).clamp(0.0, 100.0),
            over_ah,
            gem_stroom_a: gem,
            vaartijd_min: (gem >= RUST_A).then(|| (over_ah / gem * 60.0).round() as u32),
        })
    }
}

/// Voor het scherm: afronden op `stap`, maar de getoonde waarde houden zolang de ruwe
/// waarde minder dan anderhalve stap ervan af ligt (één stap was te krap voor ±7 min ruis). Zonder die marge wisselde de vaartijd in rust
/// elke seconde tussen 1660 en 1670 min (de laadtoestand wordt dan steeds opnieuw uit de
/// ruisende spanning gehaald) en ververste het e-paper elke seconde (24-11-2026).
pub fn met_marge(ruw: f32, getoond: Option<f32>, stap: f32) -> f32 {
    match getoond {
        Some(g) if (ruw - g).abs() < 1.5 * stap => g,
        _ => (ruw / stap).round() * stap,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn marge_houdt_de_getoonde_waarde_bij_ruis() {
        let mut getoond = None;
        let mut wissels = 0;
        for ruw in [1663.0, 1669.0, 1664.0, 1667.0, 1656.0, 1670.0, 1658.0] {
            let nieuw = met_marge(ruw, getoond, 10.0);
            if getoond.is_some_and(|g| g != nieuw) {
                wissels += 1;
            }
            getoond = Some(nieuw);
        }
        assert_eq!((getoond, wissels), (Some(1660.0), 0));
        // Een echte verandering komt wel door
        assert_eq!(met_marge(1675.0, Some(1660.0), 10.0), 1680.0);
        assert_eq!(met_marge(72.4, None, 5.0), 70.0);
    }

    fn tellen(v: f32) -> i16 {
        (v / VOLT_PER_TEL).round() as i16
    }

    /// Volt in de volgorde accu, stroom, temperatuur, overstroom (niet de kanaalvolgorde)
    fn meter_met(volt: [f32; KANALEN]) -> Meter {
        let mut m = Meter::new();
        for (k, v) in [ACCU, STROOM, TEMP, OVERSTROOM].into_iter().zip(volt) {
            m.meet(k, tellen(v), false);
        }
        m
    }

    #[test]
    fn pas_na_alle_kanalen_een_meting() {
        let mut m = Meter::new();
        m.meet(ACCU, tellen(2.5), false);
        assert!(m.metingen().is_none());
    }

    #[test]
    fn rekenwerk() {
        // 2,5 V op de deler (12,2 V accu), 10 A vooruit, 25 °C, geen overstroom
        let m = meter_met([2.5, 2.5 + 0.6, 0.4 + 25.0 * 0.0195, 5.0]).metingen().unwrap();
        assert!((m.accu_v - 2.5 * ACCU_DELER).abs() < 0.01);
        assert!((m.stroom_a - 10.0).abs() < 0.02);
        assert!((m.vermogen_w - 25.0 * ACCU_DELER).abs() < 0.5);
        assert!((m.temp_c - 25.0).abs() < 0.05);
        assert!(!m.overstroom && !m.stroom_vol);
    }

    #[test]
    fn achteruit_is_negatief() {
        let m = meter_met([2.5, 2.5 - 0.3, 0.9, 5.0]).metingen().unwrap();
        assert!((m.stroom_a + 5.0).abs() < 0.02);
        assert!(m.vermogen_w > 0.0);
    }

    #[test]
    fn buiten_bereik_en_overstroom() {
        // 4,9 V = ~40 A: de sensor loopt tegen de voeding aan
        let m = meter_met([2.5, 4.9, 0.9, 0.2]).metingen().unwrap();
        assert!(m.stroom_vol);
        assert_eq!(m.overstroom, OVERSTROOM_AAN);
    }

    #[test]
    fn nulpunt_alleen_bij_gas_uit() {
        let mut m = Meter::new();
        for _ in 0..500 {
            m.meet(STROOM, tellen(2.53), true);
        }
        assert!((m.stroom_nul_v - 2.53).abs() < 0.001);
        // Met gas: nulpunt blijft, 2,62 V is dan 1,5 A
        for _ in 0..500 {
            m.meet(STROOM, tellen(2.62), false);
        }
        assert!((m.stroom().unwrap() - 1.5).abs() < 0.02);
    }

    #[test]
    fn losse_draad_verschuift_het_nulpunt_niet() {
        let mut m = Meter::new();
        for _ in 0..500 {
            m.meet(STROOM, 0, true);
        }
        assert_eq!(m.stroom_nul_v, STROOM_NUL_V);
    }

    #[test]
    fn verbruik_in_ah() {
        let mut m = meter_met([2.5, 2.5 + 0.6, 0.9, 5.0]);
        for _ in 0..3600 {
            m.tel_verbruik(1.0);
        }
        assert!((m.metingen().unwrap().verbruik_ah - 10.0).abs() < 0.05);
    }

    fn meting(accu_v: f32, stroom_a: f32, verbruik_ah: f32) -> Metingen {
        Metingen { accu_v, stroom_a, verbruik_ah, ..Default::default() }
    }

    #[test]
    fn rustspanning_naar_laadtoestand() {
        assert_eq!(AccuSoort::Lood.pct_bij(12.73), 100.0);
        assert!((AccuSoort::Lood.pct_bij(12.10) - 50.0).abs() < 0.01);
        assert!((AccuSoort::Lood.pct_bij(12.17) - 55.0).abs() < 0.1);
        assert_eq!(AccuSoort::Lood.pct_bij(9.0), 0.0);
        assert_eq!(AccuSoort::Lifepo4.pct_bij(14.0), 100.0);
        assert!((AccuSoort::Lifepo4.pct_bij(13.15) - 55.0).abs() < 0.1);
    }

    #[test]
    fn vaartijd_uit_verbruik_en_gemiddelde_stroom() {
        // Lood 60 Ah, vol in rust: 30 Ah bruikbaar; 10 Ah verbruikt bij 10 A
        let mut accu = Accu::new();
        let st = accu.bij(&meting(12.73, 0.3, 0.0), 0.02, AccuSoort::Lood, 60.0).unwrap();
        assert_eq!((st.pct, st.bruikbaar_pct, st.vaartijd_min), (100.0, 100.0, None));
        let mut st = st;
        for i in 1..=3600 {
            // Onder stroom zakt de spanning in: die telt niet
            st = accu.bij(&meting(11.9, 10.0, i as f32 * 10.0 / 3600.0), 1.0, AccuSoort::Lood, 60.0).unwrap();
        }
        assert!((st.pct - 83.33).abs() < 0.1, "{}", st.pct);
        assert!((st.over_ah - 20.0).abs() < 0.1);
        assert!((st.gem_stroom_a - 10.0).abs() < 0.01);
        assert_eq!(st.vaartijd_min, Some(120));
    }

    #[test]
    fn na_een_rustpauze_opnieuw_uit_de_spanning() {
        let mut accu = Accu::new();
        accu.bij(&meting(12.73, 0.0, 0.0), 0.02, AccuSoort::Lood, 60.0);
        accu.bij(&meting(11.9, 10.0, 5.0), 1.0, AccuSoort::Lood, 60.0);
        // Kort stil: nog het verbruik
        let st = accu.bij(&meting(12.30, 0.2, 5.0), 60.0, AccuSoort::Lood, 60.0).unwrap();
        assert!((st.pct - 91.67).abs() < 0.1);
        // Na 2 min rust telt de spanning weer: 12,24 V = 60 %
        let st = accu.bij(&meting(12.24, 0.2, 5.0), 60.0, AccuSoort::Lood, 60.0).unwrap();
        assert!((st.pct - 60.0).abs() < 0.1);
        // De gemiddelde vaarstroom blijft bewaard voor de vaartijd
        assert_eq!(st.vaartijd_min, Some(36));
    }

    #[test]
    fn leeg_is_de_grens_van_de_soort() {
        let mut accu = Accu::new();
        let st = accu.bij(&meting(12.0, 0.0, 0.0), 0.02, AccuSoort::Lood, 60.0).unwrap();
        assert_eq!((st.bruikbaar_pct, st.over_ah), (0.0, 0.0));
        let mut accu = Accu::new();
        let st = accu.bij(&meting(13.0, 0.0, 0.0), 0.02, AccuSoort::Lifepo4, 100.0).unwrap();
        assert!((st.over_ah - 20.0).abs() < 0.01);
    }


    #[test]
    fn zonder_overstroom_a1_overslaan() {
        let volgorde: Vec<usize> = (0..KANALEN).scan(TEMP, |k, _| { *k = volgend_kanaal(*k); Some(*k) }).collect();
        assert_eq!(volgorde.contains(&OVERSTROOM), OVERSTROOM_AAN);
        // zonder A1 toch een meting
        let mut m = Meter::new();
        for (k, v) in [(ACCU, 2.5), (STROOM, 2.5), (TEMP, 0.9)] {
            m.meet(k, tellen(v), false);
        }
        assert_eq!(m.metingen().is_some(), !OVERSTROOM_AAN);
    }
}
