//! Minimale ADS1115-driver: één kanaal tegelijk, single-shot. `start()` zet een meting in gang,
//! `lees()` haalt hem op zodra `klaar()` (bij 128 SPS duurt een meting 8 ms, de besturingslus tot 20 ms).
//! Deelt de I²C-bus met de PCA9685 (die is eigenaar van de driver, zie `Pca9685::bus`).

use anyhow::Result;
use esp_idf_svc::hal::i2c::I2cDriver;

use crate::pca9685::i2c_wacht;

/// ADDR aan GND
pub const ADRES: u8 = 0x48;
const CONVERSIE: u8 = 0x00;
const CONFIG: u8 = 0x01;
/// OS = start, PGA ±6,144 V (000), single-shot, 128 SPS, comparator uit
const BASIS: u16 = 0x8000 | 0x0100 | (0b100 << 5) | 0b11;

/// Start een meting van `kanaal` (0–3) tegen GND.
pub fn start(i2c: &mut I2cDriver, kanaal: usize) -> Result<()> {
    let mux = (0b100 | kanaal as u16 & 0b11) << 12;
    let c = BASIS | mux;
    i2c.write(ADRES, &[CONFIG, (c >> 8) as u8, c as u8], i2c_wacht())?;
    Ok(())
}

/// Is de meting klaar? (OS-bit 1 = niet bezig.) De besturingslus draait na een melding soms al na
/// 1 ms opnieuw; wie dan leest, krijgt nog de meting van het vorige kanaal.
pub fn klaar(i2c: &mut I2cDriver) -> Result<bool> {
    let mut b = [0; 2];
    i2c.write_read(ADRES, &[CONFIG], &mut b, i2c_wacht())?;
    Ok(b[0] & 0x80 != 0)
}

/// De laatste meting, in tellen van 187,5 µV.
pub fn lees(i2c: &mut I2cDriver) -> Result<i16> {
    let mut b = [0; 2];
    i2c.write_read(ADRES, &[CONVERSIE], &mut b, i2c_wacht())?;
    Ok(i16::from_be_bytes(b))
}
