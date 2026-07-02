import sys
import gi
import os
import sqlite3
import threading
from pathlib import Path

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
gi.require_version('Gst', '1.0')
gi.require_version('GdkPixbuf', '2.0')

from gi.repository import Gtk, Adw, Gst, Gio, GLib, Gdk, GdkPixbuf
from mutagen.flac import FLAC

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
                cover_path TEXT,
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
        
        self.current_track_index = -1
        self.is_playing = False
        self.is_interacting = False
        self.seek_timeout_id = None
        self.tracks = []
        # Create cover art cache directory
        self.cover_cache = os.path.join(GLib.get_user_cache_dir(), "flacoff", "covers")
        os.makedirs(self.cover_cache, exist_ok=True)
        # Initialize GStreamer player
        self.player = Gst.ElementFactory.make("playbin", "player")
        if not self.player:
            print("Failed to create GStreamer playbin")
            
        self.build_ui()

        # Load custom CSS
        css_provider = Gtk.CssProvider()
        css_provider.load_from_path(os.path.join(os.path.dirname(__file__), "style.css"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        
        GLib.idle_add(self.scan_library)
        
    def build_ui(self):
        """Build the Spotify-style 3-pane layout"""
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_content(main_box)
        
        # === HEADER BAR ===
        header = Adw.HeaderBar()
        header.set_show_end_title_buttons(True)
        main_box.append(header)
        
        # === TOP SECTION (Sidebar + Main Content) ===
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.set_wide_handle(True)
        paned.set_position(250)
        main_box.append(paned)
        
        sidebar = self.create_sidebar()
        paned.set_start_child(sidebar)
        
        self.main_content = self.create_main_content()
        paned.set_end_child(self.main_content)
        
        # === BOTTOM PLAYER BAR ===
        player_bar = self.create_player_bar()
        main_box.append(player_bar)

    def create_sidebar(self):
        """Create the left sidebar with navigation"""
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        sidebar.set_size_request(250, -1)
        
        title_label = Gtk.Label(label="Flacoff")
        title_label.set_halign(Gtk.Align.START)
        title_label.set_margin_start(16)
        title_label.set_margin_top(16)
        title_label.set_margin_bottom(16)
        title_label.add_css_class("title-2")
        sidebar.append(title_label)
        
        nav_list = Gtk.ListBox()
        nav_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        nav_list.add_css_class("navigation-sidebar")
        
        nav_items = [("Home", self.on_nav_home), 
                     ("Search", self.on_nav_search), 
                     ("Your Library", self.on_nav_library), 
                     ("Playlists", self.on_nav_playlists)]
        
        for item_name, callback in nav_items:
            row = Gtk.ListBoxRow()
            label = Gtk.Label(label=item_name)
            label.set_halign(Gtk.Align.START)
            label.set_margin_start(16)
            label.set_margin_top(8)
            label.set_margin_bottom(8)
            row.set_child(label)
            row.connect("activate", callback)  # Add click handler
            nav_list.append(row)
            
        sidebar.append(nav_list)
        
        add_folder_btn = Gtk.Button(label="Add Folder")
        add_folder_btn.set_margin_start(16)
        add_folder_btn.set_margin_end(16)
        add_folder_btn.set_margin_top(12)
        add_folder_btn.connect("clicked", self.on_add_folder)
        sidebar.append(add_folder_btn)
        
        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        sidebar.append(spacer)
        
        return sidebar
    def on_nav_home(self, row):
        self.header_label.set_label("Good evening")
        self.load_tracks_from_db()
        
    def on_nav_search(self, row):
        self.header_label.set_label("Search")
        # TODO: Implement search functionality
        
    def on_nav_library(self, row):
        self.header_label.set_label("Your Library")
        self.load_tracks_from_db()
        
    def on_nav_playlists(self, row):
        self.header_label.set_label("Playlists")
        # TODO: Implement playlists view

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
        
        self.header_label = Gtk.Label(label="Good evening")
        self.header_label.set_halign(Gtk.Align.START)
        self.header_label.add_css_class("title-1")
        self.content_box.append(self.header_label)
        
        self.loading_label = Gtk.Label(label="Scanning for FLAC files...")
        self.loading_label.set_halign(Gtk.Align.CENTER)
        self.loading_label.set_valign(Gtk.Align.CENTER)
        self.loading_label.set_vexpand(True)
        self.loading_label.add_css_class("heading")
        self.content_box.append(self.loading_label)
        
        scrolled.set_child(self.content_box)
        return scrolled
       
    def create_player_bar(self):
        player_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        player_bar.set_size_request(-1, 90)
        player_bar.set_vexpand(False)
        player_bar.add_css_class("toolbar")
        player_bar.set_spacing(12)
        player_bar.set_margin_start(12)
        player_bar.set_margin_end(12)

        # --- Far Left: Cover Art ---
        cover_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        cover_frame.set_size_request(120, 120)
        cover_frame.set_hexpand(False)
        cover_frame.set_vexpand(False)
        cover_frame.set_margin_end(16)
        
        self.cover_image = Gtk.Image()
        self.cover_image.set_size_request(120, 120)
        self.cover_image.set_pixel_size(120)  # for icon fallback
        cover_frame.set_size_request(120, 120)
        cover_frame.set_halign(Gtk.Align.START)
        cover_frame.set_valign(Gtk.Align.CENTER)

        cover_frame.append(self.cover_image)
        player_bar.append(cover_frame)
        # --- Left: Track Info ---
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

        # --- Center: Controls & Progress ---
        center_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        center_box.set_hexpand(True)

        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        controls.set_halign(Gtk.Align.CENTER)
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

        center_box.append(controls)

        # Progress Bar
        progress_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        progress_box.set_spacing(8)

        self.time_label_start = Gtk.Label(label="0:00")
        self.time_label_start.add_css_class("caption")
        progress_box.append(self.time_label_start)

        self.progress_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.progress_scale.set_hexpand(True)
        self.progress_scale.set_draw_value(False)
        self.progress_scale.connect("value-changed", self.on_progress_changed)
        progress_box.append(self.progress_scale)

        self.time_label_end = Gtk.Label(label="0:00")
        self.time_label_end.add_css_class("caption")
        progress_box.append(self.time_label_end)

        center_box.append(progress_box)
        player_bar.append(center_box)

        # --- Right: Volume ---
        volume_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        volume_box.set_hexpand(True)
        volume_box.set_halign(Gtk.Align.END)

        volume_icon = Gtk.Image.new_from_icon_name("audio-volume-high-symbolic")
        volume_box.append(volume_icon)

        self.volume_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.volume_scale.set_value(75)
        self.volume_scale.set_size_request(100, -1)
        self.volume_scale.connect("value-changed", self.on_volume_changed)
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
            if "Dismissed by user" not in str(e):
                print(f"Error selecting folder: {e}")
    
    def scan_library(self):
        """Initial library scan from database"""
        self.load_tracks_from_db()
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
                
                title = audio.get('title', [Path(flac_path).stem])[0]
                artist = audio.get('artist', ['Unknown Artist'])[0]
                album = audio.get('album', ['Unknown Album'])[0]
                genre = audio.get('genre', ['Unknown'])[0]
                duration = audio.info.length
                
                raw_year = audio.get('date', ['0'])[0]
                year = int(raw_year[:4]) if raw_year else 0
                
                raw_track = audio.get('tracknumber', ['0'])[0]
                track_number = int(raw_track.split('/')[0]) if raw_track else 0

                # --- Extract Cover Art ---
                cover_path = None
                if audio.pictures:
                    import hashlib
                    file_hash = hashlib.md5(flac_path.encode()).hexdigest()
                    cover_path = os.path.join(self.cover_cache, f"{file_hash}.jpg")
                    
                    with open(cover_path, 'wb') as f:
                        f.write(audio.pictures[0].data)

                cursor.execute('''
                    INSERT OR REPLACE INTO tracks 
                    (file_path, title, artist, album, duration, year, genre, track_number, cover_path)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (flac_path, title, artist, album, duration, 
                      year, genre, track_number, cover_path))
                
                if i % 10 == 0:
                    GLib.idle_add(self.loading_label.set_label, 
                                 f"Processing {i+1}/{len(flac_files)}...")
                
            except Exception as e:
                print(f"Error reading {flac_path}: {e}")
        
        conn.commit()
        conn.close()
        
        GLib.idle_add(self.load_tracks_from_db)
    
    def load_tracks_from_db(self):
        """Load tracks from database and display them"""
        conn = sqlite3.connect(self.get_application().db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, title, artist, album, duration, file_path, cover_path FROM tracks ORDER BY artist, album, track_number')
        self.tracks = cursor.fetchall()
        conn.close()
        
        while self.content_box.get_last_child():
            self.content_box.remove(self.content_box.get_last_child())
        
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
        
        list_box = Gtk.ListBox()
        list_box.set_selection_mode(Gtk.SelectionMode.SINGLE)
        list_box.add_css_class("content-list")
        
        for track in self.tracks:
            track_id, title, artist, album, duration, file_path, cover_path = track
            row = self.create_track_row(track_id, title, artist, album, duration, file_path)
            list_box.append(row)
        
        self.content_box.append(list_box)

    def load_cover_art(self, cover_path):
        SIZE = 120
        if cover_path and os.path.exists(cover_path):
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    cover_path, SIZE, SIZE, preserve_aspect_ratio=False
                )
                self.cover_image.set_from_pixbuf(pixbuf)
            except Exception as e:
                print(f"Error loading cover: {e}")
                self.cover_image.set_from_icon_name("audio-x-generic-symbolic")
        else:
            self.cover_image.set_from_icon_name("audio-x-generic-symbolic")

    def create_track_row(self, track_id, title, artist, album, duration, file_path):
        """Create a track list row with a dedicated play button"""
        row = Gtk.ListBoxRow()
        
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        box.set_spacing(12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.set_margin_top(8)
        box.set_margin_bottom(8)
        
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
        
        play_btn = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
        play_btn.set_valign(Gtk.Align.CENTER)
        play_btn.connect("clicked", self.on_play_track_clicked, file_path, title, artist)
        box.append(play_btn)
        
        duration_label = Gtk.Label(label=self.format_duration(duration))
        duration_label.add_css_class("caption")
        box.append(duration_label)
        
        row.set_child(box)
        return row
    
    def format_duration(self, seconds):
        """Format duration as MM:SS"""
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins}:{secs:02d}"
    
    def on_play_track_clicked(self, button, file_path, title, artist):
        for i, track in enumerate(self.tracks):
            if track[5] == file_path:
                self.current_track_index = i
                break
                
        track = self.tracks[self.current_track_index]
        track_id, title, artist, album, duration, file_path, cover_path = track
        
        self.track_title_label.set_label(title)
        self.track_artist_label.set_label(artist)
        self.play_btn.set_icon_name("media-playback-pause-symbolic")
        self.is_playing = True
        
        self.load_cover_art(cover_path)
        
        uri = "file://" + file_path
        
        # FIX: Reset player state before loading new track
        self.player.set_state(Gst.State.NULL)
        self.player.set_property("uri", uri)
        self.player.set_state(Gst.State.PLAYING)
        
        if not hasattr(self, 'progress_timeout_id'):
            self.progress_timeout_id = GLib.timeout_add(500, self.update_progress)

    def on_play_pause(self, button):
        if self.is_playing:
            self.player.set_state(Gst.State.PAUSED)
            self.play_btn.set_icon_name("media-playback-start-symbolic")
            self.is_playing = False
        else:
            self.player.set_state(Gst.State.PLAYING)
            self.play_btn.set_icon_name("media-playback-pause-symbolic")
            self.is_playing = True

    def on_volume_changed(self, scale):
        """Update GStreamer volume when slider moves"""
        volume = scale.get_value() / 100.0
        self.player.set_property("volume", volume)

    def update_progress(self):
        """Poll GStreamer for current position and duration"""
        if not self.is_playing or self.is_interacting:
            return True
            
        success_pos, position = self.player.query_position(Gst.Format.TIME)
        success_dur, duration = self.player.query_duration(Gst.Format.TIME)
        
        if success_pos and success_dur and duration > 0:
            self.time_label_start.set_label(self.format_time(position))
            self.time_label_end.set_label(self.format_time(duration))
            
            self.progress_scale.handler_block_by_func(self.on_progress_changed)
            self.progress_scale.set_range(0, duration / Gst.SECOND)
            self.progress_scale.set_value(position / Gst.SECOND)
            self.progress_scale.handler_unblock_by_func(self.on_progress_changed)
            
        return True

    def format_time(self, ns):
        """Format nanoseconds to M:SS"""
        seconds = int(ns / Gst.SECOND)
        mins = seconds // 60
        secs = seconds % 60
        return f"{mins}:{secs:02d}"

    def on_progress_changed(self, scale):
        """Handle progress bar movement with a 200ms debounce"""
        self.is_interacting = True
        
        val = scale.get_value()
        self.time_label_start.set_label(self.format_time(val * Gst.SECOND))
        
        if self.seek_timeout_id:
            GLib.source_remove(self.seek_timeout_id)
        
        self.seek_timeout_id = GLib.timeout_add(200, self.perform_seek)

    def perform_seek(self):
        """Actually seek the audio after the user stops dragging"""
        self.is_interacting = False
        seek_time = self.progress_scale.get_value() * Gst.SECOND
        
        self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH, seek_time)
        self.seek_timeout_id = None
        return False

    def on_next(self, button):
        """Play next track"""
        if self.current_track_index < len(self.tracks) - 1:
            self.current_track_index += 1
            self.play_current_track()

    def on_prev(self, button):
        """Play previous track"""
        if self.current_track_index > 0:
            self.current_track_index -= 1
            self.play_current_track()

    def play_current_track(self):
        """Helper to play the track at current_track_index"""
        track = self.tracks[self.current_track_index]
        
        track_id, title, artist, album, duration, file_path, cover_path = track
        
        self.track_title_label.set_label(title)
        self.track_artist_label.set_label(artist)
        self.play_btn.set_icon_name("media-playback-pause-symbolic")
        self.is_playing = True
        
        self.load_cover_art(cover_path)
        
        uri = "file://" + file_path
        
        self.player.set_state(Gst.State.NULL)
        self.player.set_property("uri", uri)
        self.player.set_state(Gst.State.PLAYING)

if __name__ == "__main__":
    Gst.init(None)
    app = FlacoffApp()
    app.run(sys.argv)