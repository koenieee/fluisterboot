//! Minimale PCA9685-driver: frequentie zetten en per kanaal een duty.
//! Onthoudt wat er geschreven is, zodat `controleer()` het kan teruglezen.

use anyhow::{bail, Result};
use esp_idf_svc::hal::{delay::TickType, i2c::I2cDriver};

const MODE1: u8 = 0x00;
const MODE2: u8 = 0x01;
const LED0_ON_L: u8 = 0x06;
const PRE_SCALE: u8 = 0xFE;

const MODE1_SLEEP: u8 = 0x10;
const MODE1_AI: u8 = 0x20;
const MODE2_OUTDRV: u8 = 0x04;

/// Zo lang wacht één I²C-overdracht hooguit. Met `BLOCK` bleef de besturingslus hangen toen de
/// PCA en de ADS niet antwoordden (28-10-2026): elke ronde > 2 s, de watchdog herstartte de ESP
/// elke ~10 s en de controller kon niet verbinden. Ook gebruikt door `ads1115`.
pub const I2C_WACHT_MS: u64 = 50;

/// [`I2C_WACHT_MS`] in FreeRTOS-ticks, voor de I²C-driver
pub fn i2c_wacht() -> u32 {
    TickType::new_millis(I2C_WACHT_MS).ticks()
}

/// 12 bits: 0 = altijd laag, 4095 = bijna altijd hoog.
pub const MAX_DUTY: u16 = 4095;

/// PCA9685 met een kopie van de kanaalregisters, om na het schrijven terug te lezen en te
/// vergelijken (zie `controleer`).
pub struct Pca9685<'d> {
    i2c: I2cDriver<'d>,
    addr: u8,
    prescale: u8,
    /// ON_L, ON_H, OFF_L, OFF_H per kanaal
    kanalen: [[u8; 4]; 16],
}

impl<'d> Pca9685<'d> {
    /// `freq_hz` wordt afgekapt tot wat de chip kan: ~24 Hz … ~1526 Hz.
    /// Praat nog niet met de chip: dat doet `herstel()`. Zo blijft de bus bewaard
    /// als de PCA bij het opstarten (nog) niet antwoordt.
    pub fn new(i2c: I2cDriver<'d>, addr: u8, freq_hz: u32) -> Self {
        let prescale = (25_000_000.0 / (4096.0 * freq_hz as f32)).round() as i32 - 1;
        let prescale = prescale.clamp(3, 255) as u8;
        // Alle kanalen volledig uit, ook als alleen de ESP herstartte
        Self { i2c, addr, prescale, kanalen: [[0, 0, 0, 0x10]; 16] }
    }

    fn init(&mut self) -> Result<()> {
        // Prescale mag alleen in slaap geschreven worden. In slaap staan alle uitgangen uit (het
        // relais valt af): staat de prescale nog goed, dan niet slapen (29-10-2026, het relais
        // klikte bij elke I²C-storing)
        let mut prescale = [0];
        if self.read(PRE_SCALE, &mut prescale).is_err() || prescale[0] != self.prescale {
            self.write(&[MODE1, MODE1_SLEEP])?;
            self.write(&[PRE_SCALE, self.prescale])?;
        }
        self.write(&[MODE2, MODE2_OUTDRV])?;
        self.write(&[MODE1, MODE1_AI])?;
        // Oscillator heeft 500 µs nodig na het wakker worden
        std::thread::sleep(std::time::Duration::from_millis(1));
        Ok(())
    }

    /// Leest modus, prescale en alle kanalen terug. `Err` bij een I²C-fout of als
    /// de chip iets anders heeft dan wij schreven (bv. na een reset door een 5V-dip).
    pub fn controleer(&mut self) -> Result<()> {
        let mut modus = [0; 2];
        self.read(MODE1, &mut modus)?;
        let mut prescale = [0];
        self.read(PRE_SCALE, &mut prescale)?;
        let mut leds = [0; 64];
        self.read(LED0_ON_L, &mut leds)?;
        // RESTART (bit 7) en de subadres-bits negeren
        if modus[0] & (MODE1_SLEEP | MODE1_AI) != MODE1_AI
            || modus[1] != MODE2_OUTDRV
            || prescale[0] != self.prescale
        {
            bail!("modus {:02x} {:02x}, prescale {}: gereset?", modus[0], modus[1], prescale[0]);
        }
        if let Some(k) = (0..16).find(|&k| leds[4 * k..4 * k + 4] != self.kanalen[k]) {
            bail!("kanaal {k} is {:02x?}, geschreven {:02x?}", &leds[4 * k..4 * k + 4], self.kanalen[k]);
        }
        Ok(())
    }

    /// Opnieuw initialiseren en alle kanalen opnieuw schrijven.
    pub fn herstel(&mut self) -> Result<()> {
        self.init()?;
        for k in 0..16u8 {
            let r = self.kanalen[k as usize];
            self.write(&[LED0_ON_L + 4 * k, r[0], r[1], r[2], r[3]])?;
        }
        Ok(())
    }

    /// Duty 0–[`MAX_DUTY`]; 0 en het maximum zetten het kanaal helemaal uit of aan (zonder puls)
    pub fn set_duty(&mut self, kanaal: u8, duty: u16) -> Result<()> {
        let (on, off) = match duty {
            0 => (0, 0x1000),
            d if d >= MAX_DUTY => (0x1000, 0),
            d => (0, d),
        };
        let r = [on as u8, (on >> 8) as u8, off as u8, (off >> 8) as u8];
        self.write(&[LED0_ON_L + 4 * kanaal, r[0], r[1], r[2], r[3]])?;
        self.kanalen[kanaal as usize] = r;
        Ok(())
    }

    /// Puls van `us` microseconden per periode (servo). Eén tik duurt
    /// (prescale + 1) / 25 MHz; bij 50 Hz is dat 4,88 µs.
    pub fn set_puls_us(&mut self, kanaal: u8, us: u16) -> Result<()> {
        let tikken = (us as u32 * 25 / (self.prescale as u32 + 1)) as u16;
        self.set_duty(kanaal, tikken.clamp(1, MAX_DUTY - 1))
    }

    /// Kanaal als schakeluitgang (relais, ventilator)
    pub fn set_digitaal(&mut self, kanaal: u8, hoog: bool) -> Result<()> {
        self.set_duty(kanaal, if hoog { MAX_DUTY } else { 0 })
    }

    /// De I²C-bus, voor de andere apparaten erop (ADS1115)
    pub fn bus(&mut self) -> &mut I2cDriver<'d> {
        &mut self.i2c
    }

    fn write(&mut self, bytes: &[u8]) -> Result<()> {
        self.i2c.write(self.addr, bytes, i2c_wacht())?;
        Ok(())
    }

    fn read(&mut self, reg: u8, buf: &mut [u8]) -> Result<()> {
        self.i2c.write_read(self.addr, &[reg], buf, i2c_wacht())?;
        Ok(())
    }
}
