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
        
        # Add CSS provider for custom styling
        self.setup_css()
        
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
        
        # Create wrapper FIRST
        cover_wrapper = Gtk.Box()
        cover_wrapper.set_size_request(250, 250)
        cover_wrapper.set_hexpand(False)
        cover_wrapper.set_vexpand(False)
        cover_wrapper.set_halign(Gtk.Align.CENTER)
        cover_wrapper.set_valign(Gtk.Align.START)
        cover_wrapper.set_margin_top(16)
        
        self.right_cover = Gtk.Image()
        self.right_cover.set_pixel_size(250)  # Use pixel_size
        self.right_cover.set_size_request(250, 250)
        cover_wrapper.append(self.right_cover)
        
        # Append wrapper to panel, NOT the image directly
        panel.append(cover_wrapper)
        
        self.right_title = Gtk.Label(label="No track selected")
        self.right_title.add_css_class("title-2")
        self.right_title.set_margin_top(16)
        self.right_title.set_ellipsize(3)
        panel.append(self.right_title)
        
        self.right_artist = Gtk.Label(label="")
        self.right_artist.add_css_class("caption")
        panel.append(self.right_artist)
        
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
        
        # Clear existing pages from the stack to prevent duplicate name errors
        child = self.content_stack.get_first_child()
        while child:
            next_child = child.get_next_sibling()
            self.content_stack.remove(child)
            child = next_child
            
        self.build_home_page()
        self.build_songs_page()
        self.build_albums_page()
        self.content_stack.set_visible_child_name("home_page")

    def build_home_page(self):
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
        # Force FlowBox to respect child sizes
        grid.set_halign(Gtk.Align.START)
        
        for album, artist, cover in self.db.get_recent_albums():
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            card.set_size_request(150, 220)
            card.set_hexpand(False)
            card.set_vexpand(False)
            
            # Use pixel_size which Gtk.Image actually respects
            if cover and os.path.exists(cover):
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(cover, 150, 150, False)
                img = Gtk.Image.new_from_pixbuf(pb)
            else:
                img = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
            
            img.set_pixel_size(150)  # This is KEY for Gtk.Image
            img.set_size_request(150, 150)
            card.append(img)
            
            alb_label = Gtk.Label(label=album)
            alb_label.set_ellipsize(3)
            card.append(alb_label)
            
            art_label = Gtk.Label(label=artist)
            art_label.add_css_class("caption")
            card.append(art_label)
            
            play_btn = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
            play_btn.set_halign(Gtk.Align.CENTER)
            first_track = next((t for t in self.tracks if t[3] == album), None)
            if first_track:
                play_btn.connect("clicked", self.on_play_track_clicked, first_track[5], first_track[1], first_track[2], first_track[6])
            card.append(play_btn)
            
            grid.append(card)
            
        box.append(grid)
        page.set_child(box)
        self.content_stack.add_named(page, "home_page")

    def build_albums_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        page.set_margin_start(24)
        page.set_margin_top(24)
        label = Gtk.Label(label="Albums View (Coming Soon)")
        page.append(label)
        self.content_stack.add_named(page, "albums_page")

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
            row = Gtk.ListBoxRow()
            hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            hbox.set_spacing(12)
            hbox.set_margin_top(4)
            hbox.set_margin_bottom(4)
            
            title_lbl = Gtk.Label(label=t[1])
            title_lbl.set_halign(Gtk.Align.START)
            hbox.append(title_lbl)
            
            artist_lbl = Gtk.Label(label=f"• {t[2]}")
            artist_lbl.add_css_class("caption")
            hbox.append(artist_lbl)
            
            hbox.set_hexpand(True)
            
            play = Gtk.Button.new_from_icon_name("media-playback-start-symbolic")
            play.connect("clicked", self.on_play_track_clicked, t[5], t[1], t[2], t[6])
            hbox.append(play)
            
            row.set_child(hbox)
            box.append(row)
            
        page.set_child(box)
        self.content_stack.add_named(page, "songs_page")
    
    def build_playlists_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        page.set_margin_start(24)
        page.set_margin_top(24)
        label = Gtk.Label(label="Playlists View (Coming Soon)")
        page.append(label)
        self.content_stack.add_named(page, "playlists_page")
        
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
            except Exception as e:
                print(f"Error loading cover: {e}")
                target_image.set_from_icon_name("audio-x-generic-symbolic")
                target_image.set_pixel_size(SIZE)
        else:
            target_image.set_from_icon_name("audio-x-generic-symbolic")
            target_image.set_pixel_size(SIZE)

    def on_play_track_clicked(self, btn, path, title, artist, cover):
        for i, t in enumerate(self.tracks):
            if t[5] == path:
                self.current_track_index = i
                break
        
        self.track_title_label.set_label(title)
        self.track_artist_label.set_label(artist)
        self.right_title.set_label(title)
        self.right_artist.set_label(artist)
        self.play_btn.set_icon_name("media-playback-pause-symbolic")
        self.is_playing = True
        
        # Call with BOTH parameters
        self.load_cover_art(cover, self.cover_image)
        self.load_cover_art(cover, self.right_cover)
        
        self.player.play("file://" + path)
        if not hasattr(self, 'progress_timeout_id'):
            self.progress_timeout_id = GLib.timeout_add(500, self.update_progress)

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
        if self.current_track_index < len(self.tracks) - 1:
            self.current_track_index += 1
            self.play_current()
            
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