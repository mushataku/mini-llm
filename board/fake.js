// 試験用: 本物の Code.gs を、手元の偽の保存先につないで動かす。node board/fake.js <合言葉> → 使うポートを1行出す
// /forget で書きすぎの記録を消し、/keys で保存先の名前を見て、/break で本文の2片目から保存を失敗させる（もう一度呼ぶと戻る）
const crypto = require('crypto'), fs = require('fs'), http = require('http'), path = require('path'), vm = require('vm');
const sha = s => crypto.createHash('sha256').update(s, 'utf8').digest();
const data = new Map();
let broken = false;
const props = {
  getProperty: k => (data.has(k) ? data.get(k) : null), getKeys: () => [...data.keys()], getProperties: () => Object.fromEntries(data),
  setProperty: (k, v) => {
    if (Buffer.byteLength(String(v)) > 9216) throw Error('9KB を超えた');
    if (broken && /^d:.*:[1-9]/.test(k)) throw Error('保存に失敗');
    data.set(k, String(v));
  },
  deleteProperty: k => data.delete(k),
};
const box = vm.createContext({
  console,
  PropertiesService: { getScriptProperties: () => props },
  LockService: { getScriptLock: () => ({ tryLock: () => true, releaseLock() {} }) },
  Utilities: { DigestAlgorithm: {}, Charset: {}, computeDigest: (_, s) => [...sha(s)].map(b => (b > 127 ? b - 256 : b)) },
  ContentService: { MimeType: {}, createTextOutput: t => ({ setMimeType: () => t }) },
});
const src = fs.readFileSync(path.join(__dirname, 'src', 'Code.gs'), 'utf8').replace(/const OWNER_HASH = '.*';/, `const OWNER_HASH = '${sha(process.argv[2]).toString('hex')}';`);
vm.runInContext(src, box);
http.createServer((req, res) => {
  let body = '';
  req.on('data', d => { body += d; }).on('end', () => {
    res.setHeader('Access-Control-Allow-Origin', '*');
    res.setHeader('Content-Type', 'application/json');
    if (req.url === '/forget') { data.delete('recent'); return res.end('{}'); }
    if (req.url === '/keys') return res.end(JSON.stringify([...data.keys()]));
    if (req.url === '/break') { broken = !broken; return res.end('{}'); }
    box.arg = { postData: { contents: body } };
    res.end(vm.runInContext(req.method === 'POST' ? 'doPost(arg)' : 'doGet()', box));
  });
}).listen(0, '127.0.0.1', function () { console.log(this.address().port); });
