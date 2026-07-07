#!/bin/bash

# Flacoff Installer
# This script installs the Flacoff music player and its desktop entry.

set -e

echo "Installing Flacoff..."

# Define directories
APP_NAME="flacoff"
INSTALL_DIR="$HOME/.local/share/$APP_NAME"
DESKTOP_DIR="$HOME/.local/share/applications"
BIN_DIR="$HOME/.local/bin"
DESKTOP_FILE="$DESKTOP_DIR/${APP_NAME}.desktop"

# Create directories if they don't exist
mkdir -p "$INSTALL_DIR"
mkdir -p "$DESKTOP_DIR"
mkdir -p "$BIN_DIR"

# Copy source files to install directory
cp -r . "$INSTALL_DIR/"

# Create a launch script
cat > "$BIN_DIR/flacoff" << 'EOF'
#!/bin/bash
# Launcher for Flacoff
cd "$HOME/.local/share/flacoff"
python main.py "$@"
EOF

chmod +x "$BIN_DIR/flacoff"

# Install Python dependencies (user install)
echo "Installing Python dependencies..."
pip install --user PyGObject mutagen

# Create .desktop file with a generic icon name
cat > "$DESKTOP_FILE" << EOF
[Desktop Entry]
Name=Flacoff
Exec=flacoff
Icon=audio-x-generic
Type=Application
Categories=AudioVideo;Audio;Player;
Comment=Offline music player for FLAC files
Terminal=false
EOF

# Update desktop database
update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true

echo "Flacoff installed successfully!"
echo "You can now launch it from your applications menu or by running 'flacoff' in your terminal."