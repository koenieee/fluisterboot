# firmware/

Rust-firmware (ESP-IDF) voor de XIAO ESP32-S3 op het EE04. Pinnen, bedrading en de opbouw van de
modules: [README in de hoofdmap](../README.md) §1–§8; een overzicht van de threads staat in de
moduledoc van `src/main.rs`.

```bash
cp .env.example .env        # alleen voor --ota/--ble-ota: wachtwoord, adres, MAC
./build.sh                  # bouwen (container) + via USB flashen + monitor
./build.sh --ota            # via WiFi
./build.sh --ble-ota MAC    # via Bluetooth (standaard zit BLE erin; --geen-ble zonder)
./build.sh --test           # host-tests op de pc
./build.sh --help           # alle vlaggen
```

| Pad | Wat |
|---|---|
| `src/` | de modules; `src/web/` de webpagina en de handleiding op de ESP |
| `host-tests/` | bouwt de modules zonder ESP-IDF voor de pc (`#[path]` naar `src/`) |
| `build.sh` | bouwt in `docker.io/espressif/idf-rust:all_latest` (podman of docker), flasht met `espflash` |
| `sdkconfig.defaults`, `partitions.csv` | ESP-IDF-instellingen, twee OTA-slots van 4 MB |
| `sdkconfig.ble` | extra voor Bluetooth (NimBLE), standaard erbij; bouwt in `target-ble/` |

Instellingen en API: [`docs/INSTELLINGEN.md`](../docs/INSTELLINGEN.md),
[`docs/api/openapi.yaml`](../docs/api/openapi.yaml).
