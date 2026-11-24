//! Hoe lang een ronde van de besturingslus duurt, per deel, voor `GET /api/status`.
//!
//! Aanleiding (15-11-2026): met `servo_optrek_ms` 500 haalde de servo via
//! `/api/besturen` maar ~20 % van zijn uitslag. Het optrekken in `roer.rs` rekent
//! per ronde met hooguit 0,1 s; bij rondes van 0,2 s of langer kruipt hij. De lus
//! hoort elke 20 ms te lopen; hiermee zie je hoe lang hij echt duurt en welk deel
//! de tijd kost.
//!
//! De delen sluiten op elkaar aan (tijdstempels na elkaar in de lus), dus hun som
//! is de hele ronde. Elke [`VENSTER`] komt er een nieuwe [`LusStand`].

use std::time::{Duration, Instant};

use serde::Serialize;

/// In deze volgorde komen de tijden van [`Lusduur::ronde`]
pub const DELEN: [&str; 5] = ["wachten", "verwerken", "pca", "ads", "rest"];
pub const VENSTER: Duration = Duration::from_secs(5);

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Deel {
    pub naam: &'static str,
    pub gem_ms: f32,
    pub max_ms: f32,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct LusStand {
    /// Rondes in het laatste venster
    pub rondes: u32,
    /// Hele ronde
    pub gem_ms: f32,
    pub max_ms: f32,
    pub delen: Vec<Deel>,
}

/// Meet per ronde hoe lang elk deel van de besturingslus duurt en vat dat elke [`VENSTER`] samen
pub struct Lusduur {
    begin: Option<Instant>,
    rondes: u32,
    som: [Duration; 6],
    max: [Duration; 6],
}

fn ms(d: Duration) -> f32 {
    d.as_secs_f32() * 1000.0
}

impl Lusduur {
    pub const fn new() -> Self {
        Self { begin: None, rondes: 0, som: [Duration::ZERO; 6], max: [Duration::ZERO; 6] }
    }

    /// Eén ronde, aan het eind ervan (`nu`). Geeft een nieuwe stand als het venster vol is.
    pub fn ronde(&mut self, nu: Instant, delen: [Duration; 5]) -> Option<LusStand> {
        let begin = *self.begin.get_or_insert(nu);
        let totaal: Duration = delen.iter().sum();
        for (i, d) in std::iter::once(totaal).chain(delen).enumerate() {
            self.som[i] += d;
            self.max[i] = self.max[i].max(d);
        }
        self.rondes += 1;
        if nu.duration_since(begin) < VENSTER {
            return None;
        }
        let n = self.rondes;
        let gem = |i: usize| ms(self.som[i]) / n as f32;
        let stand = LusStand {
            rondes: n,
            gem_ms: gem(0),
            max_ms: ms(self.max[0]),
            delen: DELEN
                .iter()
                .enumerate()
                .map(|(i, naam)| Deel { naam, gem_ms: gem(i + 1), max_ms: ms(self.max[i + 1]) })
                .collect(),
        };
        *self = Self::new();
        self.begin = Some(nu);
        Some(stand)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn d(ms: u64) -> Duration {
        Duration::from_millis(ms)
    }

    #[test]
    fn geen_stand_voor_het_venster_vol_is() {
        let mut l = Lusduur::new();
        let t = Instant::now();
        assert!(l.ronde(t, [d(20), d(1), d(1), d(1), d(1)]).is_none());
        assert!(l.ronde(t + d(4000), [d(20), d(1), d(1), d(1), d(1)]).is_none());
    }

    #[test]
    fn gemiddelde_en_max_per_deel() {
        let mut l = Lusduur::new();
        let t = Instant::now();
        l.ronde(t, [d(20), d(2), d(4), d(1), d(1)]);
        let s = l.ronde(t + VENSTER, [d(0), d(2), d(200), d(3), d(1)]).unwrap();
        assert_eq!(s.rondes, 2);
        assert!((s.gem_ms - 117.0).abs() < 0.01, "{}", s.gem_ms);
        assert!((s.max_ms - 206.0).abs() < 0.01);
        let pca = s.delen.iter().find(|x| x.naam == "pca").unwrap();
        assert!((pca.gem_ms - 102.0).abs() < 0.01);
        assert!((pca.max_ms - 200.0).abs() < 0.01);
        assert_eq!(s.delen.len(), DELEN.len());
    }

    #[test]
    fn nieuw_venster_begint_leeg() {
        let mut l = Lusduur::new();
        let t = Instant::now();
        l.ronde(t, [d(500), d(0), d(0), d(0), d(0)]);
        l.ronde(t + VENSTER, [d(1), d(0), d(0), d(0), d(0)]).unwrap();
        let s = l.ronde(t + VENSTER * 2, [d(3), d(0), d(0), d(0), d(0)]).unwrap();
        assert_eq!(s.rondes, 1);
        assert!((s.max_ms - 3.0).abs() < 0.01);
    }
}
