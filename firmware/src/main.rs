//! Fluisterboot-firmware: XIAO ESP32-S3 op het EE04 stuurt via een PCA9685 het gas, het
//! richtingsrelais en de roerservo van een trollingmotor.
//!
//! Opbouw (threads, die via kanalen en `Arc<Mutex<..>>` praten):
//!
//! - [`besturing::besturen`]: de besturingslus (20 ms, watchdog 2 s). Krijgt [`besturing::Melding`]en
//!   van USB, knoppen en WiFi, rekent met [`bediening::Bediening`] gas, relais en roer uit en
//!   schrijft de PCA9685. Leest elke ronde één kanaal van de ADS1115 ([`metingen`]).
//! - [`net`]: WiFi, webpagina, API en OTA; stuurt meldingen naar de besturing en leest [`besturing::Status`].
//! - `usb` (feature `usb-host`): USB-host, HID en X-input → [`gamepad::Gamepad`].
//! - [`scherm`]: e-paper in een eigen thread; [`leds`]: ledbumper via RMT; [`knoppen`]: KEY0–KEY2.
//!
//! Instellingen staan in NVS ([`instellingen`]). Alles zonder ESP-IDF heeft unit tests in
//! `host-tests/`. Gebruikersdocumentatie: `docs/HANDLEIDING.md`, `docs/INSTELLINGEN.md`,
//! `docs/api/openapi.yaml`.

mod api;
mod ads1115;
mod bediening;
#[allow(dead_code)]
mod ble_kader;
#[cfg(feature = "ble")]
mod ble;
#[cfg(feature = "ble")]
mod ble_ota;
mod besturing;
mod epaper;
#[cfg(not(feature = "zwartwit"))]
mod jd79667;
// Zonder USB-host komt er geen controller-invoer binnen
#[cfg_attr(not(feature = "usb-host"), allow(dead_code))]
mod gamepad;
mod instellingen;
mod kanalen;
mod knoppen;
mod koppeling;
mod leds;
mod logboek;
mod lusduur;
mod meetlog;
mod metingen;
mod net;
mod pca9685;
mod rij;
mod roer;
mod scherm;
#[cfg(feature = "zwartwit")]
mod ssd1680;
mod stack;
#[cfg(feature = "usb-host")]
mod usb;

use std::sync::{mpsc, Arc, Mutex};

use esp_idf_svc::hal::{
    gpio::{PinDriver, Pull},
    i2c::{I2cConfig, I2cDriver},
    peripherals::Peripherals,
    units::FromValueType,
};
use esp_idf_svc::nvs::EspDefaultNvsPartition;
use log::info;

use besturing::Status;
use pca9685::Pca9685;

/// Opstarten: veilige stand, I²C, instellingen, scherm, leds, knoppen; dan netwerk en USB in eigen
/// threads, en tot slot de besturingslus in deze thread.
fn main() -> anyhow::Result<()> {
    esp_idf_svc::sys::link_patches();
    logboek::start();
    net::proef_rollback();
    net::ram_stap("begin");
    net::ram_bewaker();

    let p = Peripherals::take()?;

    // KEY0 (GPIO2, pull-up op het EE04) ingedrukt bij opstarten: USB-C blijft seriële poort
    let key0 = PinDriver::input(p.pins.gpio2, Pull::Floating)?;
    let flashmodus = key0.is_low();

    // I²C op J4: GPIO41 (RX1) = SDA, GPIO42 (TX1) = SCL. 17-10-2026 omgedraaid: op de gaatjesprint
    // zitten SDA en SCL andersom gesoldeerd (was 42 = SDA, 41 = SCL; PCA niet bereikbaar).
    // 50 kHz vanwege C64/C65 (300 pF) op J4, zie README.
    let i2c = I2cDriver::new(
        p.i2c0,
        p.pins.gpio41,
        p.pins.gpio42,
        &I2cConfig::new().baudrate(50.kHz().into()),
    )?;
    // Zonder PCA (kaal EE04 op de werkbank) doorstarten: anders een reboot-lus en geen OTA.
    // Antwoordt hij niet, dan blijft de besturingslus het proberen (bv. 5V die later opkomt).
    let mut pca = Pca9685::new(i2c, kanalen::PCA_ADRES, kanalen::PCA_FREQ_HZ);
    let pca_gevonden = match pca.herstel().and_then(|_| kanalen::veilige_stand(&mut pca)) {
        Ok(()) => true,
        Err(e) => {
            log::warn!("PCA9685 niet bereikbaar, besturing uit tot hij antwoordt: {e:#}");
            false
        }
    };

    // Het scherm is alleen weergave: als het niet start, vaart de boot gewoon
    let scherm = scherm::start(scherm::Pinnen {
        spi: p.spi2,
        clk: p.pins.gpio7,
        mosi: p.pins.gpio9,
        cs: p.pins.gpio44,
        busy: p.pins.gpio4,
        dc: p.pins.gpio10,
        res: p.pins.gpio38,
        pwr_en: p.pins.gpio43,
    })
    .map_err(|e| log::warn!("Scherm niet gestart: {e:#}"))
    .ok();
    net::ram_stap("scherm");

    // Ook de strip is alleen weergave
    let leds = leds::start(p.pins.gpio8).map_err(|e| log::warn!("Leds niet gestart: {e:#}")).ok();
    net::ram_stap("leds");

    info!("Fluisterboot {} gestart, alles in veilige stand", net::FIRMWARE_VERSION);

    let nvs = EspDefaultNvsPartition::take()?;
    let inst = instellingen::laad(&nvs);
    net::ram_stap("NVS + instellingen");
    let status = Arc::new(Mutex::new(Status::new(pca_gevonden)));
    let (tx, rx) = mpsc::channel();

    // Eigen thread: verbinden duurt seconden en geen WiFi (op het water) mag de
    // besturing niet tegenhouden
    // Webpagina en KEY1 wijzigen dezelfde instellingen
    let inst_gedeeld = Arc::new(Mutex::new(inst.clone()));
    knoppen::start(
        knoppen::Knoppen { key0, key1: p.pins.gpio3, key2: p.pins.gpio5 },
        tx.clone(),
        knoppen::Opslag { nvs: nvs.clone(), inst: inst_gedeeld.clone() },
    )?;
    net::ram_stap("knoppen");
    let gedeeld = net::Gedeeld {
        tx: tx.clone(),
        status: status.clone(),
        nvs,
        inst: inst_gedeeld.clone(),
    };
    let modem = p.modem;
    #[cfg(feature = "ble")]
    let ble_deps = ble::Deps {
        status: status.clone(),
        tx: tx.clone(),
        inst: inst_gedeeld.clone(),
        nvs: gedeeld.nvs.clone(),
    };
    // gemeten 23-11-2026 (stackmeting, alles aangesloten): net 3,7 KB gebruikt; was 10 KB
    std::thread::Builder::new().stack_size(6 * 1024).spawn(move || {
            let _stack = crate::stack::meld("net");
        let net = net::start(modem, gedeeld).unwrap_or_else(|e| {
            log::warn!("Netwerk niet gestart: {e:#}");
            None
        });
        net::ram_stap("WiFi + HTTP");
        // BLE: pas goedkeuren na 30 s BLE, zodat een crash terugrolt naar de vorige firmware
        // Eén van de twee is genoeg om goed te keuren: besturen en OTA gaan ook via BLE.
        // Geen van beide: niet goedkeuren, herstarten = terug naar de vorige firmware.
        // (tot 24-11-2026 rolde de proefversie ook terug als alleen WiFi ontbrak)
        #[cfg(feature = "ble")]
        if !ble::start_en_wacht(ble_deps) && net.is_none() {
            log::warn!("Geen Bluetooth en geen netwerk: herstart naar de vorige firmware");
            std::thread::sleep(std::time::Duration::from_secs(1));
            esp_idf_svc::hal::reset::restart();
        }
        // Pas goedkeuren als het netwerk geprobeerd is: dan kan OTA nog
        if cfg!(feature = "rollback-proef") {
            log::warn!("Rollback-proef: niet goedkeuren, over 10 s herstarten (bootloader gaat terug)");
            std::thread::sleep(std::time::Duration::from_secs(10));
            esp_idf_svc::hal::reset::restart();
        }
        net::boot_goedkeuren();
        match net {
            Some(net) => net.bewaak(),
            None => loop {
                std::thread::park();
            },
        }
    })?;

    #[cfg(feature = "usb-host")]
    if flashmodus {
        info!("KEY0 ingedrukt: USB-host overgeslagen, seriële poort blijft actief");
    } else {
        usb::start(tx.clone())?;
        net::ram_stap("USB-host");
    }
    #[cfg(not(feature = "usb-host"))]
    let _ = flashmodus;
    drop(tx);

    net::ram_stap("besturing start");
    besturing::besturen(rx, pca, pca_gevonden, p.twdt, inst, status, scherm, leds)
}
