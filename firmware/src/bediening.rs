//! Van controller naar boot. Welke toets wat doet staat in een [`Profiel`];
//! het standaardprofiel is gespiegeld, zodat je de controller in één hand kunt
//! houden, links of rechts:
//!
//! | Functie             | Linkerhelft   | Rechterhelft  |
//! |---------------------|---------------|---------------|
//! | Roer                | linkerstick ↔ | rechterstick ↔ |
//! | Gas een stap op     | D-pad ↑       | Y             |
//! | Gas een stap neer   | D-pad ↓       | A             |
//! | Stop: gas meteen 0  | LB            | RB            |
//! | Accu tonen          | − en + samen                  |
//!
//! Gas gaat in stappen: onder 0 is achteruit. Elke druk is één stap, dus van
//! vooruit naar achteruit kost altijd een extra druk bij 0. De stappen, de
//! roercurve en de profielen staan in de [`Instellingen`].
//!
//! Via WiFi (`POST /api/besturen`) kiest de app de stap direct; de relaispauze
//! geldt dan net zo.

use std::time::{Duration, Instant};

use crate::gamepad::Gamepad;
use crate::instellingen::{Instellingen, Profiel, RoerModus, Toets};
use crate::roer::Roer;

#[derive(Clone, Copy, PartialEq, Eq, Debug, serde::Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Richting {
    Vooruit,
    Neutraal,
    /// Relais S1 bekrachtigd
    Achteruit,
}

/// Wat de controller vraagt, los van de indeling
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Invoer {
    /// −1 (links) … 1 (rechts)
    pub roer: f32,
    pub op: bool,
    pub neer: bool,
    pub stop: bool,
    pub centreren: bool,
    /// Accu tonen: alle toetsen van `Profiel::accu` tegelijk
    pub accu: bool,
}

impl Invoer {
    /// Wat de controller vraagt volgens het profiel: toetsen en de grootste roeras
    pub fn van(pad: &Gamepad, p: &Profiel) -> Self {
        // De as met de grootste uitslag wint; zo maakt het niet uit welke hand
        let roer = p.roer.iter().map(|&a| pad.as_(a)).fold(0.0, |r: f32, x| if x.abs() > r.abs() { x } else { r });
        let ingedrukt = |toetsen: &[Toets]| {
            toetsen.iter().any(|t| match *t {
                Toets::Knop(k) => pad.knop(k),
                Toets::Hat(h) => pad.hat == Some(h),
            })
        };
        Invoer {
            roer: if p.roer_omkeren { -roer } else { roer },
            op: ingedrukt(&p.gas_op),
            neer: ingedrukt(&p.gas_neer),
            stop: ingedrukt(&p.stop),
            centreren: ingedrukt(&p.centreren),
            accu: !p.accu.is_empty()
                && p.accu.iter().all(|t| match *t {
                    Toets::Knop(k) => pad.knop(k),
                    Toets::Hat(h) => pad.hat == Some(h),
                }),
        }
    }
}

/// Wat de boot moet doen
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Uitvoer {
    /// Gekozen gasstap: negatief is achteruit
    pub stap: i8,
    /// 0–100 %
    pub gas: u8,
    /// Gekozen richting, voor het scherm
    pub richting: Richting,
    /// Relais S1 bekrachtigen (achteruit)
    pub relais: bool,
    /// Roerstand voor de servo, −1 (links) … 1; `None` = nog geen puls
    pub roer: Option<f32>,
}

impl Uitvoer {
    /// Gas als PCA-duty, 0–4095. In u32 gerekend: `gas as u16 * 4095` liep boven 16 % over
    /// (17-10-2026: 60 % gas gaf 12 %, 0,6 V i.p.v. 3 V op het filter).
    pub fn gas_duty(&self) -> u16 {
        (self.gas.min(100) as u32 * 4095 / 100) as u16
    }
}

/// Van invoer (controller of API) naar [`Uitvoer`]: houdt de gasstap, het relais met zijn pauzes
/// en de roerstand bij. Weet niets van hardware, dus volledig te testen op de pc.
pub struct Bediening {
    /// −achteruit.len() … vooruit.len()
    stap: i8,
    vorige: Invoer,
    relais: bool,
    /// Sinds wanneer het gas 0 is; `None` zolang er gas is
    nul_sinds: Option<Instant>,
    geschakeld: Option<Instant>,
    roer: Roer,
    inst: Instellingen,
}

impl Bediening {
    /// Stap 0, relais vooruit, roer zonder puls
    pub fn new(inst: Instellingen) -> Self {
        Self {
            stap: 0,
            vorige: Invoer::default(),
            relais: false,
            nul_sinds: Some(Instant::now()),
            geschakeld: None,
            roer: Roer::new(),
            inst,
        }
    }

    /// Nieuwe instellingen; een stap die niet meer bestaat wordt de hoogste die er is
    pub fn stel_in(&mut self, inst: Instellingen) {
        self.inst = inst;
        self.stap = self.begrensd(self.stap);
    }

    pub fn profiel(&self) -> &Profiel {
        self.inst.actief_profiel()
    }

    /// Gas meteen 0, van welke bron dan ook; het roer blijft staan
    pub fn stop(&mut self) {
        self.stap = 0;
    }

    pub fn inst(&self) -> &Instellingen {
        &self.inst
    }

    pub fn roer(&self) -> &Roer {
        &self.roer
    }

    /// Roer terug naar het midden
    pub fn centreren(&mut self) {
        self.roer.centreren();
    }

    fn begrensd(&self, stap: i8) -> i8 {
        stap.clamp(-(self.inst.achteruit.len() as i8), self.inst.vooruit.len() as i8)
    }

    /// Controller weg: gas uit, het roer blijft staan
    pub fn los(&mut self, nu: Instant) -> Uitvoer {
        self.stap = 0;
        self.vorige = Invoer::default();
        let roer = self.roer.houd(nu);
        self.uitvoer(roer, nu)
    }

    /// Eén ronde met controllerinvoer: een nieuwe druk op gas op/neer is één stap, stop zet het gas
    /// op 0; het roer volgt de roermodus van het profiel.
    pub fn stap(&mut self, invoer: Invoer, nu: Instant) -> Uitvoer {
        let nieuw = |nu: bool, was: bool| nu && !was;
        if invoer.stop {
            self.stap = 0;
        } else if nieuw(invoer.op, self.vorige.op) {
            self.stap = self.begrensd(self.stap + 1);
        } else if nieuw(invoer.neer, self.vorige.neer) {
            self.stap = self.begrensd(self.stap - 1);
        }
        if nieuw(invoer.centreren, self.vorige.centreren) {
            self.centreren();
        }
        self.vorige = invoer;
        let roer = self.roer_uit(invoer.roer, nu);
        self.uitvoer(roer, nu)
    }

    /// Via WiFi: de app kiest de stap en de roerstand (−1 … 1) direct, los van
    /// de roermodus van het profiel: de schuif op de webpagina is de stand
    pub fn api(&mut self, stap: i8, roer: f32, nu: Instant) -> Uitvoer {
        self.stap = self.begrensd(stap);
        self.vorige = Invoer::default();
        let roer = self.roer.naar(roer, nu);
        self.uitvoer(roer, nu)
    }

    /// Van stick (−1 … 1) naar roerstand, volgens de roermodus van het profiel
    fn roer_uit(&mut self, x: f32, nu: Instant) -> Option<f32> {
        match self.profiel().roer_modus {
            RoerModus::Terugveer => {
                let doel = self.stand_curve(x);
                self.roer.naar(doel, nu)
            }
            RoerModus::Snelheid => {
                let slag = Duration::from_millis(self.inst.roer_snelheid_ms as u64);
                let snelheid = self.roer_curve(x);
                self.roer.schuif(snelheid, slag, nu)
            }
        }
    }

    /// Terugveer: dode zone, dan recht evenredig met de gewenste stand
    fn stand_curve(&self, x: f32) -> f32 {
        let a = x.abs();
        if a < self.inst.dode_zone {
            return 0.0;
        }
        ((a - self.inst.dode_zone) / (1.0 - self.inst.dode_zone)).min(1.0).copysign(x)
    }

    fn uitvoer(&mut self, roer: Option<f32>, nu: Instant) -> Uitvoer {
        let roer = self.roer.begrensd(
            roer,
            Duration::from_millis(self.inst.servo_slag_ms as u64),
            Duration::from_millis(self.inst.servo_optrek_ms as u64),
            nu,
        );
        let roer = self.roer.na_rust(roer, Duration::from_millis(self.inst.servo_rust_ms as u64), nu);
        let (gewenst, richting) = match self.stap {
            s if s > 0 => (self.inst.vooruit[s as usize - 1], Richting::Vooruit),
            s if s < 0 => (self.inst.achteruit[(-s) as usize - 1], Richting::Achteruit),
            _ => (0, Richting::Neutraal),
        };
        let achteruit = self.stap < 0;
        let pauze = Duration::from_millis(self.inst.relais_pauze_ms as u64);
        let pauze_voorbij = |t: Instant| nu.duration_since(t) >= pauze;

        // Relais nooit onder gas: gas 0, pauze, omzetten, pauze, dan pas gas
        let gas = if achteruit != self.relais {
            if pauze_voorbij(*self.nul_sinds.get_or_insert(nu)) {
                self.relais = achteruit;
                self.geschakeld = Some(nu);
            }
            0
        } else if self.geschakeld.is_some_and(|t| !pauze_voorbij(t)) {
            0
        } else {
            gewenst
        };
        if gas == 0 {
            self.nul_sinds.get_or_insert(nu);
        } else {
            self.nul_sinds = None;
        }

        Uitvoer { stap: self.stap, gas, richting, relais: self.relais, roer }
    }

    /// Snelheidsmodus: dode zone, dan kwadratisch: kleine uitslag stuurt fijn,
    /// volle uitslag op volle snelheid
    fn roer_curve(&self, x: f32) -> f32 {
        let a = x.abs();
        if a < self.inst.dode_zone {
            return 0.0;
        }
        let t = ((a - self.inst.dode_zone) / (1.0 - self.inst.dode_zone)).min(1.0);
        (t * t).copysign(x)
    }
}

/// Draaien op de pc: `./build.sh --test`
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn gas_duty_loopt_niet_over() {
        let uit = |gas| Uitvoer { stap: 0, gas, richting: Richting::Vooruit, relais: false, roer: None };
        assert_eq!(uit(0).gas_duty(), 0);
        assert_eq!(uit(20).gas_duty(), 819);
        assert_eq!(uit(60).gas_duty(), 2457);
        assert_eq!(uit(100).gas_duty(), 4095);
        assert_eq!(uit(255).gas_duty(), 4095);
    }

    fn ms(t0: Instant, n: u64) -> Instant {
        t0 + Duration::from_millis(n)
    }

    fn op() -> Invoer {
        Invoer { op: true, ..Default::default() }
    }

    fn neer() -> Invoer {
        Invoer { neer: true, ..Default::default() }
    }

    /// Eén keer drukken en loslaten
    fn druk(b: &mut Bediening, invoer: Invoer, nu: Instant) -> Uitvoer {
        b.stap(invoer, nu);
        b.stap(Invoer::default(), nu)
    }

    /// Zolang er geen gas is geweest, loopt de relaispauze vanaf het begin
    fn nieuw() -> (Bediening, Instant) {
        let b = Bediening::new(Instellingen::default());
        (b, Instant::now() + Duration::from_secs(10))
    }

    /// Zonder optrekken: de uitgang is dan in grote tijdstappen na te rekenen
    /// (optrekken zelf: tests in roer.rs)
    fn zonder_optrek() -> (Bediening, Instant) {
        let b = Bediening::new(Instellingen { servo_optrek_ms: 0, ..Instellingen::default() });
        (b, Instant::now() + Duration::from_secs(10))
    }

    #[test]
    fn knop_vasthouden_is_een_stap() {
        let (mut b, t0) = nieuw();
        for i in 0..10 {
            b.stap(op(), ms(t0, i * 20));
        }
        assert_eq!(b.stap(Invoer::default(), ms(t0, 200)).stap, 1);
    }

    #[test]
    fn stappen_geven_het_ingestelde_gas() {
        let (mut b, t0) = nieuw();
        let uit = druk(&mut b, op(), t0);
        assert_eq!((uit.stap, uit.gas, uit.richting), (1, 20, Richting::Vooruit));
        let uit = druk(&mut b, op(), t0);
        assert_eq!((uit.stap, uit.gas), (2, 40));
    }

    #[test]
    fn stap_blijft_binnen_de_grenzen() {
        let (mut b, t0) = nieuw();
        for _ in 0..10 {
            druk(&mut b, op(), t0);
        }
        let uit = b.stap(Invoer::default(), t0);
        assert_eq!((uit.stap, uit.gas), (5, 100));
        for _ in 0..20 {
            druk(&mut b, neer(), t0);
        }
        assert_eq!(b.stap(Invoer::default(), t0).stap, -3);
    }

    #[test]
    fn stop_zet_gas_meteen_op_0() {
        let (mut b, t0) = nieuw();
        druk(&mut b, op(), t0);
        druk(&mut b, op(), t0);
        let uit = b.stap(Invoer { stop: true, ..Default::default() }, t0);
        assert_eq!((uit.stap, uit.gas, uit.richting), (0, 0, Richting::Neutraal));
    }

    #[test]
    fn relais_nooit_onder_gas() {
        let (mut b, t0) = nieuw();
        assert_eq!(druk(&mut b, op(), t0).gas, 20);
        // Twee keer neer: via 0 naar achteruit; het gas gaat direct naar 0
        druk(&mut b, neer(), ms(t0, 1000));
        let uit = druk(&mut b, neer(), ms(t0, 1000));
        assert_eq!((uit.stap, uit.gas, uit.relais), (-1, 0, false));
        // Na de pauze gaat het relais om, maar nog zonder gas
        let uit = b.stap(Invoer::default(), ms(t0, 1500));
        assert_eq!((uit.gas, uit.relais), (0, true));
        let uit = b.stap(Invoer::default(), ms(t0, 1999));
        assert_eq!(uit.gas, 0);
        // Na de tweede pauze pas gas
        let uit = b.stap(Invoer::default(), ms(t0, 2000));
        assert_eq!((uit.gas, uit.relais, uit.richting), (20, true, Richting::Achteruit));
    }

    #[test]
    fn relais_wacht_op_pauze_na_gas() {
        let (mut b, t0) = nieuw();
        druk(&mut b, op(), t0);
        // Via 0 naar achteruit binnen 100 ms: het gas was net nog aan
        druk(&mut b, neer(), ms(t0, 100));
        druk(&mut b, neer(), ms(t0, 100));
        assert!(!b.stap(Invoer::default(), ms(t0, 599)).relais);
        assert!(b.stap(Invoer::default(), ms(t0, 600)).relais);
    }

    #[test]
    fn los_zet_alles_uit() {
        let (mut b, t0) = nieuw();
        druk(&mut b, op(), t0);
        let uit = b.los(t0);
        assert_eq!((uit.stap, uit.gas, uit.roer), (0, 0, None));
    }

    #[test]
    fn roer_blijft_staan_als_de_bron_wegvalt() {
        let (mut b, t0) = nieuw();
        let stick = Invoer { roer: 1.0, ..Default::default() };
        b.stap(stick, t0);
        b.stap(stick, ms(t0, 500));
        let stand = b.roer().stand();
        assert!(stand > 0.3, "stand {stand}");
        b.los(ms(t0, 1500));
        assert_eq!(b.roer().stand(), stand);
        b.centreren();
        b.los(ms(t0, 1600));
        assert_eq!(b.roer().stand(), 0.0);
    }

    #[test]
    fn terugveer_volgt_de_stick() {
        let mut inst = Instellingen::default();
        inst.profielen[0].roer_modus = RoerModus::Terugveer;
        let mut b = Bediening::new(inst);
        let t0 = Instant::now();
        let stick = |roer| Invoer { roer, ..Default::default() };
        let stand = |b: &mut Bediening, x| {
            b.stap(stick(x), t0);
            b.roer().stand()
        };
        assert_eq!(stand(&mut b, 1.0), 1.0);
        assert_eq!(stand(&mut b, 0.0), 0.0);
        assert_eq!(stand(&mut b, -0.05), 0.0, "dode zone");
    }

    #[test]
    fn api_is_de_stand_ook_in_snelheidsmodus() {
        let (mut b, t0) = nieuw();
        assert_eq!(b.inst().actief_profiel().roer_modus, RoerModus::Snelheid);
        let stand = |b: &mut Bediening, x| {
            b.api(0, x, t0);
            b.roer().stand()
        };
        assert_eq!(stand(&mut b, 0.5), 0.5);
        assert_eq!(stand(&mut b, -0.02), -0.02, "geen dode zone");
        assert_eq!(stand(&mut b, 0.0), 0.0, "schuif los = midden");
    }

    #[test]
    fn servo_volgt_hooguit_de_slag() {
        let (mut b, t0) = zonder_optrek();
        let slag = b.inst().servo_slag_ms as u64;
        assert_eq!(b.api(0, 0.0, t0).roer, Some(0.0));
        // Schuif in één keer vol rechts: de servo doet er een halve slag over
        let u = b.api(0, 1.0, ms(t0, slag / 4)).roer.unwrap();
        assert!((u - 0.5).abs() < 0.01, "na een kwart slag: {u}");
        assert_eq!(b.api(0, 1.0, ms(t0, slag / 2)).roer, Some(1.0));
        // Centreren ook geleidelijk
        b.centreren();
        let u = b.los(ms(t0, slag / 2 + slag / 4)).roer.unwrap();
        assert!((u - 0.5).abs() < 0.01, "terug naar het midden: {u}");
    }

    #[test]
    fn roercurve() {
        let (b, _) = nieuw();
        let inst = Instellingen::default();
        assert_eq!(b.roer_curve(0.0), 0.0);
        assert_eq!(b.roer_curve(inst.dode_zone - 0.01), 0.0);
        assert_eq!(b.roer_curve(-(inst.dode_zone - 0.01)), 0.0);
        assert_eq!(b.roer_curve(1.0), 1.0);
        assert_eq!(b.roer_curve(-1.0), -1.0);
        // Kwadratisch: halverwege minder dan de helft
        let half = b.roer_curve(0.56);
        assert!(half > 0.0 && half < 0.5);
    }

    #[test]
    fn api_wordt_begrensd() {
        let (mut b, t0) = zonder_optrek();
        let uit = b.api(100, 5.0, t0);
        assert_eq!((uit.stap, uit.gas), (5, 100));
        let uit = b.api(-100, -5.0, ms(t0, 10_000));
        assert_eq!((uit.stap, uit.roer), (-3, Some(-1.0)));
    }

    #[test]
    fn minder_stappen_begrenst_huidige_stap() {
        let (mut b, t0) = nieuw();
        b.api(5, 0.0, t0);
        let inst = Instellingen { vooruit: vec![50, 100], ..Instellingen::default() };
        b.stel_in(inst);
        let uit = b.stap(Invoer::default(), t0);
        assert_eq!((uit.stap, uit.gas), (2, 100));
    }

    #[test]
    fn grootste_stickuitslag_wint() {
        let p = Profiel::default();
        let mut pad = Gamepad::default();
        pad.assen[0] = Some(-0.3);
        pad.assen[2] = Some(0.8);
        assert_eq!(Invoer::van(&pad, &p).roer, 0.8);
        pad.assen[0] = Some(-0.9);
        assert_eq!(Invoer::van(&pad, &p).roer, -0.9);
        // Y (0x31) hoort niet bij het roer
        pad.assen[1] = Some(1.0);
        assert_eq!(Invoer::van(&pad, &p).roer, -0.9);
    }

    #[test]
    fn standaardprofiel_bedient_met_beide_helften() {
        let p = Profiel::default();
        let knop = |k: u8| Gamepad { knoppen: 1 << (k - 1), ..Default::default() };
        let hat = |h| Gamepad { hat: Some(h), ..Default::default() };
        assert!(Invoer::van(&hat(0), &p).op);
        assert!(Invoer::van(&hat(4), &p).neer);
        assert!(Invoer::van(&knop(5), &p).op);
        assert!(Invoer::van(&knop(1), &p).neer);
        assert!(Invoer::van(&knop(7), &p).stop);
        assert!(Invoer::van(&knop(8), &p).stop);
        assert_eq!(Invoer::van(&knop(2), &p), Invoer::default());
    }

    #[test]
    fn accu_alleen_met_de_hele_combinatie() {
        let p = Profiel::default();
        let knoppen = |ks: &[u8]| Gamepad { knoppen: ks.iter().map(|k| 1u32 << (k - 1)).sum(), ..Default::default() };
        assert!(!Invoer::van(&knoppen(&[12]), &p).accu);
        assert!(!Invoer::van(&knoppen(&[11]), &p).accu);
        assert!(Invoer::van(&knoppen(&[11, 12]), &p).accu);
        let leeg = Profiel { accu: vec![], ..Profiel::default() };
        assert!(!Invoer::van(&Gamepad::default(), &leeg).accu);
    }

    #[test]
    fn eigen_profiel() {
        let p = Profiel {
            gas_op: vec![Toets::Knop(3)],
            gas_neer: vec![Toets::Hat(6)],
            stop: vec![Toets::Knop(10)],
            roer: vec![0x33],
            roer_omkeren: true,
            ..Profiel::default()
        };
        let mut pad = Gamepad { knoppen: 1 << 2, ..Default::default() };
        pad.assen[3] = Some(0.5);
        pad.assen[0] = Some(1.0);
        let invoer = Invoer::van(&pad, &p);
        assert!(invoer.op && !invoer.neer && !invoer.stop);
        assert_eq!(invoer.roer, -0.5);
        // De standaardtoetsen doen niets meer
        let y = Gamepad { knoppen: 1 << 4, hat: Some(0), ..Default::default() };
        assert!(!Invoer::van(&y, &p).op);
    }
}
