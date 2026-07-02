# Flacoff

A modern, Spotify-inspired music player for FLAC files built with GTK4 and Libadwaita.

## Features

- **Play FLAC files**: Full FLAC audio playback support via GStreamer
- **Cover Art Display**: Automatically extracts and displays album cover art
- **Beautiful GTK4 UI**: Modern interface inspired by Spotify with three-pane layout
  - Left sidebar for navigation
  - Center content area with multiple views
  - Right panel showing now playing information
- **Library Management**: Scan folders to automatically import your music collection
- **Search**: Search across songs, artists, and albums
- **Playback Controls**: Play, pause, skip tracks, volume control, and seekbar
- **Now Playing View**: Large cover art and track info in the right panel
- **Multiple Views**:
  - **Home**: Recently added albums with cover grid
  - **Songs**: Complete track listing with inline cover art
  - **Albums**: Browse all albums in a grid layout
  - **Playlists**: Create, manage, and play custom playlists
- **Playlist Management**: Create and delete playlists with custom names
- **Tracks Database**: SQLite backend for fast library queries

## Requirements

- Python 3.x
- GTK 4.0+
- Libadwaita 1.0+
- GStreamer 1.0+
- Python packages:
  - `PyGObject`
  - `mutagen`

## Installation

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
   python main.py
   ```

## Usage

1. Click "Add Folder" in the sidebar to import your music collection
2. Browse your library using the sidebar navigation
3. Use the playback controls at the bottom to control playback
4. Create playlists and manage your music collection
