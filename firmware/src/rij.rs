//! De hoofdrij van de besturing per ronde leeghalen (07-11-2026). Een USB-controller stuurt
//! bij elke stickbeweging een report (vaak 125–250 per seconde); de besturingslus pakte er één
//! per ronde en deed daarna een hele ronde I²C. Kostte een ronde meer dan de tijd tussen twee
//! reports, dan groeide de rij en liepen roer en leds na het sturen nog seconden door (op
//! I²C 10 kHz erg merkbaar). Nu: alles wat klaarstaat in één ronde, opeenvolgende
//! controller-invoer met dezelfde knoppen samengevoegd tot de laatste.
//!
//! Een knopwissel (indrukken of loslaten) gaat nooit verloren: per ronde hooguit één wissel;
//! de invoer erna blijft liggen voor de volgende ronde. Zo ziet de bediening een korte druk
//! (gas een stap op) altijd als indrukken én loslaten. Andere berichten (stop, instellingen,
//! verbonden/weg, API) komen allemaal door, in volgorde.

use std::sync::mpsc::{Receiver, RecvTimeoutError, TryRecvError};
use std::time::Duration;

/// Hooguit zoveel berichten per ronde, zodat de lus (en de watchdog) altijd doorloopt
pub const MAX_PER_RONDE: usize = 500;

/// De bronnen zijn allemaal weg
#[derive(Debug, PartialEq)]
pub struct Gestopt;

/// Leest de meldingenrij per ronde leeg; een melding die tot de volgende ronde moet wachten
/// (zie de moduledoc) blijft hier staan.
pub struct Rij<T> {
    uitgesteld: Option<T>,
}

impl<T> Default for Rij<T> {
    fn default() -> Self {
        Self { uitgesteld: None }
    }
}

impl<T> Rij<T> {
    /// Wacht hooguit `wacht` op het eerste bericht en haalt daarna op wat klaarstaat.
    /// `knoppen(m)` geeft de knoppenstand van controller-invoer, `None` voor andere berichten;
    /// `nu` is de knoppenstand die de besturing nu heeft.
    pub fn ronde<K: PartialEq>(
        &mut self,
        rx: &Receiver<T>,
        wacht: Duration,
        mut nu: K,
        knoppen: impl Fn(&T) -> Option<K>,
    ) -> Result<Vec<T>, Gestopt> {
        let eerste = match self.uitgesteld.take() {
            Some(m) => m,
            None => match rx.recv_timeout(wacht) {
                Ok(m) => m,
                Err(RecvTimeoutError::Timeout) => return Ok(Vec::new()),
                Err(RecvTimeoutError::Disconnected) => return Err(Gestopt),
            },
        };
        let mut uit: Vec<T> = Vec::new();
        let mut wissel = false;
        let mut volgend = Some(eerste);
        while let Some(m) = volgend.take() {
            match knoppen(&m) {
                Some(k) if k == nu => {
                    // Alleen de stick veranderd: de vorige invoer is achterhaald
                    if uit.last().is_some_and(|v| knoppen(v).is_some()) {
                        uit.pop();
                    }
                    uit.push(m);
                }
                Some(_) if wissel => {
                    self.uitgesteld = Some(m);
                    break;
                }
                Some(k) => {
                    // De invoer ervoor had de oude knoppen, die de besturing al kent: achterhaald
                    if uit.last().is_some_and(|v| knoppen(v).is_some()) {
                        uit.pop();
                    }
                    nu = k;
                    wissel = true;
                    uit.push(m);
                }
                None => uit.push(m),
            }
            if uit.len() >= MAX_PER_RONDE {
                break;
            }
            volgend = match rx.try_recv() {
                Ok(m) => Some(m),
                Err(TryRecvError::Empty) => None,
                // Wat er nog lag eerst verwerken; de volgende ronde meldt het
                Err(TryRecvError::Disconnected) => None,
            };
        }
        Ok(uit)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::mpsc::channel;

    #[derive(Debug, Clone, PartialEq)]
    enum B {
        Pad { knoppen: u32, x: i32 },
        Stop,
    }
    fn knoppen(b: &B) -> Option<u32> {
        match b {
            B::Pad { knoppen, .. } => Some(*knoppen),
            B::Stop => None,
        }
    }
    const W: Duration = Duration::from_millis(1);

    #[test]
    fn vijfhonderd_stickberichten_in_een_ronde_laatste_wint() {
        let (tx, rx) = channel();
        for x in 0..500 {
            tx.send(B::Pad { knoppen: 0, x }).unwrap();
        }
        let mut rij = Rij::default();
        assert_eq!(rij.ronde(&rx, W, 0, knoppen).unwrap(), [B::Pad { knoppen: 0, x: 499 }]);
        assert!(rij.ronde(&rx, W, 0, knoppen).unwrap().is_empty(), "rij is leeg");
    }

    #[test]
    fn korte_druk_gaat_niet_verloren() {
        // indrukken en loslaten tussen twee rondes: twee rondes, elk één wissel
        let (tx, rx) = channel();
        tx.send(B::Pad { knoppen: 0, x: 1 }).unwrap();
        tx.send(B::Pad { knoppen: 1, x: 2 }).unwrap();
        tx.send(B::Pad { knoppen: 1, x: 3 }).unwrap();
        tx.send(B::Pad { knoppen: 0, x: 4 }).unwrap();
        tx.send(B::Pad { knoppen: 0, x: 5 }).unwrap();
        let mut rij = Rij::default();
        let r1 = rij.ronde(&rx, W, 0, knoppen).unwrap();
        assert_eq!(r1, [B::Pad { knoppen: 1, x: 3 }], "x 1 achterhaald, de druk zit erin");
        let r2 = rij.ronde(&rx, W, 1, knoppen).unwrap();
        assert_eq!(r2, [B::Pad { knoppen: 0, x: 5 }], "loslaten in de volgende ronde");
    }

    #[test]
    fn stop_komt_altijd_door_in_volgorde() {
        let (tx, rx) = channel();
        tx.send(B::Pad { knoppen: 0, x: 1 }).unwrap();
        tx.send(B::Stop).unwrap();
        tx.send(B::Pad { knoppen: 0, x: 2 }).unwrap();
        tx.send(B::Pad { knoppen: 0, x: 3 }).unwrap();
        let mut rij = Rij::default();
        let r = rij.ronde(&rx, W, 0, knoppen).unwrap();
        assert_eq!(r, [B::Pad { knoppen: 0, x: 1 }, B::Stop, B::Pad { knoppen: 0, x: 3 }]);
    }

    #[test]
    fn niets_in_de_rij_en_gestopt() {
        let (tx, rx) = channel::<B>();
        let mut rij = Rij::default();
        assert!(rij.ronde(&rx, W, 0, knoppen).unwrap().is_empty());
        tx.send(B::Stop).unwrap();
        drop(tx);
        assert_eq!(rij.ronde(&rx, W, 0, knoppen).unwrap(), [B::Stop], "eerst afmaken");
        assert_eq!(rij.ronde(&rx, W, 0, knoppen), Err(Gestopt));
    }

    #[test]
    fn hooguit_max_per_ronde() {
        let (tx, rx) = channel();
        for _ in 0..MAX_PER_RONDE + 10 {
            tx.send(B::Stop).unwrap();
        }
        let mut rij = Rij::default();
        assert_eq!(rij.ronde(&rx, W, 0, knoppen).unwrap().len(), MAX_PER_RONDE);
        assert_eq!(rij.ronde(&rx, W, 0, knoppen).unwrap().len(), 10);
    }
}
