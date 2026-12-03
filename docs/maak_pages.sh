#!/bin/bash
# Bouwt de hele site (voor gh-pages) in UITMAP:
#   - alle docs als HTML, API (Redoc), bedienpagina als PWA, 3D-pagina met alle printbestanden (docs/maak_site.py)
#   - de 3D-viewers van stuurkop en bootkastje (3d/)
#   - code-docs: rustdoc van de modules die ook op de pc draaien (code/)
#   - de firmware: flstrboot.bin + manifest.json, voor "Nieuwste firmware van de site" op de bedienpagina
#
#   docs/maak_pages.sh UITMAP                    # alles; de firmware bouwt in de container (eerste keer lang)
#   docs/maak_pages.sh UITMAP --zonder-firmware
#   docs/maak_pages.sh UITMAP --firmware PAD.bin   # bestaande bin (CI: die uit de release)
#
# Vraagt uv, cargo (voor rustdoc) en podman/docker (firmware). Draai vanaf een schone checkout: de versie
# van de firmware komt uit `git describe`.
set -euo pipefail
cd "$(dirname "$0")/.."
[ $# -ge 1 ] || { sed -n 2,13p "$0"; exit 1; }
UIT=$(realpath -m "$1")
FIRMWARE=1; BIN=
case "${2:-}" in
  --zonder-firmware) FIRMWARE= ;;
  --firmware) BIN=$(realpath "$3") ;;
esac
# Links naar bestanden die geen pagina zijn: naar de repo (ssh-adres wordt https, zonder .git)
URL=$(git remote get-url origin 2>/dev/null | sed -E 's#^git@([^:]+):#https://\1/#; s#\.git$##' || true)
export FLSTR_REPO_URL=${FLSTR_REPO_URL:-$URL}

rm -rf "$UIT"; mkdir -p "$UIT"
uv run --no-project --quiet --with pyyaml --with markdown-it-py --with pillow python docs/maak_site.py "$UIT"

# 3D-viewers. boot.py schrijft ook print/ en step/ opnieuw (zelfde vormen, andere tijdstempels in de 3MF's):
# waren die schoon, dan zet ik ze terug.
(cd mechaniek/stuurkop && ../../py viewer_export.py "$UIT/3d/stuurkop")
SCHOON=$(git status --porcelain mechaniek/bootkastje/print mechaniek/bootkastje/step)
(cd mechaniek/bootkastje && ../../py boot.py "$UIT/3d/bootkastje" >/dev/null)
[ -z "$SCHOON" ] && git checkout -q -- mechaniek/bootkastje/print mechaniek/bootkastje/step
sed -i 's|<title>[^<]*</title>|<title>Fluisterboot – stuurkop</title>|' "$UIT/3d/stuurkop/viewer.html"
sed -i 's|<title>[^<]*</title>|<title>Fluisterboot – bootkastje</title>|' "$UIT/3d/bootkastje/viewer.html"

# Code-docs: de host-tests binden de src-modules in zonder ESP-IDF (ble.rs, net.rs en drivers staan er niet in)
(cd firmware/host-tests && cargo doc --no-deps --document-private-items --quiet)
cp -r firmware/host-tests/target/x86_64-unknown-linux-gnu/doc "$UIT/code"
echo '<meta http-equiv="refresh" content="0; url=flstrboot_pc_tests/index.html">' > "$UIT/code/index.html"

if [ -n "$FIRMWARE" ]; then
  if [ -z "$BIN" ]; then
    (cd firmware && ./build.sh -b)
    BIN=firmware/target-ble/xtensa-esp32s3-espidf/release/flstrboot.bin
  fi
  cp "$BIN" "$UIT/flstrboot.bin"
  VERSIE=$(git describe --tags --always --dirty)
  printf '{"versie": "%s", "bestand": "flstrboot.bin", "grootte": %d, "sha256": "%s"}\n' \
    "$VERSIE" "$(stat -c %s "$BIN")" "$(sha256sum "$BIN" | cut -d' ' -f1)" > "$UIT/manifest.json"
fi
touch "$UIT/.nojekyll"   # anders slaat GitHub Pages mappen met een _ over (rustdoc)
du -sh "$UIT"
