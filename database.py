import os
import sqlite3
import hashlib
from pathlib import Path
from mutagen.flac import FLAC
from gi.repository import GLib

class Database:
    def __init__(self):
        self.db_path = os.path.join(GLib.get_user_data_dir(), "flacoff", "flacoff.db")
        self.cover_cache = os.path.join(GLib.get_user_cache_dir(), "flacoff", "covers")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        os.makedirs(self.cover_cache, exist_ok=True)
        self.setup_database()

    def setup_database(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''CREATE TABLE IF NOT EXISTS tracks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, file_path TEXT UNIQUE, title TEXT, 
            artist TEXT, album TEXT, duration REAL, year INTEGER, genre TEXT, 
            track_number INTEGER, cover_path TEXT, added_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        conn.commit()
        conn.close()

    def get_all_tracks(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT id, title, artist, album, duration, file_path, cover_path FROM tracks ORDER BY artist, album, track_number')
        tracks = cursor.fetchall()
        conn.close()
        return tracks

    def get_recent_albums(self, limit=6):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT DISTINCT album, artist, cover_path FROM tracks ORDER BY added_date DESC LIMIT ?', (limit,))
        albums = cursor.fetchall()
        conn.close()
        return albums

    def scan_folder(self, folder_path, progress_callback):
        flac_files = []
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                if file.lower().endswith('.flac'):
                    flac_files.append(os.path.join(root, file))

        GLib.idle_add(progress_callback, f"Found {len(flac_files)} FLAC files...")
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for i, flac_path in enumerate(flac_files):
            try:
                audio = FLAC(flac_path)
                title = audio.get('title', [Path(flac_path).stem])[0]
                artist = audio.get('artist', ['Unknown Artist'])[0]
                album = audio.get('album', ['Unknown Album'])[0]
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

                cursor.execute('''INSERT OR REPLACE INTO tracks 
                    (file_path, title, artist, album, duration, year, track_number, cover_path)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', 
                    (flac_path, title, artist, album, duration, year, track_number, cover_path))
                
                if i % 10 == 0:
                    GLib.idle_add(progress_callback, f"Processing {i+1}/{len(flac_files)}...")
            except Exception as e:
                print(f"Error: {e}")
        
        conn.commit()
        conn.close()
        GLib.idle_add(progress_callback, "Scan complete!")