from gi.repository import Gst

class AudioPlayer:
    def __init__(self):
        self.player = Gst.ElementFactory.make("playbin", "player")

    def play(self, uri):
        self.player.set_state(Gst.State.NULL)
        self.player.set_property("uri", uri)
        self.player.set_state(Gst.State.PLAYING)

    def pause(self): self.player.set_state(Gst.State.PAUSED)
    def resume(self): self.player.set_state(Gst.State.PLAYING)
    
    def seek(self, time_ns):
        self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH, time_ns)

    def set_volume(self, volume):
        self.player.set_property("volume", volume)

    def get_position_and_duration(self):
        _, pos = self.player.query_position(Gst.Format.TIME)
        _, dur = self.player.query_duration(Gst.Format.TIME)
        return pos, dur