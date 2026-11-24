//! Stackmeting (BLE-proef, 23-11-2026): per taak hoeveel stack er op zijn krapst nog vrij was.
//! Eigen threads melden zich met [`meld`] aan het begin; taken van ESP-IDF zelf worden op naam
//! opgezocht. In `/api/status` als `stacks: { naam: vrij_min_bytes }`. Daarna kunnen de
//! `stack_size`'s omlaag met ~30 % marge (te klein = stack overflow = crash).
use std::sync::Mutex;

use esp_idf_svc::sys::{uxTaskGetStackHighWaterMark, xTaskGetCurrentTaskHandle, xTaskGetHandle, TaskHandle_t};

struct Taak(&'static str, TaskHandle_t);
// Een TaskHandle_t is een pointer naar de TCB; hij wordt alleen aan FreeRTOS teruggegeven
unsafe impl Send for Taak {}

static TAKEN: Mutex<Vec<Taak>> = Mutex::new(Vec::new());

/// Taken van ESP-IDF zelf (naam zoals FreeRTOS hem kent)
/// "main" = de besturingslus (CONFIG_ESP_MAIN_TASK_STACK_SIZE)
const IDF_TAKEN: [&str; 10] =
    ["main", "wifi", "tiT", "sys_evt", "nimble_host", "btController", "httpd", "mdns", "esp_timer", "ipc0"];

/// Afmelden bij drop: een gestopte thread laat geen handle naar een vrijgegeven taak achter
pub struct Aanmelding(&'static str);

impl Drop for Aanmelding {
    fn drop(&mut self) {
        if let Ok(mut t) = TAKEN.lock() {
            t.retain(|x| x.0 != self.0);
        }
    }
}

/// Als eerste regel in een thread: `let _stack = crate::stack::meld("naam");`
/// (bewaar de waarde: zodra hij weg is, telt de taak niet meer mee)
#[must_use]
pub fn meld(naam: &'static str) -> Aanmelding {
    let h = unsafe { xTaskGetCurrentTaskHandle() };
    let mut t = TAKEN.lock().unwrap();
    t.retain(|x| x.0 != naam);
    t.push(Taak(naam, h));
    Aanmelding(naam)
}

/// (naam, op zijn krapst vrij in bytes); op ESP-IDF telt de high-water mark in bytes
pub fn stand() -> Vec<(String, u32)> {
    let mut uit: Vec<(String, u32)> = TAKEN
        .lock()
        .unwrap()
        .iter()
        .map(|t| (t.0.to_string(), unsafe { uxTaskGetStackHighWaterMark(t.1) }))
        .collect();
    for naam in IDF_TAKEN {
        let c = std::ffi::CString::new(naam).unwrap_or_default();
        let h = unsafe { xTaskGetHandle(c.as_ptr()) };
        if !h.is_null() {
            uit.push((format!("idf:{naam}"), unsafe { uxTaskGetStackHighWaterMark(h) }));
        }
    }
    uit
}
