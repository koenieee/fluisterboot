//! Firmware bijwerken via Bluetooth (docs/BLUETOOTH.md). Zonder ESP-IDF,
//! zodat het in de host-tests draait; het schrijven naar flash zit in `ble.rs`.
//!
//! Verloop, beschreven in `docs/api/BLE.md`:
//! 1. verzoek `POST /ota/begin` met `{"grootte": n, "sha256": "<64 hex>"}`; antwoord
//!    `{"ok": true, "stuk": <databytes per pakket>, "venster": VENSTER, "onderweg": ONDERWEG}`;
//! 2. pakketten op kenmerk `ota` (write zonder antwoord): `[offset u32 LE][data]`;
//! 3. na elke `VENSTER` pakketten een notify op `ota`: `{"ontvangen": n}`. De zender houdt
//!    hoogstens `ONDERWEG` vensters onderweg (voorbij `n`) en wacht pas daarna. Bij een gat
//!    (pakket kwijt of wachtrij vol) één keer `{"ontvangen": n, "gat": true}`: dan stuurt de
//!    zender opnieuw vanaf `n`. Zonder melding binnen 3 s ook opnieuw vanaf de laatste `n`;
//! 4. na het laatste byte: sha256 klopt → `{"klaar": true}` en herstart; anders `{"fout": "…"}`.
//!
//! Na de herstart keurt de firmware zichzelf goed als hij ~30 s draait met BLE of WiFi aan
//! (`ble::start_en_wacht`, `net::boot_goedkeuren`). Start hij 3 keer zonder goedkeuring,
//! dan zet de app zelf het vorige slot terug (`net::proef_rollback`); de bootloader op de boot (espflash) doet geen rollback.

use sha2::{Digest, Sha256};

/// Pakketten tussen twee bevestigingen
pub const VENSTER: u32 = 16;
/// Zoveel vensters mag de zender vooruit sturen. Met 1 venster staat de zender het grootste
/// deel van de tijd te wachten op de melding (~12 KB/s)
pub const ONDERWEG: u32 = 2;
/// Eén app-slot uit partitions.csv (= `net::MAX_IMAGE_SIZE`)
pub const MAX_GROOTTE: u32 = 0x40_0000;
/// Eerste byte van een ESP-IDF app-image; vangt een ELF af
const IMAGE_MAGIC: u8 = 0xE9;

/// `{"grootte", "sha256"}` uit `POST /ota/begin`
#[derive(serde::Deserialize)]
pub struct Begin {
    pub grootte: u32,
    pub sha256: String,
}

/// Wat er met een pakket moet gebeuren
#[derive(Debug, PartialEq)]
pub enum Uitkomst<'a> {
    /// Naar flash schrijven. `melden`: notify met `ontvangen` sturen; `laatste`: daarna [`Ontvanger::klaar`]
    Schrijf { data: &'a [u8], melden: bool, laatste: bool },
    /// Dubbel of na een gat: niets schrijven. `melden` (met `"gat": true`) één keer per gat,
    /// niet bij elk pakket erna
    Overslaan { melden: bool },
}

pub struct Ontvanger {
    grootte: u32,
    sha: [u8; 32],
    ontvangen: u32,
    sinds_melding: u32,
    gat_gemeld: bool,
    hasher: Sha256,
}

impl Ontvanger {
    pub fn new(b: &Begin) -> Result<Self, String> {
        if b.grootte == 0 || b.grootte > MAX_GROOTTE {
            return Err(format!("grootte {} (1 … {MAX_GROOTTE})", b.grootte));
        }
        Ok(Self {
            grootte: b.grootte,
            sha: hex32(&b.sha256)?,
            ontvangen: 0,
            sinds_melding: 0,
            gat_gemeld: false,
            hasher: Sha256::new(),
        })
    }

    pub fn ontvangen(&self) -> u32 {
        self.ontvangen
    }

    pub fn grootte(&self) -> u32 {
        self.grootte
    }

    pub fn stuk<'a>(&mut self, pakket: &'a [u8]) -> Result<Uitkomst<'a>, String> {
        let Some((kop, data)) = pakket.split_first_chunk::<4>() else {
            return Err(format!("pakket van {} bytes, minstens 5", pakket.len()));
        };
        let offset = u32::from_le_bytes(*kop);
        if data.is_empty() {
            return Err("pakket zonder data".into());
        }
        if offset != self.ontvangen {
            let melden = !self.gat_gemeld;
            self.gat_gemeld = true;
            return Ok(Uitkomst::Overslaan { melden });
        }
        if self.ontvangen as usize + data.len() > self.grootte as usize {
            return Err(format!("meer dan {} bytes", self.grootte));
        }
        if offset == 0 && data[0] != IMAGE_MAGIC {
            return Err("geen app-image (ELF in plaats van .bin?)".into());
        }
        self.hasher.update(data);
        self.ontvangen += data.len() as u32;
        self.gat_gemeld = false;
        self.sinds_melding += 1;
        let laatste = self.ontvangen == self.grootte;
        let melden = laatste || self.sinds_melding >= VENSTER;
        if melden {
            self.sinds_melding = 0;
        }
        Ok(Uitkomst::Schrijf { data, melden, laatste })
    }

    /// Na het laatste pakket: klopt de sha256?
    pub fn klaar(self) -> Result<(), String> {
        if self.ontvangen != self.grootte {
            return Err(format!("pas {} van {} bytes", self.ontvangen, self.grootte));
        }
        let sha: [u8; 32] = self.hasher.finalize().into();
        if sha != self.sha {
            return Err("sha256 klopt niet: bestand beschadigd onderweg".into());
        }
        Ok(())
    }
}

/// Notify op `ota`: `{"ontvangen": n}`, bij een gat `{"ontvangen": n, "gat": true}`
pub fn melding_ontvangen(n: u32, gat: bool) -> Vec<u8> {
    if gat {
        format!("{{\"ontvangen\":{n},\"gat\":true}}").into_bytes()
    } else {
        format!("{{\"ontvangen\":{n}}}").into_bytes()
    }
}

fn hex32(s: &str) -> Result<[u8; 32], String> {
    let s = s.trim();
    if s.len() != 64 || !s.is_ascii() {
        return Err("sha256 moet 64 hextekens zijn".into());
    }
    let mut uit = [0u8; 32];
    for (i, b) in uit.iter_mut().enumerate() {
        *b = u8::from_str_radix(&s[2 * i..2 * i + 2], 16).map_err(|_| "sha256: geen hex".to_string())?;
    }
    Ok(uit)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn image(n: usize) -> Vec<u8> {
        let mut v: Vec<u8> = (0..n).map(|i| (i * 7) as u8).collect();
        v[0] = IMAGE_MAGIC;
        v
    }

    fn begin(data: &[u8]) -> Begin {
        let sha: String = Sha256::digest(data).iter().map(|b| format!("{b:02x}")).collect();
        Begin { grootte: data.len() as u32, sha256: sha }
    }

    fn pakket(offset: usize, data: &[u8]) -> Vec<u8> {
        let mut p = (offset as u32).to_le_bytes().to_vec();
        p.extend_from_slice(data);
        p
    }

    #[test]
    fn heel_bestand_met_meldingen_per_venster() {
        let data = image(1000);
        let mut o = Ontvanger::new(&begin(&data)).unwrap();
        let mut geschreven = Vec::new();
        let mut meldingen = 0;
        for (i, d) in data.chunks(30).enumerate() {
            match o.stuk(&pakket(i * 30, d)).unwrap() {
                Uitkomst::Schrijf { data, melden, laatste } => {
                    geschreven.extend_from_slice(data);
                    meldingen += melden as u32;
                    assert_eq!(laatste, geschreven.len() == 1000);
                }
                u => panic!("{u:?}"),
            }
        }
        // 34 pakketten: na 16, na 32, en het laatste
        assert_eq!(meldingen, 3);
        assert_eq!(geschreven, data);
        assert!(o.klaar().is_ok());
    }

    #[test]
    fn gat_eenmaal_melden_dan_opnieuw_vanaf_ontvangen() {
        let data = image(100);
        let mut o = Ontvanger::new(&begin(&data)).unwrap();
        assert!(matches!(o.stuk(&pakket(0, &data[..10])).unwrap(), Uitkomst::Schrijf { .. }));
        // Pakket 10..20 kwijt: 20..30 en 30..40 overslaan, één melding
        assert_eq!(o.stuk(&pakket(20, &data[20..30])).unwrap(), Uitkomst::Overslaan { melden: true });
        assert_eq!(o.stuk(&pakket(30, &data[30..40])).unwrap(), Uitkomst::Overslaan { melden: false });
        assert_eq!(o.ontvangen(), 10);
        // Dubbel (al ontvangen) ook overslaan
        assert!(matches!(o.stuk(&pakket(0, &data[..10])).unwrap(), Uitkomst::Overslaan { .. }));
        // Opnieuw vanaf 10
        assert!(matches!(o.stuk(&pakket(10, &data[10..])).unwrap(), Uitkomst::Schrijf { laatste: true, .. }));
        assert!(o.klaar().is_ok());
    }

    #[test]
    fn verkeerde_sha_te_veel_en_geen_image_geweigerd() {
        let data = image(50);
        let mut b = begin(&data);
        b.sha256 = "00".repeat(32);
        let mut o = Ontvanger::new(&b).unwrap();
        o.stuk(&pakket(0, &data)).unwrap();
        assert!(o.klaar().unwrap_err().contains("sha256"));

        let mut o = Ontvanger::new(&begin(&data)).unwrap();
        assert!(o.stuk(&pakket(0, &image(51))).is_err());

        let mut elf = data.clone();
        elf[0] = 0x7F;
        let mut o = Ontvanger::new(&begin(&elf)).unwrap();
        assert!(o.stuk(&pakket(0, &elf)).unwrap_err().contains("ELF"));

        let o = Ontvanger::new(&begin(&data)).unwrap();
        assert!(o.klaar().is_err(), "niets ontvangen");
    }

    #[test]
    fn melding_is_json() {
        let v: serde_json::Value = serde_json::from_slice(&melding_ontvangen(42, true)).unwrap();
        assert_eq!(v, serde_json::json!({"ontvangen": 42, "gat": true}));
        let v: serde_json::Value = serde_json::from_slice(&melding_ontvangen(7, false)).unwrap();
        assert_eq!(v, serde_json::json!({"ontvangen": 7}));
    }

    #[test]
    fn begin_controleert_grootte_en_sha() {
        assert!(Ontvanger::new(&Begin { grootte: 0, sha256: "00".repeat(32) }).is_err());
        assert!(Ontvanger::new(&Begin { grootte: MAX_GROOTTE + 1, sha256: "00".repeat(32) }).is_err());
        assert!(Ontvanger::new(&Begin { grootte: 10, sha256: "abc".into() }).is_err());
        assert!(Ontvanger::new(&Begin { grootte: 10, sha256: "zz".repeat(32) }).is_err());
        assert!(Ontvanger::new(&Begin { grootte: 10, sha256: "AB".repeat(32) }).is_ok());
        assert!(Ontvanger::new(&Begin { grootte: 10, sha256: "00".repeat(32) }).unwrap().stuk(&[0, 0, 0]).is_err());
    }
}
