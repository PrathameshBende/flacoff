mod db;
mod media;
mod player;
mod queue;
mod scanner;

use std::collections::HashSet;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;

use tauri::{AppHandle, Emitter, Manager, State};

use db::{Album, Db, Playlist, Track};
use player::{Events, Player, PlayerState, Progress};
use queue::{PlayContext, Repeat};

struct AppState {
    db: Arc<Db>,
    player: Arc<Player>,
    cover_dir: PathBuf,
    scanning: Arc<AtomicBool>,
}

/// Sends player updates to the window and to the desktop's media controls.
struct TauriEvents {
    app: AppHandle,
    media: Arc<media::Media>,
}

impl Events for TauriEvents {
    fn state(&self, state: &PlayerState) {
        let _ = self.app.emit("player:state", state);
        self.media.state(state);
    }
    fn progress(&self, progress: &Progress) {
        let _ = self.app.emit("player:progress", progress);
        self.media.progress(progress);
    }
    fn volume(&self, volume: f32) {
        let _ = self.app.emit("player:volume", volume);
        self.media.volume(volume);
    }
    fn error(&self, message: &str) {
        eprintln!("flacoff: {message}");
        let _ = self.app.emit("player:error", message);
    }
}

type CmdResult<T> = Result<T, String>;

// ---- library ------------------------------------------------------------------

#[tauri::command]
async fn get_tracks(state: State<'_, AppState>) -> CmdResult<Vec<Track>> {
    state.db.all_tracks()
}

#[tauri::command]
async fn get_albums(state: State<'_, AppState>) -> CmdResult<Vec<Album>> {
    state.db.albums()
}

#[tauri::command]
async fn get_recent_albums(state: State<'_, AppState>, limit: u32) -> CmdResult<Vec<Album>> {
    state.db.recent_albums(limit)
}

#[tauri::command]
async fn get_album_tracks(state: State<'_, AppState>, album: String, album_artist: String) -> CmdResult<Vec<Track>> {
    state.db.album_tracks(&album, &album_artist)
}

#[tauri::command]
async fn get_folders(state: State<'_, AppState>) -> CmdResult<Vec<String>> {
    state.db.folders()
}

#[tauri::command]
async fn add_folder(app: AppHandle, state: State<'_, AppState>, path: String) -> CmdResult<()> {
    state.db.add_folder(&path)?;
    start_scan(app, &state, vec![path])
}

#[tauri::command]
async fn rescan_library(app: AppHandle, state: State<'_, AppState>) -> CmdResult<()> {
    let folders = state.db.folders()?;
    start_scan(app, &state, folders)
}

#[tauri::command]
async fn remove_folder(app: AppHandle, state: State<'_, AppState>, path: String) -> CmdResult<()> {
    state.db.remove_folder(&path)?;
    after_library_change(&app, &state.db, &state.player);
    Ok(())
}

fn after_library_change(app: &AppHandle, db: &Db, player: &Player) {
    if let Ok(tracks) = db.all_tracks() {
        let alive: HashSet<i64> = tracks.iter().map(|t| t.id).collect();
        player.prune(&alive);
    }
    let _ = app.emit("library:changed", ());
}

/// Scan folders on a background thread, emitting `library:scan` progress events.
fn start_scan(app: AppHandle, state: &AppState, folders: Vec<String>) -> CmdResult<()> {
    if folders.is_empty() {
        return Ok(());
    }
    if state.scanning.swap(true, Ordering::SeqCst) {
        return Err("A scan is already running".into());
    }
    let db = state.db.clone();
    let player = state.player.clone();
    let cover_dir = state.cover_dir.clone();
    let scanning = state.scanning.clone();
    std::thread::spawn(move || {
        for folder in &folders {
            let result = scanner::scan_folder(db.path(), &cover_dir, folder, |p| {
                let _ = app.emit("library:scan", p);
            });
            if let Err(e) = result {
                let _ = app.emit("player:error", format!("Scanning {folder} failed: {e}"));
            }
        }
        scanning.store(false, Ordering::SeqCst);
        after_library_change(&app, &db, &player);
    });
    Ok(())
}

// ---- playlists ------------------------------------------------------------------

#[tauri::command]
async fn get_playlists(state: State<'_, AppState>) -> CmdResult<Vec<Playlist>> {
    state.db.playlists()
}

#[tauri::command]
async fn get_playlist_tracks(state: State<'_, AppState>, playlist_id: i64) -> CmdResult<Vec<Track>> {
    state.db.playlist_tracks(playlist_id)
}

#[tauri::command]
async fn create_playlist(state: State<'_, AppState>, name: String, track_ids: Option<Vec<i64>>) -> CmdResult<i64> {
    let id = state.db.create_playlist(&name)?;
    if let Some(ids) = track_ids {
        state.db.add_to_playlist(id, &ids)?;
    }
    Ok(id)
}

#[tauri::command]
async fn rename_playlist(state: State<'_, AppState>, playlist_id: i64, name: String) -> CmdResult<()> {
    state.db.rename_playlist(playlist_id, &name)
}

#[tauri::command]
async fn delete_playlist(state: State<'_, AppState>, playlist_id: i64) -> CmdResult<()> {
    state.db.delete_playlist(playlist_id)
}

#[tauri::command]
async fn add_to_playlist(state: State<'_, AppState>, playlist_id: i64, track_ids: Vec<i64>) -> CmdResult<usize> {
    state.db.add_to_playlist(playlist_id, &track_ids)
}

#[tauri::command]
async fn remove_from_playlist(state: State<'_, AppState>, playlist_id: i64, track_id: i64) -> CmdResult<()> {
    state.db.remove_from_playlist(playlist_id, track_id)
}

// ---- liked songs & history -----------------------------------------------------------

#[tauri::command]
async fn get_liked_ids(state: State<'_, AppState>) -> CmdResult<Vec<i64>> {
    state.db.liked_ids()
}

#[tauri::command]
async fn get_liked_tracks(state: State<'_, AppState>) -> CmdResult<Vec<Track>> {
    state.db.liked_tracks()
}

#[tauri::command]
async fn set_liked(app: AppHandle, state: State<'_, AppState>, track_ids: Vec<i64>, liked: bool) -> CmdResult<()> {
    state.db.set_liked(&track_ids, liked)?;
    let _ = app.emit("library:liked", ());
    Ok(())
}

/// Recently played contexts (albums, playlists, artists, ...), newest first.
#[tauri::command]
async fn get_recents(state: State<'_, AppState>, limit: u32) -> CmdResult<Vec<PlayContext>> {
    Ok(state
        .db
        .recents(limit)?
        .iter()
        .filter_map(|p| serde_json::from_str(p).ok())
        .collect())
}

// ---- playback ---------------------------------------------------------------------

#[tauri::command]
async fn play(state: State<'_, AppState>, track_ids: Vec<i64>, start: usize, context: PlayContext) -> CmdResult<()> {
    let tracks = state.db.tracks_by_ids(&track_ids)?;
    // Unknown ids are skipped, so map the start index onto the surviving tracks.
    let start_id = track_ids.get(start).copied();
    let start = tracks.iter().position(|t| Some(t.id) == start_id).unwrap_or(0);
    if let Some(key) = context.recent_key() {
        if let Ok(payload) = serde_json::to_string(&context) {
            let _ = state.db.record_recent(&key, &payload);
        }
    }
    state.player.play_tracks(tracks, start, context);
    Ok(())
}

#[tauri::command]
fn toggle_play(state: State<'_, AppState>) {
    state.player.toggle();
}

#[tauri::command]
fn next_track(state: State<'_, AppState>) {
    state.player.next();
}

#[tauri::command]
fn previous_track(state: State<'_, AppState>) {
    state.player.previous();
}

#[tauri::command]
fn seek(state: State<'_, AppState>, position: f64) {
    state.player.seek(position);
}

#[tauri::command]
fn set_volume(state: State<'_, AppState>, volume: f32) {
    state.player.set_volume(volume);
}

#[tauri::command]
fn set_shuffle(state: State<'_, AppState>, shuffle: bool) {
    state.player.set_shuffle(shuffle);
}

#[tauri::command]
fn set_repeat(state: State<'_, AppState>, repeat: Repeat) {
    state.player.set_repeat(repeat);
}

#[tauri::command]
async fn enqueue(state: State<'_, AppState>, track_ids: Vec<i64>, next: bool) -> CmdResult<()> {
    let tracks = state.db.tracks_by_ids(&track_ids)?;
    state.player.enqueue(tracks, next);
    Ok(())
}

#[tauri::command]
fn remove_from_queue(state: State<'_, AppState>, index: usize) {
    state.player.remove_from_queue(index);
}

#[tauri::command]
fn clear_queue(state: State<'_, AppState>) {
    state.player.clear_queue();
}

#[tauri::command]
fn skip_to(state: State<'_, AppState>, up_next: bool, index: usize) {
    state.player.skip_to(up_next, index);
}

#[tauri::command]
fn get_player_state(state: State<'_, AppState>) -> PlayerState {
    state.player.state()
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .setup(|app| {
            let data_dir = app.path().app_data_dir()?;
            let cover_dir = app.path().app_cache_dir()?.join("covers");
            std::fs::create_dir_all(&data_dir)?;
            std::fs::create_dir_all(&cover_dir)?;
            let db = Arc::new(Db::open(&data_dir.join("library.db"))?);
            let media = Arc::new(media::Media::new(app.handle()));
            let events = TauriEvents { app: app.handle().clone(), media: media.clone() };
            let player = Player::new(db.clone(), Box::new(events));
            media.state(&player.state());
            app.manage(AppState { db, player, cover_dir, scanning: Arc::new(AtomicBool::new(false)) });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            get_tracks,
            get_albums,
            get_recent_albums,
            get_album_tracks,
            get_folders,
            add_folder,
            rescan_library,
            remove_folder,
            get_playlists,
            get_playlist_tracks,
            create_playlist,
            rename_playlist,
            delete_playlist,
            add_to_playlist,
            remove_from_playlist,
            get_liked_ids,
            get_liked_tracks,
            set_liked,
            get_recents,
            play,
            toggle_play,
            next_track,
            previous_track,
            seek,
            set_volume,
            set_shuffle,
            set_repeat,
            enqueue,
            remove_from_queue,
            clear_queue,
            skip_to,
            get_player_state,
        ])
        .run(tauri::generate_context!())
        .expect("error while running Flacoff");
}
