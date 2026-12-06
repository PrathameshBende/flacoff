'use strict';

/* =============================================================================
   Flacoff UI
   ========================================================================== */

// ---- Tauri bridge -------------------------------------------------------------
const T = window.__TAURI__;
const invoke = (cmd, args) => T.core.invoke(cmd, args);
const listen = (ev, cb) => T.event.listen(ev, (e) => cb(e.payload));
const coverUrl = (p) => (p ? T.core.convertFileSrc(p) : null);

async function pickFolder() {
  if (T.dialog && T.dialog.open) return T.dialog.open({ directory: true, title: 'Add music folder' });
  return invoke('plugin:dialog|open', { options: { directory: true, title: 'Add music folder' } });
}

// ---- Icons ----------------------------------------------------------------------
const P = (d, extra = '') => `<svg viewBox="0 0 24 24" ${extra}>${d}</svg>`;
const STROKE = 'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"';
const ICON = {
  play: P('<path d="M7 4.5v15a.8.8 0 0 0 1.2.7l12-7.5a.8.8 0 0 0 0-1.4l-12-7.5A.8.8 0 0 0 7 4.5Z"/>'),
  pause: P('<rect x="5.5" y="4" width="4.5" height="16" rx="1"/><rect x="14" y="4" width="4.5" height="16" rx="1"/>'),
  prev: P('<rect x="4" y="4" width="2.4" height="16" rx="1"/><path d="M20 5.2v13.6a.8.8 0 0 1-1.2.7L8.6 12.7a.8.8 0 0 1 0-1.4l10.2-6.8a.8.8 0 0 1 1.2.7Z"/>'),
  next: P('<rect x="17.6" y="4" width="2.4" height="16" rx="1"/><path d="M4 5.2v13.6a.8.8 0 0 0 1.2.7l10.2-6.8a.8.8 0 0 0 0-1.4L5.2 4.5A.8.8 0 0 0 4 5.2Z"/>'),
  shuffle: P(`<path d="M3 17h2.6a4 4 0 0 0 3.3-1.7l6.2-8.6A4 4 0 0 1 18.4 5H21M3 7h2.6a4 4 0 0 1 3.3 1.7l.9 1.3m4.4 4 .9 1.3a4 4 0 0 0 3.3 1.7H21M18 2l3 3-3 3M18 14l3 3-3 3" ${STROKE}/>`),
  repeat: P(`<path d="M17 2l3 3-3 3M4 11V9a4 4 0 0 1 4-4h12M7 22l-3-3 3-3M20 13v2a4 4 0 0 1-4 4H4" ${STROKE}/>`),
  heart: P(`<path d="M12 20s-7.5-4.6-9.2-9.3C1.6 7.2 3.8 4 7.2 4c2 0 3.6 1.1 4.8 2.8C13.2 5.1 14.8 4 16.8 4c3.4 0 5.6 3.2 4.4 6.7C19.5 15.4 12 20 12 20Z" ${STROKE}/>`),
  heartFill: P('<path d="M12 20.5s-7.8-4.8-9.6-9.6C1.1 7.1 3.6 3.5 7.3 3.5c2 0 3.6 1 4.7 2.6 1.1-1.6 2.7-2.6 4.7-2.6 3.7 0 6.2 3.6 4.9 7.4-1.8 4.8-9.6 9.6-9.6 9.6Z"/>'),
  queue: P(`<path d="M3 5h12M3 10h12M3 15h7M15 13.5v6.5M15 20a2.5 2.5 0 1 1-2.5-2.5H15M15 13.5l5-1.5" ${STROKE}/>`),
  npview: P(`<rect x="3" y="3" width="18" height="18" rx="3" ${STROKE}/><path d="M14 3v18" ${STROKE}/><circle cx="17.5" cy="8" r="1.2"/>`),
  volume: P(`<path d="M4 9.5v5h3.5L12 19V5L7.5 9.5H4Z" fill="currentColor"/><path d="M15.5 9a4 4 0 0 1 0 6M18.5 6a8 8 0 0 1 0 12" ${STROKE}/>`),
  mute: P(`<path d="M4 9.5v5h3.5L12 19V5L7.5 9.5H4Z" fill="currentColor"/><path d="m16 9.5 5 5m0-5-5 5" ${STROKE}/>`),
  plus: P(`<path d="M12 5v14M5 12h14" ${STROKE}/>`),
  search: P(`<circle cx="10.5" cy="10.5" r="6.5" ${STROKE}/><path d="m20 20-4.8-4.8" ${STROKE}/>`),
  home: P('<path d="M12.5 2.6a.8.8 0 0 0-1 0L3.3 9.3a.8.8 0 0 0-.3.6V20a1 1 0 0 0 1 1h5a1 1 0 0 0 1-1v-5.5h4V20a1 1 0 0 0 1 1h5a1 1 0 0 0 1-1V9.9a.8.8 0 0 0-.3-.6l-8.2-6.7Z"/>'),
  browse: P(`<rect x="3" y="4" width="18" height="16" rx="2" ${STROKE}/><path d="M3 9h18M9 9v11" ${STROKE}/>`),
  library: P(`<path d="M4 3v18M9 3v18M14 4l6 16.5" ${STROKE}/>`),
  back: P(`<path d="m15 18-6-6 6-6" ${STROKE}/>`),
  fwd: P(`<path d="m9 18 6-6-6-6" ${STROKE}/>`),
  more: P('<circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/>'),
  close: P(`<path d="M6 6l12 12M18 6 6 18" ${STROKE}/>`),
  clock: P(`<circle cx="12" cy="12" r="9" ${STROKE}/><path d="M12 7v5l3 2" ${STROKE}/>`),
  note: P(`<path d="M9 18V6l11-2v12" ${STROKE}/><circle cx="6" cy="18" r="3" ${STROKE}/><circle cx="17" cy="16" r="3" ${STROKE}/>`),
  person: P(`<circle cx="12" cy="8" r="4" ${STROKE}/><path d="M4 21a8 8 0 0 1 16 0" ${STROKE}/>`),
  disc: P(`<circle cx="12" cy="12" r="9" ${STROKE}/><circle cx="12" cy="12" r="2.5" ${STROKE}/>`),
  folder: P(`<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z" ${STROKE}/>`),
  list: P(`<path d="M4 6h16M4 12h16M4 18h16" ${STROKE}/>`),
  speaker: P('<path d="M3 9.5v5h3.5L11 19V5L6.5 9.5H3Z"/><path d="M14.5 8.5a5 5 0 0 1 0 7M17.5 5.5a9 9 0 0 1 0 13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'),
  check: P(`<path d="m5 12 5 5 9-10" ${STROKE}/>`),
  pencil: P(`<path d="M4 20h4L19 9l-4-4L4 16v4Z" ${STROKE}/>`),
  trash: P(`<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" ${STROKE}/>`),
  addQueue: P(`<path d="M3 6h12M3 11h12M3 16h7M18 13v8M14 17h8" ${STROKE}/>`),
};
document.querySelectorAll('[data-icon]').forEach((el) => { el.innerHTML = ICON[el.dataset.icon] || ''; });

// ---- Small helpers --------------------------------------------------------------
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const view = $('#view');
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const plural = (n, w, ws = `${w}s`) => `${n.toLocaleString()} ${n === 1 ? w : ws}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function fmtTime(sec) {
  if (!isFinite(sec) || sec < 0) sec = 0;
  const s = Math.floor(sec % 60), m = Math.floor(sec / 60) % 60, h = Math.floor(sec / 3600);
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`;
}
function fmtLong(sec) {
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = Math.round(sec % 60);
  if (h) return `${h} hr ${m} min`;
  return m ? `${m} min ${s} sec` : `${s} sec`;
}
function fmtAdded(ts) {
  if (!ts) return '';
  const diff = Date.now() / 1000 - ts;
  if (diff < 60) return 'just now';
  if (diff < 3600) return plural(Math.floor(diff / 60), 'minute') + ' ago';
  if (diff < 86400) return plural(Math.floor(diff / 3600), 'hour') + ' ago';
  if (diff < 86400 * 30) return plural(Math.floor(diff / 86400), 'day') + ' ago';
  return new Date(ts * 1000).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
}
function greeting() {
  const h = new Date().getHours();
  return h < 5 ? 'Good night' : h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening';
}
function hashHue(s) {
  let h = 0;
  for (const c of s) h = (h * 31 + c.codePointAt(0)) >>> 0;
  return h % 360;
}

// ---- State ------------------------------------------------------------------------
const S = {
  tracks: [], albums: [], playlists: [], folders: [],
  liked: new Set(), likedCount: 0,
  recents: [],
  artists: [], artistMap: new Map(), genres: [],
  player: null,
  route: { name: 'home' }, back: [], fwd: [],
  search: '',
  seeking: false,
  libFilter: localStorage.getItem('libFilter') || null,
  libSort: localStorage.getItem('libSort') || 'recents',
  libQuery: '',
  right: localStorage.getItem('rightPanel') ?? 'np', // 'np' | 'queue' | ''
  rediscover: null,
};

// ---- Cover art + dynamic colours --------------------------------------------------
function coverHtml(path, cls = '', icon = 'note') {
  const url = coverUrl(path);
  return `<div class="cover ${cls}">${url ? `<img src="${esc(url)}" loading="lazy" decoding="async" alt="" draggable="false">` : ''}<span class="cover-ph">${ICON[icon]}</span></div>`;
}
// Broken cover files: drop the <img> so the placeholder shows (no inline handlers under CSP).
document.addEventListener('error', (e) => { if (e.target.tagName === 'IMG') e.target.remove(); }, true);

function mosaicHtml(covers, cls = '') {
  const uniq = [...new Set(covers.filter(Boolean))];
  if (uniq.length < 4) return coverHtml(uniq[0], `${cls} playlist`);
  return `<div class="cover mosaic ${cls}">${uniq.slice(0, 4).map((c) => `<img src="${esc(coverUrl(c))}" loading="lazy" alt="" draggable="false">`).join('')}</div>`;
}

const colorCache = new Map(Object.entries(JSON.parse(localStorage.getItem('coverColors') || '{}')));
let colorSaveTimer;
const FALLBACK_COLOR = 'rgb(83, 83, 83)';

function rgbToHsl(r, g, b) {
  r /= 255; g /= 255; b /= 255;
  const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2;
  if (max === min) return [0, 0, l];
  const d = max - min, s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
  const h = max === r ? (g - b) / d + (g < b ? 6 : 0) : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [h * 60, s, l];
}

/** A pleasant, dark-UI-friendly accent colour picked from a cover image. */
function coverColor(path) {
  if (!path) return Promise.resolve(FALLBACK_COLOR);
  if (colorCache.has(path)) return Promise.resolve(colorCache.get(path));
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      try {
        const N = 24, c = document.createElement('canvas');
        c.width = c.height = N;
        const ctx = c.getContext('2d', { willReadFrequently: true });
        ctx.drawImage(img, 0, 0, N, N);
        const d = ctx.getImageData(0, 0, N, N).data;
        const bins = Array.from({ length: 12 }, () => ({ w: 0, h: 0, s: 0 }));
        let gray = 0;
        for (let i = 0; i < d.length; i += 4) {
          const [h, s, l] = rgbToHsl(d[i], d[i + 1], d[i + 2]);
          const w = s * (1 - Math.abs(l - 0.5) * 1.6);
          if (s < 0.12 || l < 0.08 || l > 0.92) { gray++; continue; }
          const b = bins[Math.floor(h / 30) % 12];
          b.w += w; b.h += h * w; b.s += s * w;
        }
        const best = bins.reduce((a, b) => (b.w > a.w ? b : a));
        let color;
        if (best.w < 2 || gray > (N * N) * 0.85) color = 'hsl(0 0% 32%)';
        else color = `hsl(${Math.round(best.h / best.w)} ${Math.round(Math.min(0.62, best.s / best.w) * 100)}% 34%)`;
        colorCache.set(path, color);
        clearTimeout(colorSaveTimer);
        colorSaveTimer = setTimeout(() => {
          const obj = Object.fromEntries([...colorCache].slice(-800));
          localStorage.setItem('coverColors', JSON.stringify(obj));
        }, 1000);
        resolve(color);
      } catch { resolve(FALLBACK_COLOR); }
    };
    img.onerror = () => resolve(FALLBACK_COLOR);
    img.src = coverUrl(path);
  });
}
const hueColor = (name) => `hsl(${hashHue(name)} 45% 36%)`;

// ---- Toasts --------------------------------------------------------------------------
function toast(msg, kind = '') {
  const el = document.createElement('div');
  el.className = `toast ${kind}`;
  el.textContent = msg;
  $('#toasts').appendChild(el);
  setTimeout(() => el.classList.add('out'), 2800);
  setTimeout(() => el.remove(), 3200);
}
async function safe(fn, okMsg) {
  try {
    const r = await fn();
    if (okMsg) toast(okMsg);
    return r ?? true;
  } catch (e) {
    toast(String(e), 'error');
    return undefined;
  }
}

/* =============================================================================
   Library data
   ========================================================================== */
function deriveCollections() {
  const am = new Map();
  const getA = (name) => {
    if (!am.has(name)) am.set(name, { name, albums: [], trackCount: 0, plays: 0, cover: null, addedAt: 0 });
    return am.get(name);
  };
  for (const t of S.tracks) {
    const a = getA(t.albumArtist);
    a.trackCount++;
    a.plays += t.playCount;
    a.addedAt = Math.max(a.addedAt, t.addedAt);
    if (!a.cover && t.cover) a.cover = t.cover;
  }
  for (const al of S.albums) {
    const a = am.get(al.artist);
    if (a) { a.albums.push(al); if (al.cover && !a.coverFromAlbum) { a.cover = al.cover; a.coverFromAlbum = true; } }
  }
  am.delete('Unknown Artist');
  S.artistMap = am;
  S.artists = [...am.values()].sort((a, b) => a.name.localeCompare(b.name));
  const gm = new Map();
  for (const t of S.tracks) {
    if (!t.genre) continue;
    for (const g of t.genre.split(/[;/,]/).map((x) => x.trim()).filter(Boolean)) {
      if (!gm.has(g)) gm.set(g, { name: g, count: 0, cover: null });
      const e = gm.get(g);
      e.count++;
      if (!e.cover && t.cover) e.cover = t.cover;
    }
  }
  S.genres = [...gm.values()].sort((a, b) => b.count - a.count);
  // A stable random pick of albums for the "Rediscover" shelf.
  const pool = [...S.albums];
  for (let i = pool.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [pool[i], pool[j]] = [pool[j], pool[i]]; }
  S.rediscover = pool;
}

async function loadLibrary() {
  const [tracks, albums, playlists, folders, liked, recents] = await Promise.all([
    invoke('get_tracks'), invoke('get_albums'), invoke('get_playlists'), invoke('get_folders'),
    invoke('get_liked_ids'), invoke('get_recents', { limit: 30 }),
  ]);
  Object.assign(S, { tracks, albums, playlists, folders, recents });
  S.liked = new Set(liked);
  deriveCollections();
  renderLibrary();
  render();
}

async function reloadPlaylists() {
  S.playlists = await invoke('get_playlists');
  renderLibrary();
}
async function reloadRecents() {
  S.recents = await invoke('get_recents', { limit: 30 });
  renderLibrary();
}
async function reloadLiked() {
  S.liked = new Set(await invoke('get_liked_ids'));
  renderLibrary();
}

const artistTracks = (name) => S.tracks
  .filter((t) => t.albumArtist === name || t.artist === name)
  .sort((a, b) => a.album.localeCompare(b.album) || a.discNo - b.discNo || a.trackNo - b.trackNo);
const genreTracks = (name) => S.tracks.filter((t) => t.genre && t.genre.split(/[;/,]/).map((x) => x.trim()).includes(name));

/* =============================================================================
   Items: anything that can be shown as a card / library row and played
   ========================================================================== */
function ctxKey(c) {
  switch (c?.type) {
    case 'album': return `album:${c.album}\u001f${c.albumArtist}`;
    case 'playlist': return `playlist:${c.id}`;
    case 'liked': return 'liked';
    case 'artist': return `artist:${c.name}`;
    case 'genre': return `genre:${c.name}`;
    case 'library': return `library:${c.label}`;
    default: return '';
  }
}
function contextLabel(c) {
  switch (c?.type) {
    case 'album': return c.album;
    case 'playlist': return c.name;
    case 'liked': return 'Liked Songs';
    case 'artist': return c.name;
    case 'genre': return c.name;
    case 'library': return c.label;
    default: return '';
  }
}

const ITEMS = new Map();
function reg(item) { ITEMS.set(item.key, item); return item; }

function albumItem(a) {
  const ctx = { type: 'album', album: a.title, albumArtist: a.artist };
  return reg({
    key: ctxKey(ctx), ctx, kind: 'album', title: a.title, cover: a.cover,
    sub: `${a.year ? `${a.year} • ` : ''}${a.artist}`, libSub: `Album • ${a.artist}`,
    route: { name: 'album', album: a.title, albumArtist: a.artist }, sortTime: a.addedAt,
    load: () => invoke('get_album_tracks', { album: a.title, albumArtist: a.artist }),
  });
}
function playlistItem(p) {
  const ctx = { type: 'playlist', id: p.id, name: p.name };
  return reg({
    key: ctxKey(ctx), ctx, kind: 'playlist', title: p.name, cover: p.cover, coverCls: 'playlist',
    sub: `Playlist • ${plural(p.trackCount, 'song')}`, libSub: `Playlist • ${plural(p.trackCount, 'song')}`,
    route: { name: 'playlist', id: p.id }, sortTime: p.createdAt, playlist: p,
    load: () => invoke('get_playlist_tracks', { playlistId: p.id }),
  });
}
function likedItem() {
  const ctx = { type: 'liked' };
  return reg({
    key: 'liked', ctx, kind: 'liked', title: 'Liked Songs', special: 'liked',
    sub: `Playlist • ${plural(S.liked.size, 'song')}`, libSub: `Playlist • ${plural(S.liked.size, 'song')}`,
    route: { name: 'liked' }, load: () => invoke('get_liked_tracks'),
  });
}
function songsItem() {
  const ctx = { type: 'library', label: 'All songs' };
  return reg({
    key: ctxKey(ctx), ctx, kind: 'songs', title: 'All songs', special: 'songs',
    sub: plural(S.tracks.length, 'song'), libSub: `Library • ${plural(S.tracks.length, 'song')}`,
    route: { name: 'songs' }, load: async () => S.tracks,
  });
}
function artistItem(a) {
  const ctx = { type: 'artist', name: a.name };
  return reg({
    key: ctxKey(ctx), ctx, kind: 'artist', title: a.name, cover: a.cover, round: true,
    sub: 'Artist', libSub: 'Artist', route: { name: 'artist', artist: a.name }, sortTime: a.addedAt,
    load: async () => artistTracks(a.name),
  });
}
function genreItem(g) {
  const ctx = { type: 'genre', name: g.name };
  return reg({
    key: ctxKey(ctx), ctx, kind: 'genre', title: g.name, cover: g.cover,
    sub: `Genre • ${plural(g.count, 'song')}`, libSub: 'Genre', route: { name: 'genre', genre: g.name },
    load: async () => genreTracks(g.name),
  });
}
function itemFromCtx(c) {
  switch (c?.type) {
    case 'album': { const a = S.albums.find((x) => x.title === c.album && x.artist === c.albumArtist); return a && albumItem(a); }
    case 'playlist': { const p = S.playlists.find((x) => x.id === c.id); return p && playlistItem(p); }
    case 'liked': return S.liked.size ? likedItem() : null;
    case 'artist': { const a = S.artistMap.get(c.name); return a && artistItem(a); }
    case 'genre': { const g = S.genres.find((x) => x.name === c.name); return g && genreItem(g); }
    default: return null;
  }
}
const recentItems = () => S.recents.map(itemFromCtx).filter(Boolean);

function itemCoverHtml(it, cls = '') {
  if (it.special === 'liked') return `<div class="cover liked-cover ${cls}">${ICON.heartFill}</div>`;
  if (it.special === 'songs') return `<div class="cover songs-cover ${cls}">${ICON.note}</div>`;
  const icon = it.kind === 'artist' ? 'person' : it.kind === 'playlist' ? 'note' : 'disc';
  return coverHtml(it.cover, `${cls} ${it.coverCls || ''} ${it.round ? 'round' : ''}`, icon);
}

const isCurrentCtx = (key) => !!key && ctxKey(S.player?.context) === key;
const isPlayingCtx = (key) => isCurrentCtx(key) && !!S.player?.playing;

async function playItem(it, { shuffle = false } = {}) {
  if (!shuffle && isCurrentCtx(it.key)) return invoke('toggle_play');
  const tracks = await it.load();
  if (!tracks.length) return toast(`${it.title} has no songs yet`);
  if (shuffle) await invoke('set_shuffle', { shuffle: true });
  playList(tracks, shuffle ? Math.floor(Math.random() * tracks.length) : 0, it.ctx);
}

function playList(tracks, start, context) {
  return safe(async () => {
    await invoke('play', { trackIds: tracks.map((t) => t.id), start, context: context || { type: 'none' } });
    if (context && ['album', 'playlist', 'liked', 'artist', 'genre'].includes(context.type)) reloadRecents();
  });
}

/** The round play/pause button used on cards, heroes and sticky headers. */
function fabHtml(key, cls = '') {
  return `<button class="fab ${cls} ${isPlayingCtx(key) ? 'playing' : ''}" data-fab="${esc(key)}" title="${isPlayingCtx(key) ? 'Pause' : 'Play'}"><span class="i-play">${ICON.play}</span><span class="i-pause">${ICON.pause}</span></button>`;
}

function cardHtml(it) {
  return `<div class="card ${it.round ? 'artist-card' : ''}" data-key="${esc(it.key)}">
    <div class="card-art">${itemCoverHtml(it)}${fabHtml(it.key, 'card-fab')}</div>
    <div class="card-title" title="${esc(it.title)}">${esc(it.title)}</div>
    <div class="card-sub">${esc(it.sub)}</div>
  </div>`;
}

function shelfHtml(title, items, { showAll, sub } = {}) {
  if (!items.length) return '';
  return `<section class="shelf-section">
    <div class="section-head"><div>${sub ? `<div class="section-eyebrow">${esc(sub)}</div>` : ''}<h2>${showAll ? `<a data-route='${esc(JSON.stringify(showAll))}'>${esc(title)}</a>` : esc(title)}</h2></div>
    ${showAll ? `<a class="show-all" data-route='${esc(JSON.stringify(showAll))}'>Show all</a>` : ''}</div>
    <div class="shelf">${items.map(cardHtml).join('')}</div>
  </section>`;
}

/* =============================================================================
   Routing
   ========================================================================== */
const sameRoute = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function go(route, { replace = false } = {}) {
  if (sameRoute(route, S.route)) { view.scrollTo({ top: 0, behavior: 'smooth' }); return; }
  if (!replace) { S.back.push({ route: S.route, scroll: view.scrollTop }); S.fwd = []; }
  S.route = route;
  if (route.name !== 'search') { S.search = ''; $('#search-input').value = ''; }
  render();
  view.scrollTop = 0;
}
function goBack() {
  const prev = S.back.pop();
  if (!prev) return;
  S.fwd.push({ route: S.route, scroll: view.scrollTop });
  restore(prev);
}
function goFwd() {
  const nxt = S.fwd.pop();
  if (!nxt) return;
  S.back.push({ route: S.route, scroll: view.scrollTop });
  restore(nxt);
}
async function restore(entry) {
  S.route = entry.route;
  if (entry.route.name === 'search') { S.search = entry.route.query || ''; $('#search-input').value = S.search; }
  await render();
  view.scrollTop = entry.scroll || 0;
}

let renderSeq = 0;
async function render() {
  hideMenu();
  const seq = ++renderSeq;
  $('#back-btn').disabled = !S.back.length;
  $('#fwd-btn').disabled = !S.fwd.length;
  $('#home-btn').classList.toggle('active', S.route.name === 'home');
  $('#search-box').classList.toggle('active', S.route.name === 'search');
  markLibraryActive();
  const R = { home: renderHome, search: renderSearch, songs: renderSongs, albums: renderAlbums, artists: renderArtists, album: renderAlbum, playlist: renderPlaylist, liked: renderLiked, artist: renderArtist, genre: renderGenre, settings: renderSettings, recents: renderRecents };
  const html = await (R[S.route.name] || renderHome)(S.route);
  if (seq !== renderSeq || html === undefined) return; // superseded by a newer navigation
  mount(html.html, html.after);
}

let afterMount = null;
function mount(html, after) {
  activeList = null;
  sticky = null;
  $('#main-sticky').className = '';
  $('#main-sticky').innerHTML = '';
  view.innerHTML = html;
  afterMount = after;
  if (after) after();
  onViewScroll();
}

/* =============================================================================
   Virtualized track list
   ========================================================================== */
const ROW_H = 56;
let activeList = null;

/* modes: album (no cover/album col), list (cover+album), dated (cover+album+date added), popular (cover+plays) */
function trackList(slot, tracks, opts = {}) {
  const mode = opts.mode || 'list';
  const rows = [];
  if (mode === 'album' && new Set(tracks.map((t) => t.discNo || 1)).size > 1) {
    let disc = null;
    tracks.forEach((t, i) => {
      if ((t.discNo || 1) !== disc) { disc = t.discNo || 1; rows.push({ disc }); }
      rows.push({ i });
    });
  } else tracks.forEach((_, i) => rows.push({ i }));

  const head = {
    album: '<span class="c-num">#</span><span>Title</span><span></span><span class="c-dur">' + ICON.clock + '</span>',
    list: '<span class="c-num">#</span><span>Title</span><span>Album</span><span></span><span class="c-dur">' + ICON.clock + '</span>',
    dated: '<span class="c-num">#</span><span>Title</span><span>Album</span><span>Date added</span><span></span><span class="c-dur">' + ICON.clock + '</span>',
    popular: '',
  }[mode];

  const list = document.createElement('div');
  list.className = `tracklist mode-${mode} ${opts.underSticky ? 'under-sticky' : ''}`;
  list.innerHTML = `${head ? `<div class="tl-head">${head}</div>` : ''}<div class="tl-body" style="height:${rows.length * ROW_H}px"></div>`;
  slot.appendChild(list);
  const body = list.querySelector('.tl-body');
  const st = { tracks, rows, opts, body, first: -1, last: -1, selected: null };

  const rowHtml = (r, idx) => {
    if (r.disc) return `<div class="tl-disc" style="top:${idx * ROW_H}px">${ICON.disc}<span>Disc ${r.disc}</span></div>`;
    const t = tracks[r.i];
    const cur = S.player?.current?.id === t.id;
    const liked = S.liked.has(t.id);
    const num = cur && S.player?.playing ? '<span class="eq"><i></i><i></i><i></i><i></i></span>' : `<span class="num">${mode === 'album' ? (t.trackNo || r.i + 1) : r.i + 1}</span>`;
    const showArtist = mode !== 'album' || t.artist !== t.albumArtist;
    const title = `<span class="c-title">${mode !== 'album' ? coverHtml(t.cover, 'xs') : ''}
        <span class="tt"><span class="t1">${esc(t.title)}</span>${showArtist || mode === 'album' ? `<span class="t2"><a data-artist="${r.i}">${esc(t.artist)}</a></span>` : ''}</span></span>`;
    const heart = `<span class="c-heart"><button class="heart ${liked ? 'on' : ''}" data-like="${r.i}" title="${liked ? 'Remove from Liked Songs' : 'Save to Liked Songs'}">${liked ? ICON.heartFill : ICON.heart}</button></span>`;
    const dur = `<span class="c-dur"><span>${fmtTime(t.duration)}</span><button class="row-more" title="More options for ${esc(t.title)}">${ICON.more}</button></span>`;
    const album = `<span class="c-album"><a data-album="${r.i}">${esc(t.album)}</a></span>`;
    let mid = '';
    if (mode === 'list') mid = album;
    if (mode === 'dated') mid = album + `<span class="c-date">${esc(fmtAdded(t.addedAt))}</span>`;
    if (mode === 'popular') mid = `<span class="c-plays">${t.playCount ? plural(t.playCount, 'play') : ''}</span>`;
    return `<div class="tl-row ${cur ? 'current' : ''} ${st.selected === r.i ? 'selected' : ''}" style="top:${idx * ROW_H}px" data-i="${r.i}">
      <span class="c-num">${num}<button class="row-play" title="Play ${esc(t.title)}">${cur && S.player?.playing ? ICON.pause : ICON.play}</button></span>
      ${title}${mid}${heart}${dur}</div>`;
  };

  const draw = (force = false) => {
    const top = body.getBoundingClientRect().top - view.getBoundingClientRect().top;
    const first = Math.max(0, Math.floor(-top / ROW_H) - 6);
    const last = Math.min(rows.length, Math.ceil((view.clientHeight - top) / ROW_H) + 6);
    if (!force && first === st.first && last === st.last) return;
    st.first = first; st.last = last;
    let html = '';
    for (let k = first; k < last; k++) html += rowHtml(rows[k], k);
    body.innerHTML = html;
  };

  const play = (i) => {
    const t = tracks[i];
    if (S.player?.current?.id === t.id && isCurrentCtx(ctxKey(opts.context))) return invoke('toggle_play');
    playList(tracks, i, opts.context);
  };

  body.addEventListener('click', (e) => {
    const row = e.target.closest('.tl-row');
    if (!row) return;
    const i = +row.dataset.i;
    const t = tracks[i];
    if (e.target.closest('.row-play')) return play(i);
    if (e.target.closest('.row-more')) return trackMenu(t, e, opts);
    if (e.target.closest('[data-like]')) return toggleLike([t.id]);
    if (e.target.closest('[data-album]')) return go({ name: 'album', album: t.album, albumArtist: t.albumArtist });
    if (e.target.closest('[data-artist]')) return openArtist(t.artist, t.albumArtist);
    st.selected = i;
    $$('.tl-row.selected', body).forEach((r) => r.classList.remove('selected'));
    row.classList.add('selected');
  });
  body.addEventListener('dblclick', (e) => {
    const row = e.target.closest('.tl-row');
    if (row && !e.target.closest('button,a')) play(+row.dataset.i);
  });
  body.addEventListener('contextmenu', (e) => {
    const row = e.target.closest('.tl-row');
    if (!row) return;
    e.preventDefault();
    trackMenu(tracks[+row.dataset.i], e, opts);
  });

  activeList = { draw, st, play };
  requestAnimationFrame(() => draw(true));
  return list;
}

function openArtist(name, fallback) {
  const n = S.artistMap.has(name) ? name : fallback;
  if (S.artistMap.has(n)) go({ name: 'artist', artist: n });
  else toast(`No artist page for ${name}`);
}

/* =============================================================================
   Sticky header (title + play button appear once the hero scrolls away)
   ========================================================================== */
let sticky = null;
function setupSticky(title, key, color) {
  sticky = { title, key, color };
  const el = $('#main-sticky');
  el.innerHTML = `${key ? fabHtml(key, 'sticky-fab') : ''}<span class="sticky-title">${esc(title)}</span>`;
  el.style.setProperty('--tint', color || FALLBACK_COLOR);
}
function onViewScroll() {
  if (activeList) activeList.draw();
  const vt = view.getBoundingClientRect().top;
  $$('.tl-head', view).forEach((h) => {
    const offset = h.closest('.under-sticky') ? 64 : 0;
    h.classList.toggle('stuck', h.getBoundingClientRect().top <= vt + offset + 0.5 && view.scrollTop > 0);
  });
  const el = $('#main-sticky');
  if (!sticky) { el.classList.remove('show', 'solid'); return; }
  const hero = $('.hero', view) || $('.page-hero', view);
  const limit = hero ? hero.offsetHeight - 64 : 120;
  el.classList.toggle('solid', view.scrollTop > 40);
  el.classList.toggle('show', view.scrollTop > limit);
}
view.addEventListener('scroll', onViewScroll, { passive: true });
window.addEventListener('resize', () => activeList && activeList.draw(true));

async function tintHero(path, fallbackName) {
  const color = path ? await coverColor(path) : hueColor(fallbackName || 'x');
  const host = $('.tinted', view);
  if (host) host.style.setProperty('--tint', color);
  if (sticky) { sticky.color = color; $('#main-sticky').style.setProperty('--tint', color); }
  return color;
}

/* =============================================================================
   Views
   ========================================================================== */
function emptyLibraryHtml() {
  return `<div class="empty-state">
    <div class="empty-icon">${ICON.note}</div>
    <h2>Let's fill up your library</h2>
    <p>Add a folder with FLAC files. Flacoff reads titles, albums, artists and cover art, and keeps everything offline.</p>
    <button class="btn primary" data-action="add-folder">Add music folder</button>
  </div>`;
}

// ---- Home ----
function renderHome() {
  if (!S.tracks.length) {
    return { html: `<div class="view-pad"><h1 class="page-title">${greeting()}</h1>${emptyLibraryHtml()}</div>` };
  }
  const recents = recentItems();
  const recentAlbums = [...S.albums].sort((a, b) => b.addedAt - a.addedAt).map(albumItem);
  const quick = [];
  const seen = new Set();
  const addQ = (it) => { if (it && !seen.has(it.key) && quick.length < 8) { seen.add(it.key); quick.push(it); } };
  if (S.liked.size) addQ(likedItem());
  recents.forEach(addQ);
  S.playlists.map(playlistItem).forEach(addQ);
  recentAlbums.forEach(addQ);

  const recentKeys = new Set(recents.map((r) => r.key));
  const rediscover = S.rediscover.map(albumItem).filter((it) => !recentKeys.has(it.key)).slice(0, 12);
  const topArtists = [...S.artists].sort((a, b) => b.plays - a.plays || b.trackCount - a.trackCount).slice(0, 12).map(artistItem);
  const anyPlays = S.artists.some((a) => a.plays > 0);

  const html = `<div class="home tinted">
    <div class="home-bg"></div>
    <div class="view-pad">
      <div class="chips-row"><button class="chip on">All</button><button class="chip" data-route='{"name":"albums"}'>Albums</button><button class="chip" data-route='{"name":"artists"}'>Artists</button><button class="chip" data-route='{"name":"songs"}'>Songs</button></div>
      <h1 class="greeting">${greeting()}</h1>
      <div class="quick-grid">${quick.map((it) => `<div class="quick" data-key="${esc(it.key)}">${itemCoverHtml(it, 'quick-cover')}<span class="quick-title">${esc(it.title)}</span>${fabHtml(it.key, 'quick-fab')}</div>`).join('')}</div>
      ${shelfHtml('Jump back in', recents.slice(0, 12), { sub: 'Recently played', showAll: recents.length > 6 ? { name: 'recents' } : null })}
      ${shelfHtml('Recently added', recentAlbums.slice(0, 12), { showAll: { name: 'albums' } })}
      ${shelfHtml(anyPlays ? 'Your top artists' : 'Artists in your library', topArtists, { showAll: { name: 'artists' } })}
      ${shelfHtml('Your playlists', S.playlists.map(playlistItem))}
      ${shelfHtml('Rediscover your library', rediscover, { sub: 'Albums you haven’t played lately' })}
    </div>
  </div>`;
  return {
    html,
    after: () => {
      const bg = $('.home-bg', view);
      const setTint = async (it) => { if (bg) bg.style.backgroundColor = it ? (it.cover ? await coverColor(it.cover) : it.special === 'liked' ? 'hsl(28 70% 38%)' : hueColor(it.title)) : ''; };
      setTint(quick[0]);
      $$('.quick', view).forEach((q) => q.addEventListener('mouseenter', () => setTint(ITEMS.get(q.dataset.key))));
    },
  };
}

function renderRecents() {
  const items = recentItems();
  return { html: `<div class="view-pad"><h1 class="page-title">Recently played</h1>${items.length ? `<div class="grid">${items.map(cardHtml).join('')}</div>` : '<p class="muted">Nothing played yet.</p>'}</div>` };
}

// ---- Search ----
function scoreMatch(text, q) {
  const t = text.toLowerCase();
  if (t === q) return 100;
  if (t.startsWith(q)) return 80;
  if (t.split(/\s+/).some((w) => w.startsWith(q))) return 60;
  return t.includes(q) ? 30 : 0;
}

function renderSearch(r) {
  const q = (r.query || '').trim().toLowerCase();
  if (!q) {
    const tiles = [
      ...(S.liked.size ? [{ it: likedItem(), color: 'hsl(28 70% 42%)' }] : []),
      { it: songsItem(), color: 'hsl(205 55% 38%)' },
      ...S.genres.slice(0, 40).map((g) => ({ it: genreItem(g), color: hueColor(g.name) })),
      ...(S.artists.length ? [{ it: { key: '__artists', title: 'Artists', route: { name: 'artists' } }, color: 'hsl(330 50% 40%)' }] : []),
      ...(S.albums.length ? [{ it: { key: '__albums', title: 'Albums', route: { name: 'albums' } }, color: 'hsl(265 45% 42%)' }] : []),
    ];
    tiles.forEach((t) => { if (!ITEMS.has(t.it.key)) ITEMS.set(t.it.key, t.it); });
    return { html: `<div class="view-pad"><h2 class="browse-title">Browse all</h2>
      ${S.tracks.length ? `<div class="tiles">${tiles.map(({ it, color }) => `<div class="tile" data-key="${esc(it.key)}" style="--tile:${color}"><span>${esc(it.title)}</span>${it.cover ? coverHtml(it.cover, 'tile-cover') : ''}</div>`).join('')}</div>` : emptyLibraryHtml()}
      ${S.tracks.length && !S.genres.length ? '<p class="muted small-print">Genre tiles appear when your files have genre tags.</p>' : ''}</div>` };
  }

  const songs = S.tracks
    .map((t) => ({ t, s: Math.max(scoreMatch(t.title, q) * 1.1, scoreMatch(t.artist, q), scoreMatch(t.album, q) * 0.9) }))
    .filter((x) => x.s > 0).sort((a, b) => b.s - a.s || b.t.playCount - a.t.playCount).map((x) => x.t);
  const albums = S.albums.map((a) => ({ a, s: Math.max(scoreMatch(a.title, q), scoreMatch(a.artist, q) * 0.8) })).filter((x) => x.s > 0).sort((a, b) => b.s - a.s).map((x) => albumItem(x.a));
  const artists = S.artists.map((a) => ({ a, s: scoreMatch(a.name, q) })).filter((x) => x.s > 0).sort((a, b) => b.s - a.s).map((x) => artistItem(x.a));
  const playlists = S.playlists.filter((p) => scoreMatch(p.name, q)).map(playlistItem);

  if (!songs.length && !albums.length && !artists.length && !playlists.length) {
    return { html: `<div class="view-pad"><div class="empty-state small"><h2>No results found for “${esc(r.query)}”</h2><p>Please make sure your words are spelled correctly, or use fewer or different keywords.</p></div></div>` };
  }

  // Top result: best scoring artist/album/song.
  const cands = [
    ...artists.slice(0, 1).map((it) => ({ it, s: scoreMatch(it.title, q) + 5, label: 'Artist' })),
    ...albums.slice(0, 1).map((it) => ({ it, s: scoreMatch(it.title, q), label: 'Album' })),
    ...songs.slice(0, 1).map((t) => ({ song: t, s: scoreMatch(t.title, q) - 1, label: 'Song' })),
  ].sort((a, b) => b.s - a.s);
  const top = cands[0];
  const topHtml = top.song
    ? `<div class="top-result" data-song="${top.song.id}">${coverHtml(top.song.cover, 'top-cover')}<div class="top-title">${esc(top.song.title)}</div><div class="top-sub"><span class="pill-label">Song</span> ${esc(top.song.artist)}</div><button class="fab top-fab" data-top-song="${top.song.id}"><span class="i-play">${ICON.play}</span><span class="i-pause">${ICON.pause}</span></button></div>`
    : `<div class="top-result" data-key="${esc(top.it.key)}">${itemCoverHtml(top.it, 'top-cover')}<div class="top-title">${esc(top.it.title)}</div><div class="top-sub"><span class="pill-label">${top.label}</span> ${top.label === 'Album' ? esc(top.it.ctx.albumArtist) : ''}</div>${fabHtml(top.it.key, 'top-fab')}</div>`;

  const ctx = { type: 'library', label: `Search: ${r.query}` };
  const html = `<div class="view-pad search-results">
    <div class="search-top">
      <section><div class="section-head"><h2>Top result</h2></div>${topHtml}</section>
      <section class="search-songs"><div class="section-head"><h2>Songs</h2></div><div id="songs-slot"></div></section>
    </div>
    ${shelfHtml('Artists', artists.slice(0, 12))}
    ${shelfHtml('Albums', albums.slice(0, 12))}
    ${shelfHtml('Playlists', playlists.slice(0, 12))}
    ${songs.length > 4 ? `<section><div class="section-head"><h2>All matching songs</h2><span class="muted">${plural(songs.length, 'song')}</span></div><div id="all-slot"></div></section>` : ''}
  </div>`;
  return {
    html,
    after: () => {
      const compact = songs.slice(0, 4);
      if (compact.length) trackList($('#songs-slot'), compact, { mode: 'popular', context: ctx, compact: true });
      const topSongBtn = $('[data-top-song]', view);
      if (topSongBtn) topSongBtn.addEventListener('click', (e) => { e.stopPropagation(); playList(songs, 0, ctx); });
      if (songs.length > 4) trackList($('#all-slot'), songs, { mode: 'list', context: ctx });
    },
  };
}

// ---- Collections ----
function renderSongs() {
  const it = songsItem();
  if (!S.tracks.length) return { html: `<div class="view-pad"><h1 class="page-title">All songs</h1>${emptyLibraryHtml()}</div>` };
  const total = S.tracks.reduce((s, t) => s + t.duration, 0);
  const html = `<div class="tinted" style="--tint:hsl(205 45% 32%)">
    <div class="hero"><div class="cover songs-cover hero-cover">${ICON.note}</div>
      <div class="hero-meta"><span class="eyebrow">Library</span><h1 class="hero-title">All songs</h1>
      <div class="hero-sub">${plural(S.tracks.length, 'song')}, ${fmtLong(total)}</div></div></div>
    <div class="hero-fade"><div class="view-pad">${actionBar(it, { queue: true })}<div id="list-slot"></div></div></div></div>`;
  return { html, after: () => { setupSticky('All songs', it.key, 'hsl(205 45% 32%)'); bindActionBar(it, S.tracks); trackList($('#list-slot'), S.tracks, { mode: 'list', context: it.ctx, underSticky: true }); } };
}

function renderAlbums() {
  const items = S.albums.map(albumItem);
  return { html: `<div class="view-pad"><div class="list-header"><h1 class="page-title">Albums</h1><span class="muted">${plural(items.length, 'album')}</span></div>
    ${items.length ? `<div class="grid">${items.map(cardHtml).join('')}</div>` : (S.tracks.length ? '<p class="muted">No tagged albums yet.</p>' : emptyLibraryHtml())}</div>` };
}

function renderArtists() {
  const items = S.artists.map(artistItem);
  return { html: `<div class="view-pad"><div class="list-header"><h1 class="page-title">Artists</h1><span class="muted">${plural(items.length, 'artist')}</span></div>
    ${items.length ? `<div class="grid">${items.map(cardHtml).join('')}</div>` : emptyLibraryHtml()}</div>` };
}

function actionBar(it, { shuffle = true, queue = false, more = false, disabled = false } = {}) {
  return `<div class="action-bar">
    ${fabHtml(it.key, `big ${disabled ? 'disabled' : ''}`)}
    ${shuffle ? `<button class="ab-btn ${S.player?.shuffle ? 'on' : ''}" data-ab="shuffle" title="Shuffle play" ${disabled ? 'disabled' : ''}>${ICON.shuffle}</button>` : ''}
    ${queue ? `<button class="ab-btn" data-ab="queue" title="Add to queue" ${disabled ? 'disabled' : ''}>${ICON.addQueue}</button>` : ''}
    ${more ? `<button class="ab-btn" data-ab="more" title="More options">${ICON.more}</button>` : ''}
  </div>`;
}
function bindActionBar(it, tracks, onMore) {
  const on = (k, fn) => { const b = $(`[data-ab="${k}"]`, view); if (b) b.addEventListener('click', fn); };
  on('shuffle', () => playItem(it, { shuffle: true }));
  on('queue', () => safe(() => invoke('enqueue', { trackIds: tracks.map((t) => t.id), next: false }), `Added ${plural(tracks.length, 'song')} to queue`));
  if (onMore) on('more', onMore);
}

async function renderAlbum(r) {
  const tracks = await invoke('get_album_tracks', { album: r.album, albumArtist: r.albumArtist });
  const a = S.albums.find((x) => x.title === r.album && x.artist === r.albumArtist)
    || { title: r.album, artist: r.albumArtist, cover: tracks[0]?.cover, year: tracks[0]?.year || 0, addedAt: 0, trackCount: tracks.length, duration: 0 };
  const it = albumItem(a);
  const dur = tracks.reduce((s, t) => s + t.duration, 0);
  const artist = S.artistMap.get(a.artist);
  const more = (artist?.albums || []).filter((x) => x.title !== a.title).map(albumItem);
  const html = `<div class="tinted">
    <div class="hero">${coverHtml(a.cover, 'hero-cover', 'disc')}
      <div class="hero-meta"><span class="eyebrow">Album</span><h1 class="hero-title ${a.title.length > 28 ? 'long' : ''}">${esc(a.title)}</h1>
        <div class="hero-sub">${artist?.cover ? coverHtml(artist.cover, 'avatar round') : ''}<a class="strong" data-artist-name="${esc(a.artist)}">${esc(a.artist)}</a>${a.year ? `<span class="dot">•</span>${a.year}` : ''}<span class="dot">•</span>${plural(tracks.length, 'song')}, <span class="muted-inline">${fmtLong(dur)}</span></div></div></div>
    <div class="hero-fade"><div class="view-pad">${actionBar(it, { queue: true, more: true })}<div id="list-slot"></div>
      <div class="album-foot">${a.year ? `<div>${a.year}</div>` : ''}<div>${plural(tracks.length, 'song')} • FLAC</div></div>
      ${shelfHtml(`More by ${a.artist}`, more.slice(0, 12), { showAll: more.length ? { name: 'artist', artist: a.artist } : null })}
    </div></div></div>`;
  return {
    html,
    after: () => {
      setupSticky(a.title, it.key);
      tintHero(a.cover, a.title);
      bindActionBar(it, tracks, (e) => collectionMenu(e, tracks, { artist: a.artist }));
      trackList($('#list-slot'), tracks, { mode: 'album', context: it.ctx, underSticky: true });
    },
  };
}

async function renderPlaylist(r) {
  const p = S.playlists.find((x) => x.id === r.id);
  if (!p) { setTimeout(() => go({ name: 'home' }, { replace: true })); return undefined; }
  const tracks = await invoke('get_playlist_tracks', { playlistId: p.id });
  const it = playlistItem(p);
  const dur = tracks.reduce((s, t) => s + t.duration, 0);
  const html = `<div class="tinted">
    <div class="hero">${mosaicHtml(tracks.map((t) => t.cover), 'hero-cover')}
      <div class="hero-meta"><span class="eyebrow">Playlist</span><h1 class="hero-title clickable ${p.name.length > 28 ? 'long' : ''}" data-rename title="Rename">${esc(p.name)}</h1>
        <div class="hero-sub"><span class="strong">You</span><span class="dot">•</span>${plural(tracks.length, 'song')}${tracks.length ? `, <span class="muted-inline">${fmtLong(dur)}</span>` : ''}</div></div></div>
    <div class="hero-fade"><div class="view-pad">${actionBar(it, { queue: !!tracks.length, more: true, disabled: !tracks.length, shuffle: !!tracks.length })}
      ${tracks.length ? '<div id="list-slot"></div>' : ''}
      <div class="finder">
        <h2>${tracks.length ? 'Find more songs' : 'Let’s find something for your playlist'}</h2>
        <label class="finder-search">${ICON.search}<input id="finder-input" placeholder="Search for songs or albums" spellcheck="false"></label>
        <div id="finder-results"></div>
      </div>
    </div></div></div>`;
  return {
    html,
    after: () => {
      setupSticky(p.name, it.key);
      tintHero(tracks.find((t) => t.cover)?.cover, p.name);
      bindActionBar(it, tracks, (e) => playlistMenu(p, e, tracks));
      $('[data-rename]', view).addEventListener('click', () => renamePlaylist(p));
      if (tracks.length) trackList($('#list-slot'), tracks, { mode: 'dated', context: it.ctx, playlistId: p.id, underSticky: true });
      bindFinder(p, new Set(tracks.map((t) => t.id)));
    },
  };
}

function bindFinder(p, inPlaylist) {
  const input = $('#finder-input', view);
  const out = $('#finder-results', view);
  let timer;
  input.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      const q = input.value.trim().toLowerCase();
      if (!q) { out.innerHTML = ''; return; }
      const res = S.tracks.filter((t) => t.title.toLowerCase().includes(q) || t.artist.toLowerCase().includes(q) || t.album.toLowerCase().includes(q)).slice(0, 20);
      out.innerHTML = res.length ? res.map((t) => `<div class="finder-row">${coverHtml(t.cover, 'xs')}<span class="tt"><span class="t1">${esc(t.title)}</span><span class="t2">${esc(t.artist)}</span></span><span class="finder-album">${esc(t.album)}</span>
        <button class="btn small ${inPlaylist.has(t.id) ? 'ghost' : 'outline'}" data-add="${t.id}" ${inPlaylist.has(t.id) ? 'disabled' : ''}>${inPlaylist.has(t.id) ? 'Added' : 'Add'}</button></div>`).join('')
        : `<p class="muted">No songs match “${esc(input.value)}”.</p>`;
    }, 120);
  });
  out.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-add]');
    if (!b) return;
    const id = +b.dataset.add;
    if (await safe(() => invoke('add_to_playlist', { playlistId: p.id, trackIds: [id] })) === undefined) return;
    toast(`Added to ${p.name}`);
    const scroll = view.scrollTop;
    const q = input.value;
    await reloadPlaylists();
    await render();
    view.scrollTop = scroll;
    const ni = $('#finder-input', view);
    if (ni) { ni.value = q; ni.dispatchEvent(new Event('input')); }
  });
}

async function renderLiked() {
  const tracks = await invoke('get_liked_tracks');
  const it = likedItem();
  const dur = tracks.reduce((s, t) => s + t.duration, 0);
  const html = `<div class="tinted" style="--tint:hsl(28 62% 34%)">
    <div class="hero"><div class="cover liked-cover hero-cover">${ICON.heartFill}</div>
      <div class="hero-meta"><span class="eyebrow">Playlist</span><h1 class="hero-title">Liked Songs</h1>
      <div class="hero-sub"><span class="strong">You</span><span class="dot">•</span>${plural(tracks.length, 'song')}${tracks.length ? `, <span class="muted-inline">${fmtLong(dur)}</span>` : ''}</div></div></div>
    <div class="hero-fade"><div class="view-pad">
      ${tracks.length ? `${actionBar(it, { queue: true })}<div id="list-slot"></div>`
        : `<div class="empty-state small"><div class="empty-icon">${ICON.heart}</div><h2>Songs you like will appear here</h2><p>Save songs by tapping the heart icon.</p><button class="btn primary" data-route='{"name":"songs"}'>Find songs</button></div>`}
    </div></div></div>`;
  return { html, after: () => { setupSticky('Liked Songs', it.key, 'hsl(28 62% 34%)'); bindActionBar(it, tracks); if (tracks.length) trackList($('#list-slot'), tracks, { mode: 'dated', context: it.ctx, underSticky: true }); } };
}

function renderArtist(r) {
  const a = S.artistMap.get(r.artist);
  if (!a) { setTimeout(() => go({ name: 'artists' }, { replace: true })); return undefined; }
  const it = artistItem(a);
  const tracks = artistTracks(a.name);
  const popular = [...tracks].sort((x, y) => y.playCount - x.playCount || x.title.localeCompare(y.title));
  const appearsOn = S.albums.filter((al) => al.artist !== a.name && S.tracks.some((t) => t.album === al.title && t.albumArtist === al.artist && t.artist === a.name)).map(albumItem);
  const likedHere = tracks.filter((t) => S.liked.has(t.id)).length;
  const url = coverUrl(a.cover);
  const html = `<div class="tinted artist-page">
    <div class="hero artist-hero">${url ? `<div class="artist-bg" style="background-image:url('${esc(url)}')"></div>` : ''}
      <div class="hero-meta"><span class="eyebrow">${ICON.person} Artist in your library</span><h1 class="hero-title huge">${esc(a.name)}</h1>
      <div class="hero-sub">${plural(tracks.length, 'song')}<span class="dot">•</span>${plural(a.albums.length, 'album')}${a.plays ? `<span class="dot">•</span>${plural(a.plays, 'play')}` : ''}</div></div></div>
    <div class="hero-fade"><div class="view-pad">${actionBar(it, { queue: true })}
      <div class="artist-cols">
        <section class="artist-popular"><div class="section-head"><h2>Popular</h2></div><div id="popular-slot"></div>
          ${popular.length > 5 ? '<button class="link-btn see-more" id="see-more">See more</button>' : ''}</section>
        ${likedHere ? `<section class="artist-liked"><div class="section-head"><h2>Liked Songs</h2></div><div class="liked-pick" data-artist-liked>${coverHtml(a.cover, 'sm round')}<div><div class="t1">You've liked ${plural(likedHere, 'song')}</div><div class="t2">By ${esc(a.name)}</div></div></div></section>` : ''}
      </div>
      ${shelfHtml('Discography', a.albums.map(albumItem))}
      ${shelfHtml('Appears on', appearsOn)}
    </div></div></div>`;
  return {
    html,
    after: () => {
      setupSticky(a.name, it.key);
      tintHero(a.cover, a.name);
      bindActionBar(it, tracks);
      let n = 5;
      const slot = $('#popular-slot', view);
      const draw = () => { slot.innerHTML = ''; trackList(slot, popular.slice(0, n), { mode: 'popular', context: it.ctx }); };
      draw();
      const more = $('#see-more', view);
      if (more) more.addEventListener('click', () => { n = n === 5 ? 10 : 5; more.textContent = n === 5 ? 'See more' : 'Show less'; draw(); });
      const lk = $('[data-artist-liked]', view);
      if (lk) lk.addEventListener('click', () => go({ name: 'liked' }));
    },
  };
}

function renderGenre(r) {
  const g = S.genres.find((x) => x.name === r.genre);
  if (!g) { setTimeout(() => go({ name: 'search', query: '' }, { replace: true })); return undefined; }
  const it = genreItem(g);
  const tracks = genreTracks(g.name);
  const albums = S.albums.filter((al) => tracks.some((t) => t.album === al.title && t.albumArtist === al.artist)).map(albumItem);
  const color = hueColor(g.name);
  const html = `<div class="tinted" style="--tint:${color}">
    <div class="hero genre-hero"><div class="hero-meta"><span class="eyebrow">Genre</span><h1 class="hero-title huge">${esc(g.name)}</h1>
      <div class="hero-sub">${plural(tracks.length, 'song')}<span class="dot">•</span>${plural(albums.length, 'album')}</div></div></div>
    <div class="hero-fade"><div class="view-pad">${actionBar(it, { queue: true })}
      ${shelfHtml('Albums', albums.slice(0, 12))}
      <section><div class="section-head"><h2>Songs</h2></div><div id="list-slot"></div></section>
    </div></div></div>`;
  return { html, after: () => { setupSticky(g.name, it.key, color); bindActionBar(it, tracks); trackList($('#list-slot'), tracks, { mode: 'list', context: it.ctx }); } };
}

function renderSettings() {
  return {
    html: `<div class="view-pad narrow"><h1 class="page-title">Library folders</h1>
    <p class="muted">Flacoff watches these folders for FLAC files. Rescanning picks up new, changed and deleted files; your playlists and liked songs are kept.</p>
    <div class="folder-list">${S.folders.length ? S.folders.map((f, i) => `<div class="folder-row">${ICON.folder}<span>${esc(f)}</span><button class="btn small ghost" data-remove-folder="${i}">Remove</button></div>`).join('') : '<p class="muted">No folders yet.</p>'}</div>
    <div class="btn-row"><button class="btn primary" data-action="add-folder">Add folder</button>${S.folders.length ? '<button class="btn outline" data-action="rescan">Rescan library</button>' : ''}</div>
    <div class="stats">
      <div><strong>${S.tracks.length.toLocaleString()}</strong><span>songs</span></div>
      <div><strong>${S.albums.length.toLocaleString()}</strong><span>albums</span></div>
      <div><strong>${S.artists.length.toLocaleString()}</strong><span>artists</span></div>
      <div><strong>${S.playlists.length.toLocaleString()}</strong><span>playlists</span></div>
      <div><strong>${fmtLong(S.tracks.reduce((s, t) => s + t.duration, 0)).replace(/ \d+ sec$/, '')}</strong><span>of music</span></div>
    </div>
    <h2 class="kbd-title">Keyboard shortcuts</h2>
    <div class="kbd-grid">
      <span><kbd>Space</kbd></span><span>Play / pause</span>
      <span><kbd>Ctrl</kbd> <kbd>→</kbd> / <kbd>←</kbd></span><span>Next / previous</span>
      <span><kbd>Ctrl</kbd> <kbd>↑</kbd> / <kbd>↓</kbd></span><span>Volume</span>
      <span><kbd>Ctrl</kbd> <kbd>S</kbd></span><span>Shuffle</span>
      <span><kbd>Ctrl</kbd> <kbd>R</kbd></span><span>Repeat</span>
      <span><kbd>Alt</kbd> <kbd>Shift</kbd> <kbd>B</kbd></span><span>Like the current song</span>
      <span><kbd>Ctrl</kbd> <kbd>K</kbd> or <kbd>/</kbd></span><span>Search</span>
      <span><kbd>Alt</kbd> <kbd>←</kbd> / <kbd>→</kbd></span><span>Back / forward</span>
      <span><kbd>Enter</kbd></span><span>Play the selected row</span>
    </div>
  </div>`,
    after: () => $$('[data-remove-folder]', view).forEach((b) => b.addEventListener('click', () => {
      const f = S.folders[+b.dataset.removeFolder];
      confirmModal('Remove folder?', `Songs from “${f}” will be removed from your library, playlists and Liked Songs. Files on disk are not touched.`, 'Remove', async () => {
        await safe(() => invoke('remove_folder', { path: f }), 'Folder removed');
      });
    })),
  };
}

/* =============================================================================
   Global clicks (cards, routes, actions)
   ========================================================================== */
document.addEventListener('click', async (e) => {
  const fab = e.target.closest('[data-fab]');
  if (fab) {
    e.stopPropagation();
    if (fab.classList.contains('disabled')) return;
    const it = ITEMS.get(fab.dataset.fab);
    if (it) playItem(it);
    return;
  }
  const routeEl = e.target.closest('[data-route]');
  if (routeEl) { go(JSON.parse(routeEl.dataset.route)); return; }
  const artistEl = e.target.closest('[data-artist-name]');
  if (artistEl) { openArtist(artistEl.dataset.artistName); return; }
  const keyEl = e.target.closest('[data-key]');
  if (keyEl && !e.target.closest('#lib-list')) {
    const it = ITEMS.get(keyEl.dataset.key);
    if (it && it.route) go(it.route);
    return;
  }
  const songEl = e.target.closest('[data-song]');
  if (songEl) {
    const t = S.tracks.find((x) => x.id === +songEl.dataset.song);
    if (t) go({ name: 'album', album: t.album, albumArtist: t.albumArtist });
    return;
  }
  switch (e.target.closest('[data-action]')?.dataset.action) {
    case 'add-folder': return addFolder();
    case 'rescan': return safe(() => invoke('rescan_library'));
    default:
  }
});
document.addEventListener('contextmenu', (e) => {
  const card = e.target.closest('[data-key]');
  if (!card || e.target.closest('.tl-row')) return;
  const it = ITEMS.get(card.dataset.key);
  if (!it || !it.load) return;
  e.preventDefault();
  itemMenu(it, e);
});

async function addFolder() {
  const path = await safe(pickFolder);
  if (path && path !== true) await safe(() => invoke('add_folder', { path }));
}

async function toggleLike(ids, force) {
  const liked = force ?? !ids.every((id) => S.liked.has(id));
  if (await safe(() => invoke('set_liked', { trackIds: ids, liked })) === undefined) return;
  ids.forEach((id) => (liked ? S.liked.add(id) : S.liked.delete(id)));
  toast(liked ? 'Added to Liked Songs' : 'Removed from Liked Songs');
  refreshLikes();
}
function refreshLikes() {
  renderLibrary();
  renderPlayerTrack();
  renderRight();
  if (S.route.name === 'liked') { const s = view.scrollTop; render().then(() => { view.scrollTop = s; }); } else if (activeList) activeList.draw(true);
}

/* =============================================================================
   Your Library sidebar
   ========================================================================== */
function libraryItems() {
  const f = S.libFilter;
  let items = [];
  if (!f || f === 'playlist') items.push(...S.playlists.map(playlistItem));
  if (!f || f === 'album') items.push(...S.albums.map(albumItem));
  if (!f || f === 'artist') items.push(...S.artists.map(artistItem));
  const q = S.libQuery.toLowerCase();
  if (q) items = items.filter((it) => it.title.toLowerCase().includes(q) || it.libSub.toLowerCase().includes(q));
  if (S.libSort === 'alpha') items.sort((a, b) => a.title.localeCompare(b.title));
  else {
    const order = new Map(S.recents.map((c, i) => [ctxKey(c), i]));
    items.sort((a, b) => (order.get(a.key) ?? 1e9) - (order.get(b.key) ?? 1e9) || (b.sortTime || 0) - (a.sortTime || 0));
  }
  const pinned = [];
  if ((!f || f === 'playlist') && (!q || 'liked songs'.includes(q))) pinned.push(likedItem());
  if (!f && (!q || 'all songs'.includes(q)) && S.tracks.length) pinned.push(songsItem());
  return [...pinned, ...items];
}

function renderLibrary() {
  $$('#lib-chips .chip').forEach((c) => c.classList.toggle('on', c.dataset.filter === S.libFilter));
  $('#lib-chips').classList.toggle('filtered', !!S.libFilter);
  $('#lib-sort-label').textContent = S.libSort === 'alpha' ? 'Alphabetical' : 'Recents';
  const items = libraryItems();
  $('#lib-list').innerHTML = items.length
    ? items.map((it) => `<div class="lib-item" data-key="${esc(it.key)}" title="${esc(it.title)}">
        ${itemCoverHtml(it, 'lib-cover')}<div class="tt"><span class="t1">${it.special === 'liked' ? ICON.heartFill.replace('<svg', '<svg class="pin"') : ''}${esc(it.title)}</span><span class="t2">${esc(it.libSub)}</span></div>
        <span class="lib-playing">${ICON.speaker}</span></div>`).join('')
    : (S.tracks.length || S.playlists.length
      ? '<p class="lib-empty">Nothing matches.</p>'
      : `<div class="lib-cta"><strong>Add your music</strong><p>Point Flacoff at a folder of FLAC files to build your library.</p><button class="btn small primary" data-action="add-folder">Add folder</button></div>
         <div class="lib-cta"><strong>Create your first playlist</strong><p>It's easy, we'll help you.</p><button class="btn small" data-action="new-playlist-cta">Create playlist</button></div>`);
  markLibraryActive();
}

function markLibraryActive() {
  const routeKey = JSON.stringify(S.route);
  const curKey = ctxKey(S.player?.context);
  $$('#lib-list .lib-item').forEach((el) => {
    const it = ITEMS.get(el.dataset.key);
    el.classList.toggle('active', !!it && JSON.stringify(it.route) === routeKey);
    el.classList.toggle('current', el.dataset.key === curKey);
    el.classList.toggle('playing', el.dataset.key === curKey && !!S.player?.playing);
  });
}

$('#lib-list').addEventListener('click', (e) => {
  if (e.target.closest('[data-action="new-playlist-cta"]')) return newPlaylist();
  const el = e.target.closest('.lib-item');
  if (!el) return;
  const it = ITEMS.get(el.dataset.key);
  if (it) go(it.route);
});
$('#lib-list').addEventListener('dblclick', (e) => {
  const el = e.target.closest('.lib-item');
  const it = el && ITEMS.get(el.dataset.key);
  if (it) playItem(it);
});
$('#lib-list').addEventListener('contextmenu', (e) => {
  const el = e.target.closest('.lib-item');
  const it = el && ITEMS.get(el.dataset.key);
  if (!it) return;
  e.preventDefault();
  itemMenu(it, e);
});
$('#lib-chips').addEventListener('click', (e) => {
  const c = e.target.closest('.chip');
  if (!c) return;
  S.libFilter = S.libFilter === c.dataset.filter ? null : c.dataset.filter;
  localStorage.setItem('libFilter', S.libFilter || '');
  if (!S.libFilter) localStorage.removeItem('libFilter');
  renderLibrary();
});
$('#lib-sort').addEventListener('click', () => {
  S.libSort = S.libSort === 'alpha' ? 'recents' : 'alpha';
  localStorage.setItem('libSort', S.libSort);
  renderLibrary();
});
$('#lib-search-input').addEventListener('input', (e) => { S.libQuery = e.target.value.trim(); renderLibrary(); });
$('#lib-search').addEventListener('click', () => { $('#lib-search').classList.add('open'); $('#lib-search-input').focus(); });
$('#lib-search-input').addEventListener('blur', () => { if (!S.libQuery) $('#lib-search').classList.remove('open'); });
$('#lib-create').addEventListener('click', () => newPlaylist());
$('#lib-title').addEventListener('click', () => { S.libFilter = null; localStorage.removeItem('libFilter'); renderLibrary(); });

/* =============================================================================
   Menus
   ========================================================================== */
const menu = $('#menu');
function showMenu(items, e) {
  menu.innerHTML = items.map((it, i) => (it === '-' ? '<div class="menu-sep"></div>'
    : `<button class="menu-item ${it.danger ? 'danger' : ''}" data-i="${i}" ${it.disabled ? 'disabled' : ''}>${it.icon ? `<span class="mi-icon">${ICON[it.icon]}</span>` : '<span class="mi-icon"></span>'}<span class="mi-label">${esc(it.label)}</span>${it.sub ? `<span class="chev">${ICON.fwd}</span>` : ''}</button>`)).join('');
  menu.hidden = false;
  const r = menu.getBoundingClientRect();
  menu.style.left = `${Math.max(8, Math.min(e.clientX, innerWidth - r.width - 8))}px`;
  menu.style.top = `${Math.max(8, Math.min(e.clientY, innerHeight - r.height - 8))}px`;
  menu.onclick = (ev) => {
    const b = ev.target.closest('.menu-item');
    if (!b) return;
    ev.stopPropagation();
    const it = items[+b.dataset.i];
    if (it.sub) {
      const br = b.getBoundingClientRect();
      showMenu(it.sub(), { clientX: br.right - 8, clientY: br.top });
    } else { hideMenu(); it.run(); }
  };
}
function hideMenu() { menu.hidden = true; }
document.addEventListener('mousedown', (e) => { if (!menu.hidden && !menu.contains(e.target)) hideMenu(); });
view.addEventListener('scroll', hideMenu, { passive: true });

function addToPlaylistItems(trackIds) {
  return [
    { label: 'New playlist', icon: 'plus', run: () => newPlaylist(trackIds) },
    ...(S.playlists.length ? ['-'] : []),
    ...S.playlists.map((p) => ({ label: p.name, run: () => addTracksTo(p, trackIds) })),
  ];
}

async function addTracksTo(p, trackIds) {
  const n = await safe(() => invoke('add_to_playlist', { playlistId: p.id, trackIds }));
  if (n === undefined) return;
  toast(n === 0 ? `Already in ${p.name}` : `Added to ${p.name}`);
  await reloadPlaylists();
  if (S.route.name === 'playlist' && S.route.id === p.id) render();
}

function trackMenu(t, e, opts = {}) {
  e.stopPropagation();
  const liked = S.liked.has(t.id);
  const items = [
    { label: 'Add to playlist', icon: 'plus', sub: () => addToPlaylistItems([t.id]) },
  ];
  if (opts.playlistId) {
    items.push({ label: 'Remove from this playlist', icon: 'trash', run: async () => {
      if (await safe(() => invoke('remove_from_playlist', { playlistId: opts.playlistId, trackId: t.id })) === undefined) return;
      await reloadPlaylists();
      const s = view.scrollTop; await render(); view.scrollTop = s;
    } });
  }
  items.push(
    { label: liked ? 'Remove from your Liked Songs' : 'Save to your Liked Songs', icon: liked ? 'heartFill' : 'heart', run: () => toggleLike([t.id]) },
    { label: 'Add to queue', icon: 'addQueue', run: () => safe(() => invoke('enqueue', { trackIds: [t.id], next: false }), 'Added to queue') },
    { label: 'Play next', icon: 'next', run: () => safe(() => invoke('enqueue', { trackIds: [t.id], next: true }), 'Playing next') },
    '-',
    { label: 'Go to artist', icon: 'person', run: () => openArtist(t.artist, t.albumArtist) },
    { label: 'Go to album', icon: 'disc', run: () => go({ name: 'album', album: t.album, albumArtist: t.albumArtist }) },
  );
  showMenu(items, e);
}

async function itemMenu(it, e) {
  e.stopPropagation();
  const tracksP = it.load();
  const withTracks = (fn) => async () => { const tr = await tracksP; if (tr.length) fn(tr); else toast(`${it.title} has no songs`); };
  const items = [
    { label: isPlayingCtx(it.key) ? 'Pause' : 'Play', icon: isPlayingCtx(it.key) ? 'pause' : 'play', run: () => playItem(it) },
    { label: 'Shuffle play', icon: 'shuffle', run: () => playItem(it, { shuffle: true }) },
    { label: 'Add to queue', icon: 'addQueue', run: withTracks((tr) => safe(() => invoke('enqueue', { trackIds: tr.map((t) => t.id), next: false }), `Added ${plural(tr.length, 'song')} to queue`)) },
    { label: 'Add to playlist', icon: 'plus', sub: () => [
      { label: 'New playlist', icon: 'plus', run: withTracks((tr) => newPlaylist(tr.map((t) => t.id))) },
      ...(S.playlists.length ? ['-'] : []),
      ...S.playlists.filter((p) => p.id !== it.ctx.id).map((p) => ({ label: p.name, run: withTracks((tr) => addTracksTo(p, tr.map((t) => t.id))) })),
    ] },
  ];
  if (it.kind === 'playlist') items.push('-', { label: 'Rename', icon: 'pencil', run: () => renamePlaylist(it.playlist) }, { label: 'Delete', icon: 'trash', danger: true, run: () => deletePlaylist(it.playlist) });
  if (it.kind === 'album') items.push('-', { label: 'Go to artist', icon: 'person', run: () => openArtist(it.ctx.albumArtist) });
  showMenu(items, e);
}

function collectionMenu(e, tracks, { artist } = {}) {
  e.stopPropagation();
  const ids = tracks.map((t) => t.id);
  const allLiked = ids.length && ids.every((id) => S.liked.has(id));
  const items = [
    { label: 'Add to queue', icon: 'addQueue', run: () => safe(() => invoke('enqueue', { trackIds: ids, next: false }), `Added ${plural(ids.length, 'song')} to queue`) },
    { label: 'Add to playlist', icon: 'plus', sub: () => addToPlaylistItems(ids) },
    { label: allLiked ? 'Remove all from Liked Songs' : 'Save all to Liked Songs', icon: allLiked ? 'heartFill' : 'heart', run: () => toggleLike(ids, !allLiked) },
  ];
  if (artist) items.push('-', { label: 'Go to artist', icon: 'person', run: () => openArtist(artist) });
  const r = e.target.closest('button').getBoundingClientRect();
  showMenu(items, { clientX: r.left, clientY: r.bottom + 4 });
}

function playlistMenu(p, e, tracks) {
  e.stopPropagation();
  const r = e.target.closest('button').getBoundingClientRect();
  showMenu([
    ...(tracks.length ? [{ label: 'Add to queue', icon: 'addQueue', run: () => safe(() => invoke('enqueue', { trackIds: tracks.map((t) => t.id), next: false }), `Added ${plural(tracks.length, 'song')} to queue`) }, '-'] : []),
    { label: 'Rename', icon: 'pencil', run: () => renamePlaylist(p) },
    { label: 'Delete', icon: 'trash', danger: true, run: () => deletePlaylist(p) },
  ], { clientX: r.left, clientY: r.bottom + 4 });
}

/* =============================================================================
   Playlists: create / rename / delete
   ========================================================================== */
function newPlaylist(trackIds) {
  promptModal('Create playlist', `My Playlist #${S.playlists.length + 1}`, 'Create', async (name) => {
    const id = await safe(() => invoke('create_playlist', { name, trackIds: trackIds && trackIds.length ? trackIds : null }));
    if (id === undefined) return false;
    await reloadPlaylists();
    if (trackIds && trackIds.length) toast(`Added to ${name}`);
    else go({ name: 'playlist', id });
    return true;
  });
}
function renamePlaylist(p) {
  promptModal('Edit details', p.name, 'Save', async (name) => {
    if (await safe(() => invoke('rename_playlist', { playlistId: p.id, name })) === undefined) return false;
    await reloadPlaylists();
    if (S.route.name === 'playlist' && S.route.id === p.id) render();
    return true;
  });
}
function deletePlaylist(p) {
  confirmModal('Delete from Your Library?', `This will delete “${p.name}” from Your Library. Your songs stay where they are.`, 'Delete', async () => {
    if (await safe(() => invoke('delete_playlist', { playlistId: p.id })) === undefined) return;
    toast('Removed from Your Library');
    await reloadPlaylists();
    await reloadRecents();
    if (S.route.name === 'playlist' && S.route.id === p.id) go({ name: 'home' }, { replace: true });
  });
}

/* =============================================================================
   Modals
   ========================================================================== */
function closeModal() { $('#modal-root').innerHTML = ''; }
function modal(html, onSubmit) {
  const root = $('#modal-root');
  root.innerHTML = `<div class="modal-backdrop"><form class="modal">${html}</form></div>`;
  const form = $('form', root);
  $('.modal-backdrop', root).addEventListener('mousedown', (e) => { if (e.target === e.currentTarget) closeModal(); });
  $$('[data-cancel]', form).forEach((b) => b.addEventListener('click', closeModal));
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if ((await onSubmit(form)) !== false) closeModal();
  });
  const input = $('input', form);
  (input || $('[type=submit]', form)).focus();
  if (input) input.select();
}
function promptModal(title, value, okLabel, onOk) {
  modal(`<div class="modal-head"><h2>${esc(title)}</h2><button type="button" class="modal-x" data-cancel title="Close">${ICON.close}</button></div>
    <label class="field"><span>Name</span><input class="text-input" maxlength="100" value="${esc(value)}" required></label>
    <div class="modal-btns"><button type="submit" class="btn white">${esc(okLabel)}</button></div>`,
  (form) => {
    const v = $('input', form).value.trim();
    return v ? onOk(v) : false;
  });
}
function confirmModal(title, text, okLabel, onOk) {
  modal(`<h2>${esc(title)}</h2><p class="muted">${esc(text)}</p>
    <div class="modal-btns"><button type="button" class="btn ghost" data-cancel>Cancel</button><button type="submit" class="btn primary">${esc(okLabel)}</button></div>`,
  () => onOk());
}

/* =============================================================================
   Player bar
   ========================================================================== */
const seekEl = $('#seek');
const volEl = $('#volume');

function setSlider(el, value, max) {
  el.max = max || 1;
  el.value = value;
  el.style.setProperty('--fill', `${max ? Math.min(100, (value / max) * 100) : 0}%`);
}

function renderPlayerTrack() {
  const t = S.player?.current;
  const liked = t && S.liked.has(t.id);
  $('#pl-track').innerHTML = t ? `
    <button class="pl-cover" title="${S.right === 'np' ? 'Hide' : 'Show'} Now Playing view">${coverHtml(t.cover, 'pl-art')}</button>
    <div class="tt"><a class="t1" data-pl-album title="${esc(t.title)}">${esc(t.title)}</a><a class="t2" data-pl-artist>${esc(t.artist)}</a></div>
    <button class="heart pl-heart ${liked ? 'on' : ''}" data-pl-like title="${liked ? 'Remove from Liked Songs' : 'Save to Liked Songs'}">${liked ? ICON.heartFill : ICON.heart}</button>` : '';
}
$('#pl-track').addEventListener('click', (e) => {
  const t = S.player?.current;
  if (!t) return;
  if (e.target.closest('[data-pl-album]')) go({ name: 'album', album: t.album, albumArtist: t.albumArtist });
  else if (e.target.closest('[data-pl-artist]')) openArtist(t.artist, t.albumArtist);
  else if (e.target.closest('[data-pl-like]')) toggleLike([t.id]);
  else if (e.target.closest('.pl-cover')) setRight(S.right === 'np' ? '' : 'np');
});

let lastTrackId = null;
function renderPlayer() {
  const p = S.player;
  const t = p?.current;
  document.body.classList.toggle('is-playing', !!p?.playing);
  document.body.classList.toggle('has-track', !!t);
  $('#play-btn').title = p?.playing ? 'Pause' : 'Play';
  $('#play-btn').disabled = !t;
  const sh = $('#shuffle-btn');
  sh.classList.toggle('on', !!p?.shuffle);
  sh.title = p?.shuffle ? 'Disable shuffle' : 'Enable shuffle';
  const rep = $('#repeat-btn');
  rep.classList.toggle('on', p?.repeat !== 'off');
  rep.classList.toggle('one', p?.repeat === 'one');
  rep.title = { off: 'Enable repeat', all: 'Enable repeat one', one: 'Disable repeat' }[p?.repeat || 'off'];
  $('#prev-btn').disabled = !t;
  $('#next-btn').disabled = !t;
  if (t?.id !== lastTrackId) { lastTrackId = t?.id; renderPlayerTrack(); }
  if (!S.seeking) {
    setSlider(seekEl, p?.position || 0, p?.duration || 0);
    $('#time-pos').textContent = t ? fmtTime(p.position) : '-:--';
  }
  $('#time-dur').textContent = t ? fmtTime(p.duration) : '-:--';
  if (p && document.activeElement !== volEl) { setSlider(volEl, p.volume, 1); updateMuteIcon(p.volume); }
  document.title = t ? `${t.title} • ${t.artist}` : 'Flacoff';

  // Every play/pause button bound to a context reflects whether it's playing.
  $$('[data-fab]').forEach((b) => {
    const on = isPlayingCtx(b.dataset.fab);
    b.classList.toggle('playing', on);
    b.title = on ? 'Pause' : 'Play';
  });
  $$('[data-ab="shuffle"]').forEach((b) => b.classList.toggle('on', !!p?.shuffle));
  markLibraryActive();
  renderRight();
  if (activeList) activeList.draw(true);
}

$('#play-btn').addEventListener('click', () => invoke('toggle_play'));
$('#next-btn').addEventListener('click', () => invoke('next_track'));
$('#prev-btn').addEventListener('click', () => invoke('previous_track'));
$('#shuffle-btn').addEventListener('click', () => invoke('set_shuffle', { shuffle: !S.player?.shuffle }));
const cycleRepeat = () => invoke('set_repeat', { repeat: { off: 'all', all: 'one', one: 'off' }[S.player?.repeat || 'off'] });
$('#repeat-btn').addEventListener('click', cycleRepeat);

seekEl.addEventListener('input', () => {
  S.seeking = true;
  setSlider(seekEl, +seekEl.value, +seekEl.max);
  $('#time-pos').textContent = fmtTime(+seekEl.value);
});
seekEl.addEventListener('change', () => { invoke('seek', { position: +seekEl.value }); S.seeking = false; });

let lastVolume = 0.75;
function updateMuteIcon(v) {
  $('#mute-btn').classList.toggle('muted', v === 0);
  $('#mute-btn').title = v === 0 ? 'Unmute' : 'Mute';
}
function setVolume(v) {
  setSlider(volEl, v, 1);
  updateMuteIcon(v);
  if (S.player) S.player.volume = v;
  invoke('set_volume', { volume: v });
}
volEl.addEventListener('input', () => setVolume(+volEl.value));
volEl.addEventListener('wheel', (e) => { e.preventDefault(); setVolume(Math.max(0, Math.min(1, +volEl.value - Math.sign(e.deltaY) * 0.05))); }, { passive: false });
$('#mute-btn').addEventListener('click', () => {
  const v = +volEl.value;
  if (v > 0) { lastVolume = v; setVolume(0); } else setVolume(lastVolume || 0.75);
});

/* =============================================================================
   Right panel: Now Playing view / Queue
   ========================================================================== */
function setRight(mode) {
  S.right = mode;
  localStorage.setItem('rightPanel', mode);
  renderRight();
  renderPlayerTrack();
}
$('#np-btn').addEventListener('click', () => setRight(S.right === 'np' ? '' : 'np'));
$('#queue-btn').addEventListener('click', () => setRight(S.right === 'queue' ? '' : 'queue'));

function queueRowHtml(t, kind, idx, { current = false } = {}) {
  return `<div class="q-row ${current ? 'current' : ''}" data-kind="${kind}" data-idx="${idx}">
    <div class="q-art">${coverHtml(t.cover, 'xs')}<span class="q-play">${current && S.player?.playing ? ICON.pause : ICON.play}</span></div>
    <span class="tt"><span class="t1">${esc(t.title)}</span><span class="t2">${esc(t.artist)}</span></span>
    ${kind === 'up' ? `<button class="q-remove" title="Remove from queue">${ICON.close}</button>` : ''}
  </div>`;
}

let rightColorFor = null;
function renderRight() {
  const panel = $('#right');
  const mode = S.right;
  document.body.classList.toggle('right-open', !!mode);
  $('#np-btn').classList.toggle('on', mode === 'np');
  $('#queue-btn').classList.toggle('on', mode === 'queue');
  if (!mode) { panel.innerHTML = ''; return; }
  const p = S.player;
  const t = p?.current;
  const upNext = p?.upNext || [];
  const upcoming = p?.upcoming || [];

  if (mode === 'queue') {
    let html = `<div class="rp-head"><h3>Queue</h3><button class="rp-x" data-close-right title="Close">${ICON.close}</button></div><div class="rp-body">`;
    if (!t) html += `<div class="rp-empty">${ICON.queue}<h4>Add to your queue</h4><p>Tap “Add to queue” from a song's menu to see it here.</p></div>`;
    else {
      html += `<div class="q-label">Now playing</div>${queueRowHtml(t, 'now', 0, { current: true })}`;
      if (upNext.length) html += `<div class="q-label row"><span>Next in queue</span><button class="link-btn" data-clear-queue>Clear queue</button></div>${upNext.map((x, i) => queueRowHtml(x, 'up', i)).join('')}`;
      if (upcoming.length) html += `<div class="q-label">Next from: <a data-ctx-link>${esc(contextLabel(p.context) || 'your music')}</a></div>${upcoming.slice(0, 50).map(([pos, x]) => queueRowHtml(x, 'ctx', pos)).join('')}`;
      if (!upNext.length && !upcoming.length) html += '<p class="rp-note">Nothing else is queued. Add songs with “Add to queue”.</p>';
    }
    panel.innerHTML = html + '</div>';
    return;
  }

  // Now playing view
  if (!t) {
    panel.innerHTML = `<div class="rp-head"><h3>Now playing</h3><button class="rp-x" data-close-right title="Close">${ICON.close}</button></div>
      <div class="rp-body"><div class="rp-empty">${ICON.note}<h4>Nothing playing yet</h4><p>Pick a song, album or playlist to start listening.</p></div></div>`;
    return;
  }
  const liked = S.liked.has(t.id);
  const next = upNext[0] || upcoming[0]?.[1];
  const album = S.albums.find((a) => a.title === t.album && a.artist === t.albumArtist);
  const artist = S.artistMap.get(t.albumArtist) || S.artistMap.get(t.artist);
  const full = S.tracks.find((x) => x.id === t.id) || t;
  panel.innerHTML = `<div class="np-wrap">
    <div class="rp-head"><h3 class="np-ctx" title="${esc(contextLabel(p.context))}">${esc(contextLabel(p.context) || 'Now playing')}</h3><button class="rp-x" data-close-right title="Close">${ICON.close}</button></div>
    <div class="rp-body">
      <button class="np-art" data-np-album>${coverHtml(t.cover, 'np-cover')}</button>
      <div class="np-title-row"><div class="tt"><a class="np-title" data-np-album>${esc(t.title)}</a><a class="np-artist" data-np-artist>${esc(t.artist)}</a></div>
        <button class="heart big ${liked ? 'on' : ''}" data-np-like title="${liked ? 'Remove from Liked Songs' : 'Save to Liked Songs'}">${liked ? ICON.heartFill : ICON.heart}</button></div>
      ${artist ? `<div class="np-card np-artist-card" data-np-artist>${artist.cover ? `<div class="np-artist-img" style="background-image:url('${esc(coverUrl(artist.cover))}')"><span>About the artist</span></div>` : ''}
        <div class="np-card-body"><div class="np-card-title">${esc(artist.name)}</div><div class="np-card-text">${plural(artist.trackCount, 'song')} and ${plural(artist.albums.length, 'album')} in your library${artist.plays ? ` • ${plural(artist.plays, 'play')}` : ''}</div></div></div>` : ''}
      <div class="np-card"><div class="np-card-head">Credits</div>
        <dl class="credits">
          <dt>Album</dt><dd><a data-np-album>${esc(t.album)}</a>${t.trackNo ? ` · Track ${t.trackNo}${album ? ` of ${album.trackCount}` : ''}` : ''}</dd>
          ${t.year ? `<dt>Released</dt><dd>${t.year}</dd>` : ''}
          ${t.genre ? `<dt>Genre</dt><dd>${esc(t.genre)}</dd>` : ''}
          <dt>Format</dt><dd>FLAC · ${fmtTime(t.duration)}</dd>
          <dt>Your plays</dt><dd>${full.playCount ? plural(full.playCount, 'time') : 'First listen'}</dd>
        </dl></div>
      ${next ? `<div class="np-card"><div class="np-card-head row"><span>Next in queue</span><button class="link-btn" data-open-queue>Open queue</button></div>${queueRowHtml(next, upNext[0] ? 'up' : 'ctx', upNext[0] ? 0 : upcoming[0][0])}</div>` : ''}
    </div></div>`;
  if (rightColorFor !== t.cover) {
    rightColorFor = t.cover;
    coverColor(t.cover).then((c) => document.documentElement.style.setProperty('--np-tint', c));
  }
}

$('#right').addEventListener('click', (e) => {
  const t = S.player?.current;
  if (e.target.closest('[data-close-right]')) return setRight('');
  if (e.target.closest('[data-open-queue]')) return setRight('queue');
  if (e.target.closest('[data-clear-queue]')) return invoke('clear_queue');
  if (e.target.closest('[data-ctx-link]')) { const it = itemFromCtx(S.player?.context); if (it) go(it.route); else if (S.player?.context?.type === 'library') go({ name: 'songs' }); return; }
  if (t && e.target.closest('[data-np-like]')) return toggleLike([t.id]);
  if (t && e.target.closest('[data-np-album]')) return go({ name: 'album', album: t.album, albumArtist: t.albumArtist });
  if (t && e.target.closest('[data-np-artist]')) return openArtist(t.artist, t.albumArtist);
  const row = e.target.closest('.q-row');
  if (!row) return;
  const kind = row.dataset.kind;
  const idx = +row.dataset.idx;
  if (e.target.closest('.q-remove')) return invoke('remove_from_queue', { index: idx });
  if (kind === 'now') return invoke('toggle_play');
  invoke('skip_to', { upNext: kind === 'up', index: idx });
});

/* =============================================================================
   Top bar, search, keyboard
   ========================================================================== */
$('#back-btn').addEventListener('click', goBack);
$('#fwd-btn').addEventListener('click', goFwd);
$('#home-btn').addEventListener('click', () => go({ name: 'home' }));
$('#folders-btn').addEventListener('click', () => go({ name: 'settings' }));
$('#browse-btn').addEventListener('click', (e) => { e.preventDefault(); go({ name: 'search', query: '' }); });
$('#search-input').addEventListener('focus', () => { if (S.route.name !== 'search') go({ name: 'search', query: '' }); });

let searchTimer;
$('#search-input').addEventListener('input', (e) => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    S.search = e.target.value;
    const route = { name: 'search', query: S.search.trim() };
    if (S.route.name === 'search') { S.route = route; render(); } else go(route);
  }, 140);
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { hideMenu(); closeModal(); if (document.activeElement?.matches('input')) document.activeElement.blur(); return; }
  if ($('#modal-root').innerHTML) return;
  const typing = e.target.matches('input:not([type=range]), textarea');
  if ((e.ctrlKey && e.key.toLowerCase() === 'k') || (e.key === '/' && !typing)) { e.preventDefault(); $('#search-input').focus(); return; }
  if (typing) return;
  const k = e.key.toLowerCase();
  if (e.key === ' ' && !e.target.matches('button')) { e.preventDefault(); invoke('toggle_play'); }
  else if (e.ctrlKey && e.key === 'ArrowRight') invoke('next_track');
  else if (e.ctrlKey && e.key === 'ArrowLeft') invoke('previous_track');
  else if (e.ctrlKey && e.key === 'ArrowUp') { e.preventDefault(); setVolume(Math.min(1, +volEl.value + 0.05)); }
  else if (e.ctrlKey && e.key === 'ArrowDown') { e.preventDefault(); setVolume(Math.max(0, +volEl.value - 0.05)); }
  else if (e.ctrlKey && k === 's') { e.preventDefault(); invoke('set_shuffle', { shuffle: !S.player?.shuffle }); }
  else if (e.ctrlKey && k === 'r') { e.preventDefault(); cycleRepeat(); }
  else if (e.altKey && e.shiftKey && k === 'b') { const t = S.player?.current; if (t) toggleLike([t.id]); }
  else if (e.altKey && e.key === 'ArrowLeft') goBack();
  else if (e.altKey && e.key === 'ArrowRight') goFwd();
  else if (e.key === 'Enter' && activeList && activeList.st.selected != null) activeList.play(activeList.st.selected);
});

// Mouse back/forward buttons
document.addEventListener('mouseup', (e) => { if (e.button === 3) goBack(); if (e.button === 4) goFwd(); });

/* =============================================================================
   Backend events + boot
   ========================================================================== */
listen('player:state', (st) => { S.player = st; renderPlayer(); });
// Volume can also change from outside (media keys, the desktop's sound menu).
listen('player:volume', (v) => {
  if (S.player) S.player.volume = v;
  if (document.activeElement !== volEl) { setSlider(volEl, v, 1); updateMuteIcon(v); }
});
listen('player:progress', (pr) => {
  if (!S.player) return;
  Object.assign(S.player, pr);
  if (!S.seeking) {
    setSlider(seekEl, pr.position, pr.duration);
    $('#time-pos').textContent = fmtTime(pr.position);
  }
});
listen('player:error', (msg) => toast(msg, 'error'));
listen('library:scan', (p) => {
  const el = $('#scan-pill');
  el.hidden = p.finished;
  el.innerHTML = `<span class="spinner"></span><span>Scanning ${p.done.toLocaleString()} / ${p.total.toLocaleString()}</span>`;
  if (p.finished) {
    const bits = [];
    if (p.added) bits.push(`${p.added} added`);
    if (p.removed) bits.push(`${p.removed} removed`);
    if (p.failed) bits.push(`${p.failed} unreadable`);
    toast(bits.length ? `Library updated: ${bits.join(', ')}` : 'Your library is up to date');
  }
});
listen('library:changed', loadLibrary);

(async () => {
  S.player = await invoke('get_player_state');
  await loadLibrary();
  renderPlayer();
})();
