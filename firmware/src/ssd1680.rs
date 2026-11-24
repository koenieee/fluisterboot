//! Driver voor de SSD1680, 1 bit per pixel: Seeeds 2,9" zwart-wit (128 × 296) of,
//! met feature `zw266`, Waveshares 2,66" zwart-wit (152 × 296). Init-reeks uit
//! GxEPD2 (`GxEPD2_290_T94`, `GxEPD2_266_BN`). Het eerste beeld is een volledige
//! verversing (~3 s, knippert). De rest is gedeeltelijk (~0,5 s): de controller
//! vergelijkt RAM 0x24 (nieuw) met 0x26 (oud) en stuurt alleen de pixels aan die
//! veranderen. Een volledige komt pas weer via `opschonen` (als het beeld stilstaat)
//! of na `VOLLEDIG_NA` gedeeltelijke achter elkaar.

use anyhow::{anyhow, Result};
use embedded_graphics::prelude::*;
use embedded_hal::{
    digital::{InputPin, OutputPin},
    spi::SpiDevice,
};
use esp_idf_svc::hal::delay::FreeRtos;

use crate::epaper::{Kleur, Paneel};

#[cfg(not(feature = "zw266"))]
pub const BREEDTE: u32 = 128;
#[cfg(feature = "zw266")]
pub const BREEDTE: u32 = 152;
pub const HOOGTE: u32 = 296;
/// Het beeld is 128 hoog; op een breder paneel staat het in het midden
const MARGE: usize = (BREEDTE as usize - 128) / 2;
const BUFFER: usize = (BREEDTE * HOOGTE / 8) as usize;
/// Waveshare waarschuwt dat te veel gedeeltelijke verversingen achter elkaar het
/// paneel blijvend beschadigen (hun FAQ noemt 5). Elke 5e knipperde te vaak tijdens
/// het varen; daarom schoont `opschonen` op als het beeld stilstaat, na minstens
/// `OPSCHONEN_NA`, en dwingt `toon` het af na `VOLLEDIG_NA` (continu sturen).
const OPSCHONEN_NA: u32 = 30;
const VOLLEDIG_NA: u32 = 200;

/// Golfvorm voor de gedeeltelijke verversing. De 2,9" heeft die in OTP (mode 2),
/// de 2,66" niet: die krijgt de LUT van Waveshare (`EPD_2in66.c`, `WF_PARTIAL`,
/// gelijk aan GxEPD2 `lut_partial`), 153 bytes via 0x32.
#[cfg(not(feature = "zw266"))]
const LUT_GEDEELTELIJK: Option<&[u8]> = None;
#[cfg(feature = "zw266")]
const LUT_GEDEELTELIJK: Option<&[u8]> = Some(&[
    0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x80, 0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x40, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x0A, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02, 0x01, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x22, 0x22, 0x22, 0x22, 0x22, 0x22, 0x00, 0x00, 0x00,
]);

/// Beeldbuffer, liggend: 296 breed × 128 hoog. Bit 1 = wit.
pub struct Beeld {
    buf: Vec<u8>,
}

impl Default for Beeld {
    fn default() -> Self {
        Self { buf: vec![0xFF; BUFFER] }
    }
}

impl OriginDimensions for Beeld {
    fn size(&self) -> Size {
        Size::new(HOOGTE, 128)
    }
}

impl DrawTarget for Beeld {
    type Color = Kleur;
    type Error = core::convert::Infallible;

    fn draw_iter<I: IntoIterator<Item = Pixel<Kleur>>>(&mut self, pixels: I) -> Result<(), Self::Error> {
        for Pixel(p, kleur) in pixels {
            if p.x < 0 || p.y < 0 || p.x >= HOOGTE as i32 || p.y >= 128 {
                continue;
            }
            // Liggend naar het staande paneel: 90° gedraaid, zoals bij de JD79667.
            // Seeed meldt dat dit paneel op hun borden gespiegeld is; nog niet gezien.
            let (kol, rij) = (BREEDTE as usize - 1 - MARGE - p.y as usize, p.x as usize);
            let i = rij * BREEDTE as usize + kol;
            let bit = 0x80 >> (i % 8);
            if kleur == Kleur::Wit {
                self.buf[i / 8] |= bit;
            } else {
                self.buf[i / 8] &= !bit;
            }
        }
        Ok(())
    }
}

pub struct Ssd1680<SPI, BUSY, DC, RST> {
    spi: SPI,
    busy: BUSY,
    dc: DC,
    rst: RST,
    /// Gedeeltelijke verversingen sinds de laatste volledige; `None` = nog niets getoond
    gedeeltelijk: Option<u32>,
    /// `LUT_GEDEELTELIJK` staat in de controller; een volledige verversing laadt de OTP-LUT
    lut_geladen: bool,
}

impl<SPI, BUSY, DC, RST> Ssd1680<SPI, BUSY, DC, RST>
where
    SPI: SpiDevice,
    BUSY: InputPin,
    DC: OutputPin,
    RST: OutputPin,
{
    pub fn new(spi: SPI, busy: BUSY, dc: DC, rst: RST) -> Result<Self> {
        let mut epd = Self { spi, busy, dc, rst, gedeeltelijk: None, lut_geladen: false };
        epd.wakker()?;
        Ok(epd)
    }

    /// Hardware-reset en init; ook nodig na `slaap()`.
    pub fn wakker(&mut self) -> Result<()> {
        self.rst.set_low().map_err(|e| anyhow!("RST: {e:?}"))?;
        FreeRtos::delay_ms(10);
        self.rst.set_high().map_err(|e| anyhow!("RST: {e:?}"))?;
        FreeRtos::delay_ms(10);
        self.cmd(0x12, &[])?; // SWRESET
        self.wacht(1_000)?;

        let (h0, h1) = ((HOOGTE - 1) as u8, ((HOOGTE - 1) >> 8) as u8);
        self.cmd(0x01, &[h0, h1, 0x00])?; // driver output: 296 gates
        self.cmd(0x11, &[0x03])?; // data entry: X+, Y+
        self.cmd(0x44, &[0, (BREEDTE / 8 - 1) as u8])?; // RAM-X: bytes 0–15
        self.cmd(0x45, &[0, 0, h0, h1])?; // RAM-Y: 0–295
        self.cmd(0x3C, &[0x05])?; // rand
        self.cmd(0x21, &[0x00, 0x80])?; // display update control
        self.cmd(0x18, &[0x80])?; // interne temperatuursensor
        self.gedeeltelijk = None;
        self.lut_geladen = false;
        Ok(())
    }

    fn schrijf_ram(&mut self, ram: u8, buf: &[u8]) -> Result<()> {
        self.cmd(0x4E, &[0])?; // RAM-X-teller
        self.cmd(0x4F, &[0, 0])?; // RAM-Y-teller
        self.cmd(ram, buf)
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

    /// BUSY is hoog zolang de controller bezig is (andersom dan bij de JD79667).
    fn volledig(&mut self, beeld: &Beeld) -> Result<()> {
        self.schrijf_ram(0x24, &beeld.buf)?;
        self.cmd(0x22, &[0xF7])?; // volledig, daarna spanning uit
        self.cmd(0x20, &[])?;
        self.wacht(10_000)?;
        self.gedeeltelijk = Some(0);
        self.lut_geladen = false;
        Ok(())
    }

    fn wacht(&mut self, max_ms: u32) -> Result<()> {
        for _ in 0..max_ms / 10 {
            if self.busy.is_low().map_err(|e| anyhow!("BUSY: {e:?}"))? {
                return Ok(());
            }
            FreeRtos::delay_ms(10);
        }
        Err(anyhow!("scherm bleef {max_ms} ms bezig"))
    }
}

impl<SPI, BUSY, DC, RST> Paneel for Ssd1680<SPI, BUSY, DC, RST>
where
    SPI: SpiDevice,
    BUSY: InputPin,
    DC: OutputPin,
    RST: OutputPin,
{
    type Beeld = Beeld;
    const NAAM: &'static str = "SSD1680";

    fn toon(&mut self, beeld: &Beeld) -> Result<()> {
        match self.gedeeltelijk {
            Some(n) if n < VOLLEDIG_NA => {
                self.schrijf_ram(0x24, &beeld.buf)?;
                match LUT_GEDEELTELIJK {
                    Some(lut) => {
                        if !self.lut_geladen {
                            self.cmd(0x32, lut)?;
                            self.lut_geladen = true;
                        }
                        self.cmd(0x22, &[0xCC])?; // mode 2 met onze LUT, spanning blijft aan
                    }
                    None => self.cmd(0x22, &[0xFC])?, // gedeeltelijk (mode 2), spanning blijft aan
                }
                self.cmd(0x20, &[])?;
                self.wacht(2_000)?;
                self.gedeeltelijk = Some(n + 1);
            }
            _ => self.volledig(beeld)?,
        }
        // Wat nu op het scherm staat is het "oude" beeld voor de volgende vergelijking
        self.schrijf_ram(0x26, &beeld.buf)
    }

    fn opschonen(&mut self, beeld: &Beeld) -> Result<bool> {
        if self.gedeeltelijk.map_or(true, |n| n < OPSCHONEN_NA) {
            return Ok(false);
        }
        self.volledig(beeld)?;
        self.schrijf_ram(0x26, &beeld.buf)?;
        Ok(true)
    }

    fn slaap(&mut self) -> Result<()> {
        self.cmd(0x22, &[0x83])?; // spanning uit
        self.cmd(0x20, &[])?;
        self.wacht(1_000)?;
        self.cmd(0x10, &[0x01]) // deep sleep
    }
}
