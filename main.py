import sys
import gi
import os
import sqlite3
import threading
from pathlib import Path

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
gi.require_version('Gst', '1.0')

from gi.repository import Gtk, Adw, Gst, Gio, Gdk, GLib, GdkPixbuf
from mutagen.flac import FLAC
import io

class FlacoffApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id='dev.flacoff.app',
                         flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.db_path = os.path.join(GLib.get_user_data_dir(), "flacoff", "flacoff.db")
        self.setup_database()

    def setup_database(self):
        """Initialize SQLite database for offline library caching"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tracks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_path TEXT UNIQUE,
                title TEXT,
                artist TEXT,
                album TEXT,
                duration REAL,
                year INTEGER,
                genre TEXT,
                track_number INTEGER,
                added_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS playlists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS playlist_tracks (
                playlist_id INTEGER,
                track_id INTEGER,
                position INTEGER,
                PRIMARY KEY (playlist_id, track_id),
                FOREIGN KEY (playlist_id) REFERENCES playlists(id),
                FOREIGN KEY (track_id) REFERENCES tracks(id)
            )
        ''')
        
        conn.commit()
        conn.close()

    def do_activate(self):
        win = self.props.active_window
        if not win:
            win = FlacoffWindow(application=self)
        win.present()

class FlacoffWindow(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.set_title("Flacoff")
        self.set_default_size(1200, 800)
        
        self.current_track = None
        self.tracks = []
        
        # Initialize GStreamer player
        self.player = Gst.ElementFactory.make("playbin", "player")
        if not self.player:
            print("Failed to create GStreamer playbin")
            
        self.build_ui()
        GLib.idle_add(self.scan_library)
        
    def build_ui(self):
        """Build the Spotify-style 3-pane layout"""
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_content(main_box)
        
        # === HEADER BAR (with window controls) ===
        header = Adw.HeaderBar()
        header.set_show_end_title_buttons(True)  # Shows minimize/maximize/close
        main_box.append(header)
        
        # === TOP SECTION (Sidebar + Main Content) ===
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.set_wide_handle(True)
        paned.set_position(250)
        main_box.append(paned)
        
        # --- SIDEBAR ---
        sidebar = self.create_sidebar()
        paned.set_start_child(sidebar)
        
        # --- MAIN CONTENT AREA ---
        self.main_content = self.create_main_content()
        paned.set_end_child(self.main_content)
        
        # === BOTTOM PLAYER BAR ===
        player_bar = self.create_player_bar()
        main_box.append(player_bar)

    def create_sidebar(self):
        """Create the left sidebar with navigation"""
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        sidebar.set_size_request(250, -1)
        sidebar.add_css_class("sidebar")
        
        # App Title
        title_label = Gtk.Label(label="Flacoff")
        title_label.add_css_class("title")
        title_label.set_halign(Gtk.Align.START)
        title_label.set_margin_start(16)
        title_label.set_margin_top(16)
        title_label.set_margin_bottom(16)
        sidebar.append(title_label)
        
        # Navigation List
        nav_list = Gtk.ListBox()
        nav_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        nav_list.add_css_class("navigation-sidebar")
        
        nav_items = ["Home", "Search", "Your Library", "Playlists"]
        for item in nav_items:
            row = Gtk.ListBoxRow()
            label = Gtk.Label(label=item)
            label.set_halign(Gtk.Align.START)
            label.set_margin_start(16)
            label.set_margin_top(8)
            label.set_margin_bottom(8)
            row.set_child(label)
            nav_list.append(row)
        
        sidebar.append(nav_list)
        
        # Add Folder Button
        add_folder_btn = Gtk.Button(label="Add Folder")
        add_folder_btn.set_margin_start(16)
        add_folder_btn.set_margin_end(16)
        add_folder_btn.set_margin_top(8)
        add_folder_btn.connect("clicked", self.on_add_folder)
        sidebar.append(add_folder_btn)
        
        # Spacer
        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        sidebar.append(spacer)
        
        return sidebar
    
    def create_main_content(self):
        """Create the main content area (center)"""
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_hexpand(True)
        scrolled.set_vexpand(True)
        
        self.content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.content_box.set_margin_start(24)
        self.content_box.set_margin_end(24)
        self.content_box.set_margin_top(24)
        self.content_box.set_margin_bottom(24)
        self.content_box.set_spacing(12)
        
        # Header
        self.header_label = Gtk.Label(label="Good evening")
        self.header_label.set_halign(Gtk.Align.START)
        self.header_label.add_css_class("title-1")
        self.content_box.append(self.header_label)
        
        # Loading label
        self.loading_label = Gtk.Label(label="Scanning for FLAC files...")
        self.loading_label.set_halign(Gtk.Align.CENTER)
        self.loading_label.set_valign(Gtk.Align.CENTER)
        self.loading_label.set_vexpand(True)
        self.loading_label.add_css_class("heading")
        self.content_box.append(self.loading_label)
        
        scrolled.set_child(self.content_box)
        return scrolled
    
    def create_player_bar(self):
        """Create the bottom player control bar"""
        player_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        player_bar.set_size_request(-1, 90)
        player_bar.add_css_class("toolbar")
        player_bar.set_spacing(12)
        player_bar.set_margin_start(12)
        player_bar.set_margin_end(12)
        
        # Left: Track Info
        track_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        track_info.set_hexpand(True)
        
        self.track_title_label = Gtk.Label(label="No track playing")
        self.track_title_label.set_halign(Gtk.Align.START)
        self.track_title_label.add_css_class("heading")
        track_info.append(self.track_title_label)
        
        self.track_artist_label = Gtk.Label(label="Select a track to play")
        self.track_artist_label.set_halign(Gtk.Align.START)
        self.track_artist_label.add_css_class("caption")
        track_info.append(self.track_artist_label)
        
        player_bar.append(track_info)
        
        # Center: Playback Controls
        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        controls.set_spacing(12)
        
        self.prev_btn = Gtk.Button.new_from_icon_name("media-skip-backward-symbolic")
        self.prev_btn.connect("clicked", self.on_prev)
        controls.append(self.prev_btn)
        
        self.play_btn = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
        self.play_btn.set_size_request(40, 40)
        self.play_btn.connect("clicked", self.on_play_pause)
        controls.append(self.play_btn)
        
        self.next_btn = Gtk.Button.new_from_icon_name("media-skip-forward-symbolic")
        self.next_btn.connect("clicked", self.on_next)
        controls.append(self.next_btn)
        
        player_bar.append(controls)
        
        # Right: Volume
        # Right: Volume
        volume_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        volume_box.set_hexpand(True)
        volume_box.set_halign(Gtk.Align.END)
        
        volume_icon = Gtk.Image.new_from_icon_name("audio-volume-high-symbolic")
        volume_box.append(volume_icon)
        
        self.volume_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.volume_scale.set_value(75)
        self.volume_scale.set_size_request(100, -1)
        self.volume_scale.connect("value-changed", self.on_volume_changed) # Add this line
        volume_box.append(self.volume_scale)
        
        player_bar.append(volume_box)
        
        return player_bar
    
    def on_add_folder(self, button):
        """Open folder chooser dialog"""
        dialog = Gtk.FileDialog()
        dialog.set_title("Select Music Folder")
        dialog.select_folder(parent=self, callback=self.on_folder_selected)
    
    def on_folder_selected(self, dialog, result):
        """Handle folder selection"""
        try:
            folder = dialog.select_folder_finish(result)
            if folder:
                path = folder.get_path()
                if path:
                    self.loading_label.set_label(f"Scanning {path}...")
                    threading.Thread(target=self.scan_folder, args=(path,), daemon=True).start()
        except Exception as e:
            print(f"Error selecting folder: {e}")
    
    def scan_library(self):
        """Initial library scan from database"""
        # For now, just show the welcome message
        return False
    
    def scan_folder(self, folder_path):
        """Scan a folder for FLAC files and extract metadata"""
        flac_files = []
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                if file.lower().endswith('.flac'):
                    flac_files.append(os.path.join(root, file))
        
        GLib.idle_add(self.loading_label.set_label, f"Found {len(flac_files)} FLAC files. Extracting metadata...")
        
        conn = sqlite3.connect(self.get_application().db_path)
        cursor = conn.cursor()
        
        for i, flac_path in enumerate(flac_files):
            try:
                audio = FLAC(flac_path)
                
                # Extract metadata safely
                title = audio.get('title', [Path(flac_path).stem])[0]
                artist = audio.get('artist', ['Unknown Artist'])[0]
                album = audio.get('album', ['Unknown Album'])[0]
                genre = audio.get('genre', ['Unknown'])[0]
                duration = audio.info.length
                
                # FIX: Handle full dates like "2014-09-09" or "2014"
                raw_year = audio.get('date', ['0'])[0]
                year = int(raw_year[:4]) if raw_year else 0
                
                # FIX: Handle track numbers like "1/12" or "01"
                raw_track = audio.get('tracknumber', ['0'])[0]
                track_number = int(raw_track.split('/')[0]) if raw_track else 0

                # Insert into database
                cursor.execute('''
                    INSERT OR REPLACE INTO tracks 
                    (file_path, title, artist, album, duration, year, genre, track_number)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (flac_path, title, artist, album, duration, 
                      year, genre, track_number))
                
                # Update UI progress
                if i % 10 == 0:
                    GLib.idle_add(self.loading_label.set_label, 
                                 f"Processing {i+1}/{len(flac_files)}...")
                
            except Exception as e:
                print(f"Error reading {flac_path}: {e}")
        
        conn.commit()
        conn.close()
        
        # Load and display tracks
        GLib.idle_add(self.load_tracks_from_db)
    
    def load_tracks_from_db(self):
        """Load tracks from database and display them"""
        conn = sqlite3.connect(self.get_application().db_path)
        cursor = conn.cursor()
        
        # FIX: Added file_path to the SELECT query
        cursor.execute('SELECT id, title, artist, album, duration, file_path FROM tracks ORDER BY artist, album, track_number')
        self.tracks = cursor.fetchall()
        conn.close()
        
        # Clear content
        while self.content_box.get_last_child():
            self.content_box.remove(self.content_box.get_last_child())
        
        # Header
        header = Gtk.Label(label=f"Your Library ({len(self.tracks)} tracks)")
        header.set_halign(Gtk.Align.START)
        header.add_css_class("title-1")
        self.content_box.append(header)
        
        if not self.tracks:
            label = Gtk.Label(label="No FLAC files found. Click 'Add Folder' to scan your music.")
            label.set_halign(Gtk.Align.CENTER)
            label.set_valign(Gtk.Align.CENTER)
            label.set_vexpand(True)
            label.add_css_class("heading")
            self.content_box.append(label)
            return
        
        # Create track list
        list_box = Gtk.ListBox()
        list_box.set_selection_mode(Gtk.SelectionMode.SINGLE)
        list_box.add_css_class("content-list")
        
        for track in self.tracks:
            track_id, title, artist, album, duration, file_path = track
            row = self.create_track_row(track_id, title, artist, album, duration, file_path)
            list_box.append(row)
        
        self.content_box.append(list_box)

    def create_track_row(self, track_id, title, artist, album, duration, file_path):
        """Create a track list row with a dedicated play button"""
        row = Gtk.ListBoxRow()
        
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        box.set_spacing(12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.set_margin_top(8)
        box.set_margin_bottom(8)
        
        # Title and artist
        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        text_box.set_hexpand(True)
        
        title_label = Gtk.Label(label=title)
        title_label.set_halign(Gtk.Align.START)
        text_box.append(title_label)
        
        artist_label = Gtk.Label(label=f"{artist} • {album}")
        artist_label.set_halign(Gtk.Align.START)
        artist_label.add_css_class("caption")
        text_box.append(artist_label)
        
        box.append(text_box)
        
        # Dedicated Play Button
        play_btn = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
        play_btn.set_valign(Gtk.Align.CENTER)
        play_btn.connect("clicked", self.on_play_track_clicked, file_path, title, artist)
        box.append(play_btn)
        
        # Duration
        duration_label = Gtk.Label(label=self.format_duration(duration))
        duration_label.add_css_class("caption")
        box.append(duration_label)
        
        row.set_child(box)
        return row
    
    def on_track_clicked(self, gesture, n_press, x, y, track_id, title, artist):
        """Handle track click"""
        self.on_track_activated(None, track_id, title, artist)
    
    def format_duration(self, seconds):
        """Format duration as MM:SS"""
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins}:{secs:02d}"
    
    def on_track_activated(self, row, track_id, title, artist):
        """Handle track selection"""
        self.current_track = track_id
        self.track_title_label.set_label(title)
        self.track_artist_label.set_label(artist)
        self.play_btn.set_icon_name("media-playback-pause-symbolic")
    
    def on_play_track_clicked(self, button, file_path, title, artist):
        """Play a specific track when its row button is clicked"""
        self.track_title_label.set_label(title)
        self.track_artist_label.set_label(artist)
        self.play_btn.set_icon_name("media-playback-pause-symbolic")
        
        # Set URI and play (GStreamer handles FLAC losslessly)
        uri = "file://" + file_path
        self.player.set_property("uri", uri)
        self.player.set_state(Gst.State.PLAYING)

    def on_play_pause(self, button):
        """Toggle play/pause from the bottom bar"""
        current_state = self.player.get_state(0).state
        
        if current_state == Gst.State.PLAYING:
            self.player.set_state(Gst.State.PAUSED)
            self.play_btn.set_icon_name("media-playback-start-symbolic")
        else:
            self.player.set_state(Gst.State.PLAYING)
            self.play_btn.set_icon_name("media-playback-pause-symbolic")
            
    def on_prev(self, button):
        # TODO: Implement previous track logic
        pass
        
    def on_next(self, button):
        # TODO: Implement next track logic
        pass
    def on_volume_changed(self, scale):
        """Update GStreamer volume when slider moves"""
        # GTK scale is 0-100, GStreamer expects 0.0 to 1.0 for normal volume
        volume = scale.get_value() / 100.0
        self.player.set_property("volume", volume)

if __name__ == "__main__":
    Gst.init(None)
    app = FlacoffApp()
    app.run(sys.argv)