# Flacoff

**An offline-first music player for your FLAC library.**

No accounts, no streaming, no internet. Point Flacoff at your music folder and it builds a fast, browsable library with cover art, albums, playlists and a proper play queue.

Built with **Rust + Tauri 2**: a native Rust core (SQLite library, metadata scanner, audio engine) with an HTML/CSS interface.

## Features

- **Local playback** of FLAC files via a native Rust audio engine (rodio + Symphonia). Songs advance automatically.
- **Library scanning** in the background with live progress. Rescans only re-read changed files, remove deleted ones, and keep your playlists intact.
- **Robust metadata**: title, artist, album artist, album, track/disc number, year, genre. Odd tags never cause a file to be skipped.
- **Cover art** from embedded pictures or `cover.jpg` / `folder.jpg` next to the files, deduplicated in a cache.
- **Home** with recently added albums and quick picks, **Songs** (virtualized — smooth with tens of thousands of tracks), **Albums**, **Playlists**, and **search** across songs and albums.
- **Queue like the big streaming apps**: Play next, Add to queue, "Next from: <album>", click any queued item to jump to it, shuffle, repeat all / repeat one, and Previous that follows what you actually heard.
- **Album autoplay**: when an album ends, Flacoff continues with another album you haven't heard this session.
- **Playlists**: create, rename, delete, add from any song's menu, remove songs.
- **Media keys and desktop controls**: Flacoff registers as an MPRIS player, so keyboard and headset play/pause/next/previous keys work, and the song, cover and controls show in your desktop's media widget (GNOME top bar, KDE, lock screen). `playerctl -p flacoff …` works too.
- Volume, shuffle and repeat are remembered between sessions.

### Keyboard shortcuts

| Key | Action |
|---|---|
| `Space` | Play / pause |
| `Ctrl` + `→` / `←` | Next / previous track |
| `Ctrl` + `↑` / `↓` | Volume up / down |
| `Ctrl` + `K` or `/` | Search |
| `Alt` + `←` | Back |

## Requirements

- Rust (stable) — https://rustup.rs
- System libraries for Tauri and audio:
  - **Fedora**: `sudo dnf install webkit2gtk4.1-devel libsoup3-devel javascriptcoregtk4.1-devel librsvg2-devel alsa-lib-devel`
  - **Debian/Ubuntu**: `sudo apt install libwebkit2gtk-4.1-dev libsoup-3.0-dev libjavascriptcoregtk-4.1-dev librsvg2-dev libasound2-dev`
  - **Arch**: `sudo pacman -S webkit2gtk-4.1 libsoup3 librsvg alsa-lib`

## Install

```bash
git clone https://github.com/PrathameshBende/flacoff.git
cd flacoff
./install.sh
```

This builds a release binary and installs it to `~/.local/bin/flacoff` with a menu entry and icon.

## Uninstall

```bash
./uninstall.sh           # removes the app, keeps your library and playlists
./uninstall.sh --purge   # also deletes the library database and cover cache
```

## Development

```bash
cd src-tauri
cargo run                # debug build with the UI from ../ui
cargo test               # unit tests for the database, scanner and queue
```

Optionally install the Tauri CLI (`cargo install tauri-cli`) for `cargo tauri dev` and `cargo tauri build` (produces .deb / .rpm / AppImage bundles).

## Project layout

```
src-tauri/
  src/db.rs        SQLite schema and queries (tracks, albums, playlists, folders, settings)
  src/scanner.rs   folder walk, tag + cover extraction (lofty)
  src/queue.rs     play queue: context, up next, history, shuffle, repeat
  src/player.rs    audio thread (rodio) and playback controller
  src/media.rs     media keys / desktop now-playing controls (MPRIS via souvlaki)
  src/lib.rs       Tauri commands and events
ui/
  index.html, style.css, app.js   the interface (no build step)
```

## Where data lives

- Library database: `~/.local/share/dev.flacoff.app/library.db`
- Cover cache: `~/.cache/dev.flacoff.app/covers/`
