//! Instellingen die zonder opnieuw bouwen aan te passen zijn, via de webpagina of
//! `POST /api/instellingen`. Opgeslagen als JSON in NVS; wat ontbreekt krijgt de
//! standaardwaarde, dus nieuwe velden breken een oude opslag niet.

use anyhow::{anyhow, ensure, Result};
#[cfg(target_os = "espidf")]
use esp_idf_svc::nvs::{EspDefaultNvsPartition, EspNvs};
use serde::{Deserialize, Serialize};
use serde_json::Value;

pub use crate::metingen::AccuSoort;

#[cfg(target_os = "espidf")]
const NAMESPACE: &str = "flstrboot";
#[cfg(target_os = "espidf")]
const SLEUTEL: &str = "inst";
/// Een NVS-string is hoogstens 4000 bytes, inclusief de afsluitende nul
const MAX_OPSLAG: usize = 3999;
/// Velden die `GET /api/instellingen` niet teruggeeft
const GEHEIM: [&str; 3] = ["wifi_wachtwoord", "ap_wachtwoord", "api_wachtwoord"];

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Instellingen {
    /// Thuisnetwerk; leeg = meteen het eigen access point
    pub wifi_ssid: String,
    pub wifi_wachtwoord: String,
    /// Eigen access point "Fluisterboot" als het thuisnetwerk er niet is.
    /// Korter dan 8 tekens = geen access point (WPA2-minimum).
    pub ap_wachtwoord: String,
    /// Wachtwoord voor `X-Password` (de API)
    pub api_wachtwoord: String,
    /// Gas in % per stap vooruit
    pub vooruit: Vec<u8>,
    /// Gas in % per stap achteruit; leeg = geen achteruit
    pub achteruit: Vec<u8>,
    /// Relais pas omzetten als het gas zo lang 0 is, en daarna weer zo lang wachten
    pub relais_pauze_ms: u32,
    /// Stick-uitslag waaronder het roer stil blijft
    pub dode_zone: f32,
    /// Snelheidsmodus: tijd voor de hele slag (links naar rechts) bij volle uitslag
    pub roer_snelheid_ms: u32,
    /// Servopuls voor het roer recht, µs
    pub servo_midden_us: u16,
    /// Zoveel µs naast het midden staat het roer helemaal links of rechts.
    /// ±75 graden roer is ±87 graden servo (tandwiel 30, rondsel 26).
    pub servo_uitslag_us: u16,
    /// Servo andersom gemonteerd: links en rechts wisselen
    pub servo_omkeren: bool,
    /// Snelste hele slag van het roer (links naar rechts) in ms, voor elke bron
    /// en ook bij centreren: de servo draait nooit met een ruk naar een stand
    pub servo_slag_ms: u32,
    /// Zo lang doet de servo over optrekken van stil tot de snelheid van
    /// `servo_slag_ms`, en net zo lang over afremmen (ook bij omkeren);
    /// 0 = meteen volle snelheid
    pub servo_optrek_ms: u32,
    /// Zo lang de roerstand niet verandert, dan gaat de puls uit (servo slap,
    /// geen pieptoon); 0 = altijd vasthouden
    pub servo_rust_ms: u32,
    /// Leds: 0–100 %, 0 = uit. 17 leds vol wit is ~1 A; 30 % is in de zon goed te zien
    pub led_helderheid: u8,
    /// Leds links en rechts gewisseld (ketting begint voor aan bakboord)
    pub led_omkeren: bool,
    /// Accu's om uit te kiezen, voor de laadtoestand en de vaartijd
    pub accus: Vec<AccuKeuze>,
    /// Naam van de accu die nu in de boot zit
    pub accu: String,
    /// Knopindelingen voor de controller
    pub profielen: Vec<Profiel>,
    /// Naam van het profiel dat nu geldt
    pub profiel: String,
}

/// Een accu uit het keuzelijstje: naam, soort en capaciteit
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct AccuKeuze {
    pub naam: String,
    pub soort: AccuSoort,
    pub ah: f32,
}

impl AccuKeuze {
    fn nieuw(naam: &str, soort: AccuSoort, ah: f32) -> Self {
        AccuKeuze { naam: naam.into(), soort, ah }
    }
}

/// Een knop of een stand van de hat (D-pad). JSON: `{"knop": 5}` of `{"hat": 0}`.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Toets {
    /// HID-knopnummer, vanaf 1
    Knop(u8),
    /// 0 = boven, met de klok mee tot 7
    Hat(u8),
}

/// Wat de stick met het roer doet
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum RoerModus {
    /// Uitslag verschuift de roerstand; los = blijven staan
    #[default]
    Snelheid,
    /// Uitslag is de stand van het roer; los = terug naar het midden
    Terugveer,
}

/// Welke toetsen en assen wat doen. Bij meer toetsen per functie is één genoeg.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Profiel {
    pub naam: String,
    pub gas_op: Vec<Toets>,
    pub gas_neer: Vec<Toets>,
    /// Gas meteen 0
    pub stop: Vec<Toets>,
    /// HID-usages van de roerassen (0x30 = X … 0x35 = Rz); de grootste uitslag wint
    pub roer: Vec<u16>,
    /// Stick naar links stuurt naar rechts
    pub roer_omkeren: bool,
    pub roer_modus: RoerModus,
    /// Roer terug naar het midden; mag leeg zijn
    pub centreren: Vec<Toets>,
    /// Accu tonen (leds en scherm): deze toetsen **allemaal tegelijk**; mag leeg zijn
    pub accu: Vec<Toets>,
}

/// De 8BitDo Ultimate 2.4G in D-input, gespiegeld zodat links en rechts
/// hetzelfde doen. Knopnummers volgens de Android-indeling van 8BitDo; nog te
/// controleren (zie de webpagina: Profielen, toewijzen).
impl Default for Profiel {
    fn default() -> Self {
        const A: u8 = 1;
        const Y: u8 = 5;
        const LB: u8 = 7;
        const RB: u8 = 8;
        const SELECT: u8 = 11;
        const START: u8 = 12;
        Self {
            naam: "Standaard".into(),
            gas_op: vec![Toets::Hat(0), Toets::Knop(Y)],
            gas_neer: vec![Toets::Hat(4), Toets::Knop(A)],
            stop: vec![Toets::Knop(LB), Toets::Knop(RB)],
            // Linkerstick X en rechterstick X (Z in D-input)
            roer: vec![0x30, 0x32],
            roer_omkeren: false,
            roer_modus: RoerModus::Snelheid,
            centreren: vec![Toets::Knop(SELECT)],
            // − en + samen: geen van beide stuurt iets op zichzelf behalve centreren, en dat kan geen kwaad
            accu: vec![Toets::Knop(SELECT), Toets::Knop(START)],
        }
    }
}

impl Profiel {
    fn controleer(&self) -> Result<()> {
        let n = &self.naam;
        ensure!((1..=24).contains(&n.chars().count()), "profielnaam: 1 tot 24 tekens");
        ensure!(self.centreren.len() <= 4, "{n}: centreren heeft hoogstens 4 toetsen");
        ensure!(self.accu.len() <= 4, "{n}: accu heeft hoogstens 4 toetsen");
        let functies = [("gas_op", &self.gas_op), ("gas_neer", &self.gas_neer), ("stop", &self.stop)];
        let mag_leeg = [("centreren", &self.centreren), ("accu", &self.accu)];
        for (functie, toetsen) in functies.into_iter().chain(mag_leeg) {
            ensure!(
                matches!(functie, "centreren" | "accu") || (1..=4).contains(&toetsen.len()),
                "{n}: {functie} heeft 1 tot 4 toetsen nodig"
            );
            for t in toetsen {
                match *t {
                    Toets::Knop(k) => ensure!((1..=32).contains(&k), "{n}: knop {k} bestaat niet (1–32)"),
                    Toets::Hat(h) => ensure!(h <= 7, "{n}: hat {h} bestaat niet (0–7)"),
                }
            }
        }
        ensure!(self.roer.len() <= 6, "{n}: hoogstens 6 roerassen");
        ensure!(self.roer.iter().all(|a| (0x30..=0x35).contains(a)), "{n}: roeras moet 0x30–0x35 zijn");
        Ok(())
    }
}

impl Default for Instellingen {
    fn default() -> Self {
        Self {
            wifi_ssid: String::new(),
            wifi_wachtwoord: String::new(),
            ap_wachtwoord: String::new(),
            api_wachtwoord: String::new(),
            vooruit: vec![20, 40, 60, 80, 100],
            achteruit: vec![20, 40, 60],
            relais_pauze_ms: 500,
            dode_zone: 0.12,
            roer_snelheid_ms: 2000,
            servo_midden_us: 1500,
            // ~11 µs per graad bij een gangbare analoge servo; afstellen op de boot
            servo_uitslag_us: 960,
            servo_omkeren: false,
            servo_slag_ms: 2000, // B53DHS: in stappen naar ~1000 met een duurtest (22-11-2026)
            servo_optrek_ms: 500,
            servo_rust_ms: 0, // de B53DHS piept niet bij vasthouden (22-11-2026)
            led_helderheid: 30,
            led_omkeren: false,
            // MEET DIT: Ah van het etiket; op de webpagina aan te passen
            accus: vec![
                AccuKeuze::nieuw("Vrachtwagen", AccuSoort::Lood, 180.0),
                AccuKeuze::nieuw("Auto", AccuSoort::Lood, 60.0),
            ],
            accu: "Vrachtwagen".into(),
            profielen: vec![Profiel::default()],
            profiel: Profiel::default().naam,
        }
    }
}

impl Instellingen {
    pub(crate) fn controleer(&self) -> Result<()> {
        ensure!((1..=8).contains(&self.vooruit.len()), "vooruit: 1 tot 8 stappen");
        ensure!(self.achteruit.len() <= 8, "achteruit: hoogstens 8 stappen");
        ensure!(
            self.vooruit.iter().chain(&self.achteruit).all(|&g| (1..=100).contains(&g)),
            "gas per stap: 1 tot 100 %"
        );
        ensure!((100..=5000).contains(&self.relais_pauze_ms), "relais_pauze_ms: 100 tot 5000");
        ensure!((0.0..=0.5).contains(&self.dode_zone), "dode_zone: 0 tot 0,5");
        ensure!((300..=30_000).contains(&self.roer_snelheid_ms), "roer_snelheid_ms: 300 tot 30000");
        ensure!((1000..=2000).contains(&self.servo_midden_us), "servo_midden_us: 1000 tot 2000");
        ensure!((100..=1000).contains(&self.servo_uitslag_us), "servo_uitslag_us: 100 tot 1000");
        ensure!(
            self.servo_midden_us - self.servo_uitslag_us >= 500 && self.servo_midden_us + self.servo_uitslag_us <= 2500,
            "servo: midden ± uitslag moet tussen 500 en 2500 µs blijven"
        );
        ensure!((300..=30_000).contains(&self.servo_slag_ms), "servo_slag_ms: 300 tot 30000");
        ensure!(self.servo_optrek_ms <= 5000, "servo_optrek_ms: 0 tot 5000");
        ensure!(
            self.servo_rust_ms == 0 || (200..=60_000).contains(&self.servo_rust_ms),
            "servo_rust_ms: 0 (altijd vasthouden) of 200 tot 60000"
        );
        ensure!(self.led_helderheid <= 100, "led_helderheid: 0 tot 100 %");
        ensure!((1..=8).contains(&self.accus.len()), "accus: 1 tot 8");
        for (i, a) in self.accus.iter().enumerate() {
            ensure!((1..=20).contains(&a.naam.chars().count()), "accu: naam 1 tot 20 tekens");
            ensure!((1.0..=1000.0).contains(&a.ah), "accu {:?}: 1 tot 1000 Ah", a.naam);
            ensure!(!self.accus[..i].iter().any(|b| b.naam == a.naam), "accu {:?} bestaat twee keer", a.naam);
        }
        ensure!(self.accus.iter().any(|a| a.naam == self.accu), "accu {:?} bestaat niet", self.accu);
        ensure!(self.wifi_ssid.len() <= 32, "wifi_ssid: hoogstens 32 tekens");
        ensure!(self.wifi_wachtwoord.len() <= 64, "wifi_wachtwoord: hoogstens 64 tekens");
        ensure!(self.ap_wachtwoord.len() <= 64, "ap_wachtwoord: hoogstens 64 tekens");
        ensure!(self.api_wachtwoord.len() <= 64, "api_wachtwoord: hoogstens 64 tekens");
        ensure!((1..=8).contains(&self.profielen.len()), "profielen: 1 tot 8");
        for (i, p) in self.profielen.iter().enumerate() {
            p.controleer()?;
            ensure!(!self.profielen[..i].iter().any(|q| q.naam == p.naam), "profiel {:?} bestaat twee keer", p.naam);
        }
        ensure!(self.profielen.iter().any(|p| p.naam == self.profiel), "profiel {:?} bestaat niet", self.profiel);
        ensure!(serde_json::to_string(self)?.len() <= MAX_OPSLAG, "te veel profielen voor de opslag");
        Ok(())
    }

    /// Servopuls in µs voor roerstand −1 … 1
    pub fn servo_puls_us(&self, stand: f32) -> u16 {
        let s = if self.servo_omkeren { -stand } else { stand }.clamp(-1.0, 1.0);
        (self.servo_midden_us as f32 + s * self.servo_uitslag_us as f32).round() as u16
    }

    /// Het gekozen profiel. `controleer()` zorgt dat het bestaat.
    /// De accu die nu in de boot zit
    pub fn huidige_accu(&self) -> Option<&AccuKeuze> {
        self.accus.iter().find(|a| a.naam == self.accu)
    }

    pub fn actief_profiel(&self) -> &Profiel {
        self.profielen.iter().find(|p| p.naam == self.profiel).unwrap_or(&self.profielen[0])
    }

    /// Fabrieksinstellingen: alles terug naar de standaard, behalve het thuisnetwerk en de
    /// wachtwoorden (keuze gebruiker 24-11-2026: die staan alleen in de NVS; zonder kan de
    /// boot niet meer op WiFi en is er geen hotspot)
    pub fn fabriek(&self) -> Self {
        Self {
            wifi_ssid: self.wifi_ssid.clone(),
            wifi_wachtwoord: self.wifi_wachtwoord.clone(),
            ap_wachtwoord: self.ap_wachtwoord.clone(),
            api_wachtwoord: self.api_wachtwoord.clone(),
            ..Default::default()
        }
    }

    /// `api_wachtwoord` niet leeg én (wifi_ssid niet leeg óf ap_wachtwoord ≥ 8 tekens)
    pub fn geheimen_compleet(&self) -> bool {
        !self.api_wachtwoord.is_empty()
            && (!self.wifi_ssid.is_empty() || self.ap_wachtwoord.len() >= 8)
    }

    /// Het profiel na het actieve, na het laatste weer het eerste (KEY1)
    pub fn volgend_profiel(&self) -> Result<Self> {
        let i = self.profielen.iter().position(|p| p.naam == self.profiel).unwrap_or(0);
        let volgend = &self.profielen[(i + 1) % self.profielen.len()].naam;
        self.bijgewerkt(&serde_json::json!({ "profiel": volgend }))
    }

    /// Zonder wachtwoorden, voor `GET /api/instellingen`
    pub fn openbaar(&self) -> Value {
        let mut v = serde_json::to_value(self).unwrap_or_default();
        if let Some(o) = v.as_object_mut() {
            for k in GEHEIM {
                o.remove(k);
            }
        }
        v
    }

    /// Alleen de meegegeven velden veranderen; de rest blijft staan
    pub fn bijgewerkt(&self, wijziging: &Value) -> Result<Self> {
        let nieuw = wijziging.as_object().ok_or_else(|| anyhow!("verwacht een JSON-object"))?;
        let mut v = serde_json::to_value(self)?;
        let o = v.as_object_mut().ok_or_else(|| anyhow!("intern"))?;
        for (k, w) in nieuw {
            ensure!(o.contains_key(k), "onbekend veld {k}");
            o.insert(k.clone(), w.clone());
        }
        let inst: Self = serde_json::from_value(v)?;
        inst.controleer()?;
        Ok(inst)
    }
}

/// Lege NVS: standaardwaarden (alles leeg). Bestaande opslag: ongewijzigd terug.
#[cfg(target_os = "espidf")]
pub fn laad(nvs: &EspDefaultNvsPartition) -> Instellingen {
    let laden = || -> Result<Option<Instellingen>> {
        let opslag = EspNvs::new(nvs.clone(), NAMESPACE, true)?;
        let mut buf = vec![0u8; MAX_OPSLAG + 1];
        let Some(json) = opslag.get_str(SLEUTEL, &mut buf)? else { return Ok(None) };
        let inst: Instellingen = serde_json::from_str(json)?;
        inst.controleer()?;
        Ok(Some(inst))
    };
    match laden() {
        Ok(Some(inst)) => inst,
        Ok(None) => Instellingen::default(),
        Err(e) => {
            log::warn!("Instellingen ongeldig, standaardwaarden: {e:#}");
            Instellingen::default()
        }
    }
}

#[cfg(target_os = "espidf")]
pub fn opslaan(nvs: &EspDefaultNvsPartition, inst: &Instellingen) -> Result<()> {
    let opslag = EspNvs::new(nvs.clone(), NAMESPACE, true)?;
    opslag.set_str(SLEUTEL, &serde_json::to_string(inst)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn fabriek_houdt_netwerk_en_wachtwoorden() {
        let mut oud = Instellingen::default();
        oud.wifi_ssid = "thuis".into();
        oud.wifi_wachtwoord = "w1".into();
        oud.ap_wachtwoord = "hotspot123".into();
        oud.api_wachtwoord = "api".into();
        oud.led_helderheid = 7;
        oud.servo_midden_us = 1400;
        let f = oud.fabriek();
        assert_eq!(
            (f.wifi_ssid.as_str(), f.wifi_wachtwoord.as_str(), f.ap_wachtwoord.as_str(), f.api_wachtwoord.as_str()),
            ("thuis", "w1", "hotspot123", "api")
        );
        let standaard = Instellingen::default();
        assert_eq!((f.led_helderheid, f.servo_midden_us), (standaard.led_helderheid, standaard.servo_midden_us));
        assert_eq!(f.profielen, standaard.profielen);
    }

    #[test]
    fn standaard_is_geldig() {
        Instellingen::default().controleer().unwrap();
    }

    #[test]
    fn alleen_meegegeven_velden_veranderen() {
        let oud = Instellingen::default();
        let nieuw = oud.bijgewerkt(&json!({"vooruit": [10, 50]})).unwrap();
        assert_eq!(nieuw.vooruit, vec![10, 50]);
        assert_eq!(nieuw.achteruit, oud.achteruit);
    }

    #[test]
    fn ongeldig_wordt_geweigerd() {
        let oud = Instellingen::default();
        assert!(oud.bijgewerkt(&json!({"onbekend": 1})).is_err());
        assert!(oud.bijgewerkt(&json!({"vooruit": []})).is_err());
        assert!(oud.bijgewerkt(&json!({"vooruit": [0]})).is_err());
        assert!(oud.bijgewerkt(&json!({"relais_pauze_ms": 50})).is_err());
        assert!(oud.bijgewerkt(&json!({"dode_zone": "hoog"})).is_err());
        assert!(oud.bijgewerkt(&json!([1, 2])).is_err());
    }

    #[test]
    fn profiel_laden_op_naam() {
        let oud = Instellingen::default();
        let mut eigen = Profiel { naam: "Stuur".into(), ..Profiel::default() };
        eigen.gas_op = vec![Toets::Knop(3)];
        let nieuw = oud
            .bijgewerkt(&json!({"profielen": [Profiel::default(), eigen], "profiel": "Stuur"}))
            .unwrap();
        assert_eq!(nieuw.actief_profiel().gas_op, vec![Toets::Knop(3)]);
        let terug = nieuw.bijgewerkt(&json!({"profiel": "Standaard"})).unwrap();
        assert_eq!(terug.actief_profiel().naam, "Standaard");
    }

    #[test]
    fn ongeldige_profielen_worden_geweigerd() {
        let oud = Instellingen::default();
        assert!(oud.bijgewerkt(&json!({"profiel": "Bestaat niet"})).is_err());
        assert!(oud.bijgewerkt(&json!({"profielen": []})).is_err());
        let zonder_stop = json!({"profielen": [{"naam": "Standaard", "stop": []}]});
        assert!(oud.bijgewerkt(&zonder_stop).is_err());
        let dubbel = json!({"profielen": [{"naam": "Standaard"}, {"naam": "Standaard"}]});
        assert!(oud.bijgewerkt(&dubbel).is_err());
        let foute_knop = json!({"profielen": [{"naam": "Standaard", "gas_op": [{"knop": 0}]}]});
        assert!(oud.bijgewerkt(&foute_knop).is_err());
        let teveel: Vec<_> = (0..9).map(|i| json!({"naam": format!("p{i}")})).collect();
        assert!(oud.bijgewerkt(&json!({"profielen": teveel, "profiel": "p0"})).is_err());
    }

    #[test]
    fn roermodus_en_snelheid() {
        let oud = Instellingen::default();
        assert_eq!(oud.actief_profiel().roer_modus, RoerModus::Snelheid);
        let p = json!({"profielen": [{"naam": "Standaard", "roer_modus": "terugveer", "centreren": []}], "roer_snelheid_ms": 2500});
        let nieuw = oud.bijgewerkt(&p).unwrap();
        assert_eq!(nieuw.actief_profiel().roer_modus, RoerModus::Terugveer);
        assert_eq!(nieuw.roer_snelheid_ms, 2500);
        assert!(oud.bijgewerkt(&json!({"roer_snelheid_ms": 100})).is_err());
        assert!(oud.bijgewerkt(&json!({"profielen": [{"naam": "S", "roer_modus": "stuur"}], "profiel": "S"})).is_err());
    }

    #[test]
    fn standaard_uitslag_is_75_graden_roer() {
        // 180° servo over 2000 µs, tandwiel 30 : rondsel 26; afgesproken 12-10-2026
        let inst = Instellingen::default();
        let roer = inst.servo_uitslag_us as f32 * 180.0 / 2000.0 * 26.0 / 30.0;
        assert!((roer - 75.0).abs() < 0.5, "roer ±{roer}°");
        assert!(inst.bijgewerkt(&json!({})).is_ok(), "binnen 500–2500 µs");
    }

    #[test]
    fn servopuls() {
        let inst = Instellingen { servo_midden_us: 1500, servo_uitslag_us: 500, ..Default::default() };
        assert_eq!(inst.servo_puls_us(0.0), 1500);
        assert_eq!(inst.servo_puls_us(1.0), 2000);
        assert_eq!(inst.servo_puls_us(-0.5), 1250);
        assert_eq!(inst.servo_puls_us(3.0), 2000, "begrensd");
        let om = Instellingen { servo_omkeren: true, ..inst.clone() };
        assert_eq!(om.servo_puls_us(1.0), 1000);
        assert!(inst.bijgewerkt(&json!({"servo_uitslag_us": 50})).is_err());
        assert!(inst.bijgewerkt(&json!({"servo_midden_us": 1900, "servo_uitslag_us": 700})).is_err());
        assert!(inst.bijgewerkt(&json!({"servo_midden_us": 1600, "servo_uitslag_us": 600})).is_ok());
    }

    #[test]
    fn opslag_van_de_actuatorversie_laadt_nog() {
        // Velden van de AQMH-actuator (roer_min, roer_slag_ms) worden genegeerd
        let oud = json!({"vooruit": [30, 60], "roer_min": 0.3, "roer_slag_ms": 0, "dode_zone": 0.2});
        let inst: Instellingen = serde_json::from_value(oud).unwrap();
        inst.controleer().unwrap();
        assert_eq!(inst.vooruit, vec![30, 60]);
        assert_eq!(inst.servo_midden_us, 1500);
    }

    #[test]
    fn acht_profielen_passen_in_de_opslag() {
        let lang = |i| Profiel {
            naam: format!("{i}{}", "x".repeat(23)),
            gas_op: vec![Toets::Knop(32); 4],
            gas_neer: vec![Toets::Knop(32); 4],
            stop: vec![Toets::Knop(32); 4],
            roer: vec![0x35; 6],
            roer_omkeren: true,
            roer_modus: RoerModus::Terugveer,
            centreren: vec![Toets::Knop(32); 4],
            accu: vec![Toets::Knop(32); 4],
        };
        let inst = Instellingen {
            wifi_ssid: "x".repeat(32),
            wifi_wachtwoord: "x".repeat(64),
            ap_wachtwoord: "x".repeat(64),
            profielen: (0..8).map(lang).collect(),
            profiel: lang(0).naam,
            ..Default::default()
        };
        inst.controleer().unwrap();
    }

    #[test]
    fn volgend_profiel_loopt_rond() {
        let p = |naam: &str| Profiel { naam: naam.into(), ..Profiel::default() };
        let inst = Instellingen { profielen: vec![p("a"), p("b"), p("c")], profiel: "b".into(), ..Default::default() };
        let c = inst.volgend_profiel().unwrap();
        assert_eq!(c.profiel, "c");
        assert_eq!(c.volgend_profiel().unwrap().profiel, "a");
        let alleen = Instellingen::default();
        assert_eq!(alleen.volgend_profiel().unwrap().profiel, "Standaard");
    }

    #[test]
    fn openbaar_zonder_wachtwoorden() {
        let inst = Instellingen { wifi_wachtwoord: "geheim".into(), ..Default::default() };
        let v = inst.openbaar();
        assert!(v.get("wifi_wachtwoord").is_none());
        assert!(v.get("ap_wachtwoord").is_none());
        assert!(v.get("wifi_ssid").is_some());
    }

    #[test]
    fn accu_kiezen_uit_het_lijstje() {
        let oud = Instellingen::default();
        assert_eq!(oud.huidige_accu().unwrap().naam, "Vrachtwagen");
        let auto = oud.bijgewerkt(&json!({"accu": "Auto"})).unwrap();
        assert_eq!(auto.huidige_accu().unwrap().ah, 60.0);
        assert!(oud.bijgewerkt(&json!({"accu": "Boot"})).is_err());
        let dubbel = json!({"accus": [{"naam": "a", "soort": "lood", "ah": 60}, {"naam": "a", "soort": "lood", "ah": 70}], "accu": "a"});
        assert!(oud.bijgewerkt(&dubbel).is_err());
        let nul = json!({"accus": [{"naam": "a", "soort": "lood", "ah": 0}], "accu": "a"});
        assert!(oud.bijgewerkt(&nul).is_err());
    }
}
