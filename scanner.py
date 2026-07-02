import os
import hashlib
import threading
from pathlib import Path
from mutagen.flac import FLAC
from gi.repository import GLib

class Scanner:
    def __init__(self, db, cover_cache_dir):
        self.db = db
        self.cover_cache = cover_cache_dir
        os.makedirs(self.cover_cache, exist_ok=True)

    def scan_folder(self, folder_path, progress_callback):
        """Runs in a background thread"""
        flac_files = []
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                if file.lower().endswith('.flac'):
                    flac_files.append(os.path.join(root, file))

        GLib.idle_add(progress_callback, f"Found {len(flac_files)} FLAC files. Extracting metadata...")

        for i, flac_path in enumerate(flac_files):
            try:
                audio = FLAC(flac_path)
                title = audio.get('title', [Path(flac_path).stem])[0]
                artist = audio.get('artist', ['Unknown Artist'])[0]
                album = audio.get('album', ['Unknown Album'])[0]
                genre = audio.get('genre', ['Unknown'])[0]
                duration = audio.info.length
                
                raw_year = audio.get('date', ['0'])[0]
                year = int(raw_year[:4]) if raw_year else 0
                
                raw_track = audio.get('tracknumber', ['0'])[0]
                track_number = int(raw_track.split('/')[0]) if raw_track else 0

                cover_path = None
                if audio.pictures:
                    file_hash = hashlib.md5(flac_path.encode()).hexdigest()
                    cover_path = os.path.join(self.cover_cache, f"{file_hash}.jpg")
                    with open(cover_path, 'wb') as f:
                        f.write(audio.pictures[0].data)

                self.db.add_track(flac_path, title, artist, album, duration, year, genre, track_number, cover_path)

                if i % 10 == 0:
                    GLib.idle_add(progress_callback, f"Processing {i+1}/{len(flac_files)}...")
            except Exception as e:
                print(f"Error reading {flac_path}: {e}")

        GLib.idle_add(progress_callback, "Scan complete!")