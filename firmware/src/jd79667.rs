//! Driver voor de JD79667: Seeed 2,9" vierkleuren-e-paper (zwart/wit/geel/rood),
//! 128 × 296, 2 bits per pixel. Init-reeks en kleurcodes uit Seeed_GFX
//! (`TFT_Drivers/JD79667_Defines.h`). Alleen volledig verversen, ~25 s.

use anyhow::{anyhow, Result};
use embedded_graphics::prelude::*;
use embedded_hal::{
    digital::{InputPin, OutputPin},
    spi::SpiDevice,
};
use esp_idf_svc::hal::delay::FreeRtos;

use crate::epaper::{Kleur, Paneel};

pub const BREEDTE: u32 = 128;
pub const HOOGTE: u32 = 296;
const BUFFER: usize = (BREEDTE * HOOGTE / 4) as usize;

/// Codes volgens Seeed_GFX `COLOR_GET`
fn code(kleur: Kleur) -> u8 {
    match kleur {
        Kleur::Wit => 0b00,
        Kleur::Zwart => 0b01,
        Kleur::Geel => 0b10,
        Kleur::Rood => 0b11,
    }
}

/// Beeldbuffer, liggend: 296 breed × 128 hoog.
pub struct Beeld {
    buf: Vec<u8>,
}

impl Default for Beeld {
    fn default() -> Self {
        Self { buf: vec![0; BUFFER] }
    }
}

impl OriginDimensions for Beeld {
    fn size(&self) -> Size {
        Size::new(HOOGTE, BREEDTE)
    }
}

impl DrawTarget for Beeld {
    type Color = Kleur;
    type Error = core::convert::Infallible;

    fn draw_iter<I: IntoIterator<Item = Pixel<Kleur>>>(&mut self, pixels: I) -> Result<(), Self::Error> {
        for Pixel(p, kleur) in pixels {
            if p.x < 0 || p.y < 0 || p.x >= HOOGTE as i32 || p.y >= BREEDTE as i32 {
                continue;
            }
            // Liggend naar het staande paneel: 90° gedraaid
            let (kol, rij) = (BREEDTE as usize - 1 - p.y as usize, p.x as usize);
            let i = rij * BREEDTE as usize + kol;
            let schuif = 6 - 2 * (i % 4);
            let byte = &mut self.buf[i / 4];
            *byte = (*byte & !(0b11 << schuif)) | (code(kleur) << schuif);
        }
        Ok(())
    }
}

pub struct Jd79667<SPI, BUSY, DC, RST> {
    spi: SPI,
    busy: BUSY,
    dc: DC,
    rst: RST,
}

impl<SPI, BUSY, DC, RST> Jd79667<SPI, BUSY, DC, RST>
where
    SPI: SpiDevice,
    BUSY: InputPin,
    DC: OutputPin,
    RST: OutputPin,
{
    pub fn new(spi: SPI, busy: BUSY, dc: DC, rst: RST) -> Result<Self> {
        let mut epd = Self { spi, busy, dc, rst };
        epd.wakker()?;
        Ok(epd)
    }

    /// Hardware-reset en init; ook nodig na `slaap()`.
    pub fn wakker(&mut self) -> Result<()> {
        self.rst.set_low().map_err(|e| anyhow!("RST: {e:?}"))?;
        FreeRtos::delay_ms(20);
        self.rst.set_high().map_err(|e| anyhow!("RST: {e:?}"))?;
        FreeRtos::delay_ms(20);
        self.wacht(1_000)?;

        self.cmd(0x4D, &[0x78])?;
        self.cmd(0x00, &[0x0F, 0x29])?; // PSR
        self.cmd(0x01, &[0x07, 0x00])?; // PWR
        self.cmd(0x03, &[0x10, 0x54, 0x44])?; // POFS
        self.cmd(0x06, &[0x05, 0x00, 0x3F, 0x0A, 0x25, 0x12, 0x1A])?; // BTST
        self.cmd(0x50, &[0x37])?; // CDI
        self.cmd(0x60, &[0x02, 0x02])?; // TCON
        self.cmd(0x61, &[0, BREEDTE as u8, (HOOGTE >> 8) as u8, HOOGTE as u8])?; // TRES
        self.cmd(0xE7, &[0x1C])?;
        self.cmd(0xE3, &[0x22])?;
        self.cmd(0xB4, &[0xD0])?;
        self.cmd(0xB5, &[0x03])?;
        self.cmd(0xE9, &[0x01])?;
        self.cmd(0x30, &[0x08])?; // PLL
        self.cmd(0x04, &[])?; // PON
        self.wacht(1_000)?;
        // Seeed_GFX2 zet PSR daarna nog op 0x1F (rotatie 0)
        self.cmd(0x00, &[0x1F])
    }


    fn cmd(&mut self, cmd: u8, data: &[u8]) -> Result<()> {
        self.dc.set_low().map_err(|e| anyhow!("DC: {e:?}"))?;
        self.spi.write(&[cmd]).map_err(|e| anyhow!("SPI: {e:?}"))?;
        if !data.is_empty() {
            self.dc.set_high().map_err(|e| anyhow!("DC: {e:?}"))?;
            for stuk in data.chunks(4096) {
                self.spi.write(stuk).map_err(|e| anyhow!("SPI: {e:?}"))?;
            }
        }
        Ok(())
    }

    /// BUSY is laag zolang de controller bezig is.
    fn wacht(&mut self, max_ms: u32) -> Result<()> {
        for _ in 0..max_ms / 10 {
            if self.busy.is_high().map_err(|e| anyhow!("BUSY: {e:?}"))? {
                return Ok(());
            }
            FreeRtos::delay_ms(10);
        }
        Err(anyhow!("scherm bleef {max_ms} ms bezig"))
    }
}

impl<SPI, BUSY, DC, RST> Paneel for Jd79667<SPI, BUSY, DC, RST>
where
    SPI: SpiDevice,
    BUSY: InputPin,
    DC: OutputPin,
    RST: OutputPin,
{
    type Beeld = Beeld;
    const NAAM: &'static str = "JD79667";

    fn toon(&mut self, beeld: &Beeld) -> Result<()> {
        self.cmd(0x10, &beeld.buf)?; // DTM
        self.cmd(0x12, &[0x00])?; // DRF
        self.wacht(60_000)
    }

    fn slaap(&mut self) -> Result<()> {
        self.cmd(0x02, &[])?; // POF
        self.wacht(1_000)?;
        FreeRtos::delay_ms(100);
        self.cmd(0x07, &[0xA5]) // DSLP
    }
}
