//! Play queue: a "context" (album / playlist / song list) plus a manual
//! "up next" queue that always plays first, history for Previous, shuffle and repeat.

use std::collections::VecDeque;

use serde::{Deserialize, Serialize};

use crate::db::Track;

const HISTORY_LIMIT: usize = 500;
const UPCOMING_LIMIT: usize = 100;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "lowercase")]
pub enum Repeat {
    #[default]
    Off,
    All,
    One,
}

impl Repeat {
    pub fn as_str(self) -> &'static str {
        match self {
            Repeat::Off => "off",
            Repeat::All => "all",
            Repeat::One => "one",
        }
    }
    pub fn parse(s: &str) -> Self {
        match s {
            "all" => Repeat::All,
            "one" => Repeat::One,
            _ => Repeat::Off,
        }
    }
}

/// Where the current list of tracks came from (shown as "Playing from ...").
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, Default)]
#[serde(tag = "type", rename_all = "camelCase")]
pub enum PlayContext {
    #[default]
    None,
    #[serde(rename_all = "camelCase")]
    Library { label: String },
    #[serde(rename_all = "camelCase")]
    Album { album: String, album_artist: String },
    #[serde(rename_all = "camelCase")]
    Playlist { id: i64, name: String },
    Liked,
    #[serde(rename_all = "camelCase")]
    Artist { name: String },
    #[serde(rename_all = "camelCase")]
    Genre { name: String },
}

impl PlayContext {
    /// Stable key for the "recently played" list; None for contexts not worth remembering.
    pub fn recent_key(&self) -> Option<String> {
        match self {
            PlayContext::Album { album, album_artist } => Some(format!("album:{album}\u{1f}{album_artist}")),
            PlayContext::Playlist { id, .. } => Some(format!("playlist:{id}")),
            PlayContext::Liked => Some("liked".into()),
            PlayContext::Artist { name } => Some(format!("artist:{name}")),
            PlayContext::Genre { name } => Some(format!("genre:{name}")),
            PlayContext::None | PlayContext::Library { .. } => None,
        }
    }
}

#[derive(Debug, Clone)]
struct HistEntry {
    track: Track,
    ctx_pos: Option<usize>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct QueueSnapshot {
    pub current: Option<Track>,
    pub context: PlayContext,
    pub up_next: Vec<Track>,
    /// Upcoming context tracks, each with its absolute position (for skip_to_context).
    pub upcoming: Vec<(usize, Track)>,
    pub shuffle: bool,
    pub repeat: Repeat,
    pub has_previous: bool,
}

#[derive(Debug, Default)]
pub struct Queue {
    items: Vec<Track>,
    /// Play order as indexes into `items` (identity, or shuffled).
    order: Vec<usize>,
    /// Position in `order` of the last context track that was played.
    cursor: Option<usize>,
    up_next: VecDeque<Track>,
    history: Vec<HistEntry>,
    current: Option<Track>,
    /// Position in `order` of `current`, if it came from the context.
    current_ctx: Option<usize>,
    pub context: PlayContext,
    pub shuffle: bool,
    pub repeat: Repeat,
    rng: u64,
}

impl Queue {
    pub fn new() -> Self {
        let seed = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_nanos() as u64)
            .unwrap_or(0x9e3779b97f4a7c15);
        Self { rng: seed | 1, ..Default::default() }
    }

    pub fn current(&self) -> Option<&Track> {
        self.current.as_ref()
    }

    fn next_rand(&mut self) -> u64 {
        // xorshift64*
        let mut x = self.rng;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.rng = x;
        x.wrapping_mul(0x2545F4914F6CDD1D)
    }

    fn shuffle_slice(&mut self, v: &mut [usize]) {
        for i in (1..v.len()).rev() {
            let j = (self.next_rand() % (i as u64 + 1)) as usize;
            v.swap(i, j);
        }
    }

    /// Order with `first` (an index into items) at the front.
    fn build_order(&mut self, first: Option<usize>) -> Vec<usize> {
        let n = self.items.len();
        if !self.shuffle {
            return (0..n).collect();
        }
        let mut rest: Vec<usize> = (0..n).filter(|i| Some(*i) != first).collect();
        self.shuffle_slice(&mut rest);
        first.into_iter().chain(rest).collect()
    }

    fn push_history(&mut self) {
        if let Some(track) = self.current.take() {
            self.history.push(HistEntry { track, ctx_pos: self.current_ctx });
            if self.history.len() > HISTORY_LIMIT {
                self.history.remove(0);
            }
        }
    }

    /// Replace the context and start playing `items[start]`.
    pub fn play_context(&mut self, items: Vec<Track>, start: usize, context: PlayContext) -> Option<Track> {
        if items.is_empty() {
            return None;
        }
        let start = start.min(items.len() - 1);
        self.push_history();
        // Old context positions mean nothing in the new context.
        for h in &mut self.history {
            h.ctx_pos = None;
        }
        self.items = items;
        self.context = context;
        self.order = self.build_order(Some(start));
        let pos = self.order.iter().position(|&i| i == start).unwrap_or(0);
        self.cursor = Some(pos);
        self.current_ctx = Some(pos);
        self.current = Some(self.items[start].clone());
        self.current.clone()
    }

    /// Advance. `auto` is true when the previous track finished on its own
    /// (repeat-one only applies then; pressing Next always moves on).
    pub fn next(&mut self, auto: bool) -> Option<Track> {
        if auto && self.repeat == Repeat::One {
            if let Some(c) = &self.current {
                return Some(c.clone());
            }
        }
        let (track, ctx_pos) = if let Some(t) = self.up_next.pop_front() {
            (t, None)
        } else {
            let n = self.cursor.map_or(0, |c| c + 1);
            if n < self.order.len() {
                (self.items[self.order[n]].clone(), Some(n))
            } else if self.repeat != Repeat::Off && !self.order.is_empty() {
                if self.shuffle {
                    self.order = self.build_order(None);
                }
                (self.items[self.order[0]].clone(), Some(0))
            } else {
                return None;
            }
        };
        self.push_history();
        if ctx_pos.is_some() {
            self.cursor = ctx_pos;
        }
        self.current = Some(track);
        self.current_ctx = ctx_pos;
        self.current.clone()
    }

    /// Go back to the previously played track.
    pub fn previous(&mut self) -> Option<Track> {
        let entry = self.history.pop()?;
        if let Some(c) = self.current.take() {
            match self.current_ctx {
                // A manually queued track goes back to the front of Up Next.
                None => self.up_next.push_front(c),
                // A context track: rewind the cursor so Next replays it.
                Some(p) => self.cursor = p.checked_sub(1),
            }
        }
        if let Some(p) = entry.ctx_pos {
            self.cursor = Some(p);
        }
        self.current_ctx = entry.ctx_pos;
        self.current = Some(entry.track);
        self.current.clone()
    }

    pub fn set_shuffle(&mut self, on: bool) {
        if self.shuffle == on {
            return;
        }
        self.shuffle = on;
        let current_item = self.current_ctx.map(|p| self.order[p]);
        let cursor_item = self.cursor.map(|p| self.order[p]);
        if on {
            self.order = self.build_order(current_item.or(cursor_item));
            let pos = if current_item.or(cursor_item).is_some() { Some(0) } else { None };
            self.cursor = pos;
            self.current_ctx = current_item.and(pos);
        } else {
            self.order = (0..self.items.len()).collect();
            self.cursor = cursor_item;
            self.current_ctx = current_item;
        }
        for h in &mut self.history {
            h.ctx_pos = None;
        }
    }

    pub fn enqueue(&mut self, tracks: Vec<Track>) {
        self.up_next.extend(tracks);
    }

    pub fn play_next(&mut self, tracks: Vec<Track>) {
        for t in tracks.into_iter().rev() {
            self.up_next.push_front(t);
        }
    }

    pub fn remove_up_next(&mut self, index: usize) -> Option<Track> {
        self.up_next.remove(index)
    }

    pub fn clear_up_next(&mut self) {
        self.up_next.clear();
    }

    /// Jump to Up Next item `index`, dropping the ones before it.
    pub fn skip_to_up_next(&mut self, index: usize) -> Option<Track> {
        if index >= self.up_next.len() {
            return None;
        }
        self.up_next.drain(..index);
        self.next(false)
    }

    /// Jump to absolute context position `pos` (as given in the snapshot).
    pub fn skip_to_context(&mut self, pos: usize) -> Option<Track> {
        if pos >= self.order.len() {
            return None;
        }
        self.push_history();
        self.cursor = Some(pos);
        self.current_ctx = Some(pos);
        self.current = Some(self.items[self.order[pos]].clone());
        self.current.clone()
    }

    pub fn snapshot(&self) -> QueueSnapshot {
        let start = self.cursor.map_or(0, |c| c + 1);
        QueueSnapshot {
            current: self.current.clone(),
            context: self.context.clone(),
            up_next: self.up_next.iter().cloned().collect(),
            upcoming: (start..self.order.len())
                .take(UPCOMING_LIMIT)
                .map(|p| (p, self.items[self.order[p]].clone()))
                .collect(),
            shuffle: self.shuffle,
            repeat: self.repeat,
            has_previous: !self.history.is_empty(),
        }
    }

    /// Drop tracks that no longer exist in the library (after a rescan).
    pub fn retain_ids(&mut self, alive: &std::collections::HashSet<i64>) {
        self.up_next.retain(|t| alive.contains(&t.id));
        self.history.retain(|h| alive.contains(&h.track.id));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn t(id: i64) -> Track {
        Track {
            id,
            path: format!("/m/{id}.flac"),
            title: format!("T{id}"),
            artist: "A".into(),
            album: "Al".into(),
            album_artist: "A".into(),
            duration: 1.0,
            track_no: id as u32,
            disc_no: 1,
            year: 0,
            genre: String::new(),
            cover: None,
            added_at: 0,
            play_count: 0,
        }
    }

    fn ids(v: &[Track]) -> Vec<i64> {
        v.iter().map(|t| t.id).collect()
    }

    fn album() -> Vec<Track> {
        (1..=5).map(t).collect()
    }

    #[test]
    fn clicking_middle_track_continues_from_there() {
        let mut q = Queue::new();
        assert_eq!(q.play_context(album(), 2, PlayContext::None).unwrap().id, 3);
        assert_eq!(q.next(true).unwrap().id, 4);
        assert_eq!(q.next(true).unwrap().id, 5);
        assert!(q.next(true).is_none());
    }

    #[test]
    fn up_next_plays_first_then_context_resumes() {
        let mut q = Queue::new();
        q.play_context(album(), 0, PlayContext::None);
        q.enqueue(vec![t(99)]);
        q.play_next(vec![t(98)]);
        assert_eq!(ids(&q.snapshot().up_next), vec![98, 99]);
        assert_eq!(q.next(false).unwrap().id, 98);
        assert_eq!(q.next(false).unwrap().id, 99);
        assert_eq!(q.next(false).unwrap().id, 2);
    }

    #[test]
    fn previous_walks_real_history() {
        let mut q = Queue::new();
        q.play_context(album(), 0, PlayContext::None);
        q.next(false); // 2
        q.enqueue(vec![t(99)]);
        q.next(false); // 99
        assert_eq!(q.previous().unwrap().id, 2);
        // 99 went back to Up Next, so Next plays it again, then 3.
        assert_eq!(q.next(false).unwrap().id, 99);
        assert_eq!(q.next(false).unwrap().id, 3);
        assert_eq!(q.previous().unwrap().id, 99);
        assert_eq!(q.previous().unwrap().id, 2);
        // Stepping back past a manually queued track re-queues it.
        assert_eq!(q.next(false).unwrap().id, 99);
        assert_eq!(q.next(false).unwrap().id, 3);
    }

    #[test]
    fn repeat_modes() {
        let mut q = Queue::new();
        q.play_context(album(), 4, PlayContext::None);
        q.repeat = Repeat::One;
        assert_eq!(q.next(true).unwrap().id, 5);
        assert!(q.next(false).is_some()); // manual next with repeat-one wraps
        q.repeat = Repeat::All;
        q.play_context(album(), 4, PlayContext::None);
        assert_eq!(q.next(true).unwrap().id, 1);
    }

    #[test]
    fn shuffle_plays_every_track_once() {
        let mut q = Queue::new();
        q.shuffle = true;
        let first = q.play_context(album(), 2, PlayContext::None).unwrap();
        assert_eq!(first.id, 3);
        let mut seen = vec![first.id];
        while let Some(n) = q.next(true) {
            seen.push(n.id);
        }
        seen.sort();
        assert_eq!(seen, vec![1, 2, 3, 4, 5]);
    }

    #[test]
    fn toggling_shuffle_keeps_current_and_covers_rest() {
        let mut q = Queue::new();
        q.play_context(album(), 1, PlayContext::None); // 2
        q.set_shuffle(true);
        assert_eq!(q.current().unwrap().id, 2);
        let mut rest: Vec<i64> = q.snapshot().upcoming.iter().map(|(_, t)| t.id).collect();
        rest.sort();
        assert_eq!(rest, vec![1, 3, 4, 5]);
        q.set_shuffle(false);
        assert_eq!(q.current().unwrap().id, 2);
        let rest: Vec<i64> = q.snapshot().upcoming.iter().map(|(_, t)| t.id).collect();
        assert_eq!(rest, vec![3, 4, 5]);
    }

    #[test]
    fn skip_to_items() {
        let mut q = Queue::new();
        q.play_context(album(), 0, PlayContext::None);
        q.enqueue(vec![t(97), t(98), t(99)]);
        assert_eq!(q.skip_to_up_next(1).unwrap().id, 98);
        assert_eq!(ids(&q.snapshot().up_next), vec![99]);
        let (pos, tr) = q.snapshot().upcoming[2].clone();
        assert_eq!(q.skip_to_context(pos).unwrap().id, tr.id);
    }
}
