#!/bin/bash
# Bouwt de firmware in de espressif/idf-rust-container en flasht via USB of OTA.
#
#   ./build.sh                 bouwen en via USB flashen + monitor
#   ./build.sh --build-only    alleen bouwen (ELF + .bin voor OTA)
#   ./build.sh --ota [host]    bouwen en via WiFi uploaden
#   ./build.sh --ble-ota [MAC] bouwen en via Bluetooth flashen (tools/ble_ota.py; pc eerst gekoppeld;
#                              MAC of FLSTR_BLE_MAC in .env, zie bluetoothctl devices)
#   ./build.sh --monitor       alleen seriële monitor
#
#   Standaard: USB-host aan, Waveshares 2,66" zwart-witscherm en Bluetooth
#   (features usb-host zw266 ble; sdkconfig.ble erbij, eigen map target-ble/).
#   ./build.sh --geen-ble      zonder Bluetooth (map target/)
#   ./build.sh --rollback-proef  keurt zichzelf niet goed: test of hij na 3 starts teruggaat
#   ./build.sh --geen-usb-host USB-C blijft seriële poort
#   ./build.sh --zwartwit      Seeeds 2,9" zwart-witscherm i.p.v. het 2,66" (feature zwartwit)
#   ./build.sh --vierkleur     Seeeds vierkleurenscherm i.p.v. het 2,66" (geen schermfeature)
#   ./build.sh --ledtest       10 s alles vol wit, dan lopend lichtje 2 s per led (feature ledtest)
#   ./build.sh --test          unit tests op de pc (host-tests/, geen container)
#
# Instellingen uit .env (zie .env.example).

set -e
cd "$(dirname "$0")"

IMAGE=docker.io/espressif/idf-rust:all_latest
TARGET=target

MODE=usb
USB_HOST=usb-host
SCHERM=zw266
BLE=ble
[ -f .env ] && set -a && . ./.env && set +a
HOST="${FLSTR_HOST:-flstrboot.local}"

while [ $# -gt 0 ]; do
  case $1 in
    -b|--build-only) MODE=build ;;
    --ble-ota) MODE=ble-ota; if [ -n "$2" ] && [[ $2 != -* ]]; then FLSTR_BLE_MAC=$2; shift; fi ;;
    --ota) MODE=ota; if [ -n "$2" ] && [[ $2 != -* ]]; then HOST=$2; shift; fi ;;
    --monitor) MODE=monitor ;;
    --geen-usb-host) USB_HOST="" ;;
    --zwartwit) SCHERM=zwartwit ;;
    --vierkleur) SCHERM="" ;;
    --ledtest) LEDTEST=ledtest ;;
    --geen-ble) BLE="" ;;
    --rollback-proef) PROEF=rollback-proef ;;
    --test) cd host-tests; exec cargo test ;;   # staat al in firmware/ (cd bovenaan)
    -h|--help) sed -n 2,20p "$0"; exit 0 ;;
    *) echo "Onbekende optie: $1"; exit 1 ;;
  esac
  shift
done

# NimBLE vraagt een andere sdkconfig: eigen target-map, dan bouwt de variant zonder BLE niet steeds opnieuw
if [ -n "$BLE" ]; then
  TARGET=target-ble
  export ESP_IDF_SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ble"
fi
[ "$MODE" = ble-ota ] && [ -z "$BLE" ] && { echo "❌ --ble-ota gaat niet met --geen-ble"; exit 1; }
[ "$MODE" = ble-ota ] && [ -z "${FLSTR_BLE_MAC:-}" ] && { echo "❌ MAC-adres nodig: --ble-ota AA:BB:.. of FLSTR_BLE_MAC in .env (bluetoothctl devices)"; exit 1; }

FEATURES="$(echo $USB_HOST $SCHERM $LEDTEST $BLE $PROEF)"
ELF=$TARGET/xtensa-esp32s3-espidf/release/flstrboot
BIN=$ELF.bin

if command -v podman >/dev/null 2>&1; then CONTAINER=podman; VOL_OPT=":Z"
elif command -v docker >/dev/null 2>&1; then CONTAINER=docker; VOL_OPT=""
else echo "❌ podman of docker nodig"; exit 1; fi

find_port() {
  for p in /dev/ttyACM0 /dev/ttyACM1 /dev/ttyUSB0; do
    [ -e "$p" ] && { echo "$p"; return; }
  done
}

# Voert een commando uit in de container, met de esp-toolchain geladen
in_container() {
  local extra=()
  [ -n "$PORT" ] && extra=(--device="$PORT:$PORT")
  $CONTAINER run --rm --user root --privileged "${extra[@]}" \
    -e FIRMWARE_VERSION -e ESP_IDF_SDKCONFIG_DEFAULTS \
    -v "$(pwd):/project$VOL_OPT" -w /project "$IMAGE" \
    bash -c "set -e
      export RUSTUP_HOME=/home/esp/.rustup CARGO_HOME=/home/esp/.cargo RUSTUP_TOOLCHAIN=esp
      source /home/esp/export-esp.sh
      $1"
}

if [ "$MODE" = monitor ]; then
  PORT=$(find_port); [ -z "$PORT" ] && { echo "❌ Geen seriële poort"; exit 1; }
  exec espflash monitor --port "$PORT"
fi

export FIRMWARE_VERSION="$(git describe --tags --always --dirty 2>/dev/null || echo dev)"
echo "🔨 Bouwen flstrboot $FIRMWARE_VERSION ($CONTAINER)"
in_container "cargo build --release --target-dir $TARGET ${FEATURES:+--features \"${FEATURES# }\"}
  espflash save-image --chip esp32s3 --flash-size 16mb --partition-table partitions.csv $ELF $BIN
  chown -R $(id -u):$(id -g) $TARGET .embuild 2>/dev/null || true"
echo "📦 $ELF"
echo "📦 $BIN (OTA)"

case $MODE in
  build) ;;
  usb)
    PORT=$(find_port)
    [ -z "$PORT" ] && { echo "❌ Geen seriële poort. Als de USB-host draait: KEY0 vasthouden bij opstarten, of BOOT + RESET"; exit 1; }
    echo "⚡ Flashen via $PORT"
    # espflash staat op de host; dat voorkomt device-doorgifte naar de container
    # Bootloader van ESP-IDF meegeven (kent rollback); die van espflash zelf niet. De app doet de
    # rollback ook zelf (net::proef_rollback), dus met beide bootloaders gaat het goed (docs/BLUETOOTH.md)
    espflash flash --port "$PORT" --bootloader "$TARGET/xtensa-esp32s3-espidf/release/bootloader.bin" \
      --partition-table partitions.csv --monitor "$ELF"
    ;;
  ble-ota)
    echo "🔵 OTA via Bluetooth"
    uv run --with bleak ../tools/ble_ota.py "$BIN" "$FLSTR_BLE_MAC"
    ;;
  ota)
    echo "📡 OTA naar http://$HOST/ota/upload"
    curl --fail-with-body -H "X-Password: ${FLSTR_OTA_PASSWORD:-}" \
      --data-binary @"$BIN" "http://$HOST/ota/upload"
    ;;
esac
