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
        
    def setup_database(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''CREATE TABLE IF NOT EXISTS tracks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, file_path TEXT UNIQUE, title TEXT, 
            artist TEXT, album TEXT, duration REAL, year INTEGER, genre TEXT, 
            track_number INTEGER, cover_path TEXT, added_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        
        # Add playlists table
        cursor.execute('''CREATE TABLE IF NOT EXISTS playlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            name TEXT UNIQUE, 
            created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        
        # Add playlist_tracks junction table
        cursor.execute('''CREATE TABLE IF NOT EXISTS playlist_tracks (
            playlist_id INTEGER,
            track_id INTEGER,
            position INTEGER,
            PRIMARY KEY (playlist_id, track_id),
            FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE CASCADE,
            FOREIGN KEY (track_id) REFERENCES tracks(id) ON DELETE CASCADE)''')
        
        conn.commit()
        conn.close()

    def get_all_albums(self):
        """Get all unique albums"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''SELECT DISTINCT album, artist, cover_path, year, genre 
                        FROM tracks 
                        WHERE album != 'Unknown Album'
                        ORDER BY album''')
        albums = cursor.fetchall()
        conn.close()
        return albums

    def get_album_tracks(self, album_name):
        """Get all tracks from a specific album"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''SELECT id, title, artist, album, duration, file_path, cover_path 
                        FROM tracks 
                        WHERE album = ? 
                        ORDER BY track_number''', (album_name,))
        tracks = cursor.fetchall()
        conn.close()
        return tracks

    # Playlist methods
    def create_playlist(self, name):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        try:
            cursor.execute('INSERT INTO playlists (name) VALUES (?)', (name,))
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()

    def delete_playlist(self, playlist_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM playlists WHERE id = ?', (playlist_id,))
        cursor.execute('DELETE FROM playlist_tracks WHERE playlist_id = ?', (playlist_id,))
        conn.commit()
        conn.close()

    def get_all_playlists(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT id, name, created_date FROM playlists ORDER BY name')
        playlists = cursor.fetchall()
        conn.close()
        return playlists

    def add_track_to_playlist(self, playlist_id, track_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id, position)
                        SELECT ?, ?, COALESCE(MAX(position), 0) + 1 FROM playlist_tracks WHERE playlist_id = ?''',
                    (playlist_id, track_id, playlist_id))
        conn.commit()
        conn.close()

    def remove_track_from_playlist(self, playlist_id, track_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM playlist_tracks WHERE playlist_id = ? AND track_id = ?',
                    (playlist_id, track_id))
        conn.commit()
        conn.close()

    def get_playlist_tracks(self, playlist_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''SELECT t.id, t.title, t.artist, t.album, t.duration, t.file_path, t.cover_path
                        FROM tracks t
                        JOIN playlist_tracks pt ON t.id = pt.track_id
                        WHERE pt.playlist_id = ?
                        ORDER BY pt.position''', (playlist_id,))
        tracks = cursor.fetchall()
        conn.close()
        return tracks

    def get_playlist_cover(self, playlist_id):
        """Get cover from first track in playlist"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''SELECT t.cover_path FROM tracks t
                        JOIN playlist_tracks pt ON t.id = pt.track_id
                        WHERE pt.playlist_id = ? LIMIT 1''', (playlist_id,))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else None