//! De besturingslus: controller of WiFi in, gas/relais/roer uit. Draait elke
//! 20 ms, ook zonder invoer, zodat de relaispauze doorloopt.
//!
//! Bronnen, in volgorde van voorrang:
//! 1. USB-controller, zolang die verbonden is;
//! 2. WiFi (`POST /api/besturen`), zolang die elke seconde iets stuurt (deadman);
//! 3. niets: gas uit, het roer blijft staan.
//!
//! `STOP` via WiFi werkt altijd, ook als de controller stuurt.
//!
//! Zolang de webpagina toetsen laat toewijzen (`POST /api/leren`, elke seconde
//! herhaald) doet de controller niets: gas uit, roer blijft. Zo kun je elke knop
//! indrukken zonder dat de boot wegvaart.
//!
//! De lus hangt aan de task-watchdog: loopt hij 2 s niet rond, dan herstart de
//! ESP en zet `veilige_stand()` alles uit. De PCA houdt tot dan zijn laatste stand.

use std::sync::{mpsc::Receiver, Arc, Mutex};
use std::time::{Duration, Instant};

use anyhow::Result;
use esp_idf_svc::hal::task::watchdog::{TWDTConfig, TWDTDriver, TWDT};
use serde::Serialize;

use crate::bediening::{Bediening, Invoer, Uitvoer};
use crate::gamepad::Gamepad;
use crate::instellingen::Instellingen;
use crate::kanalen;
use crate::leds;
use crate::lusduur::{LusStand, Lusduur};
use crate::meetlog;
use crate::metingen::{self, Accu, AccuStand, Meter, Metingen};
use crate::ads1115;
use crate::pca9685::Pca9685;
use crate::rij::Rij;
use crate::scherm::{Koppeling, Richting, Stand};

const PERIODE: Duration = Duration::from_millis(20);
/// Zo vaak de PCA teruglezen, of opnieuw zoeken als hij bij het opstarten niet antwoordde
const PCA_CONTROLE: Duration = Duration::from_secs(1);
/// Zo lang na een PCA-fout knippert de middelste led rood
const PCA_STORING: Duration = Duration::from_secs(10);
/// Zo vaak de ADS1115 opnieuw zoeken als hij niet antwoordt
const ADS_ZOEK: Duration = Duration::from_secs(5);
const WATCHDOG: Duration = Duration::from_secs(2);
/// Zo lang na het laatste WiFi-commando valt de besturing terug op "niets"
const API_DEADMAN: Duration = Duration::from_secs(1);
/// Het QR-scherm via KEY0 en het spiekbriefje via KEY1 gaan hierna vanzelf weg
const KOPPELSCHERM: Duration = Duration::from_secs(120);
/// Zo lang tonen leds en scherm de accu na de toetscombinatie
const ACCU_TONEN: Duration = Duration::from_secs(8);

#[cfg_attr(not(feature = "usb-host"), allow(dead_code))]
pub enum Melding {
    /// USB-controller aangesloten
    Verbonden(&'static str),
    Invoer(Gamepad),
    Weg,
    /// Via WiFi: gasstap en roer (−1 … 1)
    Api { stap: i8, roer: f32 },
    Stop,
    Instellingen(Instellingen),
    /// Webpagina wijst toetsen toe; herhalen, anders vervalt het na 1 s
    Leren,
    /// KEY0: QR-scherm aan of uit
    Koppelscherm,
    /// KEY0 lang: eigen hotspot; QR-scherm aan (niet wisselen)
    Hotspot,
    /// KEY1 lang: spiekbriefje op het scherm aan of uit
    Handleiding,
    /// Webpagina of toets: roer naar het midden (stand 0)
    Centreren,
    /// Test: één PCA-kanaal direct zetten (0–4095), tot de volgende STOP
    Kanaal { kanaal: u8, duty: u16 },
    /// KEY2 3 s: Bluetooth-koppelmodus, 60 s
    Koppelmodus,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Bron {
    Geen,
    Controller,
    Wifi,
}

/// Voor `GET /api/status`. Alles is wat wij sturen, behalve `metingen`.
#[derive(Clone, Debug, Serialize)]
pub struct Status {
    pub bron: Bron,
    pub controller: Option<&'static str>,
    pub stap: i8,
    /// 0–100 %
    pub gas: u8,
    pub richting: Richting,
    pub relais: bool,
    /// Gestuurde roerstand −100 (links) … 100
    pub roer: i8,
    /// De servo krijgt een puls (na het opstarten pas bij het eerste commando)
    pub servo: bool,
    /// Pulsbreedte naar de servo in µs; 0 = geen puls
    pub servo_us: u16,
    pub pca: bool,
    /// Mislukte schrijfacties en afwijkende teruglezingen sinds het opstarten
    pub pca_fouten: u32,
    /// "sta 192.168.1.50" of "ap 192.168.71.1"; `None` = geen netwerk
    pub wifi: Option<String>,
    /// Ruwe stand van de controller, om toetsen toe te wijzen
    pub pad: Option<Gamepad>,
    pub profiel: String,
    /// Toetsen toewijzen: de controller stuurt niet
    pub leren: bool,
    /// Accu, motorstroom en temperatuur (ADS1115); `None` = niet aangesloten
    pub metingen: Option<Metingen>,
    /// Laadtoestand en vaartijd; `None` zonder metingen of zonder gekozen accu
    pub accu: Option<AccuStand>,
    /// Ventilator (kanaal 13) aan
    pub ventilator: bool,
    /// Duur van een ronde van de besturingslus, per deel (src/lusduur.rs); elke 5 s nieuw
    pub lus: Option<LusStand>,
    /// Wat de QR-code op het scherm toont; bevat het AP-wachtwoord
    #[serde(skip)]
    pub koppeling: Option<Koppeling>,
}

impl Status {
    /// Beginstand na het opstarten: alles uit; `pca` = PCA9685 gevonden
    pub fn new(pca: bool) -> Self {
        Self {
            bron: Bron::Geen,
            controller: None,
            stap: 0,
            gas: 0,
            richting: Richting::Neutraal,
            relais: false,
            roer: 0,
            servo: false,
            servo_us: 0,
            pca,
            pca_fouten: 0,
            wifi: None,
            pad: None,
            profiel: String::new(),
            leren: false,
            metingen: None,
            accu: None,
            ventilator: false,
            lus: None,
            koppeling: None,
        }
    }
}

/// De besturingslus: elke 20 ms meldingen verwerken, de bron kiezen (controller, WiFi of geen),
/// gas, relais, roer en ventilator naar de PCA9685 schrijven, één ADS1115-kanaal lezen en de
/// status, het scherm en de leds bijwerken. Hangt aan de task-watchdog; keert alleen terug bij
/// een fatale fout.
pub fn besturen(
    rx: Receiver<Melding>,
    pca: Pca9685,
    pca_gevonden: bool,
    twdt: TWDT<'static>,
    inst: Instellingen,
    status: Arc<Mutex<Status>>,
    scherm: Option<std::sync::mpsc::Sender<Stand>>,
    leds: Option<std::sync::mpsc::Sender<leds::Toestand>>,
) -> Result<()> {
    let mut watchdog = TWDTDriver::new(
        twdt,
        // Alleen deze lus bewaken; de idle-taken niet, anders kan een OTA-upload
        // of een schermverversing hem onterecht laten afgaan
        &TWDTConfig { duration: WATCHDOG, panic_on_trigger: true, subscribed_idle_tasks: Default::default() },
    )?;
    let mut wacht = watchdog.watch_current_task()?;

    let mut bediening = Bediening::new(inst);
    let mut controller = None;
    let mut pad = Gamepad::default();
    // Laatste WiFi-commando: (wanneer, stap, roer)
    let mut api: Option<(Instant, i8, f32)> = None;
    let mut leren: Option<Instant> = None;
    let mut koppelscherm: Option<Instant> = None;
    let mut handleiding: Option<Instant> = None;
    let mut vorige: Option<Uitvoer> = None;
    let mut getoond: Option<Stand> = None;
    let mut strip = None;
    // Zolang de PCA niet antwoordt staat hij in `pca_zoek` en is `pca` leeg
    let (mut pca, mut pca_zoek) = if pca_gevonden { (Some(pca), None) } else { (None, Some(pca)) };
    let mut pca_fouten = 0;
    let mut pca_gecontroleerd = Instant::now();
    // Voor de leds: wanneer de foutteller voor het laatst opliep
    let mut pca_fout: Option<(u32, Instant)> = None;
    // ADS1115: per ronde het vorige kanaal lezen en het volgende starten
    let mut meter = Meter::new();
    let mut ads_kanaal = 0;
    let mut ads_bezig = false;
    let mut ads_fout: Option<Instant> = None;
    let mut ads_gevonden = false;
    let mut gemeten = Instant::now();
    let mut gelogd = Instant::now();
    let mut accu = Accu::new();
    let mut accu_naam = String::new();
    // Toetscombinatie: sinds wanneer de accu getoond wordt, en of hij vorige ronde ingedrukt was
    let mut accu_tonen: Option<Instant> = None;
    let mut accu_toets = false;
    // Ventilator: altijd aan (25-10-2026); wat de PCA laatst kreeg (`None` = opnieuw schrijven)
    let ventilator = true;
    let mut ventilator_gezet: Option<bool> = None;
    let mut rij = Rij::default();
    let mut lusduur = Lusduur::new();
    loop {
        let t0 = Instant::now();
        wacht.feed()?;
        // Alles wat klaarstaat in één ronde (src/rij.rs): anders liep de rij vol met stickberichten
        let knoppen = |m: &Melding| match m {
            Melding::Invoer(p) => Some((p.knoppen, p.hat)),
            _ => None,
        };
        let berichten = rij
            .ronde(&rx, PERIODE, (pad.knoppen, pad.hat), knoppen)
            .map_err(|_| anyhow::anyhow!("alle bronnen gestopt"))?;
        let t1 = Instant::now();
        for m in berichten {
            match m {
                Melding::Verbonden(naam) => controller = Some(naam),
                Melding::Invoer(p) => {
                    if (p.knoppen, p.hat) != (pad.knoppen, pad.hat) {
                        log::info!("Controller: {}", p.ingedrukt());
                    }
                    pad = p;
                }
                Melding::Weg => {
                    controller = None;
                    pad = Gamepad::default();
                }
                Melding::Api { stap, roer } => api = Some((Instant::now(), stap, roer)),
                Melding::Stop => {
                    bediening.stop();
                    api = None;
                    // Testkanalen terug: alles uit, daarna schrijft `zet` de uitvoer opnieuw
                    if let Some(pca) = pca.as_mut() {
                        if let Err(e) = (0..16).try_for_each(|k| pca.set_duty(k, 0)) {
                            pca_fouten += 1;
                            log::warn!("Kanalen uitzetten mislukt: {e:#}");
                        }
                    }
                    vorige = None;
                    ventilator_gezet = None;
                }
                Melding::Kanaal { kanaal, duty } => {
                    log::info!("Test: kanaal {kanaal} (S{}) op {duty}", kanaal + 1);
                    if let Some(Err(e)) = pca.as_mut().map(|p| p.set_duty(kanaal, duty)) {
                        pca_fouten += 1;
                        log::warn!("Test mislukt: {e:#}");
                    }
                }
                Melding::Instellingen(i) => bediening.stel_in(i),
                Melding::Leren => leren = Some(Instant::now()),
                Melding::Centreren => bediening.centreren(),
                Melding::Koppelscherm => {
                    koppelscherm = if koppelscherm.is_some() { None } else { Some(Instant::now()) }
                }
                Melding::Hotspot => koppelscherm = Some(Instant::now()),
                Melding::Handleiding => {
                    handleiding = if handleiding.is_some() { None } else { Some(Instant::now()) }
                }
                #[cfg(feature = "ble")]
                Melding::Koppelmodus => crate::ble::koppelmodus_start(),
                #[cfg(not(feature = "ble"))]
                Melding::Koppelmodus => log::info!("Koppelmodus: geen Bluetooth in deze build (./build.sh --geen-ble)"),
            }
        }
        let nu = Instant::now();
        api = api.filter(|(t, ..)| nu.duration_since(*t) < API_DEADMAN);
        leren = leren.filter(|t| nu.duration_since(*t) < API_DEADMAN);
        koppelscherm = koppelscherm.filter(|t| nu.duration_since(*t) < KOPPELSCHERM);
        handleiding = handleiding.filter(|t| nu.duration_since(*t) < KOPPELSCHERM);
        let (bron, uit) = match (controller, api) {
            _ if leren.is_some() => (Bron::Geen, bediening.los(nu)),
            (Some(_), _) => {
                let invoer = Invoer::van(&pad, bediening.profiel());
                (Bron::Controller, bediening.stap(invoer, nu))
            }
            (None, Some((_, stap, roer))) => (Bron::Wifi, bediening.api(stap, roer, nu)),
            (None, None) => (Bron::Geen, bediening.los(nu)),
        };
        // Roer in stappen van 10 %, zodat het logboek niet volloopt bij sturen
        let roer_log = |u: &Uitvoer| u.roer.map(|r| (r * 10.0).round() as i8);
        if vorige.map(|v| (v.stap, v.richting, v.relais, roer_log(&v)))
            != Some((uit.stap, uit.richting, uit.relais, roer_log(&uit)))
        {
            let roer = match roer_log(&uit) {
                None => "uit".to_string(),
                Some(r) => format!("{} %", r as i16 * 10),
            };
            log::info!(
                "Stap {}: gas {} % {:?}{}, roer {roer}",
                uit.stap,
                uit.gas,
                uit.richting,
                if uit.relais { ", relais aan" } else { "" },
            );
        }
        let servo_us = uit.roer.map_or(0, |r| bediening.inst().servo_puls_us(r));
        let t2 = Instant::now();
        if vorige != Some(uit) {
            match zet(pca.as_mut(), &uit, servo_us) {
                Ok(()) => vorige = Some(uit),
                // `vorige` niet bijwerken: volgende ronde opnieuw proberen
                Err(e) => {
                    pca_fouten += 1;
                    log::warn!("Aansturen mislukt: {e:#}");
                }
            }
        }
        if let Some(p) = pca_zoek.as_mut().filter(|_| nu.duration_since(pca_gecontroleerd) >= PCA_CONTROLE) {
            pca_gecontroleerd = nu;
            if p.herstel().and_then(|_| kanalen::veilige_stand(p)).is_ok() {
                log::info!("PCA9685 gevonden, besturing aan");
                pca = pca_zoek.take();
                status.lock().unwrap().pca = true;
                // Uitvoer opnieuw schrijven
                vorige = None;
                ventilator_gezet = None;
            }
        }
        if let Some(pca) = pca.as_mut().filter(|_| nu.duration_since(pca_gecontroleerd) >= PCA_CONTROLE) {
            pca_gecontroleerd = nu;
            // Eén keer opnieuw lezen: een storing op de bus (relais, motor die aanloopt) gaf
            // verminkte bits terwijl de chip gewoon goed stond (29-10-2026)
            if let Err(e) = pca.controleer().or_else(|_| pca.controleer()) {
                pca_fouten += 1;
                log::warn!("PCA-controle: {e:#}");
                match pca.herstel() {
                    Ok(()) => log::info!("PCA hersteld"),
                    Err(e) => log::warn!("PCA herstellen mislukt: {e:#}"),
                }
            }
        }

        let t3 = Instant::now();
        // Bus van wie hem nu heeft: de PCA, of hij staat in `pca_zoek`
        let bus = pca.as_mut().or(pca_zoek.as_mut()).map(|p| p.bus());
        if let Some(bus) = bus.filter(|_| ads_fout.is_none_or(|t| nu.duration_since(t) >= ADS_ZOEK)) {
            let r = (|| -> Result<()> {
                if ads_bezig {
                    if !ads1115::klaar(bus)? {
                        return Ok(());           // volgende ronde opnieuw
                    }
                    let t = ads1115::lees(bus)?;
                    meter.meet(ads_kanaal, t, uit.gas == 0);
                    ads_kanaal = metingen::volgend_kanaal(ads_kanaal);
                }
                ads1115::start(bus, ads_kanaal)
            })();
            match r {
                Ok(()) => {
                    if !ads_gevonden {
                        log::info!("ADS1115 gevonden: accu, stroom en temperatuur");
                        ads_gevonden = true;
                    }
                    ads_bezig = true;
                    ads_fout = None;
                }
                Err(e) => {
                    if ads_gevonden {
                        log::warn!("ADS1115: {e:#}");
                        ads_gevonden = false;
                        meter = Meter::new();
                        accu = Accu::new();
                    }
                    ads_bezig = false;
                    ads_fout = Some(nu);
                }
            }
        }
        let t4 = Instant::now();
        let dt = nu.duration_since(gemeten).as_secs_f32();
        meter.tel_verbruik(dt);
        gemeten = nu;
        let gemeten_nu = meter.metingen().filter(|_| ads_gevonden);
        let inst = bediening.inst();
        // Andere accu gekozen: opnieuw ijken uit de rustspanning
        if inst.accu != accu_naam {
            accu = Accu::new();
            accu_naam = inst.accu.clone();
        }
        let accu_nu = inst
            .huidige_accu()
            .and_then(|k| gemeten_nu.and_then(|m| accu.bij(&m, dt, k.soort, k.ah)));

        // Accu tonen: de hele combinatie net ingedrukt (niet tijdens toewijzen)
        let combi = controller.is_some() && leren.is_none() && Invoer::van(&pad, bediening.profiel()).accu;
        if combi && !accu_toets {
            accu_tonen = Some(nu);
            match accu_nu {
                Some(a) => log::info!(
                    "Accu: {:.0} %, nog {:.1} Ah, {}",
                    a.pct,
                    a.over_ah,
                    a.vaartijd_min.map_or("vaartijd na het varen".into(), |m| format!("nog {m} min varen"))
                ),
                None => log::info!("Accu: geen schatting (ADS1115 of accu)"),
            }
        }
        accu_toets = combi;
        accu_tonen = accu_tonen.filter(|t| nu.duration_since(*t) < ACCU_TONEN);

        // Ventilator altijd aan (25-10-2026, gebruiker; eerst aan boven 45 °C en uit onder 40 °C, met de
        // MCP9701). Na een PCA-herstel opnieuw schrijven.
        if ventilator_gezet != Some(ventilator) {
            if let Some(pca) = pca.as_mut() {
                match pca.set_digitaal(kanalen::VENTILATOR, ventilator) {
                    Ok(()) => {
                        log::info!("Ventilator aan");
                        ventilator_gezet = Some(ventilator);
                    }
                    Err(e) => {
                        pca_fouten += 1;
                        log::warn!("Ventilator: {e:#}");
                    }
                }
            }
        }

        let naam = match bron {
            Bron::Geen if leren.is_some() => Some("toewijzen"),
            Bron::Controller => controller,
            Bron::Wifi => Some("WiFi"),
            Bron::Geen => None,
        };
        if nu.duration_since(gelogd) >= meetlog::INTERVAL {
            gelogd = nu;
            if let (Some(m), Some((accu_v_ruw, stroom_a_ruw))) = (gemeten_nu, meter.ruw()) {
                let monster = meetlog::Monster {
                    t_ms: (unsafe { esp_idf_svc::sys::esp_timer_get_time() } / 1000) as u32,
                    accu_v: m.accu_v,
                    accu_v_ruw,
                    stroom_a: m.stroom_a,
                    stroom_a_ruw,
                    gas: uit.gas,
                    stap: uit.stap,
                    relais: uit.relais,
                    roer: (bediening.roer().uitgang().unwrap_or(bediening.roer().stand()) * 100.0).round() as i8,
                    servo_us,
                    temp_c: m.temp_c,
                };
                // try_lock: de besturing wacht nooit op een webverzoek
                if let Ok(mut l) = meetlog::MEETLOG.try_lock() {
                    l.voeg_toe(monster);
                }
            }
        }
        let s = {
            let mut st = status.lock().unwrap();
            st.bron = bron;
            st.controller = controller;
            st.stap = uit.stap;
            st.gas = uit.gas;
            st.richting = uit.richting;
            st.relais = uit.relais;
            st.roer = (bediening.roer().uitgang().unwrap_or(bediening.roer().stand()) * 100.0).round() as i8;
            st.servo = uit.roer.is_some();
            st.servo_us = servo_us;
            st.pad = controller.map(|_| pad);
            if st.profiel != bediening.profiel().naam {
                st.profiel = bediening.profiel().naam.clone();
            }
            st.leren = leren.is_some();
            st.pca_fouten = pca_fouten;
            st.metingen = gemeten_nu;
            st.accu = accu_nu;
            st.ventilator = ventilator_gezet == Some(true);
            Stand {
                gas: uit.gas,
                richting: uit.richting,
                roer: st.roer,
                controller: naam,
                // "sta 192.168.1.50" → "192.168.1.50"
                wifi: st.wifi.as_deref().and_then(|w| w.split_once(' ')).map(|(_, ip)| ip.to_string()),
                pca: st.pca,
                koppeling: st.koppeling.clone(),
                koppelscherm: koppelscherm.is_some(),
                handleiding: handleiding.is_some(),
                #[cfg(feature = "ble")]
                ble_pin: crate::ble::pin_op_scherm(),
                #[cfg(not(feature = "ble"))]
                ble_pin: None,
                profiel: st.profiel.clone(),
                // In stappen van 0,1 V en 1 A: anders ververst het scherm bij elke ruis
                accu_dv: gemeten_nu.map(|m| (m.accu_v * 10.0).round() as i16),
                stroom_a: gemeten_nu.map(|m| (m.stroom_a.round() as i16, m.stroom_vol)),
                // In stappen van 5 % en 10 min, met een marge van één stap: het scherm
                // ververst niet bij elke ruis (metingen::met_marge)
                accu_pct: accu_nu.map(|a| {
                    let vorig = getoond.as_ref().and_then(|g| g.accu_pct).map(f32::from);
                    metingen::met_marge(a.pct, vorig, 5.0) as u8
                }),
                vaartijd_min: accu_nu.and_then(|a| a.vaartijd_min).map(|m| {
                    let vorig = getoond.as_ref().and_then(|g| g.vaartijd_min).map(f32::from);
                    metingen::met_marge(m as f32, vorig, 10.0).min(5990.0) as u16
                }),
                accu_tonen: accu_tonen.is_some(),
            }
        };
        if getoond.as_ref() != Some(&s) {
            if let Some(scherm) = &scherm {
                let _ = scherm.send(s.clone());
            }
            getoond = Some(s);
        }
        if pca_fouten > 0 && pca_fout.map(|(n, _)| n) != Some(pca_fouten) {
            pca_fout = Some((pca_fouten, nu));
        }
        let t = leds::Toestand {
            gas: uit.gas,
            richting: uit.richting,
            roer: getoond.as_ref().map_or(0, |s| s.roer),
            bron: bron != Bron::Geen,
            helderheid: bediening.inst().led_helderheid,
            omkeren: bediening.inst().led_omkeren,
            leren: leren.is_some(),
            storing: pca.is_none() || pca_fout.is_some_and(|(_, t)| nu.duration_since(t) < PCA_STORING),
            ram_krap: crate::net::RAM_KRAP.load(std::sync::atomic::Ordering::Relaxed),
            accu: accu_tonen.and(accu_nu).map(|a| a.bruikbaar_pct.round() as u8),
        };
        if strip.as_ref() != Some(&t) {
            if let Some(leds) = &leds {
                let _ = leds.send(t.clone());
            }
            strip = Some(t);
        }
        let t5 = Instant::now();
        if let Some(l) = lusduur.ronde(t5, [t1 - t0, t2 - t1, t3 - t2, t4 - t3, t5 - t4]) {
            status.lock().unwrap().lus = Some(l);
        }
    }
}

/// `servo_us` 0 = geen puls
fn zet(pca: Option<&mut Pca9685>, uit: &Uitvoer, servo_us: u16) -> Result<()> {
    let Some(pca) = pca else { return Ok(()) };
    pca.set_duty(kanalen::SPEED_PWM, uit.gas_duty())?;
    // Relais actief-laag: laag = bekrachtigd = achteruit
    pca.set_digitaal(kanalen::RELAIS, !uit.relais)?;
    match servo_us {
        0 => pca.set_duty(kanalen::SERVO, 0)?,
        us => pca.set_puls_us(kanalen::SERVO, us)?,
    }
    Ok(())
}
