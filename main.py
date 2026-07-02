import sys
import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
gi.require_version('Gst', '1.0')

from gi.repository import Gtk, Adw, Gst, Gio
from database import Database
from player import AudioPlayer
from ui import FlacoffWindow

class FlacoffApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id='dev.flacoff.app', flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.db = Database()
        self.player = AudioPlayer()

    def do_activate(self):
        win = self.props.active_window
        if not win:
            win = FlacoffWindow(self.db, self.player, application=self)
        win.present()

if __name__ == "__main__":
    Gst.init(None)
    app = FlacoffApp()
    app.run(sys.argv)