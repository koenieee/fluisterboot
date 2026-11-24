//! USB-host op de USB-C van de XIAO, met een eigen kleine HID-client voor
//! gamepads (ook achter een hub). Elk apparaat met een HID-interface waarvan de
//! report descriptor een X-as heeft, geldt als controller. Ook X-input (Xbox
//! 360-protocol): daar valt een 8BitDo-dongle op terug.
//!
//! Zodra dit draait is de USB-C geen seriële poort meer. Daarom wacht de ESP
//! na het opstarten eerst [`VENSTER`]: zolang er een pc aan de USB-C hangt
//! (die stuurt elke milliseconde een SOF-pakket, een controller niet), blijft
//! het een seriële poort. Flashen kan dus gewoon: RESET, of `espflash` reset
//! zelf. Gaat de kabel naar de pc eruit, dan wordt het na [`VENSTER`] alsnog
//! host. Terug naar serieel kan alleen via een reset.

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::Sender;
use std::time::{Duration, Instant};

use anyhow::{anyhow, Result};
use esp_idf_svc::sys::{self, esp};

use crate::besturing::Melding;
use crate::gamepad::{Gamepad, Indeling};

const HID_KLASSE: u8 = 3;
const DESC_HID: u8 = 0x21;
const DESC_REPORT: u16 = 0x22;
/// Klasse, subklasse en protocol van een X-input-interface
const XINPUT: [u8; 3] = [0xFF, 0x5D, 0x01];

/// Reports zo kort na het verbinden tellen niet: de 8BitDo-dongle stuurt eerst
/// een paar met de sticks in de uiterste stand, en dat gaf het roer een tik
const OPWARMEN: Duration = Duration::from_millis(200);

/// Zo lang zonder pc aan de USB-C voordat de ESP host wordt
const VENSTER: Duration = Duration::from_secs(5);

/// Of `usb_host_install` gelukt is; pas dan mag de poort uit
static ACTIEF: AtomicBool = AtomicBool::new(false);

/// Poort uit tijdens een OTA: geen USB-verkeer (DMA, interrupts) naast de WiFi,
/// en de dongle gaat in suspend en zendt minder. Controllers melden zich af.
/// Na een mislukte OTA weer aan; na een gelukte volgt toch een herstart.
pub fn poort(aan: bool) {
    if !ACTIEF.load(Ordering::Relaxed) {
        return;
    }
    match esp!(unsafe { sys::usb_host_lib_set_root_port_power(aan) }) {
        Ok(()) => log::info!("USB-poort {}", if aan { "weer aan" } else { "uit voor OTA" }),
        Err(e) => log::warn!("USB-poort {}: {e}", if aan { "aan" } else { "uit" }),
    }
}

/// Keert meteen terug; host wordt het pas als er [`VENSTER`] geen pc is gezien
pub fn start(tx: Sender<Melding>) -> Result<()> {
    std::thread::Builder::new()
        .name("usb-wissel".into())
        .stack_size(4096)
        .spawn(move || {
            wacht_tot_geen_pc();
            if let Err(e) = host(tx) {
                log::error!("USB-host niet gestart: {e:#}");
            }
        })?;
    Ok(())
}

fn wacht_tot_geen_pc() {
    let mut pc = false;
    let mut sinds = Instant::now();
    log::info!("USB-C blijft {} s seriële poort; daarna host als er geen pc aan hangt", VENSTER.as_secs());
    loop {
        let nu = unsafe { sys::usb_serial_jtag_is_connected() };
        if nu != pc {
            log::info!("{}", if nu { "Pc aan de USB-C: blijft seriële poort" } else { "Pc weg" });
            pc = nu;
            sinds = Instant::now();
        }
        if !pc && sinds.elapsed() >= VENSTER {
            return;
        }
        std::thread::sleep(Duration::from_millis(100));
    }
}

fn host(tx: Sender<Melding>) -> Result<()> {
    let mut cfg: sys::usb_host_config_t = unsafe { core::mem::zeroed() };
    cfg.skip_phy_setup = false;
    cfg.intr_flags = sys::ESP_INTR_FLAG_LEVEL1 as _;
    esp!(unsafe { sys::usb_host_install(&cfg) })?;
    ACTIEF.store(true, Ordering::Relaxed);

    std::thread::Builder::new()
        .name("usb-host".into())
        .stack_size(4096)
        .spawn(|| loop {
            let _stack = crate::stack::meld("usb-host");
            let mut flags = 0u32;
            let err = unsafe { sys::usb_host_lib_handle_events(u32::MAX, &mut flags) };
            if err != sys::ESP_OK {
                log::warn!("usb_host_lib_handle_events: {err}");
            }
        })?;

    std::thread::Builder::new()
        .name("hid".into())
        .stack_size(5 * 1024) // gemeten 23-11-2026 (stackmeting, alles aangesloten): 3,0 KB met 8BitDo en Switch-pad; was 8 KB
        .spawn(move || {
            let _stack = crate::stack::meld("hid");
            if let Err(e) = hid(tx) {
                log::error!("HID-client gestopt: {e:#}");
            }
        })?;

    log::info!("USB-host actief");
    Ok(())
}

/// Een geopende controller. Staat vast op de heap: de transfer wijst ernaar.
struct Controller {
    dev: sys::usb_device_handle_t,
    interface: u8,
    transfer: *mut sys::usb_transfer_t,
    /// `None` = X-input
    indeling: Option<Indeling>,
    pad: Gamepad,
    tx: Sender<Melding>,
    /// Transfer loopt niet meer; opruimen mag
    gestopt: bool,
    /// Aantal reports; de eerste paar gaan naar het log
    reports: u32,
    verbonden: Instant,
}

/// Wat de callbacks doorgeven aan de lus in `hid`
#[derive(Default)]
struct Wachtrij {
    nieuw: Vec<u8>,
    weg: Vec<sys::usb_device_handle_t>,
    control_klaar: bool,
}

fn hid(tx: Sender<Melding>) -> Result<()> {
    let mut rij = Box::new(Wachtrij::default());
    let mut cfg: sys::usb_host_client_config_t = unsafe { core::mem::zeroed() };
    cfg.is_synchronous = false;
    cfg.max_num_event_msg = 5;
    cfg.__bindgen_anon_1.async_.client_event_callback = Some(client_event);
    cfg.__bindgen_anon_1.async_.callback_arg = &mut *rij as *mut Wachtrij as _;
    let mut client = core::ptr::null_mut();
    esp!(unsafe { sys::usb_host_client_register(&cfg, &mut client) })?;

    let mut controllers: Vec<Box<Controller>> = Vec::new();
    loop {
        unsafe { sys::usb_host_client_handle_events(client, u32::MAX) };

        for adres in std::mem::take(&mut rij.nieuw) {
            match open(client, adres, &mut rij, &tx) {
                Ok(Some(c)) => controllers.push(c),
                Ok(None) => {}
                Err(e) => log::warn!("USB-apparaat {adres}: {e:#}"),
            }
        }
        for dev in std::mem::take(&mut rij.weg) {
            for c in controllers.iter_mut().filter(|c| c.dev == dev) {
                // De lopende transfer komt terug met een foutstatus; daarna opruimen
                unsafe { sys::usb_host_endpoint_halt(dev, (*c.transfer).bEndpointAddress) };
                unsafe { sys::usb_host_endpoint_flush(dev, (*c.transfer).bEndpointAddress) };
            }
        }
        controllers.retain_mut(|c| {
            if !c.gestopt {
                return true;
            }
            unsafe {
                sys::usb_host_transfer_free(c.transfer);
                sys::usb_host_interface_release(client, c.dev, c.interface);
                sys::usb_host_device_close(client, c.dev);
            }
            let _ = c.tx.send(Melding::Weg);
            log::info!("Controller weg");
            false
        });
    }
}

/// Opent het apparaat en claimt de eerste HID-interface met een interrupt-IN-endpoint.
/// `None` als het geen gamepad is.
fn open(
    client: sys::usb_host_client_handle_t,
    adres: u8,
    rij: &mut Wachtrij,
    tx: &Sender<Melding>,
) -> Result<Option<Box<Controller>>> {
    let mut dev = core::ptr::null_mut();
    esp!(unsafe { sys::usb_host_device_open(client, adres, &mut dev) })?;

    let resultaat = (|| {
        let mut desc = core::ptr::null();
        esp!(unsafe { sys::usb_host_get_device_descriptor(dev, &mut desc) })?;
        let vid = unsafe { (*desc).__bindgen_anon_1.idVendor };
        let pid = unsafe { (*desc).__bindgen_anon_1.idProduct };

        let mut config = core::ptr::null();
        esp!(unsafe { sys::usb_host_get_active_config_descriptor(dev, &mut config) })?;
        let lengte = unsafe { (*config).__bindgen_anon_1.wTotalLength } as usize;
        let bytes = unsafe { core::slice::from_raw_parts(config as *const u8, lengte) };
        let Some(hid) = zoek_hid(bytes) else {
            log::info!("USB {vid:04x}:{pid:04x}: geen HID- of X-input-interface");
            return Ok(None);
        };

        esp!(unsafe { sys::usb_host_interface_claim(client, dev, hid.interface, hid.alt) })?;
        let indeling = if hid.xinput {
            xinput_starten(client, dev, hid.uit, rij);
            None
        } else {
            let desc = report_descriptor(client, dev, hid.interface, hid.report_lengte, rij)?;
            Some((Indeling::lees(&desc), desc))
        };
        if let Some((_, desc)) = indeling.as_ref().filter(|(i, _)| !i.is_gamepad()) {
            unsafe { sys::usb_host_interface_release(client, dev, hid.interface) };
            log::info!("USB {vid:04x}:{pid:04x}: HID-interface {}, maar geen gamepad", hid.interface);
            // De descriptor in stukken, zodat een onbekende controller te ontcijferen is
            for (n, stuk) in desc.chunks(48).enumerate() {
                let hex: String = stuk.iter().map(|b| format!("{b:02x}")).collect();
                log::info!("  descriptor {:3}: {hex}", n * 48);
            }
            return Ok(None);
        }

        let indeling = indeling.map(|(i, _)| i);
        let naam = if vid == 0x2dc8 { "8BitDo" } else { "Controller" };
        let soort = if hid.xinput { "X-input" } else { "HID" };
        log::info!("USB {vid:04x}:{pid:04x}: {naam} ({soort}), endpoint {:#04x}", hid.endpoint);

        let mut transfer = core::ptr::null_mut();
        esp!(unsafe { sys::usb_host_transfer_alloc(hid.mps as usize, 0, &mut transfer) })?;
        let mut c = Box::new(Controller {
            dev,
            interface: hid.interface,
            transfer,
            indeling,
            pad: Gamepad::default(),
            tx: tx.clone(),
            gestopt: false,
            reports: 0,
            verbonden: Instant::now(),
        });
        unsafe {
            (*transfer).device_handle = dev;
            (*transfer).bEndpointAddress = hid.endpoint;
            (*transfer).num_bytes = hid.mps as i32;
            (*transfer).callback = Some(report_binnen);
            (*transfer).context = &mut *c as *mut Controller as _;
        }
        esp!(unsafe { sys::usb_host_transfer_submit(transfer) })?;
        let _ = tx.send(Melding::Verbonden(naam));
        Ok(Some(c))
    })();

    if !matches!(resultaat, Ok(Some(_))) {
        unsafe { sys::usb_host_device_close(client, dev) };
    }
    resultaat
}

struct HidInterface {
    interface: u8,
    alt: u8,
    endpoint: u8,
    mps: u16,
    report_lengte: u16,
    xinput: bool,
    /// Interrupt-OUT-endpoint (0 = geen); X-input krijgt daar het LED-commando
    uit: u8,
}

/// Loopt de configuratie-descriptor door op zoek naar interface → HID → IN-endpoint
fn zoek_hid(bytes: &[u8]) -> Option<HidInterface> {
    let mut gevonden: Option<HidInterface> = None;
    let mut i = 0;
    while i + 2 <= bytes.len() {
        let (lengte, soort) = (bytes[i] as usize, bytes[i + 1]);
        if lengte < 2 || i + lengte > bytes.len() {
            break;
        }
        let d = &bytes[i..i + lengte];
        match soort as u32 {
            sys::USB_B_DESCRIPTOR_TYPE_INTERFACE if lengte >= 9 => {
                if gevonden.as_ref().is_some_and(|h| h.endpoint != 0) {
                    break;
                }
                let xinput = d[5..8] == XINPUT;
                gevonden = (d[5] == HID_KLASSE || xinput).then_some(HidInterface {
                    interface: d[2],
                    alt: d[3],
                    endpoint: 0,
                    mps: 0,
                    report_lengte: 0,
                    xinput,
                    uit: 0,
                });
            }
            _ if soort == DESC_HID && lengte >= 9 => {
                if let Some(h) = gevonden.as_mut() {
                    h.report_lengte = u16::from_le_bytes([d[7], d[8]]);
                }
            }
            sys::USB_B_DESCRIPTOR_TYPE_ENDPOINT if lengte >= 7 => {
                // IN (bit 7) en interrupt (attributen 0b11)
                if let Some(h) = gevonden.as_mut() {
                    if d[3] & 0x03 != 0x03 {
                    } else if d[2] & 0x80 == 0 {
                        h.uit = h.uit.max(d[2]);
                    } else if h.endpoint == 0 {
                        h.endpoint = d[2];
                        h.mps = u16::from_le_bytes([d[4], d[5]]) & 0x7FF;
                    }
                }
            }
            _ => {}
        }
        i += lengte;
    }
    gevonden.filter(|h| h.endpoint != 0 && (h.xinput || h.report_lengte > 0))
}

/// GET_DESCRIPTOR(Report) via endpoint 0
fn report_descriptor(
    client: sys::usb_host_client_handle_t,
    dev: sys::usb_device_handle_t,
    interface: u8,
    lengte: u16,
    rij: &mut Wachtrij,
) -> Result<Vec<u8>> {
    let [w0, w1] = (DESC_REPORT << 8).to_le_bytes();
    let [l0, l1] = lengte.to_le_bytes();
    control_in(client, dev, [0x81, 0x06, w0, w1, interface, 0, l0, l1], rij)
        .map_err(|e| anyhow!("report descriptor niet gelezen: {e}"))
}

/// Veel X-input-controllers van derden (ook 8BitDo) sturen pas reports na dit
/// vendor-verzoek, dat Windows en Linux (xpad) altijd doen
fn xinput_starten(
    client: sys::usb_host_client_handle_t,
    dev: sys::usb_device_handle_t,
    uit: u8,
    rij: &mut Wachtrij,
) {
    if let Err(e) = control_in(client, dev, [0xC1, 0x01, 0x00, 0x01, 0, 0, 20, 0], rij) {
        log::info!("X-input startverzoek: {e} (geeft niet)");
    }
    // LED van speler 1 aan, zoals xpad; sommige ontvangers sturen pas daarna
    if uit == 0 {
        return;
    }
    let bericht = [0x01, 0x03, 0x06];
    let mut t = core::ptr::null_mut();
    if esp!(unsafe { sys::usb_host_transfer_alloc(bericht.len(), 0, &mut t) }).is_err() {
        return;
    }
    unsafe {
        core::ptr::copy_nonoverlapping(bericht.as_ptr(), (*t).data_buffer, bericht.len());
        (*t).device_handle = dev;
        (*t).bEndpointAddress = uit;
        (*t).num_bytes = bericht.len() as i32;
        (*t).callback = Some(control_klaar);
        (*t).context = rij as *mut Wachtrij as _;
    }
    rij.control_klaar = false;
    if esp!(unsafe { sys::usb_host_transfer_submit(t) }).is_ok() {
        for _ in 0..100 {
            if rij.control_klaar {
                break;
            }
            unsafe { sys::usb_host_client_handle_events(client, 10) };
        }
    }
    let status = unsafe { (*t).status };
    log::info!("X-input LED-commando naar {uit:#04x}: status {status}");
    // Niet klaar: niet vrijgeven, de host-lib kan er nog naar schrijven
    if rij.control_klaar {
        unsafe { sys::usb_host_transfer_free(t) };
    }
}

/// Een control-transfer met data naar de host, en wachten tot hij binnen is
fn control_in(
    client: sys::usb_host_client_handle_t,
    dev: sys::usb_device_handle_t,
    setup: [u8; 8],
    rij: &mut Wachtrij,
) -> Result<Vec<u8>> {
    let totaal = 8 + u16::from_le_bytes([setup[6], setup[7]]) as usize;
    let mut t = core::ptr::null_mut();
    esp!(unsafe { sys::usb_host_transfer_alloc(totaal, 0, &mut t) })?;
    unsafe {
        core::ptr::copy_nonoverlapping(setup.as_ptr(), (*t).data_buffer, 8);
        (*t).device_handle = dev;
        (*t).bEndpointAddress = 0;
        (*t).num_bytes = totaal as i32;
        (*t).callback = Some(control_klaar);
        (*t).context = rij as *mut Wachtrij as _;
    }
    rij.control_klaar = false;
    let resultaat = (|| {
        esp!(unsafe { sys::usb_host_transfer_submit_control(client, t) })?;
        for _ in 0..100 {
            if rij.control_klaar {
                break;
            }
            unsafe { sys::usb_host_client_handle_events(client, 10) };
        }
        let (status, n) = unsafe { ((*t).status, (*t).actual_num_bytes as usize) };
        if !rij.control_klaar || status != sys::usb_transfer_status_t_USB_TRANSFER_STATUS_COMPLETED || n < 8 {
            return Err(anyhow!("status {status}"));
        }
        Ok(unsafe { core::slice::from_raw_parts((*t).data_buffer.add(8), n - 8) }.to_vec())
    })();
    unsafe { sys::usb_host_transfer_free(t) };
    resultaat
}

unsafe extern "C" fn client_event(msg: *const sys::usb_host_client_event_msg_t, arg: *mut core::ffi::c_void) {
    let rij = &mut *(arg as *mut Wachtrij);
    match (*msg).event {
        sys::usb_host_client_event_t_USB_HOST_CLIENT_EVENT_NEW_DEV => {
            rij.nieuw.push((*msg).__bindgen_anon_1.new_dev.address)
        }
        sys::usb_host_client_event_t_USB_HOST_CLIENT_EVENT_DEV_GONE => {
            rij.weg.push((*msg).__bindgen_anon_1.dev_gone.dev_hdl)
        }
        _ => {}
    }
}

unsafe extern "C" fn control_klaar(t: *mut sys::usb_transfer_t) {
    (*((*t).context as *mut Wachtrij)).control_klaar = true;
}

unsafe extern "C" fn report_binnen(t: *mut sys::usb_transfer_t) {
    let c = &mut *((*t).context as *mut Controller);
    if (*t).status != sys::usb_transfer_status_t_USB_TRANSFER_STATUS_COMPLETED {
        c.gestopt = true;
        return;
    }
    let report = core::slice::from_raw_parts((*t).data_buffer, (*t).actual_num_bytes as usize);
    if c.reports < 3 {
        let hex: String = report.iter().map(|b| format!("{b:02x}")).collect();
        log::info!("  report {}: {hex}", c.reports);
    }
    c.reports = c.reports.saturating_add(1);
    if c.verbonden.elapsed() >= OPWARMEN {
        match &c.indeling {
            Some(i) => i.verwerk(report, &mut c.pad),
            None => crate::gamepad::xinput(report, &mut c.pad),
        }
        let _ = c.tx.send(Melding::Invoer(c.pad));
    }
    if sys::usb_host_transfer_submit(t) != sys::ESP_OK {
        c.gestopt = true;
    }
}
