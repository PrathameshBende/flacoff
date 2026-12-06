//! SQLite library storage: tracks, albums (derived), playlists, folders, settings.

use std::collections::{HashMap, HashSet};
use std::path::Path;
use std::sync::Mutex;

use rusqlite::{params, Connection, OptionalExtension};
use serde::Serialize;

pub type DbResult<T> = Result<T, String>;

fn err(e: impl std::fmt::Display) -> String {
    e.to_string()
}

#[derive(Debug, Clone, Serialize, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct Track {
    pub id: i64,
    pub path: String,
    pub title: String,
    pub artist: String,
    pub album: String,
    pub album_artist: String,
    pub duration: f64,
    pub track_no: u32,
    pub disc_no: u32,
    pub year: u32,
    pub genre: String,
    pub cover: Option<String>,
    /// When the track entered the library, or the playlist / Liked Songs for those lists.
    pub added_at: i64,
    pub play_count: u32,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Album {
    pub title: String,
    pub artist: String,
    pub year: u32,
    pub cover: Option<String>,
    pub track_count: u32,
    pub duration: f64,
    pub added_at: i64,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Playlist {
    pub id: i64,
    pub name: String,
    pub track_count: u32,
    pub duration: f64,
    pub cover: Option<String>,
    pub created_at: i64,
}

/// Metadata the scanner extracted from one file, ready to upsert.
#[derive(Debug, Clone)]
pub struct NewTrack {
    pub path: String,
    pub title: String,
    pub artist: String,
    pub album: String,
    pub album_artist: String,
    pub duration: f64,
    pub track_no: u32,
    pub disc_no: u32,
    pub year: u32,
    pub genre: String,
    pub cover: Option<String>,
    pub mtime: i64,
}

pub const UNKNOWN_ALBUM: &str = "Unknown Album";
pub const UNKNOWN_ARTIST: &str = "Unknown Artist";

const TRACK_COLS: &str = "t.id, t.path, t.title, t.artist, t.album, t.album_artist, t.duration, \
                          t.track_no, t.disc_no, t.year, t.genre, t.cover, t.added_at, t.play_count";

/// Same columns, but with `added_at` taken from another table (playlist / likes).
fn track_cols_added(added: &str) -> String {
    TRACK_COLS.replace("t.added_at", added)
}

fn row_to_track(r: &rusqlite::Row) -> rusqlite::Result<Track> {
    Ok(Track {
        id: r.get(0)?,
        path: r.get(1)?,
        title: r.get(2)?,
        artist: r.get(3)?,
        album: r.get(4)?,
        album_artist: r.get(5)?,
        duration: r.get(6)?,
        track_no: r.get(7)?,
        disc_no: r.get(8)?,
        year: r.get(9)?,
        genre: r.get(10)?,
        cover: r.get(11)?,
        added_at: r.get(12)?,
        play_count: r.get(13)?,
    })
}

pub fn open_connection(path: &Path) -> DbResult<Connection> {
    let conn = Connection::open(path).map_err(err)?;
    conn.execute_batch(
        "PRAGMA journal_mode = WAL;
         PRAGMA foreign_keys = ON;
         PRAGMA busy_timeout = 5000;",
    )
    .map_err(err)?;
    Ok(conn)
}

pub struct Db {
    conn: Mutex<Connection>,
    path: std::path::PathBuf,
}

impl Db {
    pub fn open(path: &Path) -> DbResult<Self> {
        let conn = open_connection(path)?;
        conn.execute_batch(
            "CREATE TABLE IF NOT EXISTS tracks (
                id           INTEGER PRIMARY KEY,
                path         TEXT NOT NULL UNIQUE,
                title        TEXT NOT NULL,
                artist       TEXT NOT NULL,
                album        TEXT NOT NULL,
                album_artist TEXT NOT NULL,
                duration     REAL NOT NULL DEFAULT 0,
                track_no     INTEGER NOT NULL DEFAULT 0,
                disc_no      INTEGER NOT NULL DEFAULT 0,
                year         INTEGER NOT NULL DEFAULT 0,
                genre        TEXT NOT NULL DEFAULT '',
                cover        TEXT,
                mtime        INTEGER NOT NULL DEFAULT 0,
                added_at     INTEGER NOT NULL DEFAULT (strftime('%s','now'))
            );
            CREATE INDEX IF NOT EXISTS idx_tracks_album ON tracks(album, album_artist);
            CREATE TABLE IF NOT EXISTS folders (path TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS playlists (
                id         INTEGER PRIMARY KEY,
                name       TEXT NOT NULL UNIQUE,
                created_at INTEGER NOT NULL DEFAULT (strftime('%s','now'))
            );
            CREATE TABLE IF NOT EXISTS playlist_tracks (
                playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
                track_id    INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
                position    INTEGER NOT NULL,
                PRIMARY KEY (playlist_id, track_id)
            );
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);",
        )
        .map_err(err)?;
        migrate(&conn)?;
        Ok(Self { conn: Mutex::new(conn), path: path.to_path_buf() })
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    fn with<T>(&self, f: impl FnOnce(&Connection) -> rusqlite::Result<T>) -> DbResult<T> {
        let conn = self.conn.lock().map_err(err)?;
        f(&conn).map_err(err)
    }

    fn query_tracks(&self, sql: &str, p: impl rusqlite::Params) -> DbResult<Vec<Track>> {
        self.with(|c| {
            let mut stmt = c.prepare(sql)?;
            let rows = stmt.query_map(p, row_to_track)?;
            rows.collect()
        })
    }

    // ---- tracks -------------------------------------------------------------

    pub fn all_tracks(&self) -> DbResult<Vec<Track>> {
        self.query_tracks(
            &format!(
                "SELECT {TRACK_COLS} FROM tracks t
                 ORDER BY t.artist COLLATE NOCASE, t.album COLLATE NOCASE, t.disc_no, t.track_no, t.title COLLATE NOCASE"
            ),
            [],
        )
    }

    /// Fetch tracks by id, preserving the order of `ids` and skipping unknown ids.
    pub fn tracks_by_ids(&self, ids: &[i64]) -> DbResult<Vec<Track>> {
        if ids.is_empty() {
            return Ok(vec![]);
        }
        let placeholders = vec!["?"; ids.len()].join(",");
        let found = self.query_tracks(
            &format!("SELECT {TRACK_COLS} FROM tracks t WHERE t.id IN ({placeholders})"),
            rusqlite::params_from_iter(ids.iter()),
        )?;
        let by_id: HashMap<i64, Track> = found.into_iter().map(|t| (t.id, t)).collect();
        Ok(ids.iter().filter_map(|id| by_id.get(id).cloned()).collect())
    }

    // ---- albums -------------------------------------------------------------

    fn query_albums(&self, order_limit: &str) -> DbResult<Vec<Album>> {
        self.with(|c| {
            let mut stmt = c.prepare(&format!(
                "SELECT album, album_artist, MAX(year), MIN(cover), COUNT(*), SUM(duration), MAX(added_at)
                 FROM tracks WHERE album != ?1
                 GROUP BY album, album_artist {order_limit}"
            ))?;
            let rows = stmt.query_map([UNKNOWN_ALBUM], |r| {
                Ok(Album {
                    title: r.get(0)?,
                    artist: r.get(1)?,
                    year: r.get(2)?,
                    cover: r.get(3)?,
                    track_count: r.get(4)?,
                    duration: r.get(5)?,
                    added_at: r.get(6)?,
                })
            })?;
            rows.collect()
        })
    }

    pub fn albums(&self) -> DbResult<Vec<Album>> {
        self.query_albums("ORDER BY album COLLATE NOCASE, album_artist COLLATE NOCASE")
    }

    pub fn recent_albums(&self, limit: u32) -> DbResult<Vec<Album>> {
        self.query_albums(&format!("ORDER BY MAX(added_at) DESC, album COLLATE NOCASE LIMIT {limit}"))
    }

    /// Tracks of one album. Albums are identified by (title, album artist) so two
    /// different "Greatest Hits" never get merged.
    pub fn album_tracks(&self, album: &str, album_artist: &str) -> DbResult<Vec<Track>> {
        self.query_tracks(
            &format!(
                "SELECT {TRACK_COLS} FROM tracks t WHERE t.album = ?1 AND t.album_artist = ?2
                 ORDER BY t.disc_no, t.track_no, t.title COLLATE NOCASE"
            ),
            params![album, album_artist],
        )
    }

    // ---- playlists ----------------------------------------------------------

    pub fn playlists(&self) -> DbResult<Vec<Playlist>> {
        self.with(|c| {
            let mut stmt = c.prepare(
                "SELECT p.id, p.name, COUNT(t.id), COALESCE(SUM(t.duration), 0),
                        (SELECT t2.cover FROM playlist_tracks pt2 JOIN tracks t2 ON t2.id = pt2.track_id
                         WHERE pt2.playlist_id = p.id AND t2.cover IS NOT NULL ORDER BY pt2.position LIMIT 1),
                        p.created_at
                 FROM playlists p
                 LEFT JOIN playlist_tracks pt ON pt.playlist_id = p.id
                 LEFT JOIN tracks t ON t.id = pt.track_id
                 GROUP BY p.id ORDER BY p.name COLLATE NOCASE",
            )?;
            let rows = stmt.query_map([], |r| {
                Ok(Playlist {
                    id: r.get(0)?,
                    name: r.get(1)?,
                    track_count: r.get(2)?,
                    duration: r.get(3)?,
                    cover: r.get(4)?,
                    created_at: r.get(5)?,
                })
            })?;
            rows.collect()
        })
    }

    pub fn playlist_tracks(&self, playlist_id: i64) -> DbResult<Vec<Track>> {
        self.query_tracks(
            &format!(
                "SELECT {} FROM tracks t JOIN playlist_tracks pt ON pt.track_id = t.id
                 WHERE pt.playlist_id = ?1 ORDER BY pt.position",
                track_cols_added("pt.added_at")
            ),
            [playlist_id],
        )
    }

    pub fn create_playlist(&self, name: &str) -> DbResult<i64> {
        let name = name.trim();
        if name.is_empty() {
            return Err("Playlist name cannot be empty".into());
        }
        let conn = self.conn.lock().map_err(err)?;
        match conn.execute("INSERT INTO playlists (name) VALUES (?1)", [name]) {
            Ok(_) => Ok(conn.last_insert_rowid()),
            Err(rusqlite::Error::SqliteFailure(e, _))
                if e.code == rusqlite::ErrorCode::ConstraintViolation =>
            {
                Err(format!("A playlist named \"{name}\" already exists"))
            }
            Err(e) => Err(err(e)),
        }
    }

    pub fn rename_playlist(&self, playlist_id: i64, name: &str) -> DbResult<()> {
        let name = name.trim();
        if name.is_empty() {
            return Err("Playlist name cannot be empty".into());
        }
        self.with(|c| c.execute("UPDATE playlists SET name = ?1 WHERE id = ?2", params![name, playlist_id]))
            .map_err(|e| {
                if e.contains("UNIQUE") {
                    format!("A playlist named \"{name}\" already exists")
                } else {
                    e
                }
            })?;
        Ok(())
    }

    pub fn delete_playlist(&self, playlist_id: i64) -> DbResult<()> {
        self.with(|c| c.execute("DELETE FROM playlists WHERE id = ?1", [playlist_id]))?;
        Ok(())
    }

    /// Append tracks to a playlist; tracks already in it are left where they are.
    pub fn add_to_playlist(&self, playlist_id: i64, track_ids: &[i64]) -> DbResult<usize> {
        let mut conn = self.conn.lock().map_err(err)?;
        let tx = conn.transaction().map_err(err)?;
        let mut added = 0;
        {
            let mut stmt = tx
                .prepare(
                    "INSERT OR IGNORE INTO playlist_tracks (playlist_id, track_id, position, added_at)
                     SELECT ?1, ?2, COALESCE(MAX(position), 0) + 1, strftime('%s','now')
                     FROM playlist_tracks WHERE playlist_id = ?1",
                )
                .map_err(err)?;
            for id in track_ids {
                added += stmt.execute(params![playlist_id, id]).map_err(err)?;
            }
        }
        tx.commit().map_err(err)?;
        Ok(added)
    }

    pub fn remove_from_playlist(&self, playlist_id: i64, track_id: i64) -> DbResult<()> {
        self.with(|c| {
            c.execute(
                "DELETE FROM playlist_tracks WHERE playlist_id = ?1 AND track_id = ?2",
                params![playlist_id, track_id],
            )
        })?;
        Ok(())
    }

    // ---- liked songs ----------------------------------------------------------

    pub fn liked_ids(&self) -> DbResult<Vec<i64>> {
        self.with(|c| {
            let mut stmt = c.prepare("SELECT track_id FROM liked_tracks")?;
            let rows = stmt.query_map([], |r| r.get(0))?;
            rows.collect()
        })
    }

    /// Most recently liked first, like the streaming apps.
    pub fn liked_tracks(&self) -> DbResult<Vec<Track>> {
        self.query_tracks(
            &format!(
                "SELECT {} FROM tracks t JOIN liked_tracks l ON l.track_id = t.id ORDER BY l.liked_at DESC, t.id",
                track_cols_added("l.liked_at")
            ),
            [],
        )
    }

    pub fn set_liked(&self, track_ids: &[i64], liked: bool) -> DbResult<()> {
        let mut conn = self.conn.lock().map_err(err)?;
        let tx = conn.transaction().map_err(err)?;
        {
            let sql = if liked {
                "INSERT OR IGNORE INTO liked_tracks (track_id, liked_at) VALUES (?1, strftime('%s','now'))"
            } else {
                "DELETE FROM liked_tracks WHERE track_id = ?1"
            };
            let mut stmt = tx.prepare(sql).map_err(err)?;
            for id in track_ids {
                stmt.execute([id]).map_err(err)?;
            }
        }
        tx.commit().map_err(err)
    }

    // ---- listening history ------------------------------------------------------

    pub fn record_play(&self, track_id: i64) -> DbResult<()> {
        self.with(|c| c.execute("UPDATE tracks SET play_count = play_count + 1 WHERE id = ?1", [track_id]))?;
        Ok(())
    }

    /// Remember that a context (album, playlist, ...) was played, keyed so each
    /// appears once. `payload` is the serialized context.
    pub fn record_recent(&self, key: &str, payload: &str) -> DbResult<()> {
        self.with(|c| {
            c.execute(
                // Millisecond timestamps so quick successive plays keep their order.
                "INSERT OR REPLACE INTO recents (key, payload, played_at)
                 VALUES (?1, ?2, CAST((julianday('now') - 2440587.5) * 86400000 AS INTEGER))",
                params![key, payload],
            )?;
            c.execute(
                "DELETE FROM recents WHERE key NOT IN (SELECT key FROM recents ORDER BY played_at DESC, rowid DESC LIMIT 50)",
                [],
            )
        })?;
        Ok(())
    }

    pub fn recents(&self, limit: u32) -> DbResult<Vec<String>> {
        self.with(|c| {
            let mut stmt = c.prepare("SELECT payload FROM recents ORDER BY played_at DESC, rowid DESC LIMIT ?1")?;
            let rows = stmt.query_map([limit], |r| r.get(0))?;
            rows.collect()
        })
    }

    // ---- folders ------------------------------------------------------------

    pub fn folders(&self) -> DbResult<Vec<String>> {
        self.with(|c| {
            let mut stmt = c.prepare("SELECT path FROM folders ORDER BY path")?;
            let rows = stmt.query_map([], |r| r.get(0))?;
            rows.collect()
        })
    }

    pub fn add_folder(&self, path: &str) -> DbResult<()> {
        self.with(|c| c.execute("INSERT OR IGNORE INTO folders (path) VALUES (?1)", [path]))?;
        Ok(())
    }

    /// Forget a folder and every track under it.
    pub fn remove_folder(&self, path: &str) -> DbResult<usize> {
        let prefix = folder_prefix(path);
        self.with(|c| {
            c.execute("DELETE FROM folders WHERE path = ?1", [path])?;
            c.execute("DELETE FROM tracks WHERE substr(path, 1, length(?1)) = ?1", [&prefix])
        })
    }

    // ---- settings -----------------------------------------------------------

    pub fn setting(&self, key: &str) -> Option<String> {
        self.with(|c| {
            c.query_row("SELECT value FROM settings WHERE key = ?1", [key], |r| r.get(0))
                .optional()
        })
        .ok()
        .flatten()
    }

    pub fn set_setting(&self, key: &str, value: &str) -> DbResult<()> {
        self.with(|c| {
            c.execute(
                "INSERT INTO settings (key, value) VALUES (?1, ?2)
                 ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                params![key, value],
            )
        })?;
        Ok(())
    }
}

/// Schema upgrades, tracked with `PRAGMA user_version`.
fn migrate(conn: &Connection) -> DbResult<()> {
    let version: i64 = conn.query_row("PRAGMA user_version", [], |r| r.get(0)).map_err(err)?;
    if version < 2 {
        conn.execute_batch(
            "BEGIN;
             ALTER TABLE playlist_tracks ADD COLUMN added_at INTEGER NOT NULL DEFAULT 0;
             ALTER TABLE tracks ADD COLUMN play_count INTEGER NOT NULL DEFAULT 0;
             CREATE TABLE IF NOT EXISTS liked_tracks (
                 track_id INTEGER PRIMARY KEY REFERENCES tracks(id) ON DELETE CASCADE,
                 liked_at INTEGER NOT NULL
             );
             CREATE TABLE IF NOT EXISTS recents (
                 key       TEXT PRIMARY KEY,
                 payload   TEXT NOT NULL,
                 played_at INTEGER NOT NULL
             );
             PRAGMA user_version = 2;
             COMMIT;",
        )
        .map_err(err)?;
    }
    Ok(())
}

/// `path` with exactly one trailing separator, so "/music" never matches "/music2/...".
pub fn folder_prefix(path: &str) -> String {
    let trimmed = path.trim_end_matches('/');
    format!("{trimmed}/")
}

// ---- scanner-side helpers (operate on their own connection) -----------------

/// path -> mtime for every known track under `folder`.
pub fn known_mtimes(conn: &Connection, folder: &str) -> DbResult<HashMap<String, i64>> {
    let prefix = folder_prefix(folder);
    let mut stmt = conn
        .prepare("SELECT path, mtime FROM tracks WHERE substr(path, 1, length(?1)) = ?1")
        .map_err(err)?;
    let rows = stmt
        .query_map([&prefix], |r| Ok((r.get::<_, String>(0)?, r.get::<_, i64>(1)?)))
        .map_err(err)?;
    rows.collect::<rusqlite::Result<_>>().map_err(err)
}

/// Insert or update by path. Updating keeps the row id (so playlists keep the
/// track) and keeps the original `added_at`.
pub fn upsert_track(conn: &Connection, t: &NewTrack) -> DbResult<()> {
    conn.prepare_cached(
        "INSERT INTO tracks (path, title, artist, album, album_artist, duration, track_no, disc_no, year, genre, cover, mtime)
         VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12)
         ON CONFLICT(path) DO UPDATE SET
            title = excluded.title, artist = excluded.artist, album = excluded.album,
            album_artist = excluded.album_artist, duration = excluded.duration,
            track_no = excluded.track_no, disc_no = excluded.disc_no, year = excluded.year,
            genre = excluded.genre, cover = excluded.cover, mtime = excluded.mtime",
    )
    .and_then(|mut s| {
        s.execute(params![
            t.path, t.title, t.artist, t.album, t.album_artist, t.duration, t.track_no,
            t.disc_no, t.year, t.genre, t.cover, t.mtime
        ])
    })
    .map_err(err)?;
    Ok(())
}

/// Delete tracks under `folder` whose files were not seen in the latest scan.
pub fn delete_missing(conn: &Connection, folder: &str, seen: &HashSet<String>) -> DbResult<usize> {
    let known = known_mtimes(conn, folder)?;
    let mut removed = 0;
    let mut stmt = conn.prepare("DELETE FROM tracks WHERE path = ?1").map_err(err)?;
    for path in known.keys().filter(|p| !seen.contains(*p)) {
        removed += stmt.execute([path]).map_err(err)?;
    }
    Ok(removed)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_db() -> (Db, std::path::PathBuf) {
        let dir = std::env::temp_dir().join(format!(
            "flacoff-test-{}-{}",
            std::process::id(),
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()
        ));
        std::fs::create_dir_all(&dir).unwrap();
        (Db::open(&dir.join("t.db")).unwrap(), dir)
    }

    fn nt(path: &str, title: &str, album: &str, artist: &str, n: u32) -> NewTrack {
        NewTrack {
            path: path.into(),
            title: title.into(),
            artist: artist.into(),
            album: album.into(),
            album_artist: artist.into(),
            duration: 100.0,
            track_no: n,
            disc_no: 1,
            year: 2020,
            genre: String::new(),
            cover: None,
            mtime: 1,
        }
    }

    #[test]
    fn rescan_keeps_ids_and_playlists() {
        let (db, dir) = temp_db();
        let conn = open_connection(db.path()).unwrap();
        upsert_track(&conn, &nt("/m/a.flac", "A", "X", "Art", 1)).unwrap();
        let id = db.all_tracks().unwrap()[0].id;
        let pl = db.create_playlist("Mix").unwrap();
        db.add_to_playlist(pl, &[id]).unwrap();
        // Re-scan with changed tags.
        upsert_track(&conn, &nt("/m/a.flac", "A (remaster)", "X", "Art", 1)).unwrap();
        let tracks = db.playlist_tracks(pl).unwrap();
        assert_eq!(tracks.len(), 1);
        assert_eq!(tracks[0].id, id);
        assert_eq!(tracks[0].title, "A (remaster)");
        std::fs::remove_dir_all(dir).ok();
    }

    #[test]
    fn same_album_name_different_artists_not_merged() {
        let (db, dir) = temp_db();
        let conn = open_connection(db.path()).unwrap();
        upsert_track(&conn, &nt("/m/1.flac", "One", "Greatest Hits", "Alpha", 1)).unwrap();
        upsert_track(&conn, &nt("/m/2.flac", "Two", "Greatest Hits", "Beta", 1)).unwrap();
        assert_eq!(db.albums().unwrap().len(), 2);
        assert_eq!(db.album_tracks("Greatest Hits", "Alpha").unwrap().len(), 1);
        std::fs::remove_dir_all(dir).ok();
    }

    #[test]
    fn likes_recents_and_play_counts() {
        let (db, dir) = temp_db();
        let conn = open_connection(db.path()).unwrap();
        upsert_track(&conn, &nt("/m/a.flac", "A", "X", "Art", 1)).unwrap();
        upsert_track(&conn, &nt("/m/b.flac", "B", "X", "Art", 2)).unwrap();
        let ids: Vec<i64> = db.all_tracks().unwrap().iter().map(|t| t.id).collect();
        db.set_liked(&ids, true).unwrap();
        db.set_liked(&ids[..1], false).unwrap();
        assert_eq!(db.liked_ids().unwrap(), vec![ids[1]]);
        assert!(db.liked_tracks().unwrap()[0].added_at > 0);
        db.record_play(ids[0]).unwrap();
        db.record_play(ids[0]).unwrap();
        assert_eq!(db.tracks_by_ids(&ids[..1]).unwrap()[0].play_count, 2);
        db.record_recent("album:X", "{\"a\":1}").unwrap();
        db.record_recent("liked", "{\"b\":2}").unwrap();
        db.record_recent("album:X", "{\"a\":3}").unwrap();
        let r = db.recents(10).unwrap();
        assert_eq!(r.len(), 2);
        assert_eq!(r[0], "{\"a\":3}");
        // Reopening must not re-run the migration.
        drop(db);
        let db = Db::open(&dir.join("t.db")).unwrap();
        assert_eq!(db.liked_ids().unwrap().len(), 1);
        std::fs::remove_dir_all(dir).ok();
    }

    #[test]
    fn deleting_playlist_and_missing_tracks_cascades() {
        let (db, dir) = temp_db();
        let conn = open_connection(db.path()).unwrap();
        upsert_track(&conn, &nt("/m/a.flac", "A", "X", "Art", 1)).unwrap();
        upsert_track(&conn, &nt("/m2/b.flac", "B", "X", "Art", 2)).unwrap();
        let ids: Vec<i64> = db.all_tracks().unwrap().iter().map(|t| t.id).collect();
        let pl = db.create_playlist("P").unwrap();
        assert!(db.create_playlist("P").is_err());
        db.add_to_playlist(pl, &ids).unwrap();
        // "/m" prefix must not touch "/m2".
        let removed = delete_missing(&conn, "/m", &HashSet::new()).unwrap();
        assert_eq!(removed, 1);
        assert_eq!(db.playlist_tracks(pl).unwrap().len(), 1);
        db.delete_playlist(pl).unwrap();
        assert!(db.playlists().unwrap().is_empty());
        std::fs::remove_dir_all(dir).ok();
    }
}
