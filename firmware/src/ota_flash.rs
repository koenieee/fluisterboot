//! Firmware in het volgende app-slot schrijven, voor OTA via WiFi (`net.rs`) en via
//! Bluetooth (`ble.rs`).

use std::time::Duration;

/// Schrijft het image rechtstreeks in het volgende app-slot. Niet via `esp_ota_begin`: die
/// wist ofwel alles in één keer (met maar 1 tick vrij per 20 ms: de besturingslus kreeg 2 s
/// geen beurt, task-watchdog, reden 6), ofwel per sector midden in de stroom (interrupt-
/// watchdog, reden 5, met twee vensters onderweg). Daarom zelf wissen per
/// 64 KB met 20 ms rust ertussen. `esp_ota_set_boot_partition` controleert het image.
pub struct Flash {
    slot: *const esp_idf_svc::sys::esp_partition_t,
}

/// Wisblok; daartussen krijgt de rest (besturingslus) de tijd
const WISBLOK: usize = 64 * 1024;

impl Flash {
    pub fn begin(grootte: u32) -> anyhow::Result<Self> {
        use esp_idf_svc::sys::*;
        // Een image dat nog op goedkeuring wacht (eerste 30 s) niet overschrijven:
        // dan klopt de rollback niet meer
        let mut stand: esp_ota_img_states_t = 0;
        let lopend = unsafe { esp_ota_get_running_partition() };
        if unsafe { esp_ota_get_state_partition(lopend, &mut stand) } == 0
            && (stand == esp_ota_img_states_t_ESP_OTA_IMG_PENDING_VERIFY
                || stand == esp_ota_img_states_t_ESP_OTA_IMG_NEW)
        {
            anyhow::bail!("de huidige firmware is nog niet goedgekeurd (eerste 30 s na de start)");
        }
        let slot = unsafe { esp_ota_get_next_update_partition(core::ptr::null()) };
        anyhow::ensure!(!slot.is_null(), "geen OTA-slot");
        let maat = unsafe { (*slot).size } as usize;
        anyhow::ensure!(grootte as usize <= maat, "image groter dan het slot");
        let tot = (grootte as usize).div_ceil(WISBLOK) * WISBLOK;
        for van in (0..tot.min(maat)).step_by(WISBLOK) {
            esp!(unsafe { esp_partition_erase_range(slot, van, WISBLOK.min(maat - van)) })?;
            std::thread::sleep(Duration::from_millis(20));
        }
        Ok(Self { slot })
    }

    pub fn schrijf(&mut self, offset: u32, d: &[u8]) -> anyhow::Result<()> {
        use esp_idf_svc::sys::*;
        esp!(unsafe { esp_partition_write(self.slot, offset as usize, d.as_ptr().cast(), d.len()) })?;
        Ok(())
    }

    /// Image controleren en als volgende opstart zetten
    pub fn af(self) -> anyhow::Result<()> {
        esp_idf_svc::sys::esp!(unsafe { esp_idf_svc::sys::esp_ota_set_boot_partition(self.slot) })?;
        Ok(())
    }
}
