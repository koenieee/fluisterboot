//! Wat de QR-code op het scherm toont: los van het scherm, zodat het ook op de pc
//! te testen is.

/// Wat de QR-code op het scherm toont
#[derive(Clone, PartialEq, Eq, Debug)]
pub enum Koppeling {
    /// Eigen access point zonder verbonden telefoon: scannen = verbinden
    Wifi { ssid: String, wachtwoord: String },
    /// Verbonden: scannen = de instellingen openen
    Url { url: String, naam: String },
}

impl Koppeling {
    pub fn qr_tekst(&self) -> String {
        match self {
            // Formaat van de ZXing-WiFi-QR; \ ; , : " moeten een backslash
            Koppeling::Wifi { ssid, wachtwoord } => {
                let esc = |t: &str| {
                    t.chars().fold(String::new(), |mut u, c| {
                        if "\\;,:\"".contains(c) {
                            u.push('\\');
                        }
                        u.push(c);
                        u
                    })
                };
                format!("WIFI:T:WPA;S:{};P:{};;", esc(ssid), esc(wachtwoord))
            }
            Koppeling::Url { url, .. } => url.clone(),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use qrcodegen::{QrCode, QrCodeEcc};

    #[test]
    fn wifi_qr_met_escapes() {
        let k = Koppeling::Wifi { ssid: "Boot;1".into(), wachtwoord: r#"a\b,c:d"e"#.into() };
        assert_eq!(k.qr_tekst(), r#"WIFI:T:WPA;S:Boot\;1;P:a\\b\,c\:d\"e;;"#);
    }

    #[test]
    fn url_qr_is_de_url() {
        let k = Koppeling::Url { url: "http://192.168.4.1/#instellingen".into(), naam: "x".into() };
        assert_eq!(k.qr_tekst(), "http://192.168.4.1/#instellingen");
    }

    /// Het scherm tekent de QR in 128 px met 2 modules rand; onder schaal 2 is
    /// hij met een telefoon niet meer te lezen
    #[test]
    fn langste_wachtwoord_past_op_het_scherm() {
        let k = Koppeling::Wifi { ssid: "Fluisterboot".into(), wachtwoord: ";".repeat(64) };
        let qr = QrCode::encode_text(&k.qr_tekst(), QrCodeEcc::Low).unwrap();
        assert!(128 / (qr.size() + 4) >= 2, "QR is {} modules", qr.size());
    }
}
