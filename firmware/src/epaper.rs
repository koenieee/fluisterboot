//! Wat de schermdrivers gemeen hebben: de kleuren waarin getekend wordt en de
//! `Paneel`-trait waarmee `scherm` een beeld naar het scherm stuurt.

use anyhow::Result;
use embedded_graphics::{pixelcolor::raw::RawU2, prelude::*};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Kleur {
    Wit,
    Zwart,
    Geel,
    Rood,
}

impl PixelColor for Kleur {
    type Raw = RawU2;
}

/// Een e-paperpaneel: `ssd1680` (zwart-wit) of `jd79667` (vierkleuren), afhankelijk van de feature
pub trait Paneel {
    /// Liggend beeld van 296 × 128. Een zwart-witpaneel tekent geel en rood als zwart.
    type Beeld: DrawTarget<Color = Kleur, Error = core::convert::Infallible> + Default;
    const NAAM: &'static str;

    fn toon(&mut self, beeld: &Self::Beeld) -> Result<()>;
    /// Het beeld staat even stil: tijd voor een volledige verversing tegen
    /// inbranden, als het paneel die nodig heeft. `true` = gedaan.
    fn opschonen(&mut self, _beeld: &Self::Beeld) -> Result<bool> {
        Ok(false)
    }
    fn slaap(&mut self) -> Result<()>;
}
