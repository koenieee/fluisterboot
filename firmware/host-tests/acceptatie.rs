//! Acceptatietest taak 2a: BLE-kaders en KEY2 10 s (geschreven door Claude, 23-11-2026).
//! NIET AANPASSEN. `tools/acceptatie.py` controleert de hash van dit bestand.
//! Spec: `taken/TAAK-2a-ble-kaders.md`.
use std::time::{Duration, Instant};

use serde_json::json;

use crate::api::{Antwoord, Methode};
use crate::ble_kader::{
    antwoord_json, in_stukken, pin_tekst, pin_uit, verzoek_uit_json, Koppelmodus, Samensteller, KOPPELTIJD, MAX_BERICHT,
    STUK,
};
use crate::knoppen::{Druk, Knop};

// ---- kaders ----

#[test]
fn klein_bericht_is_een_stuk_met_vlag_1() {
    assert_eq!(in_stukken(b"abc"), vec![vec![1, b'a', b'b', b'c']]);
    assert_eq!(in_stukken(b""), vec![vec![1]]);
}

#[test]
fn groot_bericht_in_stukken_van_hoogstens_stuk() {
    let data: Vec<u8> = (0..400u32).map(|i| (i % 251) as u8).collect();
    let stukken = in_stukken(&data);
    // STUK - 1 = 179 bytes per stuk: 179 + 179 + 42
    assert_eq!(stukken.len(), 3);
    assert!(stukken.iter().all(|s| s.len() <= STUK));
    assert_eq!(stukken[0][0], 0);
    assert_eq!(stukken[1][0], 0);
    assert_eq!(stukken[2][0], 1);
    assert_eq!(stukken[2].len(), 1 + 400 - 2 * (STUK - 1));
    let terug: Vec<u8> = stukken.iter().flat_map(|s| s[1..].to_vec()).collect();
    assert_eq!(terug, data);
}

#[test]
fn precies_stuk_min_een_is_nog_een_stuk() {
    let data = vec![7u8; STUK - 1];
    assert_eq!(in_stukken(&data).len(), 1);
    assert_eq!(in_stukken(&vec![7u8; STUK]).len(), 2);
}

#[test]
fn samensteller_heen_en_terug() {
    let data: Vec<u8> = (0..1000u32).map(|i| (i % 256) as u8).collect();
    let mut s = Samensteller::default();
    let stukken = in_stukken(&data);
    for (i, st) in stukken.iter().enumerate() {
        let r = s.stuk(st).unwrap();
        if i + 1 < stukken.len() {
            assert_eq!(r, None);
        } else {
            assert_eq!(r, Some(data.clone()));
        }
    }
    // daarna weer leeg: een nieuw bericht begint opnieuw
    assert_eq!(s.stuk(&[1, b'x']).unwrap(), Some(b"x".to_vec()));
}

#[test]
fn samensteller_weigert_kapotte_stukken_en_begint_opnieuw() {
    let mut s = Samensteller::default();
    assert!(s.stuk(&[]).is_err());
    assert!(s.stuk(&[2, b'a']).is_err());
    assert_eq!(s.stuk(&[0, b'a']).unwrap(), None);
    assert!(s.stuk(&[9]).is_err());
    // na een fout is wat er al lag weg
    assert_eq!(s.stuk(&[1, b'b']).unwrap(), Some(b"b".to_vec()));
}

#[test]
fn samensteller_te_groot_is_fout() {
    let mut s = Samensteller::default();
    let stuk = [vec![0u8], vec![b'a'; STUK - 1]].concat();
    let mut fout = false;
    for _ in 0..(MAX_BERICHT / (STUK - 1) + 2) {
        if s.stuk(&stuk).is_err() {
            fout = true;
            break;
        }
    }
    assert!(fout, "meer dan MAX_BERICHT bytes moet een fout geven");
    assert_eq!(s.stuk(&[1, b'z']).unwrap(), Some(b"z".to_vec()));
}

// ---- verzoek en antwoord ----

#[test]
fn verzoek_post_met_body() {
    let (m, pad, body) = verzoek_uit_json(br#"{"m":"POST","p":"/api/besturen","b":{"stap":2,"roer":0.5}}"#).unwrap();
    assert!(matches!(m, Methode::Post));
    assert_eq!(pad, "/api/besturen");
    let b: serde_json::Value = serde_json::from_slice(&body).unwrap();
    assert_eq!(b, json!({"stap": 2, "roer": 0.5}));
}

#[test]
fn verzoek_get_zonder_body() {
    let (m, pad, body) = verzoek_uit_json(br#"{"m":"GET","p":"/api/instellingen"}"#).unwrap();
    assert!(matches!(m, Methode::Get));
    assert_eq!(pad, "/api/instellingen");
    assert!(body.is_empty());
}

#[test]
fn verzoek_fouten() {
    assert!(verzoek_uit_json(b"{kapot").is_err());
    assert!(verzoek_uit_json(br#"{"m":"PUT","p":"/api/stop"}"#).is_err());
    assert!(verzoek_uit_json(br#"{"m":"POST"}"#).is_err());
}

#[test]
fn antwoord_als_json() {
    let a = Antwoord { code: 401, json: json!({"fout": "x"}) };
    let v: serde_json::Value = serde_json::from_slice(&antwoord_json(&a)).unwrap();
    assert_eq!(v, json!({"code": 401, "json": {"fout": "x"}}));
}

// ---- koppelmodus en pincode ----

#[test]
fn koppelmodus_60_seconden() {
    assert_eq!(KOPPELTIJD, Duration::from_secs(60));
    let t0 = Instant::now();
    let mut k = Koppelmodus::default();
    assert!(!k.actief(t0));
    k.start(t0);
    assert!(k.actief(t0 + Duration::from_secs(59)));
    assert!(!k.actief(t0 + Duration::from_secs(60)));
    // opnieuw starten verlengt
    k.start(t0 + Duration::from_secs(50));
    assert!(k.actief(t0 + Duration::from_secs(100)));
    k.stop();
    assert!(!k.actief(t0 + Duration::from_secs(51)));
}

#[test]
fn pincode_zes_cijfers() {
    assert_eq!(pin_uit(1_234_567), 234_567);
    assert_eq!(pin_uit(42), 42);
    assert!(pin_uit(u32::MAX) < 1_000_000);
    assert_eq!(pin_tekst(42), "000042");
    assert_eq!(pin_tekst(999_999), "999999");
}

// ---- KEY2: 3 s koppelen, 10 s herstarten ----

/// Houdt een knop `ms` ingedrukt (stappen van 20 ms) en laat hem dan los
fn houd(ms: u64) -> Vec<(u64, Druk)> {
    let t0 = Instant::now();
    let mut k = Knop::default();
    let mut uit = Vec::new();
    for t in (0..=ms + 200).step_by(20) {
        if let Some(d) = k.lees(t < ms, t0 + Duration::from_millis(t)) {
            uit.push((t, d));
        }
    }
    uit
}

#[test]
fn kort_lang_zeer_lang() {
    assert!(matches!(&houd(300)[..], [(_, Druk::Kort)]));
    // 5 s: alleen Lang (bij ~3 s), geen Kort bij loslaten
    assert!(matches!(&houd(5000)[..], [(t, Druk::Lang)] if (3000..3200).contains(t)));
    // 12 s: eerst Lang bij ~3 s, dan ZeerLang bij ~10 s, en niets bij loslaten
    let d = houd(12_000);
    assert!(matches!(&d[..], [(a, Druk::Lang), (b, Druk::ZeerLang)]
        if (3000..3200).contains(a) && (10_000..10_200).contains(b)), "{d:?}");
}

#[test]
fn stukken_een_voor_een_gelijk_aan_in_stukken() {
    for n in [0, 1, STUK - 1, STUK, 3 * STUK + 7] {
        let data: Vec<u8> = (0..n).map(|i| i as u8).collect();
        assert_eq!(crate::ble_kader::stukken(&data).collect::<Vec<_>>(), in_stukken(&data), "{n}");
    }
}
