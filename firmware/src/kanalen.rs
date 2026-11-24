//! Wat er aan welk PCA9685-kanaal hangt. Kanaal 0–15 = footprint-pads S1–S16.

use anyhow::Result;

use crate::pca9685::Pca9685;

pub const PCA_ADRES: u8 = 0x40;
/// 50 Hz voor de roerservo. De PCA heeft één frequentie voor alle kanalen, dus
/// het gas loopt ook op 50 Hz: het RC-filter moet dan 2k2 / 100 µF zijn (README §2).
pub const PCA_FREQ_HZ: u32 = 50;

// 17-10-2026: aangesloten op de gaatjesprint. De PCA zit ondersteboven (groene klem omlaag), dus de
// opgegeven pinnen 1/3/4 (geteld vanaf 0) zijn gespiegeld: kanaal = 15 - pin.
/// Kanaal 12 (pin 3) — gas via RC-filter naar de potmeter-ingang van de regelaar
pub const SPEED_PWM: u8 = 12;
/// Kanaal 11 (pin 4) — roerservo, puls 0,5–2,5 ms
pub const SERVO: u8 = 11;
/// Kanaal 14 (pin 1) — relaismodule (TONGLING), actief-laag
pub const RELAIS: u8 = 14;

/// Alles uit: geen gas, servo zonder puls (slap), relais niet bekrachtigd.
pub fn veilige_stand(pca: &mut Pca9685) -> Result<()> {
    // Relais eerst: bij power-on staan alle PCA-uitgangen laag = relais aan
    pca.set_digitaal(RELAIS, true)?;
    pca.set_duty(SPEED_PWM, 0)?;
    pca.set_duty(SERVO, 0)?;
    Ok(())
}
