//! Dezelfde bronbestanden als de firmware, maar gebouwd voor de pc. Alleen
//! modules zonder ESP-IDF horen hier.
#![allow(dead_code)]

#[cfg(test)]
mod acceptatie;
#[cfg(test)]
mod acceptatie_1;
#[cfg(test)]
mod acceptatie_4b;
#[path = "../src/api.rs"]
mod api;
#[path = "../src/bediening.rs"]
mod bediening;
#[path = "../src/ble_kader.rs"]
mod ble_kader;
#[path = "../src/ble_ota.rs"]
mod ble_ota;
#[path = "../src/gamepad.rs"]
mod gamepad;
#[path = "../src/instellingen.rs"]
mod instellingen;
#[path = "../src/knoppen.rs"]
mod knoppen;
#[path = "../src/koppeling.rs"]
mod koppeling;
#[path = "../src/leds.rs"]
mod leds;
#[path = "../src/logboek.rs"]
mod logboek;
#[path = "../src/lusduur.rs"]
mod lusduur;
#[path = "../src/meetlog.rs"]
mod meetlog;
#[path = "../src/metingen.rs"]
mod metingen;
#[path = "../src/rij.rs"]
mod rij;
#[path = "../src/roer.rs"]
mod roer;
