//! Acceptatietest taak 4b: geheimen uit de build (geschreven door Claude, 23-11-2026).
//! Blijft staan als regressietest (taak 4b is af).
//! Spec: `taken/TAAK-4b-geheimen-uit-de-build.md`.
use crate::instellingen::Instellingen;
use serde_json::json;

fn eigen() -> Instellingen {
    Instellingen {
        wifi_ssid: "Boot".into(),
        wifi_wachtwoord: "eigen123".into(),
        ap_wachtwoord: "eigenap1".into(),
        api_wachtwoord: "eigenapi".into(),
        ..Default::default()
    }
}

#[test]
fn default_heeft_geen_geheimen() {
    // ook als FLSTR_* bij het bouwen in de omgeving staan: die komen niet meer in de code
    let d = Instellingen::default();
    assert_eq!(d.wifi_ssid, "");
    assert_eq!(d.wifi_wachtwoord, "");
    assert_eq!(d.ap_wachtwoord, "");
    assert_eq!(d.api_wachtwoord, "");
    assert!(!d.geheimen_compleet());
}

#[test]
fn default_is_geldig() {
    assert!(Instellingen::default().controleer().is_ok());
}

#[test]
fn opgeslagen_geheimen_blijven_na_rondreis() {
    let s = serde_json::to_string(&eigen()).unwrap();
    let terug: Instellingen = serde_json::from_str(&s).unwrap();
    assert_eq!(terug, eigen());
    assert!(terug.geheimen_compleet());
}

#[test]
fn oude_nvs_zonder_api_veld_blijft_laadbaar() {
    let mut v = serde_json::to_value(eigen()).unwrap();
    v.as_object_mut().unwrap().remove("api_wachtwoord");
    let oud: Instellingen = serde_json::from_value(v).unwrap();
    assert_eq!(oud.api_wachtwoord, "");
    assert_eq!(oud.wifi_ssid, "Boot");
    assert_eq!(oud.ap_wachtwoord, "eigenap1");
}

#[test]
fn geheimen_staan_niet_in_openbaar() {
    let v = eigen().openbaar();
    for k in ["api_wachtwoord", "wifi_wachtwoord", "ap_wachtwoord"] {
        assert!(v.get(k).is_none(), "{k} lekt in GET /api/instellingen");
    }
    assert_eq!(v["wifi_ssid"], json!("Boot"));
}

#[test]
fn geheimen_wijzigen_via_bijgewerkt() {
    let n = Instellingen::default()
        .bijgewerkt(&json!({"wifi_ssid": "Thuis", "wifi_wachtwoord": "geheim12", "api_wachtwoord": "boot1234"}))
        .unwrap();
    assert_eq!(n.wifi_ssid, "Thuis");
    assert_eq!(n.api_wachtwoord, "boot1234");
    assert!(n.geheimen_compleet());
    // een veld dat niet in de wijziging staat, blijft
    let m = eigen().bijgewerkt(&json!({"vooruit": [50, 100]})).unwrap();
    assert_eq!(m.api_wachtwoord, "eigenapi");
    assert_eq!(m.wifi_wachtwoord, "eigen123");
}

#[test]
fn geheimen_compleet_grenzen() {
    let api = |ssid: &str, ap: &str| Instellingen {
        wifi_ssid: ssid.into(),
        ap_wachtwoord: ap.into(),
        api_wachtwoord: "x".into(),
        ..Default::default()
    };
    assert!(api("Boot", "").geheimen_compleet());
    assert!(api("", "12345678").geheimen_compleet());
    assert!(!api("", "1234567").geheimen_compleet());
    assert!(!Instellingen { api_wachtwoord: String::new(), ..eigen() }.geheimen_compleet());
}
