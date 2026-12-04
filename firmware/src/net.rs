//! WiFi en de HTTP-server: webpagina, API en OTA. Routes: docs/api/openapi.yaml.
//!
//! Eerst het thuisnetwerk uit de instellingen. Lukt dat niet, dan een eigen
//! access point "Fluisterboot" (192.168.71.1), zodat je op het water met een
//! telefoon kunt verbinden. KEY0 lang zet dat access point ook aan als het
//! thuisnetwerk wel werkt (tot een herstart, zie [`hotspot`]).
//!
//! Wat iets verandert, vraagt de header `X-Password` (het OTA-wachtwoord van
//! het bouwen). Zonder OTA-wachtwoord staat alles open. Uitzondering:
//! `POST /api/stop` mag altijd.
//!
//! Upload: `curl -H "X-Password: …" --data-binary @flstrboot.bin http://<host>/ota/upload`

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{mpsc::Sender, Arc, Mutex};
use std::time::Duration;

use anyhow::{anyhow, bail, Result};
use embedded_svc::http::Headers;
use esp_idf_svc::{
    eventloop::EspSystemEventLoop,
    hal::modem::Modem,
    http::{
        server::{Configuration as HttpConfig, EspHttpConnection, EspHttpServer, Request},
        Method,
    },
    io::{Read, Write},
    mdns::EspMdns,
    nvs::EspDefaultNvsPartition,
    ota::EspOta,
    wifi::{
        AccessPointConfiguration, AuthMethod, BlockingWifi, ClientConfiguration, Configuration, EspWifi,
    },
};
use serde_json::json;

use crate::api::{self, Antwoord, Methode, Omgeving, Verzoek};
use crate::besturing::{Melding, Status};
use crate::instellingen::{self, Instellingen};
use crate::scherm::Koppeling;

pub const FIRMWARE_VERSION: &str = env!("FIRMWARE_VERSION");
const AP_SSID: &str = "Fluisterboot";
/// Via mDNS bereikbaar als `flstrboot.local`
const HOSTNAAM: &str = "flstrboot";
const INDEX_HTML: &str = include_str!("web/index.html");
const HANDLEIDING_HTML: &str = include_str!("web/handleiding.html");

/// Eén app-slot uit partitions.csv
const MAX_IMAGE_SIZE: usize = 0x400000;
/// Eerste byte van een ESP-IDF app-image; vangt een geüploade ELF af
const IMAGE_MAGIC: u8 = 0xE9;
/// Instellingen met acht profielen passen hier ruim in
const MAX_JSON: usize = 4096;

/// Er loopt een OTA (via WiFi of Bluetooth): een tweede wordt geweigerd
pub static OTA_BEZIG: AtomicBool = AtomicBool::new(false);

/// KEY0 lang: `bewaak` schakelt over naar het eigen access point
static HOTSPOT: AtomicBool = AtomicBool::new(false);

/// Vraag het eigen access point aan; op het thuisnetwerk valt de verbinding dan weg
pub fn hotspot() {
    HOTSPOT.store(true, Ordering::Relaxed);
}

/// Het draaiende netwerk: WiFi, HTTP-server en mDNS. [`Net::bewaak`] houdt daarna de
/// QR-code bij en schakelt op KEY0 lang naar het eigen access point.
pub struct Net {
    wifi: BlockingWifi<EspWifi<'static>>,
    _server: EspHttpServer<'static>,
    _mdns: Option<EspMdns>,
    ip: String,
    /// `Some(wachtwoord)` als dit het eigen access point is
    ap: Option<String>,
    status: Arc<Mutex<Status>>,
    inst: Arc<Mutex<Instellingen>>,
}

/// Wat de handlers nodig hebben
#[derive(Clone)]
pub struct Gedeeld {
    pub tx: Sender<Melding>,
    pub status: Arc<Mutex<Status>>,
    pub nvs: EspDefaultNvsPartition,
    pub inst: Arc<Mutex<Instellingen>>,
}

/// `None` als er geen thuisnetwerk is en ook geen access point mag.
pub fn start(modem: Modem<'static>, g: Gedeeld) -> Result<Option<Net>> {
    let inst = g.inst.lock().unwrap().clone();
    let sysloop = EspSystemEventLoop::take()?;
    let mut wifi = BlockingWifi::wrap(EspWifi::new(modem, sysloop.clone(), Some(g.nvs.clone()))?, sysloop)?;

    let modus = match thuisnetwerk(&mut wifi, &inst) {
        Ok(true) => "sta",
        Ok(false) => {
            if !access_point(&mut wifi, &inst)? {
                log::warn!("Geen thuisnetwerk en geen ap_wachtwoord (min. 8 tekens): geen WiFi, geen OTA");
                return Ok(None);
            }
            "ap"
        }
        Err(e) => {
            log::warn!("Thuisnetwerk {:?} niet bereikt: {e:#}", inst.wifi_ssid);
            let _ = wifi.stop();
            if !access_point(&mut wifi, &inst)? {
                bail!("thuisnetwerk mislukt en geen access point ingesteld");
            }
            "ap"
        }
    };
    let ip = match modus {
        "sta" => wifi.wifi().sta_netif().get_ip_info()?.ip,
        _ => wifi.wifi().ap_netif().get_ip_info()?.ip,
    };
    log::info!("WiFi {modus}: {ip}");
    g.status.lock().unwrap().wifi = Some(format!("{modus} {ip}"));

    let status = g.status.clone();
    let inst_gedeeld = g.inst.clone();
    let server = server(g)?;
    // Zonder mDNS werkt alles nog, alleen niet op naam
    let mdns = mdns().map_err(|e| log::warn!("mDNS niet gestart: {e:#}")).ok();
    let ap = (modus == "ap").then(|| inst.ap_wachtwoord.clone());
    Ok(Some(Net { wifi, _server: server, _mdns: mdns, ip: ip.to_string(), ap, status, inst: inst_gedeeld }))
}

impl Net {
    /// Houdt de QR-code op het scherm bij: zolang niemand op het eigen access
    /// point zit de WiFi-gegevens, daarna de link naar de instellingen.
    pub fn bewaak(mut self) -> ! {
        loop {
            if HOTSPOT.swap(false, Ordering::Relaxed) && self.ap.is_none() {
                self.naar_hotspot();
            }
            let naam = if self._mdns.is_some() { format!("{HOSTNAAM}.local") } else { self.ip.clone() };
            let url = Koppeling::Url { url: format!("http://{}/#instellingen", self.ip), naam };
            let k = match &self.ap {
                Some(pw) if ap_klanten() == 0 => {
                    Koppeling::Wifi { ssid: AP_SSID.into(), wachtwoord: pw.clone() }
                }
                _ => url,
            };
            let mut st = self.status.lock().unwrap();
            if st.koppeling.as_ref() != Some(&k) {
                st.koppeling = Some(k);
            }
            drop(st);
            std::thread::sleep(Duration::from_secs(1));
        }
    }
}

impl Net {
    /// Van het thuisnetwerk naar het eigen access point. Mislukt dat, dan
    /// proberen we het thuisnetwerk weer.
    fn naar_hotspot(&mut self) {
        let inst = self.inst.lock().unwrap().clone();
        let _ = self.wifi.disconnect();
        let _ = self.wifi.stop();
        match access_point(&mut self.wifi, &inst) {
            Ok(true) => {
                if let Ok(i) = self.wifi.wifi().ap_netif().get_ip_info() {
                    self.ip = i.ip.to_string();
                }
                self.ap = Some(inst.ap_wachtwoord.clone());
                log::info!("WiFi ap: {}", self.ip);
                self.status.lock().unwrap().wifi = Some(format!("ap {}", self.ip));
                return;
            }
            Ok(false) => log::warn!("Geen hotspot: geen ap_wachtwoord (min. 8 tekens)"),
            Err(e) => log::warn!("Hotspot mislukt: {e:#}"),
        }
        let _ = self.wifi.stop();
        if let Err(e) = thuisnetwerk(&mut self.wifi, &inst) {
            log::warn!("Thuisnetwerk ook niet terug: {e:#}");
        }
    }
}

fn ap_klanten() -> u32 {
    let mut lijst: esp_idf_svc::sys::wifi_sta_list_t = unsafe { core::mem::zeroed() };
    match unsafe { esp_idf_svc::sys::esp_wifi_ap_get_sta_list(&mut lijst) } {
        0 => lijst.num as u32,
        _ => 0,
    }
}

fn mdns() -> Result<EspMdns> {
    let mut mdns = EspMdns::take()?;
    mdns.set_hostname(HOSTNAAM)?;
    mdns.set_instance_name(AP_SSID)?;
    mdns.add_service(None, "_http", "_tcp", 80, &[("versie", FIRMWARE_VERSION)])?;
    log::info!("mDNS: http://{HOSTNAAM}.local/");
    Ok(mdns)
}

/// `Ok(false)` als er geen SSID is ingesteld
fn thuisnetwerk(wifi: &mut BlockingWifi<EspWifi<'static>>, inst: &Instellingen) -> Result<bool> {
    if inst.wifi_ssid.is_empty() {
        return Ok(false);
    }
    let pw = &inst.wifi_wachtwoord;
    wifi.set_configuration(&Configuration::Client(ClientConfiguration {
        ssid: inst.wifi_ssid.as_str().try_into().map_err(|_| anyhow!("SSID te lang"))?,
        password: pw.as_str().try_into().map_err(|_| anyhow!("wachtwoord te lang"))?,
        auth_method: if pw.is_empty() { AuthMethod::None } else { AuthMethod::WPA2Personal },
        ..Default::default()
    }))?;
    wifi.start()?;
    // Geen modem sleep: die geeft pieken van meer dan een seconde, en dan lopen
    // besturen via WiFi en OTA vast. De boot heeft stroom genoeg.
    esp_idf_svc::sys::esp!(unsafe { esp_idf_svc::sys::esp_wifi_set_ps(esp_idf_svc::sys::wifi_ps_type_t_WIFI_PS_NONE) })?;
    wifi.connect()?;
    wifi.wait_netif_up()?;
    Ok(true)
}

/// `Ok(false)` als er geen (geldig) AP-wachtwoord is: een open AP stuurt geen boot
fn access_point(wifi: &mut BlockingWifi<EspWifi<'static>>, inst: &Instellingen) -> Result<bool> {
    if inst.ap_wachtwoord.len() < 8 {
        return Ok(false);
    }
    wifi.set_configuration(&Configuration::AccessPoint(AccessPointConfiguration {
        ssid: AP_SSID.try_into().unwrap(),
        password: inst.ap_wachtwoord.as_str().try_into().map_err(|_| anyhow!("AP-wachtwoord te lang"))?,
        auth_method: AuthMethod::WPA2Personal,
        channel: 6,
        ..Default::default()
    }))?;
    wifi.start()?;
    wifi.wait_netif_up()?;
    Ok(true)
}

/// Omgeving die `api::Opdracht` vertaalt naar `Melding`, instellingen opslaat en de
/// status opmaakt. Ook voor BLE (`ble.rs`): beide transporten gedragen zich zo gelijk.
pub struct NetOmgeving {
    pub tx: Sender<Melding>,
    pub nvs: EspDefaultNvsPartition,
    pub status: Arc<Mutex<Status>>,
    pub inst: Arc<Mutex<Instellingen>>,
}

impl Omgeving for NetOmgeving {
    fn opdracht(&self, o: api::Opdracht) -> Result<()> {
        let melding = match o {
            api::Opdracht::Besturen { stap, roer } => Melding::Api { stap, roer, ble: false },
            api::Opdracht::Kanaal { kanaal, duty } => Melding::Kanaal { kanaal, duty },
            api::Opdracht::Stop => Melding::Stop,
            api::Opdracht::Centreren => Melding::Centreren,
            api::Opdracht::Leren => Melding::Leren,
            api::Opdracht::Instellingen(inst) => Melding::Instellingen(inst),
            api::Opdracht::Herstart => {
                herstart_straks();
                return Ok(());
            }
        };
        self.tx.send(melding).map_err(|e| anyhow!("besturing bereikt niet: {e}"))
    }

    fn opslaan(&self, inst: &Instellingen) -> Result<()> {
        instellingen::opslaan(&self.nvs, inst)
    }

    fn status(&self) -> serde_json::Value {
        let st = self.status.lock().unwrap_or_else(|e| e.into_inner()).clone();
        let uptime_s = unsafe { esp_idf_svc::sys::esp_timer_get_time() } / 1_000_000;
        let mut v = serde_json::to_value(st).unwrap_or_default();
        v["versie"] = json!(FIRMWARE_VERSION);
        v["uptime_s"] = json!(uptime_s);
        let (vrij, min) = ram_intern();
        v["ram_intern_vrij"] = json!(vrij);
        v["ram_intern_min"] = json!(min);
        v["ram_krap"] = json!(RAM_KRAP.load(Ordering::Relaxed));
        v["stacks"] = json!(crate::stack::stand().into_iter().collect::<std::collections::BTreeMap<_, _>>());
        let inst = self.inst.lock().unwrap_or_else(|e| e.into_inner());
        v["wachtwoord_nodig"] = json!(!inst.api_wachtwoord.is_empty());
        v["geheimen_in_nvs"] = json!(inst.geheimen_compleet());
        v
    }
}

impl NetOmgeving {
    pub fn new(g: &Gedeeld) -> Self {
        Self { tx: g.tx.clone(), nvs: g.nvs.clone(), status: g.status.clone(), inst: g.inst.clone() }
    }
}

/// API-hulp: body lezen, wachtwoorden verzamelen, `api::verwerk()` aanroepen.
/// De caller stuurt het antwoord met `json_antwoord`.
fn api_verzoek(req: &mut Request<&mut EspHttpConnection>, g: &Gedeeld, methode: Methode) -> Result<Antwoord> {
    // Body lezen (alleen POST relevant; leeg is OK voor stop/centreren/leren)
    let len = req.content_len().unwrap_or(0) as usize;
    if len > MAX_JSON {
        return Ok(Antwoord { code: 400, json: json!({"fout": format!("body van {len} bytes (max {MAX_JSON})")}) });
    }
    let mut body = vec![0u8; len];
    if len > 0 {
        req.read_exact(&mut body).map_err(|e| anyhow!("lezen: {e:?}"))?;
    }

    // Wachtwoorden uit headers
    let ww = [
        req.header("X-Password"),
        req.header("X-OTA-Password"),
    ]
    .into_iter()
    .flatten()
    .collect::<Vec<_>>();

    let v = Verzoek {
        methode,
        // Met ?query (na, max): verwerk() haalt die eraf, net als bij BLE
        pad: req.uri(),
        wachtwoorden: &ww,
        body: &body,
    };
    Ok(api::verwerk(&v, &g.inst, &NetOmgeving::new(g)))
}

fn server(g: Gedeeld) -> Result<EspHttpServer<'static>> {
    let mut server = EspHttpServer::new(&HttpConfig {
        // esp_ota_write zit diep; de standaard 6 KB is te krap
        stack_size: 10240,
        max_uri_handlers: 20,
        ..Default::default()
    })?;

    server.fn_handler::<anyhow::Error, _>("/", Method::Get, |req| {
        req.into_response(200, None, &[("Content-Type", "text/html; charset=utf-8")])?
            .write_all(INDEX_HTML.as_bytes())?;
        Ok(())
    })?;

    server.fn_handler::<anyhow::Error, _>("/handleiding", Method::Get, |req| {
        req.into_response(200, None, &[("Content-Type", "text/html; charset=utf-8")])?
            .write_all(HANDLEIDING_HTML.as_bytes())?;
        Ok(())
    })?;

    // De API-routes zelf staan in api.rs (ook voor BLE); hier alleen HTTP erin en eruit.
    // (pad, methode, logregel na een 200)
    let routes: [(&str, Method, Methode, Option<&str>); 10] = [
        ("/api/status", Method::Get, Methode::Get, None),
        ("/api/log", Method::Get, Methode::Get, None),
        ("/api/besturen", Method::Post, Methode::Post, None),
        ("/api/kanaal", Method::Post, Methode::Post, None),
        ("/api/stop", Method::Post, Methode::Post, Some("STOP via WiFi")),
        ("/api/centreren", Method::Post, Methode::Post, None),
        ("/api/leren", Method::Post, Methode::Post, None),
        ("/api/instellingen", Method::Get, Methode::Get, None),
        ("/api/instellingen", Method::Post, Methode::Post, Some("Instellingen opgeslagen")),
        ("/api/herstart", Method::Post, Methode::Post, None),
    ];
    for (pad, method, methode, logregel) in routes {
        let g = g.clone();
        server.fn_handler::<anyhow::Error, _>(pad, method, move |mut req| {
            let a = api_verzoek(&mut req, &g, methode)?;
            if let (200, Some(regel)) = (a.code, logregel) {
                log::info!("{regel}");
            }
            json_antwoord(req, a.code, &a.json)
        })?;
    }

    // CSV, in stukken geschreven: 10 min is ~400 KB. Via BLE gaat het in delen van
    // api::MEETLOG_MAX regels door api::verwerk(); hier in één keer, met dezelfde ?na= en ?max=
    server.fn_handler::<anyhow::Error, _>("/api/meetlog", Method::Get, |req| {
        let na = req
            .uri()
            .split_once("na=")
            .and_then(|(_, n)| n.split('&').next()?.parse().ok())
            .unwrap_or(0);
        let max = req
            .uri()
            .split_once("max=")
            .and_then(|(_, n)| n.split('&').next()?.parse().ok())
            .unwrap_or(usize::MAX);
        let monsters = crate::meetlog::MEETLOG.lock().unwrap().sinds(na);
        let monsters = monsters.into_iter().take(max);
        let mut resp = req.into_response(
            200,
            None,
            &[("Content-Type", "text/csv"), ("Content-Disposition", "attachment; filename=meetlog.csv")],
        )?;
        let mut stuk = String::from(crate::meetlog::KOP);
        for (nr, m) in monsters {
            m.csv(nr, &mut stuk);
            if stuk.len() > 4000 {
                resp.write_all(stuk.as_bytes())?;
                stuk.clear();
            }
        }
        resp.write_all(stuk.as_bytes())?;
        Ok(())
    })?;

    // /ota/upload – gebruikt api::toegang()
    let inst = g.inst.clone();
    server.fn_handler::<anyhow::Error, _>("/ota/upload", Method::Post, move |mut req| {
        let ww = [
            req.header("X-Password"),
            req.header("X-OTA-Password"),
        ]
        .into_iter()
        .flatten()
        .collect::<Vec<_>>();
        if !api::toegang(&ww, &inst.lock().unwrap()) {
            req.into_status_response(401)?.write_all(b"Wrong X-Password\n")?;
            return Ok(());
        }
        if OTA_BEZIG.swap(true, Ordering::SeqCst) {
            req.into_status_response(409)?.write_all(b"Er loopt al een OTA (Bluetooth?)\n")?;
            return Ok(());
        }
        let len = req.content_len().unwrap_or(0) as usize;
        #[cfg(feature = "usb-host")]
        crate::usb::poort(false);
        crate::leds::ota_voortgang(Some(0));
        ram_stap("OTA begint");
        let r = ota_schrijven(&mut req, len);
        ram_stap("OTA klaar");
        crate::leds::ota_voortgang(r.as_ref().ok().map(|_| 100));
        match r {
            Ok(()) => {
                log::info!("OTA: {} KB geschreven, herstart", len / 1024);
                req.into_ok_response()?
                    .write_all(format!("OK: {} KB flashed, rebooting (httpd-stack krapst {} B vrij)\n", len / 1024, unsafe { esp_idf_svc::sys::uxTaskGetStackHighWaterMark(core::ptr::null_mut()) }).as_bytes())?;
                herstart_straks();
            }
            Err(e) => {
                log::error!("OTA mislukt: {e}");
                OTA_BEZIG.store(false, Ordering::SeqCst);
                #[cfg(feature = "usb-host")]
                crate::usb::poort(true);
                req.into_status_response(500)?.write_all(format!("{e}\n").as_bytes())?;
            }
        }
        Ok(())
    })?;

    Ok(server)
}

/// Meetversie: vrij intern RAM na een stap bij het opstarten, in `/api/log`
pub fn ram_stap(naam: &str) {
    let (vrij, min) = ram_intern();
    log::info!("RAM {naam}: {} KB vrij, laagste {} KB", vrij / 1024, min / 1024);
}

/// Onder deze grens is het interne RAM krap: WiFi-buffers en OTA kunnen dan falen
pub const RAM_GRENS: usize = 20 * 1024;
/// Ooit onder [`RAM_GRENS`] sinds het opstarten (leds oranje, `/api/status`)
pub static RAM_KRAP: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

/// Meetversie: logt elk nieuw laagste punt van het interne RAM (stappen van 1 KB),
/// met de tijd in ms. Zo zie je naast de andere logregels wat het minimum veroorzaakt.
pub fn ram_bewaker() {
    let gestart = std::thread::Builder::new().stack_size(3 * 1024).spawn(|| {
            let _stack = crate::stack::meld("ram-bewaker");
        let mut gemeld = usize::MAX;
        loop {
            let (vrij, min) = ram_intern();
            if min + 1024 <= gemeld {
                let ms = unsafe { esp_idf_svc::sys::esp_timer_get_time() } / 1000;
                log::info!("RAM nieuw laagste {} KB bij {ms} ms (nu {} KB vrij)", min / 1024, vrij / 1024);
                gemeld = min;
            }
            if min < RAM_GRENS && !RAM_KRAP.swap(true, std::sync::atomic::Ordering::Relaxed) {
                log::warn!("Intern RAM krap: laagste {} KB (grens {} KB); leds knipperen oranje", min / 1024, RAM_GRENS / 1024);
            }
            std::thread::sleep(std::time::Duration::from_millis(100));
        }
    });
    if let Err(e) = gestart {
        log::warn!("RAM-bewaker niet gestart: {e:#}");
    }
}

/// (vrij, laagste ooit) intern RAM in bytes; PSRAM telt niet mee
pub fn ram_intern() -> (usize, usize) {
    use esp_idf_svc::sys::{heap_caps_get_free_size, heap_caps_get_minimum_free_size, MALLOC_CAP_INTERNAL};
    unsafe { (heap_caps_get_free_size(MALLOC_CAP_INTERNAL), heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL)) }
}

fn json_antwoord(req: Request<&mut EspHttpConnection>, code: u16, v: &serde_json::Value) -> Result<()> {
    req.into_response(code, None, &[("Content-Type", "application/json")])?
        .write_all(serde_json::to_string(v)?.as_bytes())?;
    Ok(())
}

pub fn herstart_straks() {
    std::thread::spawn(|| {
        std::thread::sleep(Duration::from_secs(2));
        unsafe { esp_idf_svc::sys::esp_restart() };
    });
}

fn ota_schrijven(req: &mut Request<&mut EspHttpConnection>, len: usize) -> Result<()> {
    if len == 0 || len > MAX_IMAGE_SIZE {
        return Err(anyhow!("Ongeldige grootte {len} (max {MAX_IMAGE_SIZE})"));
    }
    // Zelf wissen per 64 KB met rust ertussen (ota_flash), zoals via Bluetooth. Met
    // EspOta::initiate_update wiste esp_ota_begin het hele slot in één keer: de
    // besturingslus stond dan > 2 s stil en de watchdog herstartte de ESP (reden 6).
    let mut flash = crate::ota_flash::Flash::begin(len as u32)?;
    let mut buf = vec![0u8; 4096];
    let mut geschreven = 0;
    let mut stil = 0;
    loop {
        let n = match req.read(&mut buf) {
            // HTTPD_SOCK_ERR_TIMEOUT: een haperende WiFi, niet meteen opgeven
            Err(e) if e.0.code() == -3 && stil < 6 => {
                stil += 1;
                log::warn!("OTA: {stil}e time-out na {geschreven} B, opnieuw");
                continue;
            }
            r => r.map_err(|e| anyhow!("lezen na {geschreven} B: {e:?}"))?,
        };
        stil = 0;
        if n == 0 {
            break;
        }
        if geschreven == 0 && buf[0] != IMAGE_MAGIC {
            return Err(anyhow!("Geen app-image (ELF in plaats van .bin?)"));
        }
        flash.schrijf(geschreven as u32, &buf[..n])?;
        geschreven += n;
        crate::leds::ota_voortgang(Some((geschreven * 100 / len) as u8));
    }
    if geschreven != len {
        return Err(anyhow!("Afgebroken: {geschreven} van {len} bytes"));
    }
    // Controleert het image en zet het als volgende opstart
    flash.af()?;
    Ok(())
}

/// Starts van een nog niet goedgekeurde firmware. In RTC-geheugen: overleeft een herstart,
/// crash of watchdog-reset, niet het uitzetten (dan klopt `PROEF_MAGIE` niet meer).
#[link_section = ".rtc_noinit"]
static mut PROEF_STARTS: [u32; 2] = [0; 2];
const PROEF_MAGIE: u32 = 0x464C_5354;
/// Na zoveel starts zonder goedkeuring terug naar het andere slot
const PROEF_MAX: u32 = 3;

/// Rollback door de app zelf, als eerste in `main`.
///
/// De bootloader op de boot is die van espflash, zonder rollback, en
/// hij is niet via OTA te vervangen zonder risico (stroom weg = alleen nog USB, en USB
/// kan niet). Hij leest wel otadata, dus: is deze firmware na `PROEF_MAX` starts nog niet
/// goedgekeurd, dan zet hij zelf het andere slot (de vorige firmware) als opstartslot.
/// `esp_ota_set_boot_partition` controleert dat image eerst.
pub fn proef_rollback() {
    use esp_idf_svc::sys::{
        esp, esp_ota_get_next_update_partition, esp_ota_get_running_partition, esp_ota_get_state_partition,
        esp_ota_img_states_t, esp_ota_img_states_t_ESP_OTA_IMG_NEW, esp_ota_img_states_t_ESP_OTA_IMG_PENDING_VERIFY,
        esp_ota_set_boot_partition, esp_restart,
    };
    let lopend = unsafe { esp_ota_get_running_partition() };
    let mut stand: esp_ota_img_states_t = 0;
    let gelezen = unsafe { esp_ota_get_state_partition(lopend, &mut stand) } == 0;
    // NEW: bootloader zonder rollback; PENDING_VERIFY: bootloader van ESP-IDF
    let op_proef = gelezen
        && (stand == esp_ota_img_states_t_ESP_OTA_IMG_NEW
            || stand == esp_ota_img_states_t_ESP_OTA_IMG_PENDING_VERIFY);
    // SAFETY: alleen hier en in boot_goedkeuren, allebei vóór/zonder andere threads die dit raken
    let teller = unsafe { &mut *core::ptr::addr_of_mut!(PROEF_STARTS) };
    if !op_proef {
        *teller = [0, 0];
        return;
    }
    if teller[0] != PROEF_MAGIE {
        *teller = [PROEF_MAGIE, 0];
    }
    teller[1] += 1;
    log::warn!("Firmware {FIRMWARE_VERSION} nog niet goedgekeurd: start {} van {PROEF_MAX}", teller[1]);
    if teller[1] < PROEF_MAX {
        return;
    }
    *teller = [0, 0];
    let vorig = unsafe { esp_ota_get_next_update_partition(core::ptr::null()) };
    if vorig.is_null() {
        log::error!("Rollback: geen ander slot");
        return;
    }
    match esp!(unsafe { esp_ota_set_boot_partition(vorig) }) {
        Ok(()) => {
            log::error!("Rollback: {PROEF_MAX}× gestart zonder goedkeuring, terug naar de vorige firmware");
            std::thread::sleep(std::time::Duration::from_millis(200));
            unsafe { esp_restart() };
        }
        // Vorig slot leeg of kapot: dan maar doorgaan met deze
        Err(e) => log::error!("Rollback kan niet, vorige firmware ongeldig: {e:?}"),
    }
}

/// Met rollback aan moet een nieuwe image zichzelf goedkeuren, anders valt de
/// bootloader na een reset terug op de vorige (en anders `proef_rollback`).
pub fn boot_goedkeuren() {
    // SAFETY: zie proef_rollback
    unsafe { *core::ptr::addr_of_mut!(PROEF_STARTS) = [0, 0] };
    match EspOta::new().and_then(|mut ota| ota.mark_running_slot_valid()) {
        Ok(()) => log::info!("Firmware {FIRMWARE_VERSION} goedgekeurd"),
        Err(e) => log::warn!("Slot niet goedgekeurd: {e:?}"),
    }
}
