//! Walks a music folder, reads FLAC metadata + cover art, and upserts into the DB.

use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::time::UNIX_EPOCH;

use lofty::picture::{MimeType, PictureType};
use lofty::prelude::*;
use lofty::tag::Tag;
use serde::Serialize;
use walkdir::WalkDir;

use crate::db::{self, NewTrack, UNKNOWN_ALBUM, UNKNOWN_ARTIST};

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ScanProgress {
    pub folder: String,
    pub done: usize,
    pub total: usize,
    pub finished: bool,
    pub added: usize,
    pub removed: usize,
    pub failed: usize,
}

const FOLDER_ART: &[&str] = &["cover", "folder", "front", "album", "albumart"];
const BATCH: usize = 200;

pub fn is_audio_file(path: &Path) -> bool {
    path.extension()
        .and_then(|e| e.to_str())
        .is_some_and(|e| e.eq_ignore_ascii_case("flac"))
}

/// Scan `folder` in the calling thread. Unchanged files (same mtime) are skipped,
/// files that disappeared are removed. `on_progress` is called periodically.
pub fn scan_folder(
    db_path: &Path,
    cover_dir: &Path,
    folder: &str,
    mut on_progress: impl FnMut(&ScanProgress),
) -> Result<ScanProgress, String> {
    std::fs::create_dir_all(cover_dir).map_err(|e| e.to_string())?;
    let mut conn = db::open_connection(db_path)?;

    let files: Vec<PathBuf> = WalkDir::new(folder)
        .follow_links(true)
        .into_iter()
        .filter_map(Result::ok)
        .filter(|e| e.file_type().is_file() && is_audio_file(e.path()))
        .map(|e| e.into_path())
        .collect();

    let known = db::known_mtimes(&conn, folder)?;
    let mut progress = ScanProgress {
        folder: folder.to_string(),
        done: 0,
        total: files.len(),
        finished: false,
        added: 0,
        removed: 0,
        failed: 0,
    };
    on_progress(&progress);

    let mut seen = HashSet::with_capacity(files.len());
    let mut folder_art_cache: HashMap<PathBuf, Option<String>> = HashMap::new();

    for chunk in files.chunks(BATCH) {
        let tx = conn.transaction().map_err(|e| e.to_string())?;
        for path in chunk {
            let path_str = path.to_string_lossy().into_owned();
            seen.insert(path_str.clone());
            let mtime = file_mtime(path);
            if known.get(&path_str) == Some(&mtime) {
                continue; // unchanged since last scan
            }
            match read_track(path, &path_str, mtime, cover_dir, &mut folder_art_cache) {
                Ok(t) => {
                    db::upsert_track(&tx, &t)?;
                    if !known.contains_key(&path_str) {
                        progress.added += 1;
                    }
                }
                Err(e) => {
                    progress.failed += 1;
                    eprintln!("flacoff: skipping {path_str}: {e}");
                }
            }
        }
        tx.commit().map_err(|e| e.to_string())?;
        progress.done += chunk.len();
        on_progress(&progress);
    }

    progress.removed = db::delete_missing(&conn, folder, &seen)?;
    progress.finished = true;
    on_progress(&progress);
    Ok(progress)
}

fn file_mtime(path: &Path) -> i64 {
    std::fs::metadata(path)
        .and_then(|m| m.modified())
        .ok()
        .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
        .map(|d| d.as_secs() as i64)
        .unwrap_or(0)
}

fn read_track(
    path: &Path,
    path_str: &str,
    mtime: i64,
    cover_dir: &Path,
    folder_art_cache: &mut HashMap<PathBuf, Option<String>>,
) -> Result<NewTrack, String> {
    let tagged = lofty::read_from_path(path).map_err(|e| e.to_string())?;
    let duration = tagged.properties().duration().as_secs_f64();
    let tag = tagged.primary_tag().or_else(|| tagged.first_tag());

    let text = |f: &dyn Fn(&Tag) -> Option<String>| -> Option<String> {
        tag.and_then(f).map(|s| s.trim().to_string()).filter(|s| !s.is_empty())
    };

    let title = text(&|t| t.title().map(|s| s.into_owned())).unwrap_or_else(|| {
        path.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default()
    });
    let artist = text(&|t| t.artist().map(|s| s.into_owned())).unwrap_or_else(|| UNKNOWN_ARTIST.into());
    let album = text(&|t| t.album().map(|s| s.into_owned())).unwrap_or_else(|| UNKNOWN_ALBUM.into());
    let album_artist =
        text(&|t| t.get_string(ItemKey::AlbumArtist).map(str::to_string)).unwrap_or_else(|| artist.clone());
    let genre = text(&|t| t.genre().map(|s| s.into_owned())).unwrap_or_default();

    // Lenient numeric parsing: odd tags ("unknown", "A1") become 0 instead of
    // dropping the whole file like the old Python scanner did.
    let track_no = tag
        .and_then(|t| t.track().or_else(|| leading_number(t.get_string(ItemKey::TrackNumber)?)))
        .unwrap_or(0);
    let disc_no = tag
        .and_then(|t| t.disk().or_else(|| leading_number(t.get_string(ItemKey::DiscNumber)?)))
        .unwrap_or(0);
    let year = tag
        .and_then(|t| {
            t.date().map(|d| d.year as u32).or_else(|| {
                [ItemKey::RecordingDate, ItemKey::Year, ItemKey::OriginalReleaseDate]
                    .into_iter()
                    .find_map(|k| t.get_string(k).and_then(find_year))
            })
        })
        .unwrap_or(0);

    let cover = tag
        .and_then(|t| embedded_cover(t, cover_dir))
        .or_else(|| folder_cover(path, cover_dir, folder_art_cache));

    Ok(NewTrack {
        path: path_str.to_string(),
        title,
        artist,
        album,
        album_artist,
        duration,
        track_no,
        disc_no,
        year,
        genre,
        cover,
        mtime,
    })
}

fn leading_number(s: &str) -> Option<u32> {
    let digits: String = s.trim().chars().take_while(|c| c.is_ascii_digit()).collect();
    digits.parse().ok()
}

/// First plausible 4-digit year anywhere in the string ("2001-05-03", "(c) 1999").
fn find_year(s: &str) -> Option<u32> {
    let b = s.as_bytes();
    (0..b.len().saturating_sub(3)).find_map(|i| {
        let w = &b[i..i + 4];
        if w.iter().all(u8::is_ascii_digit) {
            let y: u32 = std::str::from_utf8(w).ok()?.parse().ok()?;
            (1000..=2999).contains(&y).then_some(y)
        } else {
            None
        }
    })
}

/// Stable 64-bit FNV-1a, used to dedupe cover images by content.
fn fnv1a(data: &[u8]) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
    for &b in data {
        h ^= b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h
}

/// Write image bytes into the cover cache once per unique image; returns its path.
fn store_cover(data: &[u8], ext: &str, cover_dir: &Path) -> Option<String> {
    if data.is_empty() {
        return None;
    }
    let file = cover_dir.join(format!("{:016x}.{ext}", fnv1a(data)));
    if !file.exists() {
        std::fs::write(&file, data).ok()?;
    }
    Some(file.to_string_lossy().into_owned())
}

fn sniff_ext(data: &[u8]) -> &'static str {
    match data {
        [0x89, b'P', b'N', b'G', ..] => "png",
        [b'R', b'I', b'F', b'F', _, _, _, _, b'W', b'E', b'B', b'P', ..] => "webp",
        [b'G', b'I', b'F', ..] => "gif",
        _ => "jpg",
    }
}

fn embedded_cover(tag: &Tag, cover_dir: &Path) -> Option<String> {
    let pics = tag.pictures();
    let pic = pics
        .iter()
        .find(|p| p.pic_type() == PictureType::CoverFront)
        .or_else(|| pics.first())?;
    let ext = match pic.mime_type() {
        Some(MimeType::Png) => "png",
        Some(MimeType::Jpeg) => "jpg",
        _ => sniff_ext(pic.data()),
    };
    store_cover(pic.data(), ext, cover_dir)
}

/// cover.jpg / folder.png / ... next to the file, cached per directory.
fn folder_cover(
    track: &Path,
    cover_dir: &Path,
    cache: &mut HashMap<PathBuf, Option<String>>,
) -> Option<String> {
    let dir = track.parent()?.to_path_buf();
    if let Some(hit) = cache.get(&dir) {
        return hit.clone();
    }
    let found = std::fs::read_dir(&dir).ok().and_then(|entries| {
        entries.filter_map(Result::ok).map(|e| e.path()).find(|p| {
            let stem = p.file_stem().and_then(|s| s.to_str()).unwrap_or("").to_ascii_lowercase();
            let ext = p.extension().and_then(|s| s.to_str()).unwrap_or("").to_ascii_lowercase();
            FOLDER_ART.contains(&stem.as_str()) && matches!(ext.as_str(), "jpg" | "jpeg" | "png" | "webp")
        })
    });
    let stored = found.and_then(|p| {
        let data = std::fs::read(&p).ok()?;
        store_cover(&data, sniff_ext(&data), cover_dir)
    });
    cache.insert(dir, stored.clone());
    stored
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn lenient_numbers() {
        assert_eq!(leading_number("3/12"), Some(3));
        assert_eq!(leading_number("A1"), None);
        assert_eq!(find_year("2001-05-03"), Some(2001));
        assert_eq!(find_year("unknown"), None);
        assert_eq!(find_year("(c) 1999 Label"), Some(1999));
    }

    #[test]
    fn audio_extension() {
        assert!(is_audio_file(Path::new("/a/b.FLAC")));
        assert!(!is_audio_file(Path::new("/a/b.mp3")));
    }
}
