#!/usr/bin/env bash
# Flacoff uninstaller. Your library (database + cover cache) is kept unless you
# pass --purge.
set -euo pipefail

BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/dev.flacoff.app"
CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/dev.flacoff.app"

echo "Uninstalling Flacoff…"
rm -f "$BIN_DIR/flacoff" "$DESKTOP_DIR/flacoff.desktop"
for size in 32x32 128x128 256x256 512x512; do
    rm -f "$ICON_DIR/$size/apps/flacoff.png"
done
update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
gtk-update-icon-cache -q -t "$ICON_DIR" 2>/dev/null || true

if [[ "${1:-}" == "--purge" ]]; then
    echo "Removing library data ($DATA_DIR) and cover cache ($CACHE_DIR)…"
    rm -rf "$DATA_DIR" "$CACHE_DIR"
else
    echo "Kept your library and playlists in $DATA_DIR (run with --purge to delete them)."
fi
echo "Flacoff uninstalled."
