#!/bin/bash

# Flacoff Uninstaller
# This script removes the Flacoff music player and its files.

set -e

echo "Uninstalling Flacoff..."

# Define directories
APP_NAME="flacoff"
INSTALL_DIR="$HOME/.local/share/$APP_NAME"
DESKTOP_DIR="$HOME/.local/share/applications"
BIN_DIR="$HOME/.local/bin"
DESKTOP_FILE="$DESKTOP_DIR/${APP_NAME}.desktop"

# Remove installation directory
if [ -d "$INSTALL_DIR" ]; then
    echo "Removing $INSTALL_DIR..."
    rm -rf "$INSTALL_DIR"
fi

# Remove launcher script
if [ -f "$BIN_DIR/flacoff" ]; then
    echo "Removing launcher script..."
    rm -f "$BIN_DIR/flacoff"
fi

# Remove .desktop file
if [ -f "$DESKTOP_FILE" ]; then
    echo "Removing desktop entry..."
    rm -f "$DESKTOP_FILE"
fi

# Update desktop database
update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true

echo "Flacoff uninstalled successfully."