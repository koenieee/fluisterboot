//! HID-gamepads zonder vaste byte-indeling: de report descriptor van het
//! apparaat zegt waar elke as en knop in het report staat. Zo werkt dezelfde
//! code voor de 8BitDo in D-input en later voor het stuur.

/// Eén invoerveld uit de descriptor
#[derive(Clone, Debug)]
struct Veld {
    report_id: u8,
    /// Positie in bits, na het report-ID-byte
    bit: usize,
    bits: usize,
    min: i32,
    max: i32,
    pagina: u16,
    usage: u16,
}

#[derive(Clone, Debug, Default)]
pub struct Indeling {
    velden: Vec<Veld>,
    met_ids: bool,
}

/// Stand van een gamepad. Assen −1 … 1, `None` als de controller die as niet heeft.
#[derive(Clone, Copy, Debug, Default, PartialEq, serde::Serialize)]
pub struct Gamepad {
    /// Generic Desktop X, Y, Z, Rx, Ry, Rz (usage 0x30–0x35)
    pub assen: [Option<f32>; 6],
    /// Hat: 0 = boven, met de klok mee tot 7; `None` = losgelaten
    pub hat: Option<u8>,
    /// Bit n = knop n+1 (HID-knoppen tellen vanaf 1)
    pub knoppen: u32,
}

impl Gamepad {
    /// Stand van as `usage` (0x30–0x35), 0 als de controller die niet heeft
    pub fn as_(&self, usage: u16) -> f32 {
        usage
            .checked_sub(0x30)
            .and_then(|i| self.assen.get(i as usize).copied().flatten())
            .unwrap_or(0.0)
    }

    /// Knop `nummer` (vanaf 1) ingedrukt
    pub fn knop(&self, nummer: u8) -> bool {
        nummer >= 1 && self.knoppen & (1 << (nummer - 1)) != 0
    }

    /// Ingedrukte knoppen en D-pad voor het logboek, bijv. "Y L + d-pad ↗";
    /// namen zoals de 8BitDo-opdruk in D-input
    pub fn ingedrukt(&self) -> String {
        const PIJLEN: [&str; 8] = ["↑", "↗", "→", "↘", "↓", "↙", "←", "↖"];
        let mut delen: Vec<String> = (1..=32u8)
            .filter(|&n| self.knop(n))
            .map(|n| match n {
                1 => "A".into(),
                2 => "B".into(),
                4 => "X".into(),
                5 => "Y".into(),
                7 => "L".into(),
                8 => "R".into(),
                9 => "ZL".into(),
                10 => "ZR".into(),
                11 => "-".into(),
                12 => "+".into(),
                13 => "home".into(),
                14 => "L3".into(),
                15 => "R3".into(),
                _ => format!("knop{n}"),
            })
            .collect();
        if let Some(pijl) = self.hat.and_then(|h| PIJLEN.get(h as usize)) {
            delen.push(format!("d-pad {pijl}"));
        }
        if delen.is_empty() {
            "niets".into()
        } else {
            delen.join(" ")
        }
    }
}

pub const AS_X: u16 = 0x30;
const HAT: u16 = 0x39;
const PAGINA_DESKTOP: u16 = 0x01;
const PAGINA_KNOPPEN: u16 = 0x09;

impl Indeling {
    /// Leest een HID report descriptor. Negeert wat een gamepad niet nodig heeft
    /// (output, feature, push/pop).
    pub fn lees(desc: &[u8]) -> Self {
        let mut ind = Indeling::default();
        let (mut pagina, mut min, mut bits, mut aantal, mut id) = (0u16, 0i32, 0usize, 0usize, 0u8);
        // Logical Maximum als signed en als unsigned; welke geldt hangt af van het minimum
        let (mut max_signed, mut max_unsigned) = (0i32, 0u32);
        let mut usages: Vec<u32> = Vec::new();
        let (mut usage_min, mut usage_max) = (None::<u32>, None::<u32>);
        // Bitpositie per report-ID
        let mut pos = [0usize; 256];

        let mut i = 0;
        while i < desc.len() {
            let prefix = desc[i];
            if prefix == 0xFE {
                // Long item: overslaan
                let lengte = desc.get(i + 1).copied().unwrap_or(0) as usize;
                i += 3 + lengte;
                continue;
            }
            let grootte = [0, 1, 2, 4][(prefix & 3) as usize];
            let data = &desc[(i + 1).min(desc.len())..(i + 1 + grootte).min(desc.len())];
            i += 1 + grootte;
            let unsigned = data.iter().rev().fold(0u32, |a, &b| (a << 8) | b as u32);
            let signed = match data.len() {
                1 => data[0] as i8 as i32,
                2 => i16::from_le_bytes([data[0], data[1]]) as i32,
                4 => unsigned as i32,
                _ => 0,
            };

            match (prefix >> 2) & 3 {
                // Main
                0 => {
                    if prefix >> 4 == 0x8 {
                        let constant = unsigned & 1 != 0;
                        let begin = pos[id as usize];
                        if !constant {
                            for n in 0..aantal {
                                let usage = usages
                                    .get(n)
                                    .or(usages.last())
                                    .copied()
                                    .or_else(|| usage_min.map(|u| (u + n as u32).min(usage_max.unwrap_or(u32::MAX))));
                                let Some(usage) = usage else { continue };
                                let pagina = if usage > 0xFFFF { (usage >> 16) as u16 } else { pagina };
                                // Negatief minimum: waarden zijn signed. Anders is max unsigned.
                                let max = if min < 0 { max_signed } else { max_unsigned as i32 };
                                ind.velden.push(Veld {
                                    report_id: id,
                                    bit: begin + n * bits,
                                    bits,
                                    min,
                                    max,
                                    pagina,
                                    usage: usage as u16,
                                });
                            }
                        }
                        pos[id as usize] = begin + aantal * bits;
                    }
                    usages.clear();
                    usage_min = None;
                    usage_max = None;
                }
                // Global
                1 => match prefix >> 4 {
                    0x0 => pagina = unsigned as u16,
                    0x1 => min = signed,
                    0x2 => (max_signed, max_unsigned) = (signed, unsigned),
                    0x7 => bits = unsigned as usize,
                    0x8 => {
                        id = unsigned as u8;
                        ind.met_ids = true;
                    }
                    0x9 => aantal = unsigned as usize,
                    _ => {}
                },
                // Local
                2 => match prefix >> 4 {
                    0x0 => usages.push(unsigned),
                    0x1 => usage_min = Some(unsigned),
                    0x2 => usage_max = Some(unsigned),
                    _ => {}
                },
                _ => {}
            }
        }
        ind
    }

    /// Heeft minstens een X-as: dan is het een joystick of gamepad
    pub fn is_gamepad(&self) -> bool {
        self.velden.iter().any(|v| v.pagina == PAGINA_DESKTOP && v.usage == AS_X)
    }

    /// Werkt `pad` bij met één input-report. Reports met een ander ID laten de rest staan.
    pub fn verwerk(&self, report: &[u8], pad: &mut Gamepad) {
        let (id, data) = match (self.met_ids, report.split_first()) {
            (true, Some((&id, rest))) => (id, rest),
            (true, None) => return,
            (false, _) => (0, report),
        };
        for v in self.velden.iter().filter(|v| v.report_id == id) {
            let Some(ruw) = bits_uit(data, v.bit, v.bits) else { continue };
            let waarde = if v.min < 0 && v.bits < 32 {
                // Sign-extend
                let schuif = 32 - v.bits;
                ((ruw << schuif) as i32) >> schuif
            } else {
                ruw as i32
            };
            match (v.pagina, v.usage) {
                (PAGINA_DESKTOP, u @ 0x30..=0x35) if v.max > v.min => {
                    let genormeerd = (waarde - v.min) as f32 / (v.max - v.min) as f32 * 2.0 - 1.0;
                    pad.assen[(u - 0x30) as usize] = Some(genormeerd.clamp(-1.0, 1.0));
                }
                (PAGINA_DESKTOP, HAT) => {
                    let stand = waarde - v.min;
                    pad.hat = (0..=7).contains(&stand).then_some(stand as u8);
                }
                (PAGINA_KNOPPEN, n @ 1..=32) => {
                    let bit = 1 << (n - 1);
                    if waarde != 0 {
                        pad.knoppen |= bit;
                    } else {
                        pad.knoppen &= !bit;
                    }
                }
                _ => {}
            }
        }
    }
}

/// X-input (Xbox 360-protocol, geen HID): vaste indeling van 20 bytes. Een
/// 8BitDo-dongle valt hierop terug als de host geen Switch-handshake doet.
/// Knopnummers en assen zoals de 8BitDo in D-input, zodat profielen voor
/// beide modi gelden. Het report komt pas na het LED-commando (zie `usb.rs`).
pub fn xinput(report: &[u8], pad: &mut Gamepad) {
    // Byte 0 = soort bericht (0 = invoer), byte 1 = lengte
    if report.len() < 14 || report[0] != 0 {
        return;
    }
    let as_ = |i: usize| (i16::from_le_bytes([report[i], report[i + 1]]) as f32 / 32767.0).clamp(-1.0, 1.0);
    let trekker = |b: u8| b as f32 / 255.0 * 2.0 - 1.0;
    // HID telt Y naar beneden, X-input naar boven
    pad.assen = [
        Some(as_(6)),
        Some(-as_(8)),
        Some(as_(10)),
        Some(trekker(report[4])),
        Some(trekker(report[5])),
        Some(-as_(12)),
    ];
    let b0 = report[2];
    let aan = |byte: u8, bit: u8| byte & (1 << bit) != 0;
    pad.hat = match (aan(b0, 0), aan(b0, 1), aan(b0, 2), aan(b0, 3)) {
        (true, _, _, true) => Some(1),
        (_, true, _, true) => Some(3),
        (_, true, true, _) => Some(5),
        (true, _, true, _) => Some(7),
        (true, ..) => Some(0),
        (_, _, _, true) => Some(2),
        (_, true, ..) => Some(4),
        (_, _, true, _) => Some(6),
        _ => None,
    };
    // (knopnummer, byte, bit). X-input telt op plaats (Xbox: A onder, B rechts);
    // de 8BitDo heeft Nintendo-opdruk (A rechts, B onder). Nummers volgen de
    // opdruk, zoals in D-input: Xbox-A → B, Xbox-B → A, Xbox-X → Y, Xbox-Y → X.
    // Daarna LB RB select start home L3 R3 LT RT.
    const KNOPPEN: [(u8, usize, u8); 13] = [
        (2, 3, 4), (1, 3, 5), (5, 3, 6), (4, 3, 7), (7, 3, 0), (8, 3, 1),
        (11, 2, 5), (12, 2, 4), (13, 3, 2), (14, 2, 6), (15, 2, 7),
        (9, 4, 0), (10, 5, 0),
    ];
    pad.knoppen = 0;
    for (nummer, byte, bit) in KNOPPEN {
        let ingedrukt = match byte {
            // Trekkers: ingedrukt vanaf de helft
            4 | 5 => report[byte] >= 128,
            _ => aan(report[byte], bit),
        };
        if ingedrukt {
            pad.knoppen |= 1 << (nummer - 1);
        }
    }
}

fn bits_uit(data: &[u8], bit: usize, aantal: usize) -> Option<u32> {
    if aantal == 0 || aantal > 32 || bit + aantal > data.len() * 8 {
        return None;
    }
    let mut waarde = 0u64;
    for (n, byte) in data[bit / 8..=(bit + aantal - 1) / 8].iter().enumerate() {
        waarde |= (*byte as u64) << (8 * n);
    }
    Some(((waarde >> (bit % 8)) & ((1u64 << aantal) - 1)) as u32)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Zoals een D-input-gamepad: 16 knoppen, hat met nulstand, 4 bits opvulling,
    /// vier assen van 8 bits. Logical Maximum 255 staat er als 0xFF (= −1 signed).
    const DINPUT: &[u8] = &[
        0x05, 0x01, 0x09, 0x05, 0xA1, 0x01, // Desktop, Gamepad, Collection
        0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x10, // 16 × 1 bit
        0x05, 0x09, 0x19, 0x01, 0x29, 0x10, 0x81, 0x02, // knoppen 1–16
        0x05, 0x01, 0x25, 0x07, 0x75, 0x04, 0x95, 0x01, // 1 × 4 bits, 0–7
        0x09, 0x39, 0x81, 0x42, // hat, met nulstand
        0x75, 0x04, 0x95, 0x01, 0x81, 0x03, // opvulling
        0x25, 0xFF, 0x75, 0x08, 0x95, 0x04, // 4 × 8 bits, 0–255
        0x09, 0x30, 0x09, 0x31, 0x09, 0x32, 0x09, 0x35, 0x81, 0x02, // X Y Z Rz
        0xC0,
    ];

    /// Twee reports: 1 = twee signed assen van 16 bits, 2 = 8 knoppen
    const MET_IDS: &[u8] = &[
        0x05, 0x01, 0x09, 0x05, 0xA1, 0x01,
        0x85, 0x01, 0x16, 0x01, 0x80, 0x26, 0xFF, 0x7F, // −32767 … 32767
        0x75, 0x10, 0x95, 0x02, 0x09, 0x30, 0x09, 0x31, 0x81, 0x02,
        0x85, 0x02, 0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x08,
        0x05, 0x09, 0x19, 0x01, 0x29, 0x08, 0x81, 0x02,
        0xC0,
    ];

    #[test]
    fn dinput_gamepad() {
        let ind = Indeling::lees(DINPUT);
        assert!(ind.is_gamepad());
        let mut pad = Gamepad::default();
        ind.verwerk(&[0b0000_0001, 0b1000_0000, 0x08, 0, 255, 128, 64], &mut pad);
        assert!(pad.knop(1) && pad.knop(16) && !pad.knop(2));
        assert_eq!(pad.hat, None, "8 is de nulstand");
        assert_eq!(pad.as_(0x30), -1.0);
        assert_eq!(pad.as_(0x31), 1.0);
        assert!(pad.as_(0x32).abs() < 0.01);
        assert!((pad.as_(0x35) + 0.5).abs() < 0.01);
        assert_eq!(pad.assen[3], None, "Rx zit niet in de descriptor");

        ind.verwerk(&[0, 0, 0x02, 128, 128, 128, 128], &mut pad);
        assert_eq!(pad.hat, Some(2));
        assert_eq!(pad.knoppen, 0);
    }

    #[test]
    fn report_ids_en_signed_assen() {
        let ind = Indeling::lees(MET_IDS);
        let mut pad = Gamepad::default();
        ind.verwerk(&[1, 0x01, 0x80, 0xFF, 0x7F], &mut pad);
        assert_eq!((pad.as_(0x30), pad.as_(0x31)), (-1.0, 1.0));
        // Ander report: de assen blijven staan
        ind.verwerk(&[2, 0b100], &mut pad);
        assert!(pad.knop(3));
        assert_eq!(pad.as_(0x30), -1.0);
        // Onbekend ID en een leeg report doen niets
        let voor = pad;
        ind.verwerk(&[3, 0xFF, 0xFF], &mut pad);
        ind.verwerk(&[], &mut pad);
        assert_eq!(pad, voor);
    }

    #[test]
    fn toetsenbord_is_geen_gamepad() {
        let toetsenbord = [
            0x05, 0x01, 0x09, 0x06, 0xA1, 0x01, 0x05, 0x07, 0x19, 0xE0, 0x29, 0xE7,
            0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x08, 0x81, 0x02, 0xC0,
        ];
        assert!(!Indeling::lees(&toetsenbord).is_gamepad());
    }

    #[test]
    fn afgekapte_descriptor_en_te_kort_report() {
        let ind = Indeling::lees(&DINPUT[..DINPUT.len() - 5]);
        let mut pad = Gamepad::default();
        ind.verwerk(&[0xFF], &mut pad);
        assert!(pad.knop(8) && !pad.knop(9));
    }

    #[test]
    fn bits_over_bytegrens() {
        assert_eq!(bits_uit(&[0xF0, 0x0F], 4, 8), Some(0xFF));
        assert_eq!(bits_uit(&[0xAB], 0, 8), Some(0xAB));
        assert_eq!(bits_uit(&[0xAB], 4, 8), None);
        assert_eq!(bits_uit(&[0xAB], 0, 0), None);
    }

    #[test]
    fn xinput_report() {
        let mut pad = Gamepad::default();
        // D-pad boven+rechts, select; Xbox-A (opdruk B) en RB; LT vol; LX vol links, LY vol omhoog, RX half rechts
        let mut r = [0u8; 20];
        r[1] = 0x14;
        r[2] = 0b0010_1001;
        r[3] = 0b0001_0010;
        r[4] = 255;
        r[6..8].copy_from_slice(&(-32768i16).to_le_bytes());
        r[8..10].copy_from_slice(&32767i16.to_le_bytes());
        r[10..12].copy_from_slice(&16384i16.to_le_bytes());
        xinput(&r, &mut pad);
        assert_eq!(pad.hat, Some(1));
        assert!(pad.knop(2) && pad.knop(8) && pad.knop(9) && pad.knop(11));
        assert!(!pad.knop(1) && !pad.knop(10));
        assert_eq!(pad.as_(0x30), -1.0);
        assert_eq!(pad.as_(0x31), -1.0, "omhoog is negatief, zoals HID");
        assert!((pad.as_(0x32) - 0.5).abs() < 0.01);
        assert_eq!(pad.as_(0x33), 1.0);

        // Ander soort bericht (bijv. LED-status) verandert niets
        let voor = pad;
        xinput(&[1, 3, 6], &mut pad);
        assert_eq!(pad, voor);
    }

    #[test]
    fn ingedrukt_met_namen() {
        let mut pad = Gamepad { knoppen: 0b1001_0000, hat: Some(1), ..Default::default() };
        assert_eq!(pad.ingedrukt(), "Y R d-pad ↗");
        pad = Gamepad { knoppen: 1 << 19, ..Default::default() };
        assert_eq!(pad.ingedrukt(), "knop20");
        assert_eq!(Gamepad::default().ingedrukt(), "niets");
    }

    #[test]
    fn knopnummers_tellen_vanaf_1() {
        let pad = Gamepad { knoppen: 1, ..Default::default() };
        assert!(pad.knop(1));
        assert!(!pad.knop(0));
        assert_eq!(pad.as_(0x2F), 0.0);
    }
}
