#!/usr/bin/env bash
# Flacoff installer: builds the Rust/Tauri app and installs it for the current user.
set -euo pipefail

cd "$(dirname "$0")"

BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor"

need() { command -v "$1" >/dev/null 2>&1; }

if ! need cargo; then
    echo "Rust is required. Install it from https://rustup.rs and re-run this script." >&2
    exit 1
fi

missing=()
for pc in webkit2gtk-4.1 libsoup-3.0 javascriptcoregtk-4.1 alsa; do
    pkg-config --exists "$pc" 2>/dev/null || missing+=("$pc")
done
if ((${#missing[@]})); then
    echo "Missing system libraries: ${missing[*]}" >&2
    if need dnf; then
        echo "Install them with:" >&2
        echo "  sudo dnf install webkit2gtk4.1-devel libsoup3-devel javascriptcoregtk4.1-devel librsvg2-devel alsa-lib-devel" >&2
    elif need apt; then
        echo "Install them with:" >&2
        echo "  sudo apt install libwebkit2gtk-4.1-dev libsoup-3.0-dev libjavascriptcoregtk-4.1-dev librsvg2-dev libasound2-dev" >&2
    elif need pacman; then
        echo "Install them with:" >&2
        echo "  sudo pacman -S webkit2gtk-4.1 libsoup3 librsvg alsa-lib" >&2
    fi
    exit 1
fi

echo "Building Flacoff (release)…"
cargo build --release --manifest-path src-tauri/Cargo.toml --features tauri/custom-protocol

echo "Installing…"
mkdir -p "$BIN_DIR" "$DESKTOP_DIR"
# Replaces the old Python launcher script, if present.
install -m 755 src-tauri/target/release/flacoff "$BIN_DIR/flacoff"
for size in 32 128 256; do
    mkdir -p "$ICON_DIR/${size}x${size}/apps"
    install -m 644 "src-tauri/icons/${size}x${size}.png" "$ICON_DIR/${size}x${size}/apps/flacoff.png"
done
mkdir -p "$ICON_DIR/512x512/apps"
install -m 644 src-tauri/icons/icon.png "$ICON_DIR/512x512/apps/flacoff.png"
sed "s|^Exec=.*|Exec=$BIN_DIR/flacoff|" flacoff.desktop > "$DESKTOP_DIR/flacoff.desktop"

update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
gtk-update-icon-cache -q -t "$ICON_DIR" 2>/dev/null || true

echo "Flacoff installed. Launch it from your app menu or run 'flacoff'."
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) echo "Note: $BIN_DIR is not on your PATH." ;;
esac
