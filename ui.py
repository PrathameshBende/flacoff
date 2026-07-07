import os
import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
gi.require_version('Gst', '1.0')
gi.require_version('GdkPixbuf', '2.0')

from gi.repository import Gtk, Adw, Gst, GLib, Gdk, GdkPixbuf

class FlacoffWindow(Adw.ApplicationWindow):
    def __init__(self, db, player, **kwargs):
        super().__init__(**kwargs)
        self.set_title("Flacoff")
        self.set_default_size(1400, 900)
        
        self.db = db
        self.player = player
        self.tracks = []
        self.current_track_index = -1
        self.is_playing = False
        self.is_interacting = False
        self.seek_timeout_id = None
        
        # Initialize Queue Manager
        from queue_manager import QueueManager
        self.queue_manager = QueueManager()
        
        self.build_ui()
        GLib.idle_add(self.load_library)
        
    def setup_css(self):
        """Setup CSS provider for custom widget sizing"""
        css = """
        .album-cover {
            min-width: 150px;
            min-height: 150px;
        }
        
        .right-cover {
            min-width: 250px;
            min-height: 250px;
        }
        
        flowbox flowboxchild {
            min-width: 150px;
            min-height: 220px;
        }
        """
        
        provider = Gtk.CssProvider()
        provider.load_from_string(css)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def build_ui(self):
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_content(main_box)
        
        header = Adw.HeaderBar()
        header.set_show_end_title_buttons(True)
        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Search songs, artists, albums...")
        self.search_entry.set_max_width_chars(40)
        self.search_entry.connect("search-changed", self.on_search_changed)
        header.set_title_widget(self.search_entry)
        main_box.append(header)
        
        middle_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        main_box.append(middle_box)
        
        sidebar = self.create_sidebar()
        middle_box.append(sidebar)
        
        self.content_stack = Gtk.Stack()
        self.content_stack.set_hexpand(True)
        self.content_stack.set_vexpand(True)
        middle_box.append(self.content_stack)
        
        right_panel = self.create_right_panel()
        middle_box.append(right_panel)

        main_box.append(self.create_player_bar())

    def create_sidebar(self):
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        sidebar.set_size_request(220, -1)
        sidebar.add_css_class("sidebar")
        
        title = Gtk.Label(label="Flacoff")
        title.set_halign(Gtk.Align.START)
        title.set_margin_start(16)
        title.set_margin_top(16)
        title.set_margin_bottom(16)
        title.add_css_class("title-2")
        sidebar.append(title)
        
        nav_list = Gtk.ListBox()
        nav_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        
        nav_items = [
            ("Home", "home_page"),
            ("Songs", "songs_page"),
            ("Albums", "albums_page"),
            ("Playlists", "playlists_page")
        ]
        
        for name, page_id in nav_items:
            row = Gtk.ListBoxRow()
            row.set_name(page_id)
            label = Gtk.Label(label=name)
            label.set_halign(Gtk.Align.START)
            label.set_margin_start(16)
            label.set_margin_top(8)
            label.set_margin_bottom(8)
            row.set_child(label)
            nav_list.append(row)

        nav_list.set_activate_on_single_click(True)
        nav_list.connect("row-activated", self.on_nav_row_activated)
        sidebar.append(nav_list)
        
        btn = Gtk.Button(label="Add Folder")
        btn.set_margin_start(16)
        btn.set_margin_end(16)
        btn.set_margin_top(12)
        btn.connect("clicked", self.on_add_folder)
        sidebar.append(btn)
        
        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        sidebar.append(spacer)
        return sidebar
    
    def on_nav_row_activated(self, listbox, row):
        self.content_stack.set_visible_child_name(row.get_name())

    def create_right_panel(self):
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        panel.set_size_request(300, -1)
        panel.add_css_class("sidebar")
        
        label = Gtk.Label(label="Now Playing")
        label.set_margin_top(16)
        label.add_css_class("title-3")
        panel.append(label)
        
        # Wrapper exactly like player bar
        cover_wrapper = Gtk.Box()
        cover_wrapper.set_size_request(250, 250)
        cover_wrapper.set_hexpand(False)
        cover_wrapper.set_vexpand(False)
        cover_wrapper.set_halign(Gtk.Align.CENTER)
        cover_wrapper.set_valign(Gtk.Align.START)
        cover_wrapper.set_margin_top(16)
        
        self.right_cover = Gtk.Image()
        self.right_cover.set_size_request(250, 250)
        self.right_cover.set_pixel_size(250)  # FIX: Prevents shrinking when empty
        cover_wrapper.append(self.right_cover)
        
        panel.append(cover_wrapper)
        
        self.right_title = Gtk.Label(label="No track selected")
        self.right_title.add_css_class("title-2")
        self.right_title.set_margin_top(16)
        self.right_title.set_ellipsize(3)
        panel.append(self.right_title)
        
        self.right_artist = Gtk.Label(label="")
        self.right_artist.add_css_class("caption")
        panel.append(self.right_artist)
        
        # Queue Section
        queue_label = Gtk.Label(label="Up Next")
        queue_label.set_margin_top(24)
        queue_label.set_margin_bottom(8)
        queue_label.add_css_class("title-4")
        queue_label.set_halign(Gtk.Align.START)
        panel.append(queue_label)
        
        self.queue_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.queue_list.set_spacing(8)
        panel.append(self.queue_list)
        
        return panel

    def create_player_bar(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        bar.set_size_request(-1, 90)
        bar.set_vexpand(False)
        bar.add_css_class("toolbar")
        bar.set_spacing(12)
        bar.set_margin_start(12)
        bar.set_margin_end(12)

        cover_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        cover_frame.set_size_request(120, 120)
        cover_frame.set_hexpand(False)
        cover_frame.set_vexpand(False)
        cover_frame.set_margin_end(16)
        cover_frame.set_valign(Gtk.Align.CENTER)
        self.cover_image = Gtk.Image()
        self.cover_image.set_size_request(120, 120)
        self.cover_image.set_pixel_size(120)
        cover_frame.append(self.cover_image)
        bar.append(cover_frame)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        info.set_hexpand(True)
        self.track_title_label = Gtk.Label(label="No track playing")
        self.track_title_label.set_halign(Gtk.Align.START)
        info.append(self.track_title_label)
        self.track_artist_label = Gtk.Label(label="")
        self.track_artist_label.set_halign(Gtk.Align.START)
        self.track_artist_label.add_css_class("caption")
        info.append(self.track_artist_label)
        bar.append(info)

        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        controls.set_spacing(12)
        self.prev_btn = Gtk.Button.new_from_icon_name("media-skip-backward-symbolic")
        self.prev_btn.connect("clicked", self.on_prev)
        controls.append(self.prev_btn)
        self.play_btn = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
        self.play_btn.connect("clicked", self.on_play_pause)
        controls.append(self.play_btn)
        self.next_btn = Gtk.Button.new_from_icon_name("media-skip-forward-symbolic")
        self.next_btn.connect("clicked", self.on_next)
        controls.append(self.next_btn)
        bar.append(controls)

        self.progress_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.progress_scale.set_hexpand(True)
        self.progress_scale.set_draw_value(False)
        self.progress_scale.connect("value-changed", self.on_progress_changed)
        bar.append(self.progress_scale)

        vol_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        vol_box.append(Gtk.Image.new_from_icon_name("audio-volume-high-symbolic"))
        self.volume_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.volume_scale.set_value(75)
        self.volume_scale.set_size_request(100, -1)
        self.volume_scale.connect("value-changed", lambda s: self.player.set_volume(s.get_value()/100.0))
        vol_box.append(self.volume_scale)
        bar.append(vol_box)

        return bar

    def load_library(self):
        self.tracks = self.db.get_all_tracks()
        # Clear existing pages from the stack
        child = self.content_stack.get_first_child()
        while child:
            next_child = child.get_next_sibling()
            self.content_stack.remove(child)
            child = next_child
        self.build_home_page()
        self.build_songs_page()
        self.build_albums_page()
        self.build_playlists_page()  # Add this line
        self.content_stack.set_visible_child_name("home_page")

    def build_home_page(self):
        existing = self.content_stack.get_child_by_name("home_page")
        if existing:
            self.content_stack.remove(existing)

        page = Gtk.ScrolledWindow()
        page.set_hexpand(True)
        page.set_vexpand(True)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_start(24)
        box.set_margin_top(24)
        box.set_spacing(16)
        
        header = Gtk.Label(label="Good evening")
        header.set_halign(Gtk.Align.START)
        header.add_css_class("title-1")
        box.append(header)

        grid = Gtk.FlowBox()
        grid.set_column_spacing(16)
        grid.set_row_spacing(16)
        grid.set_max_children_per_line(4)
        grid.set_halign(Gtk.Align.START)
        
        # FIX: Use get_recent_tracks() to show individual songs
        recent_tracks = self.db.get_recent_tracks(limit=12)
        
        for t in recent_tracks:
            track_title = t[1]
            track_artist = t[2]
            track_cover = t[6]
            track_path = t[5]
            
            # EXACT WORKING COVER ART PATTERN
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            card.set_size_request(150, 220)
            card.set_hexpand(False)
            card.set_vexpand(False)
            
            if track_cover and os.path.exists(track_cover):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(track_cover, 150, 150, False)
                img = Gtk.Image.new_from_pixbuf(pb)
            else:
                img = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
            
            img.set_pixel_size(150)
            img.set_size_request(150, 150)
            card.append(img)
            
            title_label = Gtk.Label(label=track_title)
            title_label.set_ellipsize(3)
            card.append(title_label)
            
            artist_label = Gtk.Label(label=track_artist)
            artist_label.add_css_class("caption")
            card.append(artist_label)
            
            # Buttons side by side
            btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            btn_box.set_halign(Gtk.Align.CENTER)
            btn_box.set_spacing(8)
            
            play_btn = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
            play_btn.set_tooltip_text("Play")
            play_btn.connect("clicked", self.on_play_track_clicked, track_path, track_title, track_artist, track_cover, 'home')
            btn_box.append(play_btn)
            
            add_queue = Gtk.Button.new_from_icon_name("media-playlist-append-symbolic")
            add_queue.set_tooltip_text("Add to queue")
            add_queue.connect("clicked", self.on_add_to_queue_clicked, t)
            btn_box.append(add_queue)
            
            card.append(btn_box)
            grid.append(card)
            
        box.append(grid)
        page.set_child(box)
        self.content_stack.add_named(page, "home_page")

    def build_albums_page(self):
        existing = self.content_stack.get_child_by_name("albums_page")
        if existing:
            self.content_stack.remove(existing)

        page = Gtk.ScrolledWindow()
        page.set_hexpand(True)
        page.set_vexpand(True)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_start(24)
        box.set_margin_top(24)
        box.set_spacing(16)
        
        header = Gtk.Label(label="All Albums")
        header.set_halign(Gtk.Align.START)
        header.add_css_class("title-1")
        box.append(header)

        grid = Gtk.FlowBox()
        grid.set_column_spacing(16)
        grid.set_row_spacing(16)
        grid.set_max_children_per_line(5)
        grid.set_halign(Gtk.Align.START)
        
        albums = self.db.get_all_albums()
        
        for album, artist, cover in albums:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            card.set_size_request(150, 220)
            card.set_hexpand(False)
            card.set_vexpand(False)
            
            if cover and os.path.exists(cover):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(cover, 150, 150, False)
                img = Gtk.Image.new_from_pixbuf(pb)
            else:
                img = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
            
            img.set_pixel_size(150)
            img.set_size_request(150, 150)
            card.append(img)
            
            alb_label = Gtk.Label(label=album)
            alb_label.set_ellipsize(3)
            card.append(alb_label)
            
            art_label = Gtk.Label(label=artist)
            art_label.add_css_class("caption")
            card.append(art_label)
            
            # Make the card clickable
            gesture = Gtk.GestureClick()
            gesture.connect("pressed", self.on_album_clicked, album, artist, cover)
            card.add_controller(gesture)
            
            grid.append(card)
            
        box.append(grid)
        page.set_child(box)
        self.content_stack.add_named(page, "albums_page")

    def on_album_clicked(self, gesture, n_press, x, y, album, artist, cover):
        # Get all albums for auto-switching
        all_albums_data = self.db.get_all_albums()
        # Get tracks for this specific album
        album_tracks = self.db.get_album_tracks(album)
        # Convert to standard format
        self.tracks = [(t[0], t[1], t[2], t[3], t[4], t[5], t[6]) for t in album_tracks]
        self.open_album_detail(album, artist, cover, all_albums_data)

    def open_album_detail(self, album_name, artist, cover, all_albums_data=None):
        existing = self.content_stack.get_child_by_name("album_detail_page")
        if existing:
            self.content_stack.remove(existing)
            
        page = Gtk.ScrolledWindow()
        page.set_hexpand(True)
        page.set_vexpand(True)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_start(24)
        box.set_margin_top(24)
        box.set_spacing(16)
        
        # Header with Back Button
        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        header_box.set_spacing(12)
        
        back_btn = Gtk.Button.new_from_icon_name("go-previous-symbolic")
        back_btn.connect("clicked", lambda b: self.content_stack.set_visible_child_name("albums_page"))
        header_box.append(back_btn)
        
        title_lbl = Gtk.Label(label=album_name)
        title_lbl.set_halign(Gtk.Align.START)
        title_lbl.add_css_class("title-1")
        header_box.append(title_lbl)
        box.append(header_box)
        
        # Album Info
        info_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        info_box.set_spacing(24)
        info_box.set_margin_bottom(24)
        
        cover_wrapper = Gtk.Box()
        cover_wrapper.set_size_request(200, 200)
        cover_wrapper.set_hexpand(False)
        cover_wrapper.set_vexpand(False)
        
        if cover and os.path.exists(cover):
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(cover, 200, 200, False)
            img = Gtk.Image.new_from_pixbuf(pb)
        else:
            img = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
        img.set_pixel_size(200)
        img.set_size_request(200, 200)
        cover_wrapper.append(img)
        info_box.append(cover_wrapper)
        
        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        text_box.set_valign(Gtk.Align.END)
        text_box.set_spacing(8)
        
        alb_title = Gtk.Label(label=album_name)
        alb_title.set_halign(Gtk.Align.START)
        alb_title.add_css_class("title-2")
        text_box.append(alb_title)
        
        art_lbl = Gtk.Label(label=artist)
        art_lbl.set_halign(Gtk.Align.START)
        art_lbl.add_css_class("caption")
        text_box.append(art_lbl)
        
        # Get album tracks
        tracks = self.db.get_album_tracks(album_name)
        
        if tracks:
            first_track = tracks[0]
            play_album_btn = Gtk.Button(label="Play")
            play_album_btn.add_css_class("suggested-action")
            play_album_btn.set_halign(Gtk.Align.START)
            play_album_btn.set_margin_top(16)
            play_album_btn.connect("clicked", self.on_play_track_clicked, first_track[5], first_track[1], first_track[2], first_track[6], 'album', tracks, all_albums_data)
            text_box.append(play_album_btn)
            
        info_box.append(text_box)
        box.append(info_box)
        
        # Track List
        track_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        track_list_box.set_spacing(8)
        
        for t in tracks:
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            row_box.set_spacing(12)
            row_box.set_margin_top(4)
            row_box.set_margin_bottom(4)
            row_box.set_hexpand(True)
            
            # Small Cover
            if t[6] and os.path.exists(t[6]):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(t[6], 48, 48, False)
                img = Gtk.Image.new_from_pixbuf(pb)
            else:
                img = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
            img.set_pixel_size(48)
            img.set_size_request(48, 48)
            img.set_hexpand(False)
            img.set_vexpand(False)
            row_box.append(img)
            
            # Text
            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            text_box.set_hexpand(False)
            text_box.set_vexpand(False)
            
            title_lbl = Gtk.Label(label=t[1])
            title_lbl.set_halign(Gtk.Align.START)
            text_box.append(title_lbl)
            
            artist_lbl = Gtk.Label(label=t[2])
            artist_lbl.set_halign(Gtk.Align.START)
            artist_lbl.add_css_class("caption")
            text_box.append(artist_lbl)
            row_box.append(text_box)
            
            # Spacer
            spacer = Gtk.Box()
            spacer.set_hexpand(True)
            row_box.append(spacer)
            
            # Play Button - Pass album mode
            play = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
            play.set_hexpand(False)
            play.set_vexpand(False)
            play.connect("clicked", self.on_play_track_clicked, t[5], t[1], t[2], t[6], 'album', tracks, all_albums_data)
            row_box.append(play)
            
            track_list_box.append(row_box)
            
        box.append(track_list_box)
        page.set_child(box)
        self.content_stack.add_named(page, "album_detail_page")
        self.content_stack.set_visible_child_name("album_detail_page")

    def build_songs_page(self, tracks=None):
        tracks = self.tracks if tracks is None else tracks
        existing = self.content_stack.get_child_by_name("songs_page")
        if existing:
            self.content_stack.remove(existing)
            
        page = Gtk.ScrolledWindow()
        page.set_hexpand(True)
        page.set_vexpand(True)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_start(24)
        box.set_margin_top(24)
        box.set_spacing(8)
        
        header = Gtk.Label(label=f"All Songs ({len(tracks)})")
        header.set_halign(Gtk.Align.START)
        header.add_css_class("title-1")
        box.append(header)

        for t in tracks:
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            row_box.set_spacing(12)
            row_box.set_margin_top(4)
            row_box.set_margin_bottom(4)
            row_box.set_hexpand(True)
            
            # Cover Art
            if t[6] and os.path.exists(t[6]):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(t[6], 48, 48, False)
                img = Gtk.Image.new_from_pixbuf(pb)
            else:
                img = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
            img.set_pixel_size(48)
            img.set_size_request(48, 48)
            img.set_hexpand(False)
            img.set_vexpand(False)
            row_box.append(img)
            
            # Text
            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            text_box.set_hexpand(False)
            text_box.set_vexpand(False)
            
            title_lbl = Gtk.Label(label=t[1])
            title_lbl.set_halign(Gtk.Align.START)
            text_box.append(title_lbl)
            
            artist_lbl = Gtk.Label(label=t[2])
            artist_lbl.set_halign(Gtk.Align.START)
            artist_lbl.add_css_class("caption")
            text_box.append(artist_lbl)
            row_box.append(text_box)
            
            # Spacer
            spacer = Gtk.Box()
            spacer.set_hexpand(True)
            row_box.append(spacer)
            
            # Play Button
            play = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
            play.set_hexpand(False)
            play.set_vexpand(False)
            play.connect("clicked", self.on_play_track_clicked, t[5], t[1], t[2], t[6], 'home')
            row_box.append(play)
            
            # Add to Queue Button - DIFFERENT ICON
            add_queue = Gtk.Button.new_from_icon_name("media-playlist-append-symbolic")
            add_queue.set_tooltip_text("Add to queue")
            add_queue.set_hexpand(False)
            add_queue.set_vexpand(False)
            add_queue.connect("clicked", self.on_add_to_queue_clicked, t)
            row_box.append(add_queue)
            
            # Add to Playlist Button - ORIGINAL ICON
            add_playlist = Gtk.Button.new_from_icon_name("list-add-symbolic")
            add_playlist.set_tooltip_text("Add to playlist")
            add_playlist.set_hexpand(False)
            add_playlist.set_vexpand(False)
            add_playlist.connect("clicked", self.on_add_to_playlist_clicked, t[0])
            row_box.append(add_playlist)
            
            box.append(row_box)
            
        page.set_child(box)
        self.content_stack.add_named(page, "songs_page")

    def build_playlists_page(self):
        existing = self.content_stack.get_child_by_name("playlists_page")
        if existing:
            self.content_stack.remove(existing)

        page = Gtk.ScrolledWindow()
        page.set_hexpand(True)
        page.set_vexpand(True)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_start(24)
        box.set_margin_top(24)
        box.set_spacing(16)
        
        # Header with create button
        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        header_box.set_spacing(12)
        
        header = Gtk.Label(label="Playlists")
        header.set_halign(Gtk.Align.START)
        header.add_css_class("title-1")
        header_box.append(header)
        
        create_btn = Gtk.Button.new_from_icon_name("list-add-symbolic")
        create_btn.set_tooltip_text("Create Playlist")
        create_btn.connect("clicked", self.on_create_playlist)
        header_box.append(create_btn)
        
        box.append(header_box)

        grid = Gtk.FlowBox()
        grid.set_column_spacing(16)
        grid.set_row_spacing(16)
        grid.set_max_children_per_line(5)
        grid.set_halign(Gtk.Align.START)
        
        playlists = self.db.get_all_playlists()
        
        for playlist_id, name, created in playlists:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            card.set_size_request(150, 220)
            card.set_hexpand(False)
            card.set_vexpand(False)
            
            # Get playlist cover
            cover = self.db.get_playlist_cover(playlist_id)
            
            if cover and os.path.exists(cover):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(cover, 150, 150, False)
                img = Gtk.Image.new_from_pixbuf(pb)
            else:
                img = Gtk.Image.new_from_icon_name("folder-music-symbolic")
            
            img.set_pixel_size(150)
            img.set_size_request(150, 150)
            card.append(img)
            
            # Playlist name
            name_label = Gtk.Label(label=name)
            name_label.set_ellipsize(3)
            card.append(name_label)
            
            # Track count
            tracks = self.db.get_playlist_tracks(playlist_id)
            count_label = Gtk.Label(label=f"{len(tracks)} songs")
            count_label.add_css_class("caption")
            card.append(count_label)
            
            # Make card clickable to open playlist
            gesture = Gtk.GestureClick()
            gesture.connect("pressed", self.on_playlist_clicked, playlist_id, name)
            card.add_controller(gesture)
            
            grid.append(card)
            
        box.append(grid)
        page.set_child(box)
        self.content_stack.add_named(page, "playlists_page")

    def on_playlist_clicked(self, gesture, n_press, x, y, playlist_id, playlist_name):
        # Get playlist tracks
        playlist_tracks = self.db.get_playlist_tracks(playlist_id)
        # Convert to same format as self.tracks
        self.tracks = [(t[0], t[1], t[2], t[3], t[4], t[5], t[6]) for t in playlist_tracks]
        self.open_playlist_detail(playlist_id, playlist_name)

    def open_playlist_detail(self, playlist_id, playlist_name):
        existing = self.content_stack.get_child_by_name(f"playlist_detail_{playlist_id}")
        if existing:
            self.content_stack.remove(existing)
            
        page = Gtk.ScrolledWindow()
        page.set_hexpand(True)
        page.set_vexpand(True)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_start(24)
        box.set_margin_top(24)
        box.set_spacing(16)
        
        # Header with Back Button
        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        header_box.set_spacing(12)
        
        back_btn = Gtk.Button.new_from_icon_name("go-previous-symbolic")
        back_btn.connect("clicked", lambda b: self.content_stack.set_visible_child_name("playlists_page"))
        header_box.append(back_btn)
        
        title_lbl = Gtk.Label(label=playlist_name)
        title_lbl.set_halign(Gtk.Align.START)
        title_lbl.add_css_class("title-1")
        header_box.append(title_lbl)
        box.append(header_box)
        
        # Track List
        tracks = self.db.get_playlist_tracks(playlist_id)
        # Convert to standard format
        track_list = [(t[0], t[1], t[2], t[3], t[4], t[5], t[6]) for t in tracks]
        
        if not tracks:
            empty_lbl = Gtk.Label(label="This playlist is empty")
            empty_lbl.set_margin_top(40)
            empty_lbl.add_css_class("caption")
            box.append(empty_lbl)
        else:
            track_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            track_list_box.set_spacing(8)
            
            for t in tracks:
                row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
                row_box.set_spacing(12)
                row_box.set_margin_top(4)
                row_box.set_margin_bottom(4)
                row_box.set_hexpand(True)
                
                # Small Cover
                if t[6] and os.path.exists(t[6]):
                    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(t[6], 48, 48, False)
                    img = Gtk.Image.new_from_pixbuf(pb)
                else:
                    img = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
                img.set_pixel_size(48)
                img.set_size_request(48, 48)
                img.set_hexpand(False)
                img.set_vexpand(False)
                row_box.append(img)
                
                # Text
                text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                text_box.set_hexpand(False)
                text_box.set_vexpand(False)
                
                title_lbl = Gtk.Label(label=t[1])
                title_lbl.set_halign(Gtk.Align.START)
                text_box.append(title_lbl)
                
                artist_lbl = Gtk.Label(label=t[2])
                artist_lbl.set_halign(Gtk.Align.START)
                artist_lbl.add_css_class("caption")
                text_box.append(artist_lbl)
                row_box.append(text_box)
                
                # Spacer
                spacer = Gtk.Box()
                spacer.set_hexpand(True)
                row_box.append(spacer)
                
                # Play Button - Pass playlist mode
                play = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
                play.set_hexpand(False)
                play.set_vexpand(False)
                play.connect("clicked", self.on_play_track_clicked, t[5], t[1], t[2], t[6], 'playlist')
                row_box.append(play)
                
                # Remove button
                remove_btn = Gtk.Button.new_from_icon_name("list-remove-symbolic")
                remove_btn.set_tooltip_text("Remove from playlist")
                remove_btn.set_hexpand(False)
                remove_btn.set_vexpand(False)
                remove_btn.connect("clicked", self.on_remove_from_playlist, playlist_id, t[0], playlist_name)
                row_box.append(remove_btn)
                
                track_list_box.append(row_box)
                
            box.append(track_list_box)
            
        page.set_child(box)
        page_name = f"playlist_detail_{playlist_id}"
        self.content_stack.add_named(page, page_name)
        self.content_stack.set_visible_child_name(page_name)

    def on_remove_from_playlist(self, btn, playlist_id, track_id, playlist_name):
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text="Remove this song from the playlist?"
        )
        
        def on_response(dialog, response):
            if response == Gtk.ResponseType.YES:
                # Remove from DB
                self.db.remove_track_from_playlist(playlist_id, track_id)
                
                # FIX: Rebuild the main playlists page to update the song count on the grid
                self.build_playlists_page()
                
                # Refresh the current detail view so the row disappears
                self.open_playlist_detail(playlist_id, playlist_name)
                
            dialog.destroy()
        
        dialog.connect("response", on_response)
        dialog.present()
        
    def on_search_changed(self, entry):
        query = entry.get_text().lower().strip()
        if not query:
            self.content_stack.set_visible_child_name("home_page")
            return
        filtered = [t for t in self.tracks
                    if query in t[1].lower() or query in t[2].lower() or query in t[3].lower()]
        self.build_songs_page(filtered)
        self.content_stack.set_visible_child_name("songs_page")

    def load_cover_art(self, cover_path, target_image=None):
        if target_image is None:
            target_image = self.cover_image
        if target_image == self.cover_image:
            SIZE = 120
        else:
            SIZE = 250
            
        if cover_path and os.path.exists(cover_path):
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    cover_path, SIZE, SIZE, False
                )
                target_image.clear()
                target_image.set_from_pixbuf(pixbuf)
                target_image.set_size_request(SIZE, SIZE)
                target_image.set_pixel_size(SIZE)  # ADD THIS
            except Exception as e:
                print(f"Error loading cover: {e}")
                target_image.set_from_icon_name("audio-x-generic-symbolic")
                target_image.set_pixel_size(SIZE)
        else:
            target_image.set_from_icon_name("audio-x-generic-symbolic")
            target_image.set_pixel_size(SIZE)

    def on_play_track_clicked(self, btn, path, title, artist, cover, queue_mode=None, album_tracks=None, all_albums=None):
        # Find track data
        track_data = None
        for i, t in enumerate(self.tracks):
            if t[5] == path:
                self.current_track_index = i
                track_data = t
                break
        
        if not track_data:
            return
        
        current_id = track_data[0]

        # Mark as played immediately (for home mode)
        if hasattr(self, 'queue_manager') and queue_mode == 'home':
            if current_id not in self.queue_manager.played_tracks:
                self.queue_manager.played_tracks.append(current_id)

        # Initialize queue based on mode, passing current_id
        if queue_mode == 'home':
            self.queue_manager.set_home_queue(self.tracks, current_id)
        elif queue_mode == 'album' and album_tracks:
            album_tracks_formatted = [(t[0], t[1], t[2], t[3], t[4], t[5], t[6]) for t in album_tracks]
            self.queue_manager.set_album_queue(album_tracks_formatted, all_albums, current_id)
        elif queue_mode == 'playlist':
            self.queue_manager.set_playlist_queue(self.tracks, current_id)
        
        self.track_title_label.set_label(title)
        self.track_artist_label.set_label(artist)
        self.right_title.set_label(title)
        self.right_artist.set_label(artist)
        self.play_btn.set_icon_name("media-playback-pause-symbolic")
        self.is_playing = True
        
        self.load_cover_art(cover, self.cover_image)
        self.load_cover_art(cover, self.right_cover)
        self.player.play("file://" + path)
        
        if not hasattr(self, 'progress_timeout_id'):
            self.progress_timeout_id = GLib.timeout_add(500, self.update_progress)
            
        if hasattr(self, 'update_queue_display'):
            self.update_queue_display()

    def on_play_pause(self, btn):
        if self.is_playing:
            self.player.pause()
            self.play_btn.set_icon_name("media-playback-start-symbolic")
            self.is_playing = False
        else:
            self.player.resume()
            self.play_btn.set_icon_name("media-playback-pause-symbolic")
            self.is_playing = True

    def on_next(self, btn):
        next_track = self.queue_manager.get_next_track()
        if next_track:
            # next_track = (id, title, artist, album, duration, file_path, cover_path)
            self.on_play_track_clicked(None, next_track[5], next_track[1], next_track[2], next_track[6])
            self.update_queue_display()
            
    def on_prev(self, btn):
        if self.current_track_index > 0:
            self.current_track_index -= 1
            self.play_current()

    def play_current(self):
        t = self.tracks[self.current_track_index]
        self.on_play_track_clicked(None, t[5], t[1], t[2], t[6])

    def update_progress(self):
        if not self.is_playing or self.is_interacting:
            return True
        pos, dur = self.player.get_position_and_duration()
        if dur > 0:
            self.progress_scale.handler_block_by_func(self.on_progress_changed)
            self.progress_scale.set_range(0, dur / Gst.SECOND)
            self.progress_scale.set_value(pos / Gst.SECOND)
            self.progress_scale.handler_unblock_by_func(self.on_progress_changed)
        return True

    def on_progress_changed(self, scale):
        self.is_interacting = True
        if self.seek_timeout_id: GLib.source_remove(self.seek_timeout_id)
        self.seek_timeout_id = GLib.timeout_add(200, self.perform_seek)

    def perform_seek(self):
        self.is_interacting = False
        self.player.seek(self.progress_scale.get_value() * Gst.SECOND)
        self.seek_timeout_id = None
        return False

    def on_add_folder(self, btn):
        dialog = Gtk.FileDialog()
        dialog.set_title("Select Music Folder")
        dialog.select_folder(parent=self, callback=self.on_folder_selected)

    def on_folder_selected(self, dialog, result):
        try:
            folder = dialog.select_folder_finish(result)
            if folder:
                import threading
                threading.Thread(target=self.db.scan_folder, args=(folder.get_path(), lambda x: print(x)), daemon=True).start()
                GLib.timeout_add(2000, self.load_library)
        except Exception as e:
            if "Dismissed" not in str(e): print(e)

    def on_create_playlist(self, btn):
        dialog = Gtk.Dialog(
            title="Create Playlist",
            transient_for=self
        )
        dialog.set_modal(True)
        dialog.set_default_size(300, 120)
        
        box = dialog.get_content_area()
        entry = Gtk.Entry()
        entry.set_placeholder_text("Playlist name")
        entry.set_margin_start(12)
        entry.set_margin_end(12)
        entry.set_margin_top(12)
        entry.set_margin_bottom(12)
        box.append(entry)
        
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Create", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        
        def on_response(dialog, response):
            if response == Gtk.ResponseType.OK:
                name = entry.get_text().strip()
                if name:
                    if self.db.create_playlist(name):
                        self.build_playlists_page()
                    else:
                        error_dialog = Gtk.MessageDialog(
                            transient_for=self,
                            modal=True,
                            message_type=Gtk.MessageType.ERROR,
                            buttons=Gtk.ButtonsType.OK,
                            text="Playlist already exists"
                        )
                        error_dialog.connect("response", lambda d, r: d.destroy())
                        error_dialog.present()
            dialog.destroy()
        
        dialog.connect("response", on_response)
        dialog.present()

    def on_delete_playlist(self, btn, playlist_id):
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text="Delete this playlist?"
        )
        
        def on_response(dialog, response):
            if response == Gtk.ResponseType.YES:
                self.db.delete_playlist(playlist_id)
                self.build_playlists_page()
            dialog.destroy()
        
        dialog.connect("response", on_response)
        dialog.present()

    def on_play_playlist(self, btn, playlist_id):
        tracks = self.db.get_playlist_tracks(playlist_id)
        if tracks:
            # Convert to same format as self.tracks
            self.tracks = [(t[0], t[1], t[2], t[3], t[4], t[5], t[6]) for t in tracks]
            self.current_track_index = 0
            self.play_current()
    def on_add_to_playlist_clicked(self, btn, track_id):
        popover = Gtk.Popover()
        popover.set_parent(btn)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_start(8)
        box.set_margin_end(8)
        box.set_margin_top(8)
        box.set_margin_bottom(8)
        box.set_spacing(4)
        
        playlists = self.db.get_all_playlists()
        if not playlists:
            lbl = Gtk.Label(label="No playlists yet")
            lbl.set_margin_start(16)
            lbl.set_margin_end(16)
            box.append(lbl)
        else:
            for pid, pname, created in playlists:
                row_btn = Gtk.Button(label=pname)
                row_btn.set_halign(Gtk.Align.FILL)
                row_btn.connect("clicked", self.add_track_to_playlist_action, pid, track_id, popover)
                box.append(row_btn)
                
        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        box.append(sep)
        
        new_btn = Gtk.Button(label="Create New Playlist...")
        new_btn.set_halign(Gtk.Align.FILL)
        new_btn.connect("clicked", self.on_create_playlist_from_popover, track_id, popover)
        box.append(new_btn)
        
        popover.set_child(box)
        popover.popup()

    def add_track_to_playlist_action(self, btn, playlist_id, track_id, popover):
        self.db.add_track_to_playlist(playlist_id, track_id)
        popover.popdown()
        # Refresh the playlists page to show updated count
        self.build_playlists_page()

    def on_create_playlist_from_popover(self, btn, track_id, popover):
        popover.popdown()
        
        dialog = Gtk.Dialog(title="New Playlist", transient_for=self, modal=True)
        dialog.set_default_size(300, 120)
        
        box = dialog.get_content_area()
        entry = Gtk.Entry()
        entry.set_placeholder_text("Playlist name")
        entry.set_margin_start(12)
        entry.set_margin_end(12)
        entry.set_margin_top(12)
        entry.set_margin_bottom(12)
        box.append(entry)
        
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Create", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        
        def on_response(dialog, response):
            if response == Gtk.ResponseType.OK:
                name = entry.get_text().strip()
                if name:
                    pid = self.db.create_playlist(name)
                    if pid:
                        self.db.add_track_to_playlist(pid, track_id)
            dialog.destroy()
            
        dialog.connect("response", on_response)
        dialog.present()

    def on_add_to_queue_clicked(self, btn, track):
        self.queue_manager.add_to_up_next(track)
        self.update_queue_display()
        print(f"Added to queue: {track[1]}")

    def update_queue_display(self):
        """Update the right panel to show upcoming queue"""
        # Clear existing queue items
        child = self.queue_list.get_first_child()
        while child:
            next_child = child.get_next_sibling()
            self.queue_list.remove(child)
            child = next_child
        
        # Get queue manager (you'll need to add this to your __init__)
        if not hasattr(self, 'queue_manager'):
            empty_lbl = Gtk.Label(label="No songs queued")
            empty_lbl.add_css_class("caption")
            self.queue_list.append(empty_lbl)
            return
        
        queue_items = []
        
        # Show up to 3 from immediate queue
        for track in self.queue_manager.up_next[:3]:
            queue_items.append((track, "Next"))
        
        # Show up to 3 from current queue
        for track in self.queue_manager.current_queue[:3]:
            queue_items.append((track, None))
        
        if not queue_items:
            empty_lbl = Gtk.Label(label="No songs queued")
            empty_lbl.add_css_class("caption")
            self.queue_list.append(empty_lbl)
            return
        
        for i, (track, label_text) in enumerate(queue_items):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            row.set_spacing(8)
            
            # Small cover
            if track[6] and os.path.exists(track[6]):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(track[6], 32, 32, False)
                img = Gtk.Image.new_from_pixbuf(pb)
            else:
                img = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
            img.set_pixel_size(32)
            img.set_size_request(32, 32)
            row.append(img)
            
            # Text
            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            title_lbl = Gtk.Label(label=track[1])
            title_lbl.set_halign(Gtk.Align.START)
            title_lbl.set_ellipsize(3)
            text_box.append(title_lbl)
            
            artist_lbl = Gtk.Label(label=track[2])
            artist_lbl.set_halign(Gtk.Align.START)
            artist_lbl.add_css_class("caption")
            text_box.append(artist_lbl)
            row.append(text_box)
            
            # "Next" label for immediate queue
            if label_text:
                next_lbl = Gtk.Label(label="Next")
                next_lbl.add_css_class("caption")
                next_lbl.add_css_class("warning")
                row.append(next_lbl)
            
            self.queue_list.append(row)