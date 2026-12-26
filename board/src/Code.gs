// お話ページの「拓也が直した文」と「質問・独り言」の受け口。保存先はこのスクリプトのプロパティ（合計 500KB まで）。
// 作者の合言葉そのものはどこにも置かず、ハッシュだけを持つ。作り直しは board/README.md
const OWNER_HASH = 'f1ba1e534852e0c17d4a26d085a0fd8631d7159adb0be7fcdb371e6e48c8cf82';
const MAX = { note: 500, name: 20, edit: 2000, notes: 200, per10min: 20, each10min: 5 };
const ID = /^[a-z0-9]{6,24}$/;
const RESERVED = /拓也|武者野|たくや|むしゃの|takuya|mushano|mushataku|claude|作者/;

function doGet() {
  return reply_(list_(PropertiesService.getScriptProperties().getProperties(), false));
}

function doPost(e) {
  let q;
  try { q = JSON.parse(e.postData.contents); } catch (_) { return reply_({ error: 'bad' }); }
  if (!q || typeof q !== 'object') return reply_({ error: 'bad' });
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) return reply_({ error: 'busy' });
  try {
    const store = PropertiesService.getScriptProperties();
    const owner = typeof q.key === 'string' && hash_(q.key) === OWNER_HASH;
    if (q.key && !owner) return reply_({ error: 'key' });
    const error = act_(q, owner, store, Date.now());
    return reply_(error ? { error } : list_(store.getProperties(), owner));
  } finally {
    lock.releaseLock();
  }
}

/** 頼まれたことを1つ行う。断るときだけ理由を返す。 */
function act_(q, owner, store, now) {
  if (q.a === 'list') return null;
  if (q.a === 'note') return addNote_(q, owner, store, now);
  if (q.a === 'del') return removeNote_(q, owner, store);
  if (!owner) return 'key';
  if (q.a === 'open') { store.setProperty('closed', q.v ? '' : '1'); return null; }
  if (!ID.test(q.id)) return 'bad';
  const old = store.getProperty('e:' + q.id);
  if (q.a === 'edit') {
    if (typeof q.t !== 'string' || typeof q.orig !== 'string') return 'bad';
    if (q.t.length > MAX.edit || q.orig.length > MAX.edit) return 'long';
    if (old !== null) store.setProperty('h:' + q.id, old);
    store.setProperty('o:' + q.id, q.orig);
    store.setProperty('e:' + q.id, q.t);
    return null;
  }
  if (q.a === 'reset') {
    if (old !== null) store.setProperty('h:' + q.id, old);  // 間違えて戻したときに拾えるよう、直前の文は残す
    store.deleteProperty('e:' + q.id);
    return null;
  }
  return 'bad';
}

function addNote_(q, owner, store, now) {
  const x = clean_(q.x, true), n = clean_(q.n, false);
  if (!ID.test(q.id) || !ID.test(q.s) || (q.to && !ID.test(q.to)) || typeof q.kill !== 'string' || q.kill.length < 16) return 'bad';
  if (!x) return 'empty';
  if (x.length > MAX.note || n.length > MAX.name) return 'long';
  if (store.getProperty('n:' + q.id) !== null) return null;  // 送り直し。1回目が届いていた
  if (q.to && store.getProperty('n:' + q.to) === null) return 'gone';
  let recent = [];
  if (!owner) {
    if (store.getProperty('closed')) return 'closed';
    if (RESERVED.test(n.normalize('NFKC').toLowerCase().replace(/[\s\u200b-\u200f\u2060\ufeff・._-]/g, ''))) return 'name';
    recent = JSON.parse(store.getProperty('recent') || '[]').filter(r => now - r[0] < 600000);
    const c = String(q.c || '').slice(0, 24);
    if (recent.length >= MAX.per10min || recent.filter(r => r[1] === c).length >= MAX.each10min) return 'fast';
    recent.push([now, c]);
  }
  if (store.getKeys().filter(k => k.startsWith('n:')).length >= MAX.notes) return 'full';
  store.setProperty('n:' + q.id, JSON.stringify({ s: q.s, to: q.to || '', k: q.k === 'q' ? 'q' : 'm', n: n || '匿名', x, at: now, o: owner, kill: hash_(q.kill) }));
  if (!owner) store.setProperty('recent', JSON.stringify(recent));
  return null;
}

function removeNote_(q, owner, store) {
  if (!ID.test(q.id)) return 'bad';
  const raw = store.getProperty('n:' + q.id);
  if (raw === null) return null;
  const note = JSON.parse(raw);
  if (!owner && !(typeof q.kill === 'string' && note.kill && hash_(q.kill) === note.kill)) return 'key';
  const all = store.getProperties(), kids = id => Object.keys(all).filter(k => k.startsWith('n:') && JSON.parse(all[k]).to === id);
  if (kids(q.id).length) {  // 返事が付いていれば、場所だけ残す
    store.setProperty('n:' + q.id, JSON.stringify({ s: note.s, to: note.to, k: note.k, n: '', x: '', at: note.at, o: false, gone: true }));
    return null;
  }
  store.deleteProperty('n:' + q.id);
  const parent = note.to && all['n:' + note.to];
  if (parent && JSON.parse(parent).gone && kids(note.to).length === 1) store.deleteProperty('n:' + note.to);
  return null;
}

/** 見せる物。直す前の文と1つ前の文は、作者にだけ返す。 */
function list_(all, owner) {
  const out = { notes: [], edits: {}, closed: !!all.closed };
  if (owner) Object.assign(out, { owner: true, orig: {}, prev: {} });
  for (const key of Object.keys(all)) {
    const id = key.slice(2);
    if (key.startsWith('n:')) {
      const { kill, ...note } = JSON.parse(all[key]);
      out.notes.push({ id, ...note });
    } else if (key.startsWith('e:')) out.edits[id] = all[key];
    else if (owner && key.startsWith('o:')) out.orig[id] = all[key];
    else if (owner && key.startsWith('h:')) out.prev[id] = all[key];
  }
  out.notes.sort((a, b) => a.at - b.at);
  return out;
}

function clean_(s, lines) {
  s = String(s == null ? '' : s).replace(/\r\n?/g, '\n').replace(/[\u0000-\u0009\u000b-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g, '');
  return (lines ? s.replace(/\n{3,}/g, '\n\n') : s.replace(/\n/g, ' ')).trim();
}

function hash_(s) {
  return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, s, Utilities.Charset.UTF_8).map(b => ((b + 256) % 256).toString(16).padStart(2, '0')).join('');
}

function reply_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}
