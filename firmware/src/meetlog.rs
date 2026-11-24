//! Meetlog: elke [`INTERVAL`] een regel met spanning, stroom, gas en roer, voor
//! `GET /api/meetlog` (CSV). Zo zie je achteraf wat de accu deed bij sturen en gas
//! geven, ook korte dips die op `/api/status` (1× per s, gedempt) wegvallen.
//!
//! De ADS1115 meet één kanaal per lusronde; elk kanaal komt dus ~elke 60 ms langs.
//! `*_ruw` is de laatste losse meting, de andere waarden zijn gedempt.

use std::collections::VecDeque;
use std::fmt::Write;
use std::sync::Mutex;
use std::time::Duration;

pub const INTERVAL: Duration = Duration::from_millis(100);
/// 10 min bij 10 per seconde; ~40 B per regel, dat gaat naar de PSRAM
const REGELS: usize = 6000;

pub const KOP: &str = "nr,t_s,accu_v,accu_v_ruw,stroom_a,stroom_a_ruw,gas_pct,stap,relais,roer_pct,servo_us,temp_c\n";

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Monster {
    /// ms sinds het opstarten
    pub t_ms: u32,
    pub accu_v: f32,
    pub accu_v_ruw: f32,
    pub stroom_a: f32,
    pub stroom_a_ruw: f32,
    pub gas: u8,
    pub stap: i8,
    pub relais: bool,
    pub roer: i8,
    pub servo_us: u16,
    pub temp_c: f32,
}

impl Monster {
    pub fn csv(&self, nr: u32, uit: &mut String) {
        let _ = writeln!(
            uit,
            "{nr},{:.1},{:.2},{:.2},{:.2},{:.2},{},{},{},{},{},{:.1}",
            self.t_ms as f32 / 1000.0,
            self.accu_v,
            self.accu_v_ruw,
            self.stroom_a,
            self.stroom_a_ruw,
            self.gas,
            self.stap,
            self.relais as u8,
            self.roer,
            self.servo_us,
            self.temp_c
        );
    }
}

/// Ringbuffer met de laatste 10 minuten [`Monster`]s
pub struct Meetlog {
    regels: VecDeque<Monster>,
    /// Nummer van het volgende monster; `?na=` vraagt alleen wat daarna kwam
    volgende: u32,
}

impl Meetlog {
    pub const fn new() -> Self {
        Self { regels: VecDeque::new(), volgende: 0 }
    }

    pub fn voeg_toe(&mut self, m: Monster) {
        if self.regels.len() == REGELS {
            self.regels.pop_front();
        }
        self.regels.push_back(m);
        self.volgende = self.volgende.wrapping_add(1);
    }

    /// Kopie van de monsters vanaf nummer `na` (met hun nummer); buiten de lock opmaken
    pub fn sinds(&self, na: u32) -> Vec<(u32, Monster)> {
        let eerste = self.volgende.wrapping_sub(self.regels.len() as u32);
        let overslaan = na.saturating_sub(eerste) as usize;
        self.regels.iter().enumerate().skip(overslaan).map(|(i, m)| (eerste + i as u32, *m)).collect()
    }
}

/// Het meetlog; de besturingslus vult het, `GET /api/meetlog` leest het
pub static MEETLOG: Mutex<Meetlog> = Mutex::new(Meetlog::new());

#[cfg(test)]
mod tests {
    use super::*;

    fn m(t: u32) -> Monster {
        Monster { t_ms: t, ..Default::default() }
    }

    #[test]
    fn alleen_nieuwe_monsters() {
        let mut l = Meetlog::new();
        l.voeg_toe(m(0));
        l.voeg_toe(m(100));
        assert_eq!(l.sinds(0).len(), 2);
        assert_eq!(l.sinds(1), vec![(1, m(100))]);
        assert!(l.sinds(2).is_empty());
    }

    #[test]
    fn oudste_vallen_eraf_nummers_blijven() {
        let mut l = Meetlog::new();
        for i in 0..REGELS as u32 + 10 {
            l.voeg_toe(m(i));
        }
        let alles = l.sinds(0);
        assert_eq!(alles.len(), REGELS);
        assert_eq!(alles[0], (10, m(10)));
        assert_eq!(l.sinds(REGELS as u32 + 9), vec![(REGELS as u32 + 9, m(REGELS as u32 + 9))]);
    }

    #[test]
    fn csv_regel_past_bij_kop() {
        let mut s = String::new();
        Monster { t_ms: 1500, accu_v: 12.3, stap: -2, relais: true, servo_us: 1500, ..Default::default() }.csv(7, &mut s);
        assert_eq!(s, "7,1.5,12.30,0.00,0.00,0.00,0,-2,1,0,1500,0.0\n");
        assert_eq!(s.split(',').count(), KOP.split(',').count());
    }
}
