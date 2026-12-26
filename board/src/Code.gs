// お話ページの「公開版と下書き」と「質問・独り言」の受け口。保存先はこのスクリプトのプロパティ（1値 9KB・合計 500KB まで）。
// 作者の合言葉そのものはどこにも置かず、ハッシュだけを持つ。作り直しは board/new_key.py
const OWNER_HASH = 'f1ba1e534852e0c17d4a26d085a0fd8631d7159adb0be7fcdb371e6e48c8cf82';
const MAX = { note: 500, name: 20, doc: 16000, heads: 60, versions: 6, notes: 200, per10min: 20, each10min: 5 };
const PART = 2800; // 日本語（1字3バイト）でも1値に収まる長さ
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
    let error;
    try { error = act_(q, owner, store, Date.now()); } catch (e) { console.error(e); error = 'disk'; }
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
  if (q.a === 'draft') return saveDraft_(q, store, now);
  if (q.a === 'publish') return publish_(q, store, now);
  if (q.a === 'restore') return restore_(q, store, now);
  if (q.a === 'drop') return drop_(q, store);
  return 'bad';
}

// 版の一覧 hist（新しい順。先頭が見る人に出る版）と下書き draft は、本文の置き場 d:<id>:<番号> を id で指す。
// 書く順は「本文 → 指し先 → 要らない本文を消す」。途中で失敗しても、半分だけの版は指されない
function saveDraft_(q, store, now) {
  const draft = JSON.parse(store.getProperty('draft') || 'null');
  if (draft && draft.id === q.id) return null;  // 送り直し
  // was は、この端末が知っている下書き。返事が届かなかった保存の id も入るので、自分の保存は食い違いにならない
  if (!q.force && !(Array.isArray(q.was) && q.was.includes(draft ? draft.id : ''))) return 'draft';
  if (q.text === null) {
    store.deleteProperty('draft');
  } else {
    if (typeof q.text !== 'string') return 'bad';
    if (q.text.length > MAX.doc) return 'long';
    write_(store, q.id, q.text);
    store.setProperty('draft', JSON.stringify({ id: q.id, at: now, base: String(q.base || '').slice(0, 24) }));
  }
  sweep_(store);
  return null;
}

function publish_(q, store, now) {
  const keys = q.keys;
  if (typeof q.text !== 'string' || !Array.isArray(keys) || keys.length > MAX.heads || !keys.every(k => typeof k === 'string' && ID.test(k))) return 'bad';
  if (!q.text.trim()) return 'empty';
  if (q.text.length > MAX.doc) return 'long';
  return advance_(q, store, () => {
    write_(store, q.id, q.text);
    return { id: q.id, doc: q.id, n: q.text.length, at: now, keys };
  });
}

/** 前の版をもう一度出す。v が空なら、ページに焼いてある最初の文。 */
function restore_(q, store, now) {
  const old = q.v ? history_(store).find(h => h.id === q.v) : { doc: '', n: 0, keys: [] };
  if (!old) return 'gone';
  return advance_(q, store, () => ({ id: q.id, doc: old.doc, n: old.n, at: now, keys: old.keys }));
}

/** 見る人に出る版を進める。base が今の版と違えば、別の端末で先に公開されている。 */
function advance_(q, store, make) {
  const hist = history_(store);
  if (hist.some(h => h.id === q.id)) return null;  // 送り直し
  if (!q.force && q.base !== (hist.length ? hist[0].id : '')) return 'moved';
  store.setProperty('hist', JSON.stringify([make(), ...hist].slice(0, MAX.versions)));
  const draft = JSON.parse(store.getProperty('draft') || 'null');
  if (draft && Array.isArray(q.was) && q.was.includes(draft.id)) store.deleteProperty('draft');  // 別の端末の下書きは残す
  sweep_(store);
  return null;
}

/** 版を一覧から消す（試した跡を残さないため）。 */
function drop_(q, store) {
  store.setProperty('hist', JSON.stringify(history_(store).filter(h => h.id !== q.v)));
  sweep_(store);
  return null;
}

function history_(store) {
  return JSON.parse(store.getProperty('hist') || '[]');
}

function write_(store, id, text) {
  for (let at = 0, i = 0; at < text.length; i++) {
    let end = Math.min(at + PART, text.length);
    if (/[\ud800-\udbff]/.test(text[end - 1])) end--;  // 絵文字を半分に割らない
    store.setProperty(`d:${id}:${i}`, text.slice(at, end));
    at = end;
  }
}

function read_(all, id) {
  let text = '';
  for (let i = 0; id && all[`d:${id}:${i}`] !== undefined; i++) text += all[`d:${id}:${i}`];
  return text;
}

function sweep_(store) {
  const draft = JSON.parse(store.getProperty('draft') || 'null');
  const used = new Set([...history_(store).map(h => h.doc), draft && draft.id]);
  for (const key of store.getKeys()) if (key.startsWith('d:') && !used.has(key.split(':')[1])) store.deleteProperty(key);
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

/** 見せる物。下書きと版の一覧は、作者にだけ返す。 */
function list_(all, owner) {
  const hist = JSON.parse(all.hist || '[]'), head = hist[0];
  const out = { notes: [], closed: !!all.closed, v: head ? head.id : '', doc: head ? read_(all, head.doc) : '', keys: head ? head.keys : [] };
  if (owner) {
    const d = JSON.parse(all.draft || 'null');
    Object.assign(out, { owner: true, draft: d && { ...d, text: read_(all, d.id) }, history: hist.map(h => ({ id: h.id, at: h.at, n: h.n, original: !h.doc })) });
  }
  for (const key of Object.keys(all)) {
    if (!key.startsWith('n:')) continue;
    const { kill, ...note } = JSON.parse(all[key]);
    out.notes.push({ id: key.slice(2), ...note });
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
