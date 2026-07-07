import random

class QueueManager:
    def __init__(self):
        self.up_next = []  # Immediate queue (added manually)
        self.current_queue = []  # Intermediate queue (album/playlist/home)
        self.played_tracks = []  # For Home mode
        self.played_albums = []  # For Album mode
        self.current_mode = None  # 'home', 'album', 'playlist'
        self.current_album_name = None
        
    def set_home_queue(self, all_tracks):
        """Initialize randomized home queue"""
        self.current_mode = 'home'
        available = [t for t in all_tracks if t[0] not in self.played_tracks]
        if not available:
            # Reshuffle all tracks
            self.played_tracks = []
            available = all_tracks.copy()
        random.shuffle(available)
        self.current_queue = available
        
    def set_album_queue(self, album_tracks, all_albums=None):
        """Initialize album queue with auto-switching"""
        self.current_mode = 'album'
        self.current_queue = album_tracks.copy()
        if all_albums:
            # Store all albums for auto-switching
            self.all_albums = all_albums
        
    def set_playlist_queue(self, playlist_tracks):
        """Initialize playlist queue"""
        self.current_mode = 'playlist'
        self.current_queue = playlist_tracks.copy()
        
    def add_to_up_next(self, track):
        """Add track to immediate queue"""
        self.up_next.append(track)
        
    def get_next_track(self):
        """Get next track respecting queue priority"""
        # 1. Check immediate queue first
        if self.up_next:
            return self.up_next.pop(0)
        
        # 2. Check current queue
        if self.current_queue:
            track = self.current_queue.pop(0)
            
            # Track played history for Home mode
            if self.current_mode == 'home':
                self.played_tracks.append(track[0])
            
            return track
        
        # 3. Auto-switch albums if in Album mode
        if self.current_mode == 'album' and hasattr(self, 'all_albums'):
            # Get unplayed albums
            unplayed = [a for a in self.all_albums if a not in self.played_albums]
            if unplayed:
                # Pick random unplayed album
                import random
                next_album = random.choice(unplayed)
                self.played_albums.append(next_album[0])  # album name
                self.current_queue = next_album[1]  # tracks
                if self.current_queue:
                    return self.current_queue.pop(0)
        
        return None
        
    def clear_up_next(self):
        """Clear immediate queue"""
        self.up_next = []
        
    def remove_from_up_next(self, index):
        """Remove track from immediate queue by index"""
        if 0 <= index < len(self.up_next):
            return self.up_next.pop(index)
        return None
        
    def reset_session(self):
        """Reset played history for new session"""
        self.played_tracks = []
        self.played_albums = []