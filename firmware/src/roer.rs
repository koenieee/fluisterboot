//! Waar moet het roer staan? Een servo (B53DHS, 180° over 500-2500 µs; eerder de
//! TK-20MG en SG-5010) op het rondsel van de stuurkop zet het roer zelf op de stand die hij
//! krijgt; hier wordt alleen die stand bepaald. Stand −1 is helemaal links, 1
//! helemaal rechts; de pulsbreedte daarbij staat in de [`Instellingen`].
//!
//! - **Terugveer** ([`RoerModus::Terugveer`]): de stick is de stand; loslaten
//!   zet het roer terug in het midden.
//! - **Snelheid** ([`RoerModus::Snelheid`]): de stick verschuift de stand;
//!   loslaten laat het roer staan. Volle uitslag doet de hele slag (van links
//!   naar rechts) in [`Instellingen::roer_snelheid_ms`].
//!
//! Na het opstarten krijgt de servo geen puls, zodat hij niet meteen ergens
//! heen springt: pas het eerste commando van een bron zet hem aan. Daarna blijft
//! hij zijn stand houden, ook als de bron wegvalt. Verandert de stand een tijd
//! niet ([`Instellingen::servo_rust_ms`]), dan gaat de puls uit tot de volgende
//! verandering: een digitale servo piept zolang hij vasthoudt.
//!
//! De uitgang naar de servo volgt de stand hooguit met de hele slag per
//! [`Instellingen::servo_slag_ms`], ook bij terugveer, WiFi en centreren. Met
//! [`Instellingen::servo_optrek_ms`] trekt hij daarbij geleidelijk op en remt hij
//! op tijd af, ook bij omkeren (07-11-2026: de TK-20MG liep vast bij harde
//! omkeringen met een vaste snelheid: slag 1500 ms hing na ~12 slagen). Na het
//! opstarten (en als iemand hem slap met de hand verdraait) weet niemand waar
//! de servo staat: de eerste puls blijft een sprong.
//!
//! Een analoge servo meldt zijn stand niet terug: de stand hier is de
//! gestuurde stand. Staat het rondsel los (opgetild), dan klopt hij niet met
//! het roer tot het weer is ingeschakeld.
//!
//! [`Instellingen`]: crate::instellingen::Instellingen
//! [`Instellingen::roer_snelheid_ms`]: crate::instellingen::Instellingen::roer_snelheid_ms
//! [`Instellingen::servo_rust_ms`]: crate::instellingen::Instellingen::servo_rust_ms
//! [`Instellingen::servo_slag_ms`]: crate::instellingen::Instellingen::servo_slag_ms
//! [`Instellingen::servo_optrek_ms`]: crate::instellingen::Instellingen::servo_optrek_ms
//! [`RoerModus::Terugveer`]: crate::instellingen::RoerModus::Terugveer
//! [`RoerModus::Snelheid`]: crate::instellingen::RoerModus::Snelheid

use std::time::{Duration, Instant};

/// Roerstand (−1 … 1) en de begrensde uitgang naar de servo
pub struct Roer {
    /// −1 … 1
    stand: f32,
    /// De servo krijgt een puls; na het opstarten pas bij het eerste commando
    pub aan: bool,
    /// Wanneer de stand voor het laatst is bijgewerkt (snelheidsmodus)
    vorige: Option<Instant>,
    /// Laatst gestuurde stand en sinds wanneer die zo is (rust)
    gezien: Option<(f32, Instant)>,
    /// Uitgang naar de servo, die de stand begrensd volgt, en wanneer bijgewerkt
    uitgang: Option<(f32, Instant)>,
    /// Snelheid van de uitgang, eenheden per seconde (optrekken en afremmen)
    snelheid: f32,
}

impl Roer {
    pub const fn new() -> Self {
        Self { stand: 0.0, aan: false, vorige: None, gezien: None, uitgang: None, snelheid: 0.0 }
    }

    /// Gestuurde stand, −1 … 1
    pub fn stand(&self) -> f32 {
        self.stand
    }

    /// `None` zolang de servo nog geen puls krijgt
    pub fn uit(&self) -> Option<f32> {
        self.aan.then_some(self.stand)
    }

    /// Terug naar het midden (knop of webpagina); zet de servo ook aan
    pub fn centreren(&mut self) {
        self.stand = 0.0;
        self.aan = true;
    }

    /// Terugveer: de stand is `doel` (−1 … 1)
    pub fn naar(&mut self, doel: f32, nu: Instant) -> Option<f32> {
        self.stand = doel.clamp(-1.0, 1.0);
        self.aan = true;
        self.vorige = Some(nu);
        self.uit()
    }

    /// Snelheidsmodus: de stand schuift met `snelheid` (−1 … 1) maal de volle
    /// slag per `slag`. Snelheid 0 laat hem staan, en zet de servo niet aan.
    pub fn schuif(&mut self, snelheid: f32, slag: Duration, nu: Instant) -> Option<f32> {
        if let Some(t) = self.vorige {
            if snelheid != 0.0 && !slag.is_zero() {
                // Volle slag is 2 eenheden
                let dt = nu.duration_since(t).as_secs_f32();
                self.stand = (self.stand + snelheid * 2.0 * dt / slag.as_secs_f32()).clamp(-1.0, 1.0);
            }
        }
        if snelheid != 0.0 {
            self.aan = true;
        }
        self.vorige = Some(nu);
        self.uit()
    }

    /// Uitgang naar de servo, −1 … 1; `None` zolang hij nog niets kreeg
    pub fn uitgang(&self) -> Option<f32> {
        self.uitgang.map(|(u, _)| u)
    }

    /// De uitgang schuift naar `doel`, hooguit de hele slag (2 eenheden) per
    /// `slag`; de eerste keer meteen (de stand van de servo is onbekend).
    /// `optrek` > 0: in die tijd van stil naar de volle snelheid, en net zo
    /// geleidelijk afremmen voor het doel en bij omkeren. 0 = meteen volle snelheid.
    pub fn begrensd(&mut self, doel: Option<f32>, slag: Duration, optrek: Duration, nu: Instant) -> Option<f32> {
        let doel = doel?;
        let u = match self.uitgang {
            Some((u, t)) if !slag.is_zero() => {
                let dt = nu.duration_since(t).as_secs_f32();
                let vmax = 2.0 / slag.as_secs_f32();
                if optrek.is_zero() {
                    self.snelheid = 0.0;
                    u + (doel - u).clamp(-vmax * dt, vmax * dt)
                } else {
                    // Een lange pauze (geen doel) telt niet als één grote stap
                    self.met_optrek(u, doel, vmax, vmax / optrek.as_secs_f32(), dt.min(0.1))
                }
            }
            _ => {
                self.snelheid = 0.0;
                doel
            }
        };
        self.uitgang = Some((u, nu));
        Some(u)
    }

    /// Eén stap met versnelling `a` (eenheden/s²): de snelheid gaat naar wat
    /// nodig is om het doel te halen en daar stil te staan (remweg v²/2a)
    fn met_optrek(&mut self, u: f32, doel: f32, vmax: f32, a: f32, dt: f32) -> f32 {
        let d = doel - u;
        let dv = a * dt;
        // Remweg in stappen van dt: met n stappen afremmen leg je a·dt²·n(n+1)/2 af
        let n = -0.5 + (0.25 + 2.0 * d.abs() / (dv * dt).max(1e-9)).sqrt();
        let gewenst = d.signum() * vmax.min(n * dv);
        self.snelheid += (gewenst - self.snelheid).clamp(-dv, dv);
        let nieuw = (u + self.snelheid * dt).clamp(-1.0, 1.0);
        // Over het doel heen met een lage snelheid: aangekomen. Te snel (het doel
        // sprong vlak voor ons): doorschieten en rustig terugkomen, geen ruk.
        if d != 0.0 && (doel - nieuw) * d <= 0.0 && self.snelheid.abs() <= 2.0 * dv {
            self.snelheid = 0.0;
            return doel;
        }
        if nieuw.abs() >= 1.0 {
            self.snelheid = 0.0;
        }
        nieuw
    }

    /// `uit` na de rust: `None` als de stand al `rust` lang niet veranderd is
    /// (rust 0 = altijd vasthouden)
    pub fn na_rust(&mut self, uit: Option<f32>, rust: Duration, nu: Instant) -> Option<f32> {
        let s = uit?;
        let sinds = match self.gezien {
            Some((v, t)) if v == s => t,
            _ => {
                self.gezien = Some((s, nu));
                nu
            }
        };
        (rust.is_zero() || nu.duration_since(sinds) < rust).then_some(s)
    }

    /// Geen bron: de stand blijft, alleen de tijd loopt door
    pub fn houd(&mut self, nu: Instant) -> Option<f32> {
        self.vorige = Some(nu);
        self.uit()
    }
}

/// Draaien op de pc: `./build.sh --test`
#[cfg(test)]
mod tests {
    use super::*;

    const SLAG: Duration = Duration::from_millis(2000);

    /// Loopt `ms` milliseconden in stappen van 20 ms, zoals de besturingslus
    fn schuif(r: &mut Roer, snelheid: f32, t: &mut Instant, ms: u64) -> Option<f32> {
        let mut s = r.schuif(snelheid, SLAG, *t);
        for _ in 0..ms / 20 {
            *t += Duration::from_millis(20);
            s = r.schuif(snelheid, SLAG, *t);
        }
        s
    }

    #[test]
    fn na_opstarten_geen_puls() {
        let mut r = Roer::new();
        let mut t = Instant::now();
        assert_eq!(r.houd(t), None);
        assert_eq!(schuif(&mut r, 0.0, &mut t, 500), None, "stick in het midden zet hem niet aan");
        assert_eq!(r.naar(0.0, t), Some(0.0), "terugveer stuurt altijd een stand");
    }

    #[test]
    fn terugveer_is_de_stand() {
        let mut r = Roer::new();
        let t = Instant::now();
        assert_eq!(r.naar(0.5, t), Some(0.5));
        assert_eq!(r.naar(-2.0, t), Some(-1.0));
        assert_eq!(r.naar(0.0, t), Some(0.0));
    }

    #[test]
    fn snelheid_schuift_en_blijft_staan() {
        let mut r = Roer::new();
        let mut t = Instant::now();
        // Halve snelheid, 1 s: een kwart van de 2 eenheden = 0,5
        let s = schuif(&mut r, 0.5, &mut t, 1000).unwrap();
        assert!((s - 0.5).abs() < 0.03, "stand {s}");
        // Los: blijft staan
        let los = schuif(&mut r, 0.0, &mut t, 1000).unwrap();
        assert!((los - s).abs() < 1e-6);
        // Lang vol rechts: niet verder dan 1
        assert_eq!(schuif(&mut r, 1.0, &mut t, 5000), Some(1.0));
    }

    #[test]
    fn houden_telt_de_tijd_niet_mee() {
        let mut r = Roer::new();
        let mut t = Instant::now();
        schuif(&mut r, 1.0, &mut t, 200);
        let s = r.stand();
        // Twee seconden geen bron, dan weer schuiven: geen sprong
        t += Duration::from_secs(2);
        r.houd(t);
        t += Duration::from_millis(20);
        let na = r.schuif(1.0, SLAG, t).unwrap();
        assert!(na - s < 0.03, "sprong van {s} naar {na}");
    }

    #[test]
    fn uitgang_volgt_hooguit_de_slag() {
        let mut r = Roer::new();
        let t = Instant::now();
        let slag = Duration::from_millis(2000);
        let op = |ms| t + Duration::from_millis(ms);
        assert_eq!(r.begrensd(None, slag, Duration::ZERO, t), None);
        assert_eq!(r.begrensd(Some(0.0), slag, Duration::ZERO, t), Some(0.0), "eerste keer meteen");
        // Naar vol rechts: 1 eenheid per seconde
        let u = r.begrensd(Some(1.0), slag, Duration::ZERO, op(500)).unwrap();
        assert!((u - 0.5).abs() < 1e-4, "na 0,5 s: {u}");
        assert_eq!(r.begrensd(Some(1.0), slag, Duration::ZERO, op(1500)), Some(1.0), "niet voorbij het doel");
        // Loslaten (terugveer): ook terug naar het midden geleidelijk
        let u = r.begrensd(Some(0.0), slag, Duration::ZERO, op(1600)).unwrap();
        assert!((u - 0.9).abs() < 1e-4, "na 0,1 s terug: {u}");
        assert_eq!(r.begrensd(Some(0.0), Duration::ZERO, Duration::ZERO, op(1600)), Some(0.0), "slag 0 = onbegrensd");
    }

    /// Loopt de uitgang in stappen van 20 ms naar `doel`; geeft de standen
    fn volg(r: &mut Roer, doel: f32, slag: Duration, optrek: Duration, t: &mut Instant, ms: u64) -> Vec<f32> {
        (0..ms / 20)
            .map(|_| {
                *t += Duration::from_millis(20);
                r.begrensd(Some(doel), slag, optrek, *t).unwrap()
            })
            .collect()
    }

    #[test]
    fn optrekken_en_afremmen() {
        // 07-11-2026: de TK-20MG liep vast bij harde omkeringen
        let (slag, optrek) = (Duration::from_millis(1000), Duration::from_millis(500));
        let mut r = Roer::new();
        let mut t = Instant::now();
        r.begrensd(Some(-1.0), slag, optrek, t);
        let heen = volg(&mut r, 1.0, slag, optrek, &mut t, 3000);
        assert_eq!(*heen.last().unwrap(), 1.0, "komt aan");
        // Snelheid per stap: nooit boven de slag, en per stap hooguit a·dt erbij
        let vmax = 2.0 * 0.02;
        let mut vorige = -1.0f32;
        let mut v_vorig = 0.0f32;
        for &u in &heen {
            let v = u - vorige;
            assert!(v <= vmax + 1e-4, "te snel: {v}");
            assert!((v - v_vorig).abs() <= vmax * 0.02 / 0.5 + 1e-4, "ruk: {v_vorig} -> {v}");
            assert!(u >= vorige - 1e-6, "terug zonder reden");
            (vorige, v_vorig) = (u, v);
        }
        // Langzamer dan zonder optrekken (1 s), maar niet veel: ~1,5 s
        let aan = heen.iter().position(|&u| u == 1.0).unwrap() as f32 * 0.02;
        assert!((1.3..1.8).contains(&aan), "hele slag in {aan} s");
    }

    #[test]
    fn omkeren_halverwege_zonder_ruk() {
        let (slag, optrek) = (Duration::from_millis(1000), Duration::from_millis(500));
        let mut r = Roer::new();
        let mut t = Instant::now();
        r.begrensd(Some(-1.0), slag, optrek, t);
        let mut alles = volg(&mut r, 1.0, slag, optrek, &mut t, 700);
        alles.extend(volg(&mut r, -1.0, slag, optrek, &mut t, 3000));
        assert_eq!(*alles.last().unwrap(), -1.0);
        let dv_max = 2.0 * 0.02 * 0.02 / 0.5 + 1e-4;
        let mut v_vorig = alles[1] - alles[0];
        for w in alles.windows(2).skip(1) {
            let v = w[1] - w[0];
            assert!((v - v_vorig).abs() <= dv_max, "ruk bij omkeren: {v_vorig} -> {v}");
            v_vorig = v;
        }
    }

    #[test]
    fn klein_stapje_en_stilstaan() {
        let (slag, optrek) = (Duration::from_millis(3000), Duration::from_millis(500));
        let mut r = Roer::new();
        let mut t = Instant::now();
        r.begrensd(Some(0.0), slag, optrek, t);
        let s = volg(&mut r, 0.05, slag, optrek, &mut t, 2000);
        assert_eq!(*s.last().unwrap(), 0.05);
        assert!(s.iter().all(|&u| u <= 0.05 + 1e-6), "niet doorschieten");
        // Na een lange pauze geen sprong
        t += Duration::from_secs(10);
        let u = r.begrensd(Some(1.0), slag, optrek, t).unwrap();
        assert!(u - 0.05 < 0.02, "sprong na pauze: {u}"); // één stap van hooguit 0,1 s optrekken
    }

    #[test]
    fn rust_zet_de_puls_uit_tot_de_stand_verandert() {
        let mut r = Roer::new();
        let t = Instant::now();
        let rust = Duration::from_millis(2000);
        let na = |r: &mut Roer, stand, ms| {
            let uit = r.naar(stand, t + Duration::from_millis(ms));
            r.na_rust(uit, rust, t + Duration::from_millis(ms))
        };
        assert_eq!(na(&mut r, 0.5, 0), Some(0.5));
        assert_eq!(na(&mut r, 0.5, 1900), Some(0.5));
        assert_eq!(na(&mut r, 0.5, 2000), None, "stil: puls uit");
        assert_eq!(na(&mut r, 0.6, 5000), Some(0.6), "bewogen: puls weer aan");
        assert_eq!(r.na_rust(Some(0.6), Duration::ZERO, t + Duration::from_secs(60)), Some(0.6), "0 = altijd");
        assert_eq!(r.na_rust(None, rust, t), None, "nog nooit aan");
    }

    #[test]
    fn centreren_zet_aan_en_in_het_midden() {
        let mut r = Roer::new();
        let mut t = Instant::now();
        schuif(&mut r, -1.0, &mut t, 600);
        r.centreren();
        assert_eq!(r.houd(t), Some(0.0));
    }
}
