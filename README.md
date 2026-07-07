# Flacoff

**An offline-first music player for your FLAC library.**

Flacoff is a modern, desktop music player designed for audiophiles who want a beautiful, responsive app to browse and play their own music collection. No accounts, no streaming, no internet required — just your music, the way it was meant to be heard.

## Features

- **100% Offline Playback**: All local files, no internet required. Your music stays on your machine.
- **FLAC Audio Support**: High-fidelity playback using GStreamer, with full metadata support.
- **Beautiful GTK4 Interface**: A clean, modern three-pane layout:
  - Left sidebar for easy navigation
  - Center content area for browsing your library
  - Right panel showing what's currently playing and what's coming next
- **Automatic Library Scanning**: Point Flacoff at your music folder and it automatically extracts metadata and cover art.
- **Cover Art Display**: Automatically extracts and displays embedded album artwork.
- **Powerful Search**: Find anything in seconds — search by song title, artist, or album name.
- **Smart Queue & Now Playing**: View your current track, see what's coming next, and manage your playback queue on the fly.
- **Flexible Playback Controls**: Play, pause, skip, volume control, and seekbar with full keyboard support.
- **Multiple Library Views**:
  - **Home**: Overview with recently added albums
  - **Songs**: Full browsable and searchable track listing
  - **Albums**: Grid view of all your albums with quick access to tracklists
  - **Playlists**: Create, manage, and play custom playlists
- **Queue Manager**: Intelligent queue system that handles home randomized mode, album mode, and playlist mode automatically.
- **Playlist Management**: Create custom playlists, add/remove tracks, and organize your music.
- **SQLite-Powered**: Fast and lightweight library backed by SQLite for instant queries.

## Why Flacoff?

In a world of always-online streaming services, **Flacoff dares to ask: what if your music player worked without the internet?**

No subscription fees. No buffering. No DRM. No privacy concerns. Just your music, beautifully organized and instantly accessible.

## Requirements

- Python 3.x
- GTK 4.0+
- Libadwaita 1.0+
- GStreamer 1.0+
- Python packages:
  - `PyGObject`
  - `mutagen`

## Installation

```bash
cd Flaccoff
bash install.sh
```

This will install the application, its desktop entry, and required dependencies.

## Uninstallation

```bash
cd Flaccoff
bash uninstall.sh
```

This removes the application and its associated files.

## Manual Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/PrathameshBende/flacoff.git
   cd flacoff
   ```

2. Install dependencies:
   ```bash
   pip install PyGObject mutagen
   ```

3. Run the application:
   ```bash
   python Flacoff.py
   ```

## Usage

1. Click "Add Folder" in the sidebar to import your music collection
2. Browse your library using the sidebar navigation
3. Use the playback controls at the bottom to control playback
4. Create playlists and manage your music collection