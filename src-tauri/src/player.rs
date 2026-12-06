//! Playback engine: a dedicated audio thread (rodio) driven by commands, plus the
//! controller logic tying it to the queue. The audio thread detects end-of-track
//! and advances automatically, which the old GStreamer version never did.

use std::collections::HashSet;
use std::fs::File;
use std::sync::mpsc::{self, RecvTimeoutError, Sender};
use std::sync::{Arc, Mutex, MutexGuard, Weak};
use std::thread;
use std::time::Duration;

use rodio::{Decoder, DeviceSinkBuilder};
use serde::Serialize;

use crate::db::{Db, Track};
use crate::queue::{PlayContext, Queue, QueueSnapshot, Repeat};

const TICK: Duration = Duration::from_millis(250);
const RESTART_THRESHOLD_SECS: f64 = 3.0;
const MAX_CONSECUTIVE_FAILURES: u32 = 5;

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlayerState {
    #[serde(flatten)]
    pub queue: QueueSnapshot,
    pub playing: bool,
    pub position: f64,
    pub duration: f64,
    pub volume: f32,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Progress {
    pub position: f64,
    pub duration: f64,
    pub playing: bool,
}

/// How the engine reports back to the UI (Tauri events in the app, a stub in tests).
pub trait Events: Send + Sync + 'static {
    fn state(&self, state: &PlayerState);
    fn progress(&self, progress: &Progress);
    /// The volume changed (0.0–1.0, as shown on the slider).
    fn volume(&self, _volume: f32) {}
    fn error(&self, message: &str);
}

enum Cmd {
    Load { path: String, play: bool, generation: u64 },
    Play,
    Pause,
    Seek(f64),
    Volume(f32),
    Stop,
}

struct Inner {
    queue: Queue,
    playing: bool,
    position: f64,
    duration: f64,
    volume: f32,
    played_albums: HashSet<(String, String)>,
    failures: u32,
    /// Bumped on every load so stale end-of-track reports are ignored.
    generation: u64,
    /// Whether the current track's play has been counted yet.
    counted: bool,
}

pub struct Player {
    db: Arc<Db>,
    inner: Mutex<Inner>,
    tx: Sender<Cmd>,
    events: Box<dyn Events>,
}

impl Player {
    pub fn new(db: Arc<Db>, events: Box<dyn Events>) -> Arc<Self> {
        let mut queue = Queue::new();
        queue.shuffle = db.setting("shuffle").as_deref() == Some("true");
        queue.repeat = Repeat::parse(db.setting("repeat").as_deref().unwrap_or("off"));
        let volume = db
            .setting("volume")
            .and_then(|v| v.parse::<f32>().ok())
            .unwrap_or(0.75)
            .clamp(0.0, 1.0);

        let (tx, rx) = mpsc::channel::<Cmd>();
        let player = Arc::new(Self {
            db,
            inner: Mutex::new(Inner {
                queue,
                playing: false,
                position: 0.0,
                duration: 0.0,
                volume,
                played_albums: HashSet::new(),
                failures: 0,
                generation: 0,
                counted: false,
            }),
            tx,
            events,
        });

        let weak = Arc::downgrade(&player);
        thread::Builder::new()
            .name("flacoff-audio".into())
            .spawn(move || audio_thread(rx, weak, volume))
            .expect("spawn audio thread");
        player
    }

    fn lock(&self) -> MutexGuard<'_, Inner> {
        self.inner.lock().unwrap_or_else(|p| p.into_inner())
    }

    fn send(&self, cmd: Cmd) {
        let _ = self.tx.send(cmd);
    }

    fn build_state(inner: &Inner) -> PlayerState {
        PlayerState {
            queue: inner.queue.snapshot(),
            playing: inner.playing,
            position: inner.position,
            duration: inner.duration,
            volume: inner.volume,
        }
    }

    pub fn state(&self) -> PlayerState {
        Self::build_state(&self.lock())
    }

    fn emit(&self, inner: &Inner) {
        self.events.state(&Self::build_state(inner));
    }

    /// Load `track` into the audio thread (or stop if None) and notify the UI.
    fn load(&self, inner: &mut Inner, track: Option<Track>, play: bool) {
        match track {
            Some(t) => {
                if let PlayContext::Album { album, album_artist } = &inner.queue.context {
                    inner.played_albums.insert((album.clone(), album_artist.clone()));
                }
                inner.playing = play;
                inner.position = 0.0;
                inner.duration = t.duration;
                inner.generation += 1;
                inner.counted = false;
                self.send(Cmd::Load { path: t.path, play, generation: inner.generation });
            }
            None => {
                inner.playing = false;
                inner.position = 0.0;
                self.send(Cmd::Stop);
            }
        }
        self.emit(inner);
    }

    // ---- commands called from the UI -----------------------------------------

    pub fn play_tracks(&self, tracks: Vec<Track>, start: usize, context: PlayContext) {
        let mut inner = self.lock();
        inner.failures = 0;
        let t = inner.queue.play_context(tracks, start, context);
        self.load(&mut inner, t, true);
    }

    pub fn toggle(&self) {
        let mut inner = self.lock();
        if inner.queue.current().is_none() {
            return;
        }
        inner.playing = !inner.playing;
        self.send(if inner.playing { Cmd::Play } else { Cmd::Pause });
        self.emit(&inner);
    }

    pub fn next(&self) {
        self.advance(false, false);
    }

    pub fn previous(&self) {
        let mut inner = self.lock();
        if inner.position > RESTART_THRESHOLD_SECS || !inner.queue.snapshot().has_previous {
            inner.position = 0.0;
            self.send(Cmd::Seek(0.0));
            self.emit(&inner);
            return;
        }
        let play = inner.playing || inner.queue.current().is_none();
        let t = inner.queue.previous();
        self.load(&mut inner, t, play);
    }

    pub fn seek(&self, seconds: f64) {
        let mut inner = self.lock();
        let s = seconds.clamp(0.0, inner.duration.max(0.0));
        inner.position = s;
        self.send(Cmd::Seek(s));
        self.events.progress(&Progress { position: s, duration: inner.duration, playing: inner.playing });
    }

    pub fn set_volume(&self, volume: f32) {
        let v = volume.clamp(0.0, 1.0);
        self.lock().volume = v;
        self.send(Cmd::Volume(v));
        self.events.volume(v);
        let _ = self.db.set_setting("volume", &v.to_string());
    }

    pub fn set_shuffle(&self, on: bool) {
        let mut inner = self.lock();
        inner.queue.set_shuffle(on);
        let _ = self.db.set_setting("shuffle", if on { "true" } else { "false" });
        self.emit(&inner);
    }

    pub fn set_repeat(&self, repeat: Repeat) {
        let mut inner = self.lock();
        inner.queue.repeat = repeat;
        let _ = self.db.set_setting("repeat", repeat.as_str());
        self.emit(&inner);
    }

    pub fn enqueue(&self, tracks: Vec<Track>, next: bool) {
        let mut inner = self.lock();
        let was_idle = inner.queue.current().is_none();
        if next {
            inner.queue.play_next(tracks);
        } else {
            inner.queue.enqueue(tracks);
        }
        if was_idle {
            // Nothing loaded yet: start playing what was just queued.
            let t = inner.queue.next(false);
            self.load(&mut inner, t, true);
        } else {
            self.emit(&inner);
        }
    }

    pub fn remove_from_queue(&self, index: usize) {
        let mut inner = self.lock();
        inner.queue.remove_up_next(index);
        self.emit(&inner);
    }

    pub fn clear_queue(&self) {
        let mut inner = self.lock();
        inner.queue.clear_up_next();
        self.emit(&inner);
    }

    pub fn skip_to(&self, up_next: bool, index: usize) {
        let mut inner = self.lock();
        let t = if up_next { inner.queue.skip_to_up_next(index) } else { inner.queue.skip_to_context(index) };
        if t.is_some() {
            self.load(&mut inner, t, true);
        }
    }

    /// After a rescan: forget queued tracks that were removed from the library.
    pub fn prune(&self, alive: &HashSet<i64>) {
        let mut inner = self.lock();
        inner.queue.retain_ids(alive);
        self.emit(&inner);
    }

    // ---- driven by the audio thread ------------------------------------------

    /// Move to the next track. `auto`: the previous one finished by itself.
    /// `after_error`: the current track could not be played, so never reload it.
    fn advance(&self, auto: bool, after_error: bool) {
        let mut inner = self.lock();
        let play = auto || after_error || inner.playing || inner.queue.current().is_none();
        // After an error, ignore repeat-one so a broken file isn't retried.
        let mut next = inner.queue.next(auto && !after_error);
        if next.is_none() {
            next = self.continue_with_another_album(&mut inner);
        }
        match next {
            Some(t) => self.load(&mut inner, Some(t), play),
            None if after_error => self.load(&mut inner, None, false),
            None => {
                // End of everything: keep the last track loaded, paused at 0:00.
                let last = inner.queue.current().cloned();
                self.load(&mut inner, last, false);
            }
        }
    }

    /// When an album finishes (and repeat is off), keep the music going with a
    /// random album that hasn't been played this session.
    fn continue_with_another_album(&self, inner: &mut Inner) -> Option<Track> {
        let PlayContext::Album { album, album_artist } = inner.queue.context.clone() else {
            return None;
        };
        let albums = self.db.albums().ok()?;
        let current = (album, album_artist);
        let mut candidates: Vec<_> = albums
            .iter()
            .map(|a| (a.title.clone(), a.artist.clone()))
            .filter(|k| *k != current && !inner.played_albums.contains(k))
            .collect();
        if candidates.is_empty() {
            inner.played_albums.clear();
            inner.played_albums.insert(current.clone());
            candidates = albums
                .iter()
                .map(|a| (a.title.clone(), a.artist.clone()))
                .filter(|k| *k != current)
                .collect();
        }
        if candidates.is_empty() {
            return None;
        }
        let nanos = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.subsec_nanos() as usize)
            .unwrap_or(0);
        let (title, artist) = candidates.swap_remove(nanos % candidates.len());
        let tracks = self.db.album_tracks(&title, &artist).ok()?;
        inner.queue.play_context(tracks, 0, PlayContext::Album { album: title, album_artist: artist })
    }

    fn is_current(&self, generation: u64) -> bool {
        self.lock().generation == generation
    }

    fn on_track_end(&self, generation: u64) {
        if !self.is_current(generation) {
            return; // the user already moved on
        }
        self.lock().failures = 0;
        self.advance(true, false);
    }

    fn on_load_error(&self, generation: u64, message: String) {
        if !self.is_current(generation) {
            return;
        }
        self.events.error(&message);
        let give_up = {
            let mut inner = self.lock();
            inner.failures += 1;
            inner.failures >= MAX_CONSECUTIVE_FAILURES
        };
        if give_up {
            let mut inner = self.lock();
            inner.failures = 0;
            self.load(&mut inner, None, false);
        } else {
            self.advance(true, true);
        }
    }

    fn on_progress(&self, generation: u64, position: f64) {
        let mut inner = self.lock();
        if inner.generation != generation {
            return;
        }
        inner.position = position;
        self.events.progress(&Progress { position, duration: inner.duration, playing: inner.playing });
        // Count a play after 30s (or half of a short track), like streaming services do.
        if !inner.counted && position >= (inner.duration * 0.5).min(30.0) {
            inner.counted = true;
            if let Some(id) = inner.queue.current().map(|t| t.id) {
                let _ = self.db.record_play(id);
            }
        }
    }
}

fn audio_thread(rx: mpsc::Receiver<Cmd>, owner: Weak<Player>, mut volume: f32) {
    let sink = match DeviceSinkBuilder::open_default_sink() {
        Ok(mut s) => {
            s.log_on_drop(false);
            s
        }
        Err(e) => {
            if let Some(p) = owner.upgrade() {
                p.events.error(&format!("Could not open the audio device: {e}"));
            }
            return;
        }
    };
    // Perceptual volume curve: slider position squared.
    let gain = |v: f32| v * v;
    let mut out: Option<rodio::Player> = None;
    let mut current_gen = 0u64;

    loop {
        match rx.recv_timeout(TICK) {
            Ok(Cmd::Load { path, play, generation }) => {
                current_gen = generation;
                out = None; // dropping the old player stops it immediately
                let opened = File::open(&path)
                    .map_err(|e| format!("Cannot open {path}: {e}"))
                    .and_then(|f| Decoder::try_from(f).map_err(|e| format!("Cannot decode {path}: {e}")));
                match opened {
                    Ok(source) => {
                        let p = rodio::Player::connect_new(sink.mixer());
                        p.set_volume(gain(volume));
                        if !play {
                            p.pause();
                        }
                        p.append(source);
                        out = Some(p);
                    }
                    Err(e) => match owner.upgrade() {
                        Some(o) => o.on_load_error(generation, e),
                        None => break,
                    },
                }
            }
            Ok(Cmd::Play) => {
                if let Some(p) = &out {
                    p.play();
                }
            }
            Ok(Cmd::Pause) => {
                if let Some(p) = &out {
                    p.pause();
                }
            }
            Ok(Cmd::Seek(s)) => {
                if let Some(p) = &out {
                    if let Err(e) = p.try_seek(Duration::from_secs_f64(s)) {
                        eprintln!("flacoff: seek failed: {e}");
                    }
                }
            }
            Ok(Cmd::Volume(v)) => {
                volume = v;
                if let Some(p) = &out {
                    p.set_volume(gain(v));
                }
            }
            Ok(Cmd::Stop) => out = None,
            Err(RecvTimeoutError::Timeout) => {}
            Err(RecvTimeoutError::Disconnected) => break,
        }

        let Some(p) = &out else { continue };
        let Some(owner) = owner.upgrade() else { break };
        if p.empty() {
            out = None;
            owner.on_track_end(current_gen);
        } else if !p.is_paused() {
            owner.on_progress(current_gen, p.get_pos().as_secs_f64());
        }
    }
}

#[cfg(test)]
mod hardware_tests {
    //! Needs a sound device and real FLAC files: `cargo test -- --ignored`.
    use super::*;
    use std::sync::Mutex as StdMutex;

    #[derive(Default)]
    struct Recorder {
        states: StdMutex<Vec<PlayerState>>,
        progress: StdMutex<Vec<Progress>>,
        errors: StdMutex<Vec<String>>,
    }
    struct Rec(Arc<Recorder>);
    impl Events for Rec {
        fn state(&self, s: &PlayerState) { self.0.states.lock().unwrap().push(s.clone()); }
        fn progress(&self, p: &Progress) { self.0.progress.lock().unwrap().push(p.clone()); }
        fn error(&self, m: &str) { self.0.errors.lock().unwrap().push(m.to_string()); }
    }

    fn music_tracks() -> Vec<Track> {
        let dir = std::env::var("FLACOFF_TEST_DIR").unwrap_or_else(|_| format!("{}/Music", std::env::var("HOME").unwrap()));
        let tmp = std::env::temp_dir().join(format!("flacoff-hw-{}", std::process::id()));
        std::fs::create_dir_all(&tmp).unwrap();
        let db = Db::open(&tmp.join("l.db")).unwrap();
        crate::scanner::scan_folder(db.path(), &tmp.join("covers"), &dir, |_| {}).unwrap();
        db.all_tracks().unwrap()
    }

    #[test]
    #[ignore]
    fn plays_seeks_and_auto_advances() {
        let tracks = music_tracks();
        assert!(tracks.len() >= 2, "need at least 2 FLAC files");
        let tmp = std::env::temp_dir().join(format!("flacoff-hw2-{}", std::process::id()));
        std::fs::create_dir_all(&tmp).unwrap();
        let db = Arc::new(Db::open(&tmp.join("p.db")).unwrap());
        db.set_setting("volume", "0.05").unwrap();
        let rec = Arc::new(Recorder::default());
        let p = Player::new(db, Box::new(Rec(rec.clone())));

        let mut two = tracks[..2].to_vec();
        let broken = Track { id: 999, path: "/nonexistent.flac".into(), ..two[0].clone() };
        two.push(broken);
        p.play_tracks(two.clone(), 0, PlayContext::None);
        thread::sleep(Duration::from_millis(1200));
        let pos = p.state().position;
        println!("position after 1.2s: {pos:.2}");
        assert!(pos > 0.5, "audio did not advance (pos {pos})");

        // Seek near the end; the engine must advance to track 2 on its own.
        p.seek(two[0].duration - 1.0);
        thread::sleep(Duration::from_millis(2500));
        let st = p.state();
        println!("now: {:?} playing={} pos={:.2}", st.queue.current.as_ref().map(|t| &t.title), st.playing, st.position);
        assert_eq!(st.queue.current.as_ref().unwrap().id, two[1].id, "did not auto-advance");
        assert!(st.playing);

        p.toggle();
        thread::sleep(Duration::from_millis(600));
        let a = p.state().position;
        thread::sleep(Duration::from_millis(600));
        assert!((p.state().position - a).abs() < 0.01, "kept playing while paused");

        // Next -> broken file -> error reported, end of list -> last track loaded paused.
        p.toggle();
        p.next();
        thread::sleep(Duration::from_millis(1500));
        let errs = rec.errors.lock().unwrap().clone();
        println!("errors: {errs:?}");
        assert_eq!(errs.len(), 1, "broken file retried");
        let st = p.state();
        println!("end: {:?} playing={}", st.queue.current.as_ref().map(|t| &t.title), st.playing);
        assert!(!st.playing);
        println!("progress events: {}", rec.progress.lock().unwrap().len());
    }
}
