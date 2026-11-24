//! Bluetooth (fase 2–3 uit docs/PLAN-BLUETOOTH.md), standaard in `./build.sh` (zonder: `--geen-ble`).
//!
//! Eén GATT-dienst; elk kenmerk eist een versleutelde, geauthenticeerde verbinding:
//!
//! | Kenmerk    | Soort                 | Inhoud |
//! |------------|-----------------------|--------|
//! | `verzoek`  | write                 | JSON `{"m","p","b"}` in stukken (`ble_kader`) → `api::verwerk()` |
//! | `antwoord` | notify                | `{"code","json"}` in stukken |
//! | `status`   | read + notify (2 Hz)  | compacte status in stukken |
//! | `besturen` | write (zonder antwoord) | 2 bytes: stap, roer in % (`ble_kader::besturen_uit`) |
//! | `ota`      | write (zonder antwoord) + notify | firmware: `[offset u32 LE][data]`, meldingen als JSON (`ble_ota`) |
//!
//! Koppelen: LE Secure Connections met een pincode van 6 cijfers die alleen in de
//! koppelmodus (KEY2 3 s, 60 s) op het e-paper staat. Buiten de koppelmodus krijgt
//! elke koppelpoging een nieuwe pincode die nergens staat, dus lukt koppelen niet.
//! Een koppeling zonder pincode (Just Works) wordt verbroken en vergeten.
//!
//! Veiligheid: valt de verbinding weg terwijl de telefoon stuurde, dan meteen STOP.
//! De deadman van de besturingslus (1 s) geldt ook voor `besturen`.
//!
//! Protocol voor een app: `docs/api/BLE.md` (werk die bij als hier iets verandert).
use std::sync::atomic::Ordering;
use std::sync::mpsc::{self, Receiver, Sender};
use std::sync::{Arc, LazyLock, Mutex};
use std::time::{Duration, Instant};

use esp32_nimble::enums::{AuthReq, SecurityIOCap};
use esp32_nimble::utilities::mutex::Mutex as NimbleMutex;
use esp32_nimble::{uuid128, BLEAdvertisementData, BLECharacteristic, BLEDevice, NimbleProperties};
use esp_idf_svc::nvs::EspDefaultNvsPartition;
use serde_json::{json, Value};

use crate::api::{self, Verzoek};
use crate::besturing::{Melding, Status};
use crate::ble_ota::{self, Ontvanger, Uitkomst};
use crate::ble_kader::{
    antwoord_json, besturen_uit, controleer_geavanceerd, pin_uit, stukken, verzoek_uit_json,
    Koppelmodus, Samensteller,
};
use crate::instellingen::Instellingen;
use crate::net::{ram_intern, NetOmgeving, OTA_BEZIG};

const DIENST: &str = "1b50ca63-672c-40c2-a94c-0f46bcd15559";
/// ATT-fout "onvoldoende authenticatie": de telefoon start dan het koppelen
const ATT_ONVOLDOENDE_AUTHEN: u8 = 0x05;
const STATUS_PERIODE: Duration = Duration::from_millis(500);
/// Zo lang zonder OTA-pakket: afbreken
const OTA_STIL: Duration = Duration::from_secs(15);

/// Van de NimBLE-callbacks naar de BLE-thread
enum Bericht {
    Verzoek(u16, Vec<u8>),
    /// OTA-pakket in plek `plek` van [`POOL`], `lengte` bytes
    Ota { plek: usize, lengte: usize },
}

/// Plekken voor OTA-pakketten: wat de zender onderweg mag hebben, plus wat marge
const PLEKKEN: usize = (ble_ota::ONDERWEG * ble_ota::VENSTER) as usize + 4;
/// Grootste pakket: MTU 517 − 3 bytes ATT-kop
const PLEK: usize = 514;

/// Eén blok voor alle OTA-pakketten. Groter dan 4 KB, dus in PSRAM
/// (`SPIRAM_MALLOC_ALWAYSINTERNAL` = 4096): 36 losse Vec's van 0,5 KB stonden in het interne
/// RAM en gaven bij 48 plekken een dip tot 24 KB (24-11-2026).
static POOL: LazyLock<Mutex<Vec<u8>>> = LazyLock::new(|| Mutex::new(vec![0; PLEKKEN * PLEK]));

/// Wat `ble` van de rest nodig heeft
pub struct Deps {
    pub status: Arc<Mutex<Status>>,
    pub tx: Sender<Melding>,
    pub inst: Arc<Mutex<Instellingen>>,
    pub nvs: EspDefaultNvsPartition,
}

/// Gedeeld tussen de NimBLE-callbacks, de BLE-thread en de besturingslus
#[derive(Default)]
struct Staat {
    koppel: Koppelmodus,
    pin: u32,
    /// Verbinding met een geldige koppeling (versleuteld én met pincode)
    vertrouwd: Option<u16>,
    /// De vertrouwde verbinding heeft `besturen` gestuurd: bij verbreken STOP
    stuurde: bool,
    samen: Samensteller,
}

static STAAT: LazyLock<Mutex<Staat>> = LazyLock::new(Default::default);

fn staat() -> std::sync::MutexGuard<'static, Staat> {
    STAAT.lock().unwrap_or_else(|e| e.into_inner())
}

fn willekeurige_pin() -> u32 {
    pin_uit(unsafe { esp_idf_svc::sys::esp_random() })
}

/// KEY2 3 s: koppelmodus aan (of verlengd) met een nieuwe pincode
pub fn koppelmodus_start() {
    let mut s = staat();
    if !s.koppel.actief(Instant::now()) {
        s.pin = willekeurige_pin();
    }
    s.koppel.start(Instant::now());
    // De pincode niet loggen: /api/log is zonder wachtwoord te lezen
    log::info!("Bluetooth-koppelmodus aan (60 s), pincode op het scherm");
}

/// De pincode voor het scherm, zolang de koppelmodus loopt
pub fn pin_op_scherm() -> Option<u32> {
    let s = staat();
    s.koppel.actief(Instant::now()).then_some(s.pin)
}

fn vertrouwd(conn: u16) -> bool {
    staat().vertrouwd == Some(conn)
}

/// Zet BLE aan en wacht 30 s voordat hij terugkeert. Roep dit aan vóór `net::boot_goedkeuren()`:
/// crasht de boot in die tijd (te weinig RAM, WiFi/BLE botsen), dan zet de bootloader bij de
/// herstart vanzelf de vorige firmware terug. Zonder USB, want daar kom je slecht bij.
/// `true` als BLE adverteert en 30 s zonder crash draaide.
pub fn start_en_wacht(deps: Deps) -> bool {
    let (klaar_tx, klaar_rx) = mpsc::channel();
    // gemeten 23-11-2026 (ble-proef): 5 KB was genoeg voor alleen status; api::verwerk
    // met instellingen-JSON zit ongeveer op de httpd-stack (3,3 KB gebruikt), dus 7 KB.
    // gemeten 24-11-2026 tijdens OTA via BLE: 6 KB gebruikt (3,1 KB vrij van 9), dus 8 KB
    let gestart = std::thread::Builder::new().name("ble".into()).stack_size(8 * 1024).spawn(move || {
        let _stack = crate::stack::meld("ble");
        if let Err(e) = draai(deps, klaar_tx) {
            log::warn!("BLE gestopt: {e:#}");
        }
    });
    if let Err(e) = gestart {
        log::warn!("BLE niet gestart: {e:#}");
        return false;
    }
    // Wacht tot BLE aan staat (of faalde), daarna nog 30 s proefdraaien
    let aan = klaar_rx.recv_timeout(Duration::from_secs(15)).is_ok();
    std::thread::sleep(Duration::from_secs(30));
    let (vrij, min) = ram_intern();
    log::info!("BLE 30 s zonder crash (adverteert: {aan}): intern RAM {} KB vrij, laagste {} KB", vrij / 1024, min / 1024);
    aan
}

fn draai(deps: Deps, klaar: Sender<()>) -> anyhow::Result<()> {
    let voor = ram_intern();
    let ble = BLEDevice::take();
    // GAP-naam (kenmerk 0x2A00): die toont Android na het koppelen; standaard "nimble".
    // Gelijk houden aan de naam in de advertentie hieronder.
    BLEDevice::set_device_name("Fluisterboot")?;
    ble.security()
        .set_auth(AuthReq::all())
        .set_io_cap(SecurityIOCap::DisplayOnly)
        .resolve_rpa();
    // Een stuk van 180 bytes + 3 bytes ATT-kop past al in 185. Groter (Chrome op Android
    // haalt 517) maakt alleen OTA sneller: `stuk` in het antwoord op /ota/begin volgt de MTU.
    // Terugval als het hapert: 185.
    ble.set_preferred_mtu(517)?;

    let server = ble.get_server();
    server.advertise_on_disconnect(true);
    server.on_connect(|_, desc| log::info!("BLE verbonden: {:?}", desc.address()));
    server.on_passkey_request(|| {
        let s = staat();
        if s.koppel.actief(Instant::now()) {
            log::info!("BLE: koppelen met de pincode van het scherm");
            s.pin
        } else {
            log::warn!("BLE: koppelpoging buiten de koppelmodus (KEY2 3 s), geweigerd");
            willekeurige_pin()
        }
    });
    server.on_authentication_complete(|server, desc, uitkomst| {
        let conn = desc.conn_handle();
        if let Err(e) = uitkomst {
            log::warn!("BLE: koppelen mislukt: {e:?}");
            return;
        }
        if !desc.authenticated() {
            // Just Works: geen pincode gezien, dus geen vertrouwen
            log::warn!("BLE: koppeling zonder pincode, verbroken");
            let _ = BLEDevice::take().delete_bond(&desc.id_address());
            let _ = server.disconnect(conn);
            return;
        }
        let mut s = staat();
        s.vertrouwd = Some(conn);
        s.stuurde = false;
        if s.koppel.actief(Instant::now()) {
            s.koppel.stop();
            log::info!("BLE: gekoppeld, koppelmodus uit");
        } else {
            log::info!("BLE: gekoppelde telefoon terug");
        }
    });
    let tx_weg = deps.tx.clone();
    server.on_disconnect(move |desc, reden| {
        let mut s = staat();
        let stuurde = s.vertrouwd == Some(desc.conn_handle()) && s.stuurde;
        s.vertrouwd = None;
        s.stuurde = false;
        s.samen = Samensteller::default();
        drop(s);
        log::info!("BLE verbroken ({reden:?})");
        if stuurde {
            log::warn!("BLE: verbinding weg tijdens het sturen: STOP");
            let _ = tx_weg.send(Melding::Stop);
        }
    });

    let dienst = server.create_service(uuid128!("1b50ca63-672c-40c2-a94c-0f46bcd15559"));
    let lees = NimbleProperties::READ | NimbleProperties::READ_ENC | NimbleProperties::READ_AUTHEN;
    let schrijf = NimbleProperties::WRITE_ENC | NimbleProperties::WRITE_AUTHEN;
    let status = dienst
        .lock()
        .create_characteristic(uuid128!("9a60ff5a-030a-4471-87e9-37afddc7d93d"), lees | NimbleProperties::NOTIFY);
    let antwoord = dienst
        .lock()
        .create_characteristic(uuid128!("9a60ff5b-030a-4471-87e9-37afddc7d93d"), NimbleProperties::NOTIFY);
    let verzoek = dienst
        .lock()
        .create_characteristic(uuid128!("9a60ff5c-030a-4471-87e9-37afddc7d93d"), NimbleProperties::WRITE | schrijf);
    let besturen = dienst.lock().create_characteristic(
        uuid128!("9a60ff5d-030a-4471-87e9-37afddc7d93d"),
        NimbleProperties::WRITE | NimbleProperties::WRITE_NO_RSP | schrijf,
    );

    let ota = dienst.lock().create_characteristic(
        uuid128!("9a60ff5e-030a-4471-87e9-37afddc7d93d"),
        NimbleProperties::WRITE | NimbleProperties::WRITE_NO_RSP | schrijf | NimbleProperties::NOTIFY,
    );

    // Verzoeken: in de callback alleen samenvoegen; het werk (NVS, JSON, flash) in de BLE-thread.
    // Begrensd: bij OTA komen de pakketten sneller dan flash schrijft. Een vol kanaal laat een
    // pakket vallen; de ontvanger ziet dan een gat en de zender stuurt opnieuw.
    // OTA-pakketten in een vaste pool (PSRAM); `vrij` geeft de lege plekken. Geen plek vrij
    // = pakket kwijt = gat = de zender stuurt opnieuw.
    let (verzoek_tx, verzoek_rx) = mpsc::sync_channel::<Bericht>(PLEKKEN + 4);
    let (vrij_tx, vrij_rx) = mpsc::sync_channel::<usize>(PLEKKEN);
    LazyLock::force(&POOL);
    for i in 0..PLEKKEN {
        let _ = vrij_tx.send(i);
    }
    let ota_tx = verzoek_tx.clone();
    // De callback moet Sync zijn; Receiver is dat niet
    let vrij_rx = Mutex::new(vrij_rx);
    ota.lock().on_write(move |args| {
        if !vertrouwd(args.desc().conn_handle()) {
            return args.reject_with_error_code(ATT_ONVOLDOENDE_AUTHEN);
        }
        let data = args.recv_data();
        if data.len() > PLEK {
            return;
        }
        let Ok(plek) = vrij_rx.lock().unwrap_or_else(|e| e.into_inner()).try_recv() else { return };
        POOL.lock().unwrap_or_else(|e| e.into_inner())[plek * PLEK..][..data.len()].copy_from_slice(data);
        let _ = ota_tx.try_send(Bericht::Ota { plek, lengte: data.len() });
    });
    verzoek.lock().on_write(move |args| {
        let conn = args.desc().conn_handle();
        if !vertrouwd(conn) {
            return args.reject_with_error_code(ATT_ONVOLDOENDE_AUTHEN);
        }
        let stuk = staat().samen.stuk(args.recv_data());
        match stuk {
            Ok(Some(bericht)) => {
                if verzoek_tx.try_send(Bericht::Verzoek(conn, bericht)).is_err() {
                    log::warn!("BLE-verzoek: wachtrij vol, verzoek kwijt");
                }
            }
            Ok(None) => {}
            Err(e) => log::warn!("BLE-verzoek: {e}"),
        }
    });
    let tx_besturen = deps.tx.clone();
    besturen.lock().on_write(move |args| {
        if !vertrouwd(args.desc().conn_handle()) {
            return args.reject_with_error_code(ATT_ONVOLDOENDE_AUTHEN);
        }
        match besturen_uit(args.recv_data()) {
            Ok((stap, roer)) => {
                let mut s = staat();
                if !s.stuurde {
                    log::info!("BLE: telefoon stuurt (stap {stap}, roer {:.0} %)", roer * 100.0);
                }
                s.stuurde = true;
                drop(s);
                let _ = tx_besturen.send(Melding::Api { stap, roer });
            }
            Err(e) => log::warn!("BLE-besturen: {e}"),
        }
    });

    let reclame = ble.get_advertising();
    reclame.lock().set_data(
        BLEAdvertisementData::new()
            .name("Fluisterboot")
            .add_service_uuid(uuid128!("1b50ca63-672c-40c2-a94c-0f46bcd15559")),
    )?;
    reclame.lock().start()?;
    let na = ram_intern();
    log::info!(
        "BLE aan (dienst {DIENST}): intern RAM {} → {} KB vrij (NimBLE kost {} KB), {} gekoppelde telefoon(s)",
        voor.0 / 1024,
        na.0 / 1024,
        voor.0.saturating_sub(na.0) / 1024,
        ble.bonded_addresses().map_or(0, |b| b.len())
    );
    let _ = klaar.send(());
    lus(&deps, verzoek_rx, vrij_tx, &antwoord, &status, &ota)
}

/// Huidig verbindingsinterval in ms, of 0
fn interval_ms(conn: u16) -> f32 {
    let mut d: esp_idf_svc::sys::ble_gap_conn_desc = unsafe { core::mem::zeroed() };
    match unsafe { esp_idf_svc::sys::ble_gap_conn_find(conn, &mut d) } {
        0 => d.conn_itvl as f32 * 1.25,
        _ => 0.0,
    }
}

/// Snelle verbinding voor OTA: interval 7,5–15 ms, 2M PHY, lange pakketten (DLE).
/// Alleen een verzoek: de telefoon beslist. Mislukt = gewoon trager.
fn snelle_verbinding(conn: u16) {
    use esp_idf_svc::sys::*;
    let params = ble_gap_upd_params {
        itvl_min: 6,
        itvl_max: 12,
        latency: 0,
        supervision_timeout: 400, // 4 s
        min_ce_len: 0,
        max_ce_len: 0,
    };
    let r1 = unsafe { ble_gap_update_params(conn, &params) };
    // BLE_GAP_LE_PHY_2M_MASK = 0x02, BLE_GAP_LE_PHY_CODED_ANY = 0
    let r2 = unsafe { ble_gap_set_prefered_le_phy(conn, 0x02, 0x02, 0) };
    // 251 bytes per linklaagpakket, 2120 µs
    let r3 = unsafe { ble_gap_set_data_len(conn, 251, 2120) };
    ::log::info!("OTA: interval nu {:.1} ms; snellere verbinding gevraagd (interval {r1}, 2M PHY {r2}, DLE {r3}; 0 = gelukt)", interval_ms(conn));
}

/// Schrijft het image rechtstreeks in het volgende app-slot. Niet via `esp_ota_begin`: die
/// wist ofwel alles in één keer (met maar 1 tick vrij per 20 ms: de besturingslus kreeg 2 s
/// geen beurt, task-watchdog, reden 6), ofwel per sector midden in de stroom (interrupt-
/// watchdog, reden 5, met twee vensters onderweg; beide 24-11-2026). Hier: zelf wissen per
/// 64 KB met 20 ms rust ertussen. `esp_ota_set_boot_partition` controleert het image.
struct Flash {
    slot: *const esp_idf_svc::sys::esp_partition_t,
}

/// Wisblok; daartussen krijgt de rest (besturingslus) de tijd
const WISBLOK: usize = 64 * 1024;

impl Flash {
    fn begin(grootte: u32) -> anyhow::Result<Self> {
        use esp_idf_svc::sys::*;
        // Een image dat nog op goedkeuring wacht (eerste 30 s) niet overschrijven:
        // dan klopt de rollback niet meer
        let mut stand: esp_ota_img_states_t = 0;
        let lopend = unsafe { esp_ota_get_running_partition() };
        if unsafe { esp_ota_get_state_partition(lopend, &mut stand) } == 0
            && (stand == esp_ota_img_states_t_ESP_OTA_IMG_PENDING_VERIFY
                || stand == esp_ota_img_states_t_ESP_OTA_IMG_NEW)
        {
            anyhow::bail!("de huidige firmware is nog niet goedgekeurd (eerste 30 s na de start)");
        }
        let slot = unsafe { esp_ota_get_next_update_partition(core::ptr::null()) };
        anyhow::ensure!(!slot.is_null(), "geen OTA-slot");
        let maat = unsafe { (*slot).size } as usize;
        anyhow::ensure!(grootte as usize <= maat, "image groter dan het slot");
        let tot = (grootte as usize).div_ceil(WISBLOK) * WISBLOK;
        for van in (0..tot.min(maat)).step_by(WISBLOK) {
            esp!(unsafe { esp_partition_erase_range(slot, van, WISBLOK.min(maat - van)) })?;
            std::thread::sleep(Duration::from_millis(20));
        }
        Ok(Self { slot })
    }

    fn schrijf(&mut self, offset: u32, d: &[u8]) -> anyhow::Result<()> {
        use esp_idf_svc::sys::*;
        esp!(unsafe { esp_partition_write(self.slot, offset as usize, d.as_ptr().cast(), d.len()) })?;
        Ok(())
    }

    /// Image controleren en als volgende opstart zetten
    fn af(self) -> anyhow::Result<()> {
        esp_idf_svc::sys::esp!(unsafe { esp_idf_svc::sys::esp_ota_set_boot_partition(self.slot) })?;
        Ok(())
    }
}

/// Een lopende OTA via Bluetooth
struct Ota {
    ontvanger: Ontvanger,
    flash: Flash,
    laatst: Instant,
    gestart: Instant,
    /// Tijd in esp_ota_write: laat zien of flash of Bluetooth de snelheid bepaalt
    flash_tijd: Duration,
    gaten: u32,
}

/// Terug naar normaal na een mislukte of afgebroken OTA
fn ota_opruimen(reden: &str) {
    log::warn!("OTA via Bluetooth afgebroken: {reden}");
    #[cfg(feature = "usb-host")]
    crate::usb::poort(true);
    crate::leds::ota_voortgang(None);
    OTA_BEZIG.store(false, Ordering::SeqCst);
}

/// `POST /ota/begin`: `Ok(antwoord)` met `stuk` en `venster`
fn ota_begin(body: &[u8], conn: u16, deps: &Deps) -> Result<(Ota, api::Antwoord), api::Antwoord> {
    let fout = |code: u16, t: String| api::Antwoord { code, json: json!({"fout": t}) };
    let b: ble_ota::Begin = serde_json::from_slice(body).map_err(|e| fout(400, e.to_string()))?;
    let ontvanger = Ontvanger::new(&b).map_err(|e| fout(400, e))?;
    if OTA_BEZIG.swap(true, Ordering::SeqCst) {
        return Err(fout(409, "er loopt al een OTA".into()));
    }
    let t = Instant::now();
    let flash = Flash::begin(b.grootte).map_err(|e| {
        OTA_BEZIG.store(false, Ordering::SeqCst);
        fout(500, format!("{e:#}"))
    })?;
    // Veilig: gas uit, USB-host uit (zoals OTA via WiFi), ledring toont de voortgang
    let _ = deps.tx.send(Melding::Stop);
    #[cfg(feature = "usb-host")]
    crate::usb::poort(false);
    crate::leds::ota_voortgang(Some(0));
    let mtu = unsafe { esp_idf_svc::sys::ble_att_mtu(conn) };
    // ATT-kop 3 bytes, offset 4 bytes
    log::info!("OTA: {} KB gewist in {:.1} s", b.grootte / 1024, t.elapsed().as_secs_f32());
    let stuk = mtu.saturating_sub(7).max(16);
    snelle_verbinding(conn);
    log::info!("OTA via Bluetooth: {} KB, stukken van {stuk} B (MTU {mtu})", b.grootte / 1024);
    let nu = Instant::now();
    Ok((
        Ota { ontvanger, flash, laatst: nu, gestart: nu, flash_tijd: Duration::ZERO, gaten: 0 },
        api::Antwoord {
            code: 200,
            json: json!({"ok": true, "stuk": stuk, "venster": ble_ota::VENSTER, "onderweg": ble_ota::ONDERWEG}),
        },
    ))
}

/// Eén OTA-pakket. `Err` = afbreken met die melding
fn ota_pakket(o: &mut Ota, pakket: &[u8], kenmerk: &NimbleMutex<BLECharacteristic>, conn: Option<u16>) -> Result<bool, String> {
    o.laatst = Instant::now();
    let melden = |m: &[u8]| {
        if let Some(c) = conn {
            let _ = kenmerk.lock().notify_with(m, c);
        }
    };
    match o.ontvanger.stuk(pakket)? {
        Uitkomst::Overslaan { melden: true } => {
            o.gaten += 1;
            melden(&ble_ota::melding_ontvangen(o.ontvanger.ontvangen(), true))
        }
        Uitkomst::Overslaan { melden: false } => {}
        Uitkomst::Schrijf { data, melden: m, laatste } => {
            let t = Instant::now();
            let offset = o.ontvanger.ontvangen() - data.len() as u32;
            o.flash.schrijf(offset, data).map_err(|e| format!("flash: {e:#}"))?;
            o.flash_tijd += t.elapsed();
            if m {
                let pct = (o.ontvanger.ontvangen() as u64 * 100 / o.ontvanger.grootte() as u64) as u8;
                crate::leds::ota_voortgang(Some(pct));
                melden(&ble_ota::melding_ontvangen(o.ontvanger.ontvangen(), false));
            }
            return Ok(laatste);
        }
    }
    Ok(false)
}

/// Verzoeken afhandelen en twee keer per seconde de status sturen
fn lus(
    deps: &Deps,
    verzoeken: Receiver<Bericht>,
    vrij: mpsc::SyncSender<usize>,
    antwoord: &NimbleMutex<BLECharacteristic>,
    status: &NimbleMutex<BLECharacteristic>,
    ota_kenmerk: &NimbleMutex<BLECharacteristic>,
) -> anyhow::Result<()> {
    let mut ota: Option<Ota> = None;
    // Eén pakket uit de pool, buiten de lock verwerkt (flash schrijven duurt ms)
    let mut pakket = vec![0u8; PLEK];
    let omg = NetOmgeving {
        tx: deps.tx.clone(),
        nvs: deps.nvs.clone(),
        status: deps.status.clone(),
        inst: deps.inst.clone(),
    };
    let mut volgende_status = Instant::now();
    loop {
        let wacht = volgende_status.saturating_duration_since(Instant::now());
        match verzoeken.recv_timeout(wacht) {
            Ok(Bericht::Ota { plek, lengte }) => {
                pakket[..lengte].copy_from_slice(&POOL.lock().unwrap_or_else(|e| e.into_inner())[plek * PLEK..][..lengte]);
                let _ = vrij.try_send(plek);
                let Some(o) = ota.as_mut() else {
                    // Zonder /ota/begin hoort er niets te komen
                    continue;
                };
                let conn = staat().vertrouwd;
                match ota_pakket(o, &pakket[..lengte], ota_kenmerk, conn) {
                    Ok(false) => {}
                    Ok(true) => {
                        let o = ota.take().unwrap();
                        let duur = o.gestart.elapsed().as_secs_f32();
                        let kb = o.ontvanger.grootte() / 1024;
                        let (flash_s, gaten) = (o.flash_tijd.as_secs_f32(), o.gaten);
                        let itv = conn.map_or(0.0, interval_ms);
                        let uitslag = o.ontvanger.klaar().and_then(|()| o.flash.af().map_err(|e| format!("{e:#}")));
                        let melding = match &uitslag {
                            Ok(()) => json!({"klaar": true}),
                            Err(e) => json!({"fout": e}),
                        };
                        if let Some(c) = conn {
                            let _ = ota_kenmerk.lock().notify_with(melding.to_string().as_bytes(), c);
                        }
                        match uitslag {
                            Ok(()) => {
                                crate::leds::ota_voortgang(Some(100));
                                log::info!(
                                    "OTA via Bluetooth: {kb} KB in {duur:.0} s ({:.1} KB/s; {flash_s:.0} s flash, {gaten} gaten, interval {itv:.1} ms), herstart",
                                    kb as f32 / duur
                                );
                                crate::net::herstart_straks();
                            }
                            Err(e) => ota_opruimen(&e),
                        }
                    }
                    Err(e) => {
                        if let Some(c) = conn {
                            let _ = ota_kenmerk.lock().notify_with(json!({"fout": e}).to_string().as_bytes(), c);
                        }
                        ota = None;
                        ota_opruimen(&e);
                    }
                }
                continue;
            }
            Ok(Bericht::Verzoek(conn, bericht)) => {
                let pad = verzoek_uit_json(&bericht).map(|(_, p, b)| (p, b));
                let a = match pad {
                    Ok((p, body)) if p == "/ota/begin" => match ota_begin(&body, conn, deps) {
                        Ok((o, a)) => {
                            ota = Some(o);
                            a
                        }
                        Err(a) => a,
                    },
                    Ok((p, _)) if p == "/ota/afbreken" => {
                        if ota.take().is_some() {
                            ota_opruimen("op verzoek");
                        }
                        api::Antwoord { code: 200, json: json!({"ok": true}) }
                    }
                    _ => verwerk(&bericht, deps, &omg),
                };
                // Zichtbaar in /api/log wat de telefoon vraagt (behalve wat vaak gepolld wordt)
                if let Ok((m, p, _)) = verzoek_uit_json(&bericht) {
                    let pad = p.split('?').next().unwrap_or("");
                    if !matches!(pad, "/api/log" | "/api/status" | "/api/meetlog") || a.code != 200 {
                        let m = if matches!(m, api::Methode::Post) { "POST" } else { "GET" };
                        log::info!("BLE-verzoek: {m} {p} → {}", a.code);
                    }
                }
                if let Some(conn) = staat().vertrouwd.filter(|c| *c == conn) {
                    stuur(antwoord, conn, &antwoord_json(&a));
                }
            }
            Err(mpsc::RecvTimeoutError::Timeout) => {}
            Err(mpsc::RecvTimeoutError::Disconnected) => anyhow::bail!("verzoekkanaal dicht"),
        }
        if ota.as_ref().is_some_and(|o| o.laatst.elapsed() > OTA_STIL) {
            ota = None;
            ota_opruimen(&format!("{} s geen data", OTA_STIL.as_secs()));
        }
        if Instant::now() >= volgende_status {
            volgende_status = Instant::now() + STATUS_PERIODE;
            let bericht = status_json(deps)?;
            // Ook lezen (READ) geeft de laatste status; die eist een koppeling
            status.lock().set_value(&bericht);
            if let Some(conn) = staat().vertrouwd {
                stuur(status, conn, &bericht);
            }
        }
    }
}

/// Een BLE-verzoek naar `api::verwerk()`. De koppeling is het wachtwoord: wie gekoppeld
/// is, heeft de pincode op het scherm gezien en mag wat het API-wachtwoord ook toestaat.
/// Geavanceerde instellingen alleen na een waarschuwing (`controleer_geavanceerd`).
fn verwerk(bericht: &[u8], deps: &Deps, omg: &NetOmgeving) -> api::Antwoord {
    let (methode, pad, mut body) = match verzoek_uit_json(bericht) {
        Ok(v) => v,
        Err(e) => return api::Antwoord { code: 400, json: json!({"fout": e}) },
    };
    if matches!(methode, api::Methode::Post) && pad == "/api/instellingen" {
        let huidig = serde_json::to_value(&*deps.inst.lock().unwrap_or_else(|e| e.into_inner()))
            .unwrap_or_default();
        body = match controleer_geavanceerd(&huidig, &body) {
            Ok(b) => b,
            Err(a) => return a,
        };
    }
    let ww = deps.inst.lock().unwrap_or_else(|e| e.into_inner()).api_wachtwoord.clone();
    let v = Verzoek { methode, pad: &pad, wachtwoorden: &[ww.as_str()], body: &body };
    api::verwerk(&v, &deps.inst, omg)
}

fn status_json(deps: &Deps) -> anyhow::Result<Vec<u8>> {
    // Lock alleen voor het kopiëren, niet tijdens het versturen
    let st = serde_json::to_value(deps.status.lock().unwrap_or_else(|e| e.into_inner()).clone())?;
    let veld = |k: &str| st.get(k).cloned().unwrap_or(Value::Null);
    let (vrij, _) = ram_intern();
    Ok(json!({
        "gas": veld("gas"),
        "stap": veld("stap"),
        "roer": veld("roer"),
        "richting": veld("richting"),
        "bron": veld("bron"),
        "controller": veld("controller"),
        "profiel": veld("profiel"),
        "accu": veld("accu"),
        "ram": vrij / 1024,
    })
    .to_string()
    .into_bytes())
}

/// Stuurt een bericht in stukken; bij een volle zendbuffer even wachten en opnieuw
fn stuur(kenmerk: &NimbleMutex<BLECharacteristic>, conn: u16, bericht: &[u8]) {
    for stuk in stukken(bericht) {
        let mut gelukt = false;
        for _ in 0..5 {
            if kenmerk.lock().notify_with(&stuk, conn).is_ok() {
                gelukt = true;
                break;
            }
            std::thread::sleep(Duration::from_millis(20));
        }
        if !gelukt {
            // Niet geabonneerd of verbinding weg: de rest heeft geen zin
            return;
        }
    }
}
