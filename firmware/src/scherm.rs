//! E-inkscherm op de 24-pins FPC-connector van het EE04: standaard Seeeds 2,9"
//! vierkleuren (HINK-E029A176-A0, JD79667), met feature `zwartwit` Seeeds 2,9"
//! zwart-wit (SSD1680), met `zw266` Waveshares 2,66" zwart-wit (SSD1680). Het scherm draait in een eigen thread, zodat een
//! verversing (~25 s in kleur, ~0,5 s zwart-wit) de besturing nooit ophoudt.

use std::sync::mpsc::{channel, Receiver, RecvTimeoutError, Sender};
use std::time::Duration;

use anyhow::Result;
use embedded_graphics::{
    mono_font::{
        ascii::{FONT_10X20, FONT_6X13, FONT_9X15},
        MonoTextStyle,
    },
    prelude::*,
    primitives::{Circle, Line, PrimitiveStyle, Rectangle, Triangle},
    text::{Alignment, Baseline, Text, TextStyleBuilder},
};
use esp_idf_svc::hal::{
    delay::FreeRtos,
    gpio::{AnyIOPin, Gpio10, Gpio38, Gpio4, Gpio43, Gpio44, Gpio7, Gpio9, PinDriver, Pull},
    spi::{config::Config, SpiDeviceDriver, SpiDriver, SpiDriverConfig, SPI2},
    units::FromValueType,
};
use log::info;
use profont::PROFONT_24_POINT;

pub use crate::bediening::Richting;
pub use crate::koppeling::Koppeling;
use crate::epaper::{Kleur, Paneel};

/// Zo lang moet het beeld stilstaan voor `Paneel::opschonen`
const STIL: Duration = Duration::from_secs(10);

/// Wat er op het scherm staat. Alles is wat wij sturen, behalve accu en stroom.
#[derive(Clone, PartialEq, Eq, Debug)]
pub struct Stand {
    /// 0–100 %, de gasstand naar SPEED_PWM
    pub gas: u8,
    pub richting: Richting,
    /// −100 (links) … 100 (rechts)
    pub roer: i8,
    /// Naam van de verbonden controller; `None` = weg, gas uit
    pub controller: Option<&'static str>,
    /// IP-adres; `None` = geen netwerk
    pub wifi: Option<String>,
    pub pca: bool,
    /// Zonder controller: QR-code om te verbinden of de webpagina te openen
    pub koppeling: Option<Koppeling>,
    /// KEY0: QR-scherm ook met controller
    pub koppelscherm: bool,
    /// KEY1 lang: spiekbriefje met de knoppen
    pub handleiding: bool,
    /// KEY2 3 s: Bluetooth-koppelmodus met deze pincode, gaat voor alles
    pub ble_pin: Option<u32>,
    /// Naam van het actieve profiel
    pub profiel: String,
    /// Accuspanning in 0,1 V; `None` = geen ADS1115
    pub accu_dv: Option<i16>,
    /// Motorstroom in A, en of hij buiten het meetbereik is
    pub stroom_a: Option<(i16, bool)>,
    /// Laadtoestand in stappen van 5 %; `None` = geen schatting (geen ADS1115)
    pub accu_pct: Option<u8>,
    /// Nog zo lang varen, in stappen van 10 min; `None` = nog niet gevaren
    pub vaartijd_min: Option<u16>,
    /// Toetscombinatie: bovenste helft toont de accu i.p.v. richting en gas
    pub accu_tonen: bool,
}

/// "1u40", "0u20"
pub fn uren(min: u16) -> String {
    format!("{}u{:02}", min / 60, min % 60)
}

/// De pinnen van het e-paper op het EE04 (SPI2)
pub struct Pinnen {
    pub spi: SPI2<'static>,
    pub clk: Gpio7<'static>,
    pub mosi: Gpio9<'static>,
    pub cs: Gpio44<'static>,
    pub busy: Gpio4<'static>,
    pub dc: Gpio10<'static>,
    pub res: Gpio38<'static>,
    pub pwr_en: Gpio43<'static>,
}

/// Zet het scherm aan en start de teken-thread. Stuur een `Stand` om te verversen.
pub fn start(p: Pinnen) -> Result<Sender<Stand>> {
    // PWR_EN schakelt via een TPS22916 de VCC_3V3 van het scherm (100k pull-down)
    let mut pwr_en = PinDriver::output(p.pwr_en)?;
    pwr_en.set_high()?;
    FreeRtos::delay_ms(10);

    let busy = PinDriver::input(p.busy, Pull::Floating)?;
    let dc = PinDriver::output(p.dc)?;
    let res = PinDriver::output(p.res)?;
    let driver = SpiDriver::new(p.spi, p.clk, p.mosi, None::<AnyIOPin>, &SpiDriverConfig::new())?;
    let spi = SpiDeviceDriver::new(driver, Some(p.cs), &Config::new().baudrate(10.MHz().into()))?;

    let (tx, rx) = channel();
    std::thread::Builder::new()
        .name("scherm".into())
        .stack_size(8 * 1024) // gemeten 23-11-2026 (stackmeting, alles aangesloten): 2,9 KB gebruikt; was 16 KB
        .spawn(move || {
            let _stack = crate::stack::meld("scherm");
            let _pwr_en = pwr_en;
            if let Err(e) = draai(spi, busy, dc, res, rx) {
                log::warn!("Scherm gestopt: {e:#}");
            }
        })?;
    Ok(tx)
}

fn draai<SPI, BUSY, DC, RST>(
    spi: SPI,
    busy: BUSY,
    dc: DC,
    res: RST,
    rx: Receiver<Stand>,
) -> Result<()>
where
    SPI: embedded_hal::spi::SpiDevice,
    BUSY: embedded_hal::digital::InputPin,
    DC: embedded_hal::digital::OutputPin,
    RST: embedded_hal::digital::OutputPin,
{
    #[cfg(not(feature = "zwartwit"))]
    let epd = crate::jd79667::Jd79667::new(spi, busy, dc, res)?;
    #[cfg(feature = "zwartwit")]
    let epd = crate::ssd1680::Ssd1680::new(spi, busy, dc, res)?;
    ververs(epd, rx)
}

fn ververs<P: Paneel>(mut epd: P, rx: Receiver<Stand>) -> Result<()> {
    info!("Scherm: {} geïnitialiseerd", P::NAAM);

    let mut beeld = P::Beeld::default();
    let mut vorige: Option<Stand> = None;

    loop {
        let mut stand = match rx.recv_timeout(STIL) {
            Ok(s) => s,
            Err(RecvTimeoutError::Timeout) => {
                if vorige.is_some() && epd.opschonen(&beeld)? {
                    info!("Scherm opgeschoond");
                }
                continue;
            }
            Err(RecvTimeoutError::Disconnected) => break,
        };
        // Alleen de nieuwste stand tekenen, tussenstanden overslaan
        while let Ok(nieuwer) = rx.try_recv() {
            stand = nieuwer;
        }
        if vorige.as_ref() == Some(&stand) {
            continue;
        }
        teken(&mut beeld, &stand).unwrap_or_else(|e| match e {});
        epd.toon(&beeld)?;
        info!("Scherm ververst");
        vorige = Some(stand);
    }
    epd.slaap()
}

fn teken<D: DrawTarget<Color = Kleur>>(d: &mut D, s: &Stand) -> Result<(), D::Error> {
    let zwart = PrimitiveStyle::with_fill(Kleur::Zwart);
    let rood = PrimitiveStyle::with_fill(Kleur::Rood);
    let lijn = PrimitiveStyle::with_stroke(Kleur::Zwart, 2);
    let groot = MonoTextStyle::new(&FONT_10X20, Kleur::Zwart);
    let klein = MonoTextStyle::new(&FONT_9X15, Kleur::Zwart);
    let getal = MonoTextStyle::new(&PROFONT_24_POINT, Kleur::Zwart);
    let rechts = TextStyleBuilder::new()
        .alignment(Alignment::Right)
        .baseline(Baseline::Top)
        .build();
    let midden = TextStyleBuilder::new()
        .alignment(Alignment::Center)
        .baseline(Baseline::Top)
        .build();

    d.clear(Kleur::Wit)?;

    if let Some(pin) = s.ble_pin {
        return ble_koppelen(d, pin);
    }
    if s.handleiding {
        return handleiding(d, s);
    }
    if s.koppelscherm || (s.controller.is_none() && s.koppeling.is_some()) {
        return koppelscherm(d, s);
    }

    // Bovenste helft: accu (toetscombinatie), richting en gas, of groot alarm als de controller weg is
    if s.accu_tonen {
        Text::with_baseline("ACCU", Point::new(4, 8), groot, Baseline::Top).draw(d)?;
        let pct = s.accu_pct.map_or("?".to_string(), |p| format!("{p} %"));
        Text::with_text_style(&pct, Point::new(290, 2), getal, rechts).draw(d)?;
        let nog = match (s.accu_pct, s.vaartijd_min) {
            (None, _) => "geen meting".to_string(),
            (_, Some(m)) => format!("nog {} varen", uren(m)),
            (_, None) => "vaartijd na het varen".to_string(),
        };
        Text::with_baseline(&nog, Point::new(4, 34), groot, Baseline::Top).draw(d)?;
    } else if s.controller.is_some() {
        match s.richting {
            Richting::Vooruit => {
                Triangle::new(Point::new(22, 6), Point::new(4, 40), Point::new(40, 40))
                    .into_styled(zwart)
                    .draw(d)?;
            }
            Richting::Achteruit => {
                Triangle::new(Point::new(4, 6), Point::new(40, 6), Point::new(22, 40))
                    .into_styled(rood)
                    .draw(d)?;
            }
            Richting::Neutraal => {
                Rectangle::new(Point::new(8, 10), Size::new(28, 28))
                    .into_styled(zwart)
                    .draw(d)?;
            }
        }
        let naam = match s.richting {
            Richting::Vooruit => "VOORUIT",
            Richting::Neutraal => "NEUTRAAL",
            Richting::Achteruit => "ACHTERUIT",
        };
        let tekst = if s.richting == Richting::Achteruit {
            MonoTextStyle::new(&FONT_10X20, Kleur::Rood)
        } else {
            groot
        };
        Text::with_baseline(naam, Point::new(48, 14), tekst, Baseline::Top).draw(d)?;

        Text::with_baseline("GAS", Point::new(160, 8), klein, Baseline::Top).draw(d)?;
        let pct = format!("{} %", s.gas);
        Text::with_text_style(&pct, Point::new(290, 2), getal, rechts).draw(d)?;
        Rectangle::new(Point::new(160, 36), Size::new(130, 14))
            .into_styled(lijn)
            .draw(d)?;
        let breedte = 130 * s.gas.min(100) as u32 / 100;
        Rectangle::new(Point::new(161, 37), Size::new(breedte.saturating_sub(2), 12))
            .into_styled(PrimitiveStyle::with_fill(Kleur::Geel))
            .draw(d)?;
    } else {
        Rectangle::new(Point::new(0, 0), Size::new(296, 56))
            .into_styled(rood)
            .draw(d)?;
        let wit = MonoTextStyle::new(&FONT_10X20, Kleur::Wit);
        Text::with_text_style("CONTROLLER WEG", Point::new(148, 6), wit, midden).draw(d)?;
        Text::with_text_style("GAS UIT", Point::new(148, 30), wit, midden).draw(d)?;
    }

    // Roer: balk vanuit het midden naar links of rechts
    Text::with_baseline("ROER", Point::new(4, 66), klein, Baseline::Top).draw(d)?;
    let (x0, breed, midden_x) = (56, 234u32, 56 + 117);
    Rectangle::new(Point::new(x0, 64), Size::new(breed, 18))
        .into_styled(lijn)
        .draw(d)?;
    let uitslag = 117 * s.roer.unsigned_abs().min(100) as u32 / 100;
    let links = if s.roer < 0 { midden_x - uitslag as i32 } else { midden_x };
    Rectangle::new(Point::new(links, 64), Size::new(uitslag, 18))
        .into_styled(zwart)
        .draw(d)?;
    Line::new(Point::new(midden_x, 58), Point::new(midden_x, 88))
        .into_styled(lijn)
        .draw(d)?;
    let roer = match s.roer {
        0 => "recht".to_string(),
        r if r < 0 => format!("{} % links", -(r as i16)),
        r => format!("{r} % rechts"),
    };
    Text::with_text_style(&roer, Point::new(midden_x, 88), klein, midden).draw(d)?;
    // Accu links en stroom rechts onder de roerbalk, naast de roertekst
    if let Some(dv) = s.accu_dv {
        // Met een schatting de laadtoestand, anders de spanning
        let accu = match s.accu_pct {
            Some(p) => format!("{p}%"),
            None => format!("{}.{}V", dv / 10, (dv % 10).abs()),
        };
        Text::with_baseline(&accu, Point::new(4, 88), klein, Baseline::Top).draw(d)?;
    }
    if let Some((a, vol)) = s.stroom_a {
        let stroom = if vol { format!(">{}A", a.abs()) } else { format!("{a}A") };
        Text::with_text_style(&stroom, Point::new(292, 88), klein, rechts).draw(d)?;
    }

    // Statusregel
    Line::new(Point::new(0, 107), Point::new(295, 107))
        .into_styled(PrimitiveStyle::with_stroke(Kleur::Zwart, 1))
        .draw(d)?;
    let mut status = |x: i32, tekst: &str, aan: bool| -> Result<(), D::Error> {
        let stijl = if aan { zwart } else { PrimitiveStyle::with_stroke(Kleur::Zwart, 1) };
        Circle::new(Point::new(x, 113), 10).into_styled(stijl).draw(d)?;
        Text::with_baseline(tekst, Point::new(x + 14, 111), klein, Baseline::Top).draw(d)?;
        Ok(())
    };
    // Het profiel zegt meer dan de controllernaam. Tot 10 tekens, anders loopt
    // de naam in het PCA-bolletje.
    let naam = if s.controller.is_some() { s.profiel.as_str() } else { "controller" };
    let naam: String = naam.chars().take(10).collect();
    status(4, &naam, s.controller.is_some())?;
    status(112, "PCA", s.pca)?;
    // Een IP-adres tot 12 tekens past in 9×15; langer in 6×13
    let wifi = s.wifi.as_deref().unwrap_or("WiFi");
    if wifi.len() <= 12 {
        status(170, wifi, s.wifi.is_some())?;
    } else {
        Circle::new(Point::new(170, 113), 10).into_styled(zwart).draw(d)?;
        let smal = MonoTextStyle::new(&FONT_6X13, Kleur::Zwart);
        Text::with_baseline(wifi, Point::new(184, 112), smal, Baseline::Top).draw(d)?;
    }
    Ok(())
}

/// Spiekbriefje (KEY1 lang): links de knoppen, rechts een QR naar `/handleiding`.
/// Standaardtoetsen; een eigen profiel kan andere hebben, de webpagina toont de echte.
fn handleiding<D: DrawTarget<Color = Kleur>>(d: &mut D, s: &Stand) -> Result<(), D::Error> {
    let kop = MonoTextStyle::new(&FONT_9X15, Kleur::Rood);
    let smal = MonoTextStyle::new(&FONT_6X13, Kleur::Zwart);
    Text::with_baseline("HANDLEIDING", Point::new(4, 2), kop, Baseline::Top).draw(d)?;
    // 6×13: 27 tekens per regel naast de QR
    for (i, t) in [
        "1 QR      3s hotspot",
        "2 profiel 3s dit",
        "3 STOP 3s BT 10s herst.",
        "1+2 5s: fabriek",
        "pad - : roer naar midden",
        "pad - en + : accu tonen",
        "rood op spiegel: PCA/I2C",
        "Meer: scan de QR",
    ]
    .iter()
    .enumerate()
    {
        Text::with_baseline(t, Point::new(4, 20 + 13 * i as i32), smal, Baseline::Top).draw(d)?;
    }
    let Some(ip) = &s.wifi else {
        return Ok(());
    };
    qr(d, &format!("http://{ip}/handleiding"))
}

/// KEY2 3 s: de pincode groot, zodat je hem op de telefoon kunt intikken
fn ble_koppelen<D: DrawTarget<Color = Kleur>>(d: &mut D, pin: u32) -> Result<(), D::Error> {
    let kop = MonoTextStyle::new(&FONT_10X20, Kleur::Rood);
    let klein = MonoTextStyle::new(&FONT_9X15, Kleur::Zwart);
    let getal = MonoTextStyle::new(&PROFONT_24_POINT, Kleur::Zwart);
    let midden = TextStyleBuilder::new().alignment(Alignment::Center).baseline(Baseline::Top).build();
    Text::with_text_style("BLUETOOTH KOPPELEN", Point::new(148, 4), kop, midden).draw(d)?;
    Text::with_text_style("pincode op de telefoon:", Point::new(148, 32), klein, midden).draw(d)?;
    let tekst = crate::ble_kader::pin_tekst(pin);
    let (a, b) = tekst.split_at(3);
    Text::with_text_style(&format!("{a} {b}"), Point::new(148, 56), getal, midden).draw(d)?;
    Text::with_text_style("60 s; knop 3 kort = STOP", Point::new(148, 104), klein, midden).draw(d)?;
    Ok(())
}

/// QR-code rechts in een vierkant van 128 px, met minstens 2 modules witte rand
fn qr<D: DrawTarget<Color = Kleur>>(d: &mut D, tekst: &str) -> Result<(), D::Error> {
    let Ok(qr) = qrcodegen::QrCode::encode_text(tekst, qrcodegen::QrCodeEcc::Low) else {
        return Ok(());
    };
    let n = qr.size();
    let schaal = (128 / (n + 4)).max(1);
    let x0 = 296 - 64 - n * schaal / 2;
    let y0 = 64 - n * schaal / 2;
    let zwart = PrimitiveStyle::with_fill(Kleur::Zwart);
    for y in 0..n {
        for x in 0..n {
            if qr.get_module(x, y) {
                Rectangle::new(Point::new(x0 + x * schaal, y0 + y * schaal), Size::new_equal(schaal as u32))
                    .into_styled(zwart)
                    .draw(d)?;
            }
        }
    }
    Ok(())
}

/// Links wat te doen, rechts de QR-code. Zonder controller en met netwerk
/// vanzelf, anders via KEY0.
fn koppelscherm<D: DrawTarget<Color = Kleur>>(d: &mut D, s: &Stand) -> Result<(), D::Error> {
    let rood = MonoTextStyle::new(&FONT_10X20, Kleur::Rood);
    let groot = MonoTextStyle::new(&FONT_10X20, Kleur::Zwart);
    let klein = MonoTextStyle::new(&FONT_9X15, Kleur::Zwart);
    let smal = MonoTextStyle::new(&FONT_6X13, Kleur::Zwart);
    // "profiel " + naam: tot 18 tekens in 9×15
    let past_smal = |t: &str, ruimte: usize| if t.chars().count() <= ruimte { klein } else { smal };
    let regel = |d: &mut D, y: i32, t: &str, stijl| Text::with_baseline(t, Point::new(4, y), stijl, Baseline::Top).draw(d);

    if s.controller.is_some() {
        let richting = match s.richting {
            Richting::Vooruit => "VOORUIT",
            Richting::Neutraal => "NEUTRAAL",
            Richting::Achteruit => "ACHTERUIT",
        };
        regel(d, 2, &format!("{richting} {} %", s.gas), groot)?;
        regel(d, 22, &format!("profiel {}", s.profiel), past_smal(&s.profiel, 10))?;
    } else {
        regel(d, 2, "GEEN CONTROLLER", rood)?;
        regel(d, 22, "gas uit, roer blijft", klein)?;
    }
    Line::new(Point::new(0, 42), Point::new(166, 42))
        .into_styled(PrimitiveStyle::with_stroke(Kleur::Zwart, 1))
        .draw(d)?;
    // Een regel van 9×15 is 18 tekens breed, van 6×13 27 tekens
    let past = |t: &str| if t.len() <= 18 { klein } else { smal };
    let Some(k) = &s.koppeling else {
        regel(d, 48, "Geen netwerk.", klein)?;
        regel(d, 66, "Stel een thuisnetwerk", smal)?;
        regel(d, 80, "of AP-wachtwoord in", smal)?;
        return regel(d, 94, "(.env of webpagina).", smal).map(|_| ());
    };
    match k {
        Koppeling::Wifi { ssid, wachtwoord } => {
            regel(d, 48, "Verbind met", klein)?;
            regel(d, 64, ssid, groot)?;
            regel(d, 88, "wachtwoord:", klein)?;
            regel(d, 106, wachtwoord, past(wachtwoord))?;
        }
        Koppeling::Url { url, naam } => {
            regel(d, 48, "Instellingen:", klein)?;
            regel(d, 66, naam, past(naam))?;
            let kort = url.trim_start_matches("http://");
            regel(d, 86, kort, past(kort))?;
            regel(d, 106, "of scan de QR", klein)?;
        }
    }

    if qrcodegen::QrCode::encode_text(&k.qr_tekst(), qrcodegen::QrCodeEcc::Low).is_err() {
        return regel(d, 106, "QR: tekst te lang", smal).map(|_| ());
    }
    qr(d, &k.qr_tekst())
}
