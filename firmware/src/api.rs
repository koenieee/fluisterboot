//! API-handlers zonder HTTP of ESP-IDF: dezelfde voor HTTP (`net.rs`) en Bluetooth (`ble.rs`).
//!
//! `net.rs` vertaalt HTTP-verzoeken naar `Verzoek`, roept `verwerk()` aan,
//! en stuurt het `Antwoord` terug als JSON. `net.rs` zet een `Opdracht` om
//! in een bericht voor de besturingslus.

use std::sync::Mutex;

use anyhow::Result;
use serde::Deserialize;
use serde_json::{json, Value};

use crate::instellingen::Instellingen;

/// HTTP-methode voor een verzoek.
#[derive(Clone, Copy)]
pub enum Methode {
    Get,
    Post,
}

/// Een API-verzoek: methode, pad, wachtwoorden en body.
pub struct Verzoek<'a> {
    pub methode: Methode,
    /// Pad, eventueel met `?na=…&max=…` (zelfde vorm via HTTP en BLE)
    pub pad: &'a str,
    pub wachtwoorden: &'a [&'a str],
    pub body: &'a [u8],
}

/// Wat de handler kan terugsturen als opdracht.
#[derive(Debug, Clone, PartialEq)]
pub enum Opdracht {
    Besturen { stap: i8, roer: f32 },
    Kanaal { kanaal: u8, duty: u16 },
    Stop,
    Centreren,
    Leren,
    Instellingen(Instellingen),
    Herstart,
}

/// Het antwoord op een verzoek.
#[derive(Debug, Clone, PartialEq)]
pub struct Antwoord {
    pub code: u16,
    pub json: Value,
}

/// Omgeving die opdrachten uitvoert en instellingen opslaat.
pub trait Omgeving {
    fn opdracht(&self, o: Opdracht) -> Result<()>;
    fn opslaan(&self, inst: &Instellingen) -> Result<()>;
    /// De inhoud van `GET /api/status` (ESP-IDF: RAM, stacks, uptime); standaard leeg
    fn status(&self) -> Value {
        json!({})
    }
}

/// Getal uit de query (`na=12&max=50`), of `None`
fn query_getal(query: &str, naam: &str) -> Option<u32> {
    query.split('&').find_map(|d| d.strip_prefix(naam)?.strip_prefix('=')?.parse().ok())
}

/// Zoveel meetlogregels per antwoord als `max` ontbreekt: ~12 KB, past ruim in PSRAM.
/// Via HTTP streamt `net.rs` het hele meetlog zelf; dit geldt voor BLE.
pub const MEETLOG_MAX: u32 = 200;

/// Wachtwoordcontrole: `true` als `inst.api_wachtwoord` leeg is,
/// of als één van de `wachtwoorden` er precies gelijk aan is.
pub fn toegang(wachtwoorden: &[&str], inst: &Instellingen) -> bool {
    inst.api_wachtwoord.is_empty() || wachtwoorden.contains(&inst.api_wachtwoord.as_str())
}

const FOUT_WW: &str = "X-Password ontbreekt of klopt niet";

fn fout(code: u16, tekst: impl std::fmt::Display) -> Antwoord {
    Antwoord { code, json: json!({"fout": tekst.to_string()}) }
}

/// Opdracht doorgeven; 200 `{"ok":true}` of 500 met de fout
fn doorgeven(omg: &dyn Omgeving, o: Opdracht) -> Antwoord {
    match omg.opdracht(o) {
        Ok(()) => Antwoord { code: 200, json: json!({"ok": true}) },
        Err(e) => fout(500, e),
    }
}

/// Het eigenlijke werk: route matchen, wachtwoord controleren, opdracht doorgeven.
///
/// De instellingen-lock zit **nooit** vast tijdens `omg.opdracht()`: die stuurt naar de
/// besturingslus, en die leest dezelfde instellingen (anders een deadlock).
pub fn verwerk(v: &Verzoek, inst: &Mutex<Instellingen>, omg: &dyn Omgeving) -> Antwoord {
    let lock = || inst.lock().unwrap_or_else(|e| e.into_inner());
    let open = || toegang(v.wachtwoorden, &lock());
    let (pad, query) = v.pad.split_once('?').unwrap_or((v.pad, ""));
    let na = query_getal(query, "na").unwrap_or(0);
    let max = query_getal(query, "max");
    match (v.methode, pad) {
        (Methode::Post, "/api/stop") => doorgeven(omg, Opdracht::Stop),
        (Methode::Get, "/api/status") => Antwoord { code: 200, json: omg.status() },
        (Methode::Get, "/api/log") => {
            let (mut regels, volgende) = crate::logboek::LOGBOEK.lock().unwrap_or_else(|e| e.into_inner()).sinds(na);
            if let Some(m) = max {
                // De nieuwste `max` regels; `volgende` blijft gelijk
                regels.drain(..regels.len().saturating_sub(m as usize));
            }
            Antwoord { code: 200, json: json!({"regels": regels, "volgende": volgende}) }
        }
        (Methode::Get, "/api/meetlog") => {
            // Kopie buiten de lock opmaken; de oudste `max` vanaf `na`, verder met na = laatste nr + 1
            let monsters = crate::meetlog::MEETLOG.lock().unwrap_or_else(|e| e.into_inner()).sinds(na);
            let mut csv = String::from(crate::meetlog::KOP);
            for (nr, m) in monsters.iter().take(max.unwrap_or(MEETLOG_MAX) as usize) {
                m.csv(*nr, &mut csv);
            }
            Antwoord { code: 200, json: Value::String(csv) }
        }
        (Methode::Get, "/api/instellingen") => Antwoord { code: 200, json: lock().openbaar() },
        (Methode::Post, "/api/besturen" | "/api/kanaal" | "/api/centreren" | "/api/leren" | "/api/herstart")
            if !open() =>
        {
            fout(401, FOUT_WW)
        }
        (Methode::Post, "/api/besturen") => match serde_json::from_slice::<Besturen>(v.body) {
            Ok(b) => doorgeven(omg, Opdracht::Besturen { stap: b.stap, roer: b.roer }),
            Err(e) => fout(400, e),
        },
        (Methode::Post, "/api/kanaal") => match serde_json::from_slice::<Kanaal>(v.body) {
            Ok(k) if k.kanaal < 16 && k.duty <= 4095 => {
                doorgeven(omg, Opdracht::Kanaal { kanaal: k.kanaal, duty: k.duty })
            }
            Ok(_) => fout(400, "kanaal 0–15, duty 0–4095"),
            Err(e) => fout(400, e),
        },
        (Methode::Post, "/api/centreren") => doorgeven(omg, Opdracht::Centreren),
        (Methode::Post, "/api/leren") => doorgeven(omg, Opdracht::Leren),
        (Methode::Post, "/api/herstart") => doorgeven(omg, Opdracht::Herstart),
        (Methode::Post, "/api/instellingen") => {
            // Eén lock van controle tot en met bijwerken: anders kan een gelijktijdige
            // wijziging (KEY1, profiel) tussendoor weer overschreven worden
            let mut huidig = lock();
            if !toegang(v.wachtwoorden, &huidig) {
                return fout(401, FOUT_WW);
            }
            let wijziging: Value = match serde_json::from_slice(v.body) {
                Ok(w) => w,
                Err(e) => return fout(400, e),
            };
            let nieuw = match huidig.bijgewerkt(&wijziging) {
                Ok(n) => n,
                Err(e) => return fout(400, format!("{e:#}")),
            };
            if let Err(e) = omg.opslaan(&nieuw) {
                return fout(500, format!("{e:#}"));
            }
            let herstart_nodig = nieuw.wifi_ssid != huidig.wifi_ssid
                || nieuw.wifi_wachtwoord != huidig.wifi_wachtwoord
                || nieuw.ap_wachtwoord != huidig.ap_wachtwoord;
            *huidig = nieuw.clone();
            drop(huidig);
            match omg.opdracht(Opdracht::Instellingen(nieuw)) {
                Ok(()) => Antwoord { code: 200, json: json!({"ok": true, "herstart_nodig": herstart_nodig}) },
                Err(e) => fout(500, e),
            }
        }
        _ => fout(404, format!("onbekend: {} {}", method_name(v.methode), pad)),
    }
}

/// Naam van een methode voor de 404-melding.
fn method_name(m: Methode) -> &'static str {
    match m {
        Methode::Get => "GET",
        Methode::Post => "POST",
    }
}

// ── privé: deserialisatie-structs (verhuizen van net.rs) ──

#[derive(Deserialize)]
struct Besturen {
    stap: i8,
    #[serde(default)]
    roer: f32,
}

#[derive(Deserialize)]
struct Kanaal {
    kanaal: u8,
    duty: u16,
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Leeg;
    impl Omgeving for Leeg {
        fn opdracht(&self, _: Opdracht) -> Result<()> {
            Ok(())
        }
        fn opslaan(&self, _: &Instellingen) -> Result<()> {
            Ok(())
        }
        fn status(&self) -> Value {
            json!({"gas": 0})
        }
    }

    fn get(pad: &str) -> Antwoord {
        let inst = Mutex::new(Instellingen { api_wachtwoord: "geheim".into(), ..Default::default() });
        verwerk(&Verzoek { methode: Methode::Get, pad, wachtwoorden: &[], body: b"" }, &inst, &Leeg)
    }

    #[test]
    fn query_getallen() {
        assert_eq!(query_getal("na=12&max=50", "na"), Some(12));
        assert_eq!(query_getal("na=12&max=50", "max"), Some(50));
        assert_eq!(query_getal("nax=3", "na"), None);
        assert_eq!(query_getal("", "na"), None);
    }

    #[test]
    fn status_log_en_meetlog_zonder_wachtwoord_en_met_query() {
        assert_eq!(get("/api/status").json, json!({"gas": 0}));
        assert_eq!(get("/api/status?x=1").code, 200);
        crate::logboek::LOGBOEK.lock().unwrap().voeg_toe("een".into());
        crate::logboek::LOGBOEK.lock().unwrap().voeg_toe("twee".into());
        let log = get("/api/log?max=1").json;
        assert_eq!(log["regels"].as_array().unwrap().len(), 1);
        assert_eq!(log["regels"][0][1], "twee");
        let volgende = log["volgende"].as_u64().unwrap();
        assert!(get(&format!("/api/log?na={volgende}")).json["regels"].as_array().unwrap().is_empty());

        for t in 0..5 {
            crate::meetlog::MEETLOG.lock().unwrap().voeg_toe(crate::meetlog::Monster { t_ms: t, ..Default::default() });
        }
        let csv = get("/api/meetlog?na=1&max=2").json;
        let regels: Vec<&str> = csv.as_str().unwrap().lines().collect();
        assert_eq!(regels.len(), 3, "kop + 2 regels");
        assert!(regels[0].starts_with("nr,"));
        assert!(regels[1].starts_with("1,") && regels[2].starts_with("2,"));
        assert_eq!(get("/api/onzin?na=1").json["fout"], "onbekend: GET /api/onzin");
    }
}
