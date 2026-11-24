//! Acceptatietest fase 1: `api.rs`, de API zonder HTTP (geschreven door Claude, 23-11-2026).
//! Blijft staan als regressietest (fase 1 is af).
//! Spec: `taken/TAAK-1-api-zonder-http.md`.
use std::cell::RefCell;
use std::sync::{Arc, Mutex};

use serde_json::json;

use crate::api::{verwerk, Antwoord, Methode, Omgeving, Opdracht, Verzoek};
use crate::instellingen::Instellingen;

/// Neemt op wat `verwerk` doorgeeft, en of de instellingen-lock vrij was tijdens `opdracht()`
struct Nep {
    inst: Arc<Mutex<Instellingen>>,
    opdrachten: RefCell<Vec<Opdracht>>,
    opgeslagen: RefCell<Vec<Instellingen>>,
    lock_bezet_tijdens_opdracht: RefCell<bool>,
    opslaan_faalt: bool,
}

impl Omgeving for Nep {
    fn opdracht(&self, o: Opdracht) -> anyhow::Result<()> {
        if self.inst.try_lock().is_err() {
            *self.lock_bezet_tijdens_opdracht.borrow_mut() = true;
        }
        self.opdrachten.borrow_mut().push(o);
        Ok(())
    }
    fn opslaan(&self, inst: &Instellingen) -> anyhow::Result<()> {
        if self.opslaan_faalt {
            anyhow::bail!("NVS vol");
        }
        self.opgeslagen.borrow_mut().push(inst.clone());
        Ok(())
    }
}

fn nep(api_wachtwoord: &str) -> Nep {
    Nep {
        inst: Arc::new(Mutex::new(Instellingen { api_wachtwoord: api_wachtwoord.into(), ..Default::default() })),
        opdrachten: RefCell::new(vec![]),
        opgeslagen: RefCell::new(vec![]),
        lock_bezet_tijdens_opdracht: RefCell::new(false),
        opslaan_faalt: false,
    }
}

fn doe(n: &Nep, methode: Methode, pad: &str, wachtwoorden: &[&str], body: &str) -> Antwoord {
    let v = Verzoek { methode, pad, wachtwoorden, body: body.as_bytes() };
    let a = verwerk(&v, &n.inst, n);
    assert!(!*n.lock_bezet_tijdens_opdracht.borrow(), "instellingen-lock vastgehouden tijdens opdracht() ({pad})");
    a
}

const FOUT_WW: &str = "X-Password ontbreekt of klopt niet";

#[test]
fn stop_mag_altijd_zonder_wachtwoord() {
    let n = nep("geheim");
    let a = doe(&n, Methode::Post, "/api/stop", &[], "");
    assert_eq!(a, Antwoord { code: 200, json: json!({"ok": true}) });
    assert_eq!(*n.opdrachten.borrow(), vec![Opdracht::Stop]);
}

#[test]
fn besturen_met_wachtwoord() {
    let n = nep("geheim");
    let a = doe(&n, Methode::Post, "/api/besturen", &["geheim"], r#"{"stap": 2, "roer": 0.5}"#);
    assert_eq!(a, Antwoord { code: 200, json: json!({"ok": true}) });
    assert_eq!(*n.opdrachten.borrow(), vec![Opdracht::Besturen { stap: 2, roer: 0.5 }]);
}

#[test]
fn besturen_zonder_of_met_fout_wachtwoord_401_en_niets_doorgegeven() {
    let n = nep("geheim");
    for ww in [&[][..], &["fout"][..]] {
        let a = doe(&n, Methode::Post, "/api/besturen", ww, r#"{"stap": 1}"#);
        assert_eq!(a, Antwoord { code: 401, json: json!({"fout": FOUT_WW}) });
    }
    assert!(n.opdrachten.borrow().is_empty());
}

#[test]
fn tweede_header_telt_ook() {
    // net.rs geeft X-Password en X-OTA-Password allebei mee; één goede is genoeg
    let n = nep("geheim");
    let a = doe(&n, Methode::Post, "/api/centreren", &["fout", "geheim"], "");
    assert_eq!(a.code, 200);
    assert_eq!(*n.opdrachten.borrow(), vec![Opdracht::Centreren]);
}

#[test]
fn leeg_api_wachtwoord_is_open() {
    let n = nep("");
    assert_eq!(doe(&n, Methode::Post, "/api/leren", &[], "").code, 200);
    assert_eq!(*n.opdrachten.borrow(), vec![Opdracht::Leren]);
}

#[test]
fn roer_mag_weg_en_kapotte_json_is_400() {
    let n = nep("");
    assert_eq!(doe(&n, Methode::Post, "/api/besturen", &[], r#"{"stap": -1}"#).code, 200);
    assert_eq!(*n.opdrachten.borrow(), vec![Opdracht::Besturen { stap: -1, roer: 0.0 }]);
    let a = doe(&n, Methode::Post, "/api/besturen", &[], "{stap");
    assert_eq!(a.code, 400);
    assert!(a.json["fout"].is_string());
    assert_eq!(n.opdrachten.borrow().len(), 1);
}

#[test]
fn kanaal_grenzen() {
    let n = nep("");
    assert_eq!(doe(&n, Methode::Post, "/api/kanaal", &[], r#"{"kanaal": 15, "duty": 4095}"#).code, 200);
    for body in [r#"{"kanaal": 16, "duty": 0}"#, r#"{"kanaal": 0, "duty": 4096}"#] {
        let a = doe(&n, Methode::Post, "/api/kanaal", &[], body);
        assert_eq!(a, Antwoord { code: 400, json: json!({"fout": "kanaal 0–15, duty 0–4095"}) });
    }
    assert_eq!(*n.opdrachten.borrow(), vec![Opdracht::Kanaal { kanaal: 15, duty: 4095 }]);
}

#[test]
fn instellingen_lezen_zonder_wachtwoord_en_zonder_geheimen() {
    let n = nep("geheim");
    let a = doe(&n, Methode::Get, "/api/instellingen", &[], "");
    assert_eq!(a.code, 200);
    assert!(a.json.get("api_wachtwoord").is_none());
    assert!(a.json.get("dode_zone").is_some());
    assert!(n.opdrachten.borrow().is_empty());
}

#[test]
fn instellingen_schrijven_slaat_op_werkt_bij_en_meldt() {
    let n = nep("geheim");
    let a = doe(&n, Methode::Post, "/api/instellingen", &["geheim"], r#"{"dode_zone": 0.2}"#);
    assert_eq!(a, Antwoord { code: 200, json: json!({"ok": true, "herstart_nodig": false}) });
    assert_eq!(n.opgeslagen.borrow().len(), 1);
    assert_eq!(n.opgeslagen.borrow()[0].dode_zone, 0.2);
    assert_eq!(n.inst.lock().unwrap().dode_zone, 0.2);
    let o = n.opdrachten.borrow();
    assert!(matches!(&o[..], [Opdracht::Instellingen(i)] if i.dode_zone == 0.2));
}

#[test]
fn wifi_wijzigen_vraagt_herstart() {
    let n = nep("");
    let a = doe(&n, Methode::Post, "/api/instellingen", &[], r#"{"wifi_ssid": "Boot"}"#);
    assert_eq!(a.json, json!({"ok": true, "herstart_nodig": true}));
    let a = doe(&n, Methode::Post, "/api/instellingen", &[], r#"{"ap_wachtwoord": "nieuw1234"}"#);
    assert_eq!(a.json, json!({"ok": true, "herstart_nodig": true}));
}

#[test]
fn ongeldige_instelling_400_en_niets_veranderd() {
    let n = nep("");
    let voor = n.inst.lock().unwrap().clone();
    let a = doe(&n, Methode::Post, "/api/instellingen", &[], r#"{"dode_zone": 0.9}"#);
    assert_eq!(a.code, 400);
    assert!(a.json["fout"].as_str().unwrap().contains("dode_zone"));
    assert!(n.opgeslagen.borrow().is_empty());
    assert!(n.opdrachten.borrow().is_empty());
    assert_eq!(*n.inst.lock().unwrap(), voor);
}

#[test]
fn opslaan_mislukt_500_en_niets_veranderd() {
    let mut n = nep("");
    n.opslaan_faalt = true;
    let voor = n.inst.lock().unwrap().clone();
    let a = doe(&n, Methode::Post, "/api/instellingen", &[], r#"{"dode_zone": 0.2}"#);
    assert_eq!(a.code, 500);
    assert!(a.json["fout"].as_str().unwrap().contains("NVS vol"));
    assert!(n.opdrachten.borrow().is_empty());
    assert_eq!(*n.inst.lock().unwrap(), voor);
}

#[test]
fn nieuw_api_wachtwoord_geldt_meteen() {
    let n = nep("oud");
    let a = doe(&n, Methode::Post, "/api/instellingen", &["oud"], r#"{"api_wachtwoord": "nieuw"}"#);
    assert_eq!(a.code, 200);
    assert_eq!(doe(&n, Methode::Post, "/api/centreren", &["oud"], "").code, 401);
    assert_eq!(doe(&n, Methode::Post, "/api/centreren", &["nieuw"], "").code, 200);
}

#[test]
fn instellingen_schrijven_vraagt_wachtwoord() {
    let n = nep("geheim");
    let a = doe(&n, Methode::Post, "/api/instellingen", &[], r#"{"dode_zone": 0.2}"#);
    assert_eq!(a, Antwoord { code: 401, json: json!({"fout": FOUT_WW}) });
    assert!(n.opgeslagen.borrow().is_empty());
}

#[test]
fn herstart_met_wachtwoord() {
    let n = nep("geheim");
    assert_eq!(doe(&n, Methode::Post, "/api/herstart", &[], "").code, 401);
    let a = doe(&n, Methode::Post, "/api/herstart", &["geheim"], "");
    assert_eq!(a, Antwoord { code: 200, json: json!({"ok": true}) });
    assert_eq!(*n.opdrachten.borrow(), vec![Opdracht::Herstart]);
}

#[test]
fn onbekend_pad_of_methode_404() {
    let n = nep("");
    assert_eq!(doe(&n, Methode::Get, "/api/bestaatniet", &[], "").code, 404);
    assert_eq!(doe(&n, Methode::Get, "/api/stop", &[], "").code, 404);
    assert!(n.opdrachten.borrow().is_empty());
}

#[test]
fn toegang_los_te_gebruiken() {
    // voor fase 2 (BLE) en de OTA-handler, die zelf geen verwerk() gebruiken
    let i = Instellingen { api_wachtwoord: "geheim".into(), ..Default::default() };
    assert!(crate::api::toegang(&["geheim"], &i));
    assert!(!crate::api::toegang(&[], &i));
    assert!(!crate::api::toegang(&[""], &i));
    assert!(crate::api::toegang(&[], &Instellingen::default()));
}
