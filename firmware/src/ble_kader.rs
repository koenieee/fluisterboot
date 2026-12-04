//! BLE-kaders: berichten in stukken knippen en weer samenvoegen, verzoeken als
//! JSON naar `api::verwerk()`, de koppelmodus en de pincode. Zonder ESP-IDF, zodat
//! het in de host-tests draait. De GATT-dienst zelf staat in `ble.rs`.
//!
//! Een stuk is `[vlag, data...]`: vlag 1 = laatste stuk, 0 = er komt meer. Een stuk `[2]`
//! (alleen ESP → telefoon) betekent: het halve bericht tot nu toe weggooien, het komt niet af.

use std::time::{Duration, Instant};

use serde::Deserialize;
use serde_json::{json, Value};

use crate::api::{Antwoord, Methode};

/// Hoogstens zoveel bytes per pakket, vlag meegeteld
pub const STUK: usize = 180;
/// Langer bericht = fout
pub const MAX_BERICHT: usize = 4096;
/// Zo lang staat de koppelmodus aan na KEY2 3 s
pub const KOPPELTIJD: Duration = Duration::from_secs(60);

const MEER: u8 = 0;
const LAATSTE: u8 = 1;

/// Knipt een bericht in stukken van hoogstens `STUK` bytes; leeg bericht = `[1]`
pub fn in_stukken(data: &[u8]) -> Vec<Vec<u8>> {
    stukken(data).collect()
}

/// Zoals [`in_stukken`], maar één stuk tegelijk: een groot antwoord (meetlog, log) hoeft
/// dan niet in tientallen kleine stukjes in het interne RAM te staan
pub fn stukken(data: &[u8]) -> impl Iterator<Item = Vec<u8>> + '_ {
    let n = data.len().div_ceil(STUK - 1).max(1);
    (0..n).map(move |i| {
        let d = &data[(i * (STUK - 1)).min(data.len())..((i + 1) * (STUK - 1)).min(data.len())];
        let mut s = Vec::with_capacity(d.len() + 1);
        s.push(if i + 1 == n { LAATSTE } else { MEER });
        s.extend_from_slice(d);
        s
    })
}

/// Voegt stukken samen tot een bericht. Na een fout begint hij opnieuw.
#[derive(Default)]
pub struct Samensteller {
    buf: Vec<u8>,
}

impl Samensteller {
    /// `Some(bericht)` bij het laatste stuk, `None` als er nog meer komt
    pub fn stuk(&mut self, s: &[u8]) -> Result<Option<Vec<u8>>, String> {
        let fout = match s.split_first() {
            None => Some("leeg stuk".to_string()),
            Some((&v, _)) if v != MEER && v != LAATSTE => Some(format!("onbekende vlag {v}")),
            Some((_, d)) if self.buf.len() + d.len() > MAX_BERICHT => {
                Some(format!("bericht langer dan {MAX_BERICHT} bytes"))
            }
            _ => None,
        };
        if let Some(f) = fout {
            self.buf.clear();
            return Err(f);
        }
        let (&vlag, data) = s.split_first().ok_or("leeg stuk")?;
        self.buf.extend_from_slice(data);
        Ok((vlag == LAATSTE).then(|| std::mem::take(&mut self.buf)))
    }
}

#[derive(Deserialize)]
struct JsonVerzoek {
    m: String,
    p: Option<String>,
    b: Option<Value>,
}

/// `{"m": "GET"|"POST", "p": "/api/...", "b": <optioneel>}` → (methode, pad, body)
pub fn verzoek_uit_json(b: &[u8]) -> Result<(Methode, String, Vec<u8>), String> {
    let v: JsonVerzoek = serde_json::from_slice(b).map_err(|e| format!("kapotte JSON: {e}"))?;
    let methode = match v.m.as_str() {
        "GET" => Methode::Get,
        "POST" => Methode::Post,
        m => return Err(format!("onbekende methode {m}")),
    };
    let pad = v.p.ok_or("pad \"p\" ontbreekt")?;
    let body = match v.b {
        Some(b) => serde_json::to_vec(&b).map_err(|e| e.to_string())?,
        None => Vec::new(),
    };
    Ok((methode, pad, body))
}

/// Het `"id"` van een verzoek, als het er een heeft. De pagina koppelt het antwoord daarop,
/// niet op de volgorde: na één verloren antwoord schoof anders alles een plek op (de status
/// kreeg het log-antwoord).
pub fn verzoek_id(b: &[u8]) -> Option<Value> {
    #[derive(Deserialize)]
    struct MetId {
        id: Option<Value>,
    }
    serde_json::from_slice::<MetId>(b).ok()?.id.filter(|v| !v.is_null())
}

/// `{"code": <code>, "json": <json>}` als bytes, met `"id"` van het verzoek als dat er was
pub fn antwoord_json(a: &Antwoord, id: Option<&Value>) -> Vec<u8> {
    let mut v = json!({"code": a.code, "json": a.json});
    if let Some(id) = id {
        v["id"] = id.clone();
    }
    v.to_string().into_bytes()
}

/// Koppelmodus: actief tot `KOPPELTIJD` na de laatste start
#[derive(Default)]
pub struct Koppelmodus {
    tot: Option<Instant>,
}

impl Koppelmodus {
    /// Aan tot `nu + KOPPELTIJD`; opnieuw starten verlengt
    pub fn start(&mut self, nu: Instant) {
        self.tot = Some(nu + KOPPELTIJD);
    }

    pub fn stop(&mut self) {
        self.tot = None;
    }

    pub fn actief(&self, nu: Instant) -> bool {
        self.tot.is_some_and(|t| nu < t)
    }
}

/// Pincode van 6 cijfers uit een willekeurig getal
pub fn pin_uit(willekeurig: u32) -> u32 {
    willekeurig % 1_000_000
}

/// Altijd 6 cijfers, met voorloopnullen
pub fn pin_tekst(pin: u32) -> String {
    format!("{pin:06}")
}

/// Snel pad voor besturen (kenmerk `besturen`, geen JSON): 2 bytes,
/// `[stap als i8, roer in % als i8 (−100 … 100)]` → (stap, roer −1 … 1)
pub fn besturen_uit(b: &[u8]) -> Result<(i8, f32), String> {
    let &[stap, roer] = b else {
        return Err(format!("besturen is 2 bytes, niet {}", b.len()));
    };
    let roer = roer as i8;
    if !(-100..=100).contains(&roer) {
        return Err(format!("roer {roer} buiten −100 … 100"));
    }
    Ok((stap as i8, f32::from(roer) / 100.0))
}

/// De velden onder "Geavanceerd" op de webpagina (`<details id="geavanceerd">` in
/// `web/index.html`; houd beide gelijk). Via Bluetooth alleen met `"bevestigd": true`
/// (gekoppeld mag instellingen wijzigen, maar bij deze velden eerst een waarschuwing).
pub const GEAVANCEERD: [&str; 13] = [
    "wifi_ssid",
    "wifi_wachtwoord",
    "ap_wachtwoord",
    "api_wachtwoord",
    "relais_pauze_ms",
    "roer_snelheid_ms",
    "servo_midden_us",
    "servo_uitslag_us",
    "servo_omkeren",
    "servo_slag_ms",
    "servo_optrek_ms",
    "servo_rust_ms",
    "led_omkeren",
];

/// Body van `POST /api/instellingen` via Bluetooth. `huidig` = de huidige instellingen
/// als JSON, mét geheimen. Verandert de wijziging een geavanceerd veld zonder
/// `"bevestigd": true`, dan `Err(409 met waarschuwing en velden)`: niets opslaan.
/// Anders `Ok(body zonder "bevestigd")`. Geen JSON-object: ongewijzigd door, de API
/// geeft dan zelf de fout.
pub fn controleer_geavanceerd(huidig: &Value, body: &[u8]) -> Result<Vec<u8>, Antwoord> {
    let Ok(Value::Object(mut w)) = serde_json::from_slice::<Value>(body) else {
        return Ok(body.to_vec());
    };
    let bevestigd = w.remove("bevestigd") == Some(Value::Bool(true));
    let velden: Vec<&str> = GEAVANCEERD
        .into_iter()
        .filter(|k| w.get(*k).is_some_and(|n| huidig.get(*k) != Some(n)))
        .collect();
    if !velden.is_empty() && !bevestigd {
        return Err(Antwoord {
            code: 409,
            json: json!({
                "waarschuwing": "Geavanceerde instellingen: een fout hierin kan de WiFi, \
                    het wachtwoord of het roer onbruikbaar maken. Stuur opnieuw met \
                    \"bevestigd\": true om toch op te slaan.",
                "velden": velden,
            }),
        });
    }
    Ok(Value::Object(w).to_string().into_bytes())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn geavanceerd_eerst_waarschuwen() {
        let huidig = json!({"led_helderheid": 50, "servo_midden_us": 1500, "api_wachtwoord": "geheim"});
        // Gewoon veld: zonder bevestiging door
        assert!(controleer_geavanceerd(&huidig, br#"{"led_helderheid": 30}"#).is_ok());
        // Geavanceerd maar ongewijzigd (webpagina stuurt alles mee): door
        assert!(controleer_geavanceerd(&huidig, br#"{"servo_midden_us": 1500}"#).is_ok());
        // Geavanceerd en gewijzigd: 409 met de velden, ook een leeg wachtwoord
        let a = controleer_geavanceerd(&huidig, br#"{"servo_midden_us": 1450, "api_wachtwoord": ""}"#)
            .unwrap_err();
        assert_eq!(a.code, 409);
        assert_eq!(a.json["velden"], json!(["api_wachtwoord", "servo_midden_us"]));
        // bevestigd: false telt niet
        assert!(controleer_geavanceerd(&huidig, br#"{"servo_midden_us": 1450, "bevestigd": false}"#).is_err());
        // Bevestigd: door, zonder het veld "bevestigd" (dat kent de API niet)
        let b = controleer_geavanceerd(&huidig, br#"{"servo_midden_us": 1450, "bevestigd": true}"#).unwrap();
        assert_eq!(serde_json::from_slice::<Value>(&b).unwrap(), json!({"servo_midden_us": 1450}));
        // Geen object: ongewijzigd door
        assert_eq!(controleer_geavanceerd(&huidig, b"[1]").unwrap(), b"[1]");
    }

    #[test]
    fn antwoord_draagt_id_van_verzoek() {
        let a = Antwoord { code: 200, json: json!({"ok": true}) };
        let id = verzoek_id(br#"{"m":"GET","p":"/api/status","id":7}"#);
        assert_eq!(id, Some(json!(7)));
        let v: Value = serde_json::from_slice(&antwoord_json(&a, id.as_ref())).unwrap();
        assert_eq!(v, json!({"code": 200, "json": {"ok": true}, "id": 7}));
        // Zonder id (oude pagina, tools/ble_ota.py): antwoord zonder id
        assert_eq!(verzoek_id(br#"{"m":"GET","p":"/api/status"}"#), None);
        assert_eq!(verzoek_id(b"kapot"), None);
        let v: Value = serde_json::from_slice(&antwoord_json(&a, None)).unwrap();
        assert!(v.get("id").is_none());
    }

    #[test]
    fn besturen_twee_bytes() {
        assert_eq!(besturen_uit(&[2, 50]), Ok((2, 0.5)));
        assert_eq!(besturen_uit(&[(-3i8) as u8, (-100i8) as u8]), Ok((-3, -1.0)));
        assert!(besturen_uit(&[1]).is_err());
        assert!(besturen_uit(&[1, 2, 3]).is_err());
        assert!(besturen_uit(&[0, 101]).is_err());
    }
}
