//! OS media controls: on Linux this registers Flacoff as an MPRIS player, so keyboard
//! media keys, headset buttons and the desktop's now-playing widget can drive playback.

use std::sync::Mutex;
use std::time::Duration;

use souvlaki::{
    MediaControlEvent, MediaControls, MediaMetadata, MediaPlayback, MediaPosition, PlatformConfig, SeekDirection,
};
use tauri::{AppHandle, Manager};

use crate::player::{PlayerState, Progress};
use crate::AppState;

/// How far the desktop's plain "seek" request jumps.
const SEEK_STEP_SECS: f64 = 10.0;

/// What was last published, so unchanged values are not re-sent.
#[derive(Default)]
struct Published {
    track: Option<i64>,
    playing: bool,
    second: i64,
    volume: Option<f32>,
}

pub struct Media {
    inner: Mutex<Option<(MediaControls, Published)>>,
}

impl Media {
    /// Register with the desktop. Without a session bus this logs and does nothing.
    pub fn new(app: &AppHandle) -> Self {
        let controls = Self::connect(app)
            .map_err(|e| eprintln!("flacoff: media controls unavailable: {e:?}"))
            .ok();
        Self { inner: Mutex::new(controls.map(|c| (c, Published::default()))) }
    }

    fn connect(app: &AppHandle) -> Result<MediaControls, souvlaki::Error> {
        let mut controls =
            MediaControls::new(PlatformConfig { dbus_name: "flacoff", display_name: "Flacoff", hwnd: None })?;
        let app = app.clone();
        controls.attach(move |event| handle(&app, event))?;
        Ok(controls)
    }

    /// Publish the current track, play state and volume.
    pub fn state(&self, s: &PlayerState) {
        let mut guard = self.inner.lock().unwrap_or_else(|e| e.into_inner());
        let Some((controls, published)) = guard.as_mut() else { return };

        let track = s.queue.current.as_ref();
        let id = track.map(|t| t.id);
        if id != published.track {
            let cover = track.and_then(|t| t.cover.as_deref()).map(|p| format!("file://{p}"));
            let metadata = match track {
                Some(t) => MediaMetadata {
                    title: Some(&t.title),
                    artist: Some(&t.artist),
                    album: Some(&t.album),
                    cover_url: cover.as_deref(),
                    duration: (t.duration > 0.0).then(|| Duration::from_secs_f64(t.duration)),
                },
                None => MediaMetadata::default(),
            };
            let _ = controls.set_metadata(metadata);
            published.track = id;
        }
        publish_playback(controls, published, id.is_some(), s.playing, s.position);

        publish_volume(controls, published, s.volume);
    }

    pub fn volume(&self, volume: f32) {
        let mut guard = self.inner.lock().unwrap_or_else(|e| e.into_inner());
        if let Some((controls, published)) = guard.as_mut() {
            publish_volume(controls, published, volume);
        }
    }

    /// Keep the reported position current (once per second, and after seeks).
    pub fn progress(&self, p: &Progress) {
        let mut guard = self.inner.lock().unwrap_or_else(|e| e.into_inner());
        let Some((controls, published)) = guard.as_mut() else { return };
        if published.track.is_none() {
            return;
        }
        if p.position.floor() as i64 != published.second || p.playing != published.playing {
            publish_playback(controls, published, true, p.playing, p.position);
        }
    }
}

fn publish_volume(controls: &mut MediaControls, published: &mut Published, volume: f32) {
    if published.volume != Some(volume) {
        let _ = controls.set_volume(f64::from(volume));
        published.volume = Some(volume);
    }
}

fn publish_playback(controls: &mut MediaControls, published: &mut Published, loaded: bool, playing: bool, position: f64) {
    let progress = Some(MediaPosition(Duration::from_secs_f64(position.max(0.0))));
    let playback = match (loaded, playing) {
        (false, _) => MediaPlayback::Stopped,
        (true, true) => MediaPlayback::Playing { progress },
        (true, false) => MediaPlayback::Paused { progress },
    };
    let _ = controls.set_playback(playback);
    published.playing = playing;
    published.second = position.floor() as i64;
}

/// Act on a request from the desktop (media key, widget button, `playerctl`, ...).
fn handle(app: &AppHandle, event: MediaControlEvent) {
    let Some(state) = app.try_state::<AppState>() else { return };
    let player = &state.player;
    let relative = |direction: SeekDirection, secs: f64| {
        let now = player.state().position;
        player.seek(match direction {
            SeekDirection::Forward => now + secs,
            SeekDirection::Backward => now - secs,
        });
    };
    match event {
        MediaControlEvent::Toggle => player.toggle(),
        MediaControlEvent::Play => {
            if !player.state().playing {
                player.toggle();
            }
        }
        MediaControlEvent::Pause | MediaControlEvent::Stop => {
            if player.state().playing {
                player.toggle();
            }
        }
        MediaControlEvent::Next => player.next(),
        MediaControlEvent::Previous => player.previous(),
        MediaControlEvent::Seek(direction) => relative(direction, SEEK_STEP_SECS),
        MediaControlEvent::SeekBy(direction, by) => relative(direction, by.as_secs_f64()),
        MediaControlEvent::SetPosition(MediaPosition(at)) => player.seek(at.as_secs_f64()),
        MediaControlEvent::SetVolume(v) => player.set_volume(v.clamp(0.0, 1.0) as f32),
        MediaControlEvent::SetShuffle(on) => player.set_shuffle(on),
        MediaControlEvent::Raise => {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.show();
                let _ = window.set_focus();
            }
        }
        MediaControlEvent::Quit => app.exit(0),
        _ => {}
    }
}
