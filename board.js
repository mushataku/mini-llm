// お話ページの「直接編集（作者だけ）」と「質問・独り言（だれでも）」。受け口は board/src/Code.gs。$ は story.html が持つ
(()=>{
const API='https://script.google.com/macros/s/AKfycbymJRRD9USf1Wn146H5Fc11slBYZTccDlr5SHSiQ3a3nkbAyLRzScTNaXfss51274o/exec';
const SAY={key:'作者用の合言葉が合いませんでした。',busy:'混み合っています。少し待って、もう一度送ってください。',fast:'書き込みが続いたので、少し止めています。10分ほど待ってください。',full:'書き込みがいっぱいです。今は新しく書けません。',closed:'今は、書き込みを止めています。',name:'その名前は使えません。別の名前にしてください。',empty:'文を入れてください。',long:'文か名前が長すぎます。',gone:'返事の相手の書き込みは、もう消えています。',bad:'うまく読み取れませんでした。',net:'送れませんでした。文は残してあります。もう一度押してください。'};
const mem={get(k){try{return localStorage.getItem('mini-llm.'+k)}catch{return null}},set(k,v){try{v==null?localStorage.removeItem('mini-llm.'+k):localStorage.setItem('mini-llm.'+k,v)}catch{}}};
const json=(k,d)=>{try{return JSON.parse(mem.get(k))||d}catch{return d}};
const make=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
const btn=(text,run,cls)=>{const b=make('button',cls,text);b.type='button';b.onclick=run;return b};
const rid=()=>[...crypto.getRandomValues(new Uint8Array(10))].map(v=>(v%36).toString(36)).join('');
const long=()=>[...crypto.getRandomValues(new Uint8Array(16))].map(v=>v.toString(16).padStart(2,'0')).join('');

// 専用リンクの合言葉は、この端末に覚えさせて、アドレス欄からは消す
const given=/^#k=([\w-]{20,})$/.exec(location.hash);
let key=given?given[1]:mem.get('key');
if(given)history.replaceState(null,'',location.pathname+location.search);
let owner=false,closed=false,editing=null,mode=false,data=null;
async function call(q){
  let r;try{r=await(await fetch(API,q?{method:'POST',body:JSON.stringify({...q,...(key?{key}:{})})}:{})).json()}catch{throw Error('net')}
  if(r.error)throw Error(r.error);
  return r}
const why=e=>SAY[e.message]||SAY.net;

/* ---- 文のかたまり ---- */
function hash(s){let a=0xdeadbeef,b=0x41c6ce57;for(const ch of s){const c=ch.codePointAt(0);a=Math.imul(a^c,2654435761);b=Math.imul(b^c,1597334677)}a=Math.imul(a^a>>>16,2246822507)^Math.imul(b^b>>>13,3266489909);b=Math.imul(b^b>>>16,2246822507)^Math.imul(a^a>>>13,3266489909);return(4294967296*(2097151&b)+(a>>>0)).toString(36).padStart(11,'0')}
// 名札は元の文から作る。元の文が変わると、古い直しは当たらなくなる（帯の「外れた直し」に出る）
const blocks=new Map,idOf=new Map;
for(const e of document.querySelectorAll('main h1,main h2,main p:not([id],.links,.bars p),main li,main figcaption')){
  let id=hash(e.textContent.replace(/\s/g,''));while(blocks.has(id))id+='x';
  blocks.set(id,{e,orig:[...e.childNodes].map(n=>n.cloneNode(true)),text:write(e).trim()});idOf.set(e,id)}
const HREF=/^(https:\/\/[^\s"<>]+|[\w.-]+\.html(#[\w-]+)?)$/;
// 太字は **、リンクは [文](行き先)、改行は \n。保存するのはこの形だけで、HTML は保存しない
function write(e){let s='';for(const n of e.childNodes){
  if(n.nodeType===3)s+=n.data.replace(/[\u00a0\n]/g,' ');
  else if(n.nodeName==='BR')s+='\n';
  else if(n.nodeName==='B'||n.nodeName==='STRONG'){const t=write(n);s+=t.trim()?'**'+t+'**':t}
  else if(n.nodeName==='A')s+='['+write(n)+']('+n.getAttribute('href')+')';
  else if(n.nodeType===1)s+=write(n)}
  return s}
function read(s){const out=[],re=/\*\*([^]+?)\*\*|\[([^\]\n]+)\]\(([^)\s]+)\)/g;let at=0,m;
  const plain=t=>t.split('\n').forEach((x,i)=>{if(i)out.push(make('br'));if(x)out.push(document.createTextNode(x))});
  while(m=re.exec(s)){plain(s.slice(at,m.index));at=re.lastIndex;
    if(m[1]!=null){const b=make('b');b.append(...read(m[1]));out.push(b)}
    else if(HREF.test(m[3])){const a=make('a',null,m[2]);a.href=m[3];out.push(a)}
    else plain(m[0])}
  plain(s.slice(at));return out}
function apply(edits){for(const[id,b]of blocks){if(editing&&editing.id===id)continue;const t=edits[id];if(t===b.shown)continue;b.shown=t;
  b.e.replaceChildren(...(t==null?b.orig.map(n=>n.cloneNode(true)):read(t)));b.e.classList.toggle('cut',t==='');b.e.classList.toggle('fixed',t!=null)}}

/* ---- 作者の編集 ---- */
const bar=make('div','own');bar.hidden=true;document.body.append(bar);
function drawBar(){bar.hidden=!owner;document.body.classList.toggle('owned',owner);document.body.classList.toggle('mode',mode);if(!owner)return;
  const lost=Object.keys(data.edits).filter(id=>!blocks.has(id)),row=make('div','row');
  row.append(btn(mode?'編集を終わる':'本文を直す',()=>{if(editing&&!leave())return;mode=!mode;if(mode)showAll();drawBar()},'main'),
    btn(closed?'書き込みを再開':'書き込みを止める',async e=>{const b=e.currentTarget;b.disabled=true;try{take(await call({a:'open',v:closed}))}catch(x){tell(why(x))}b.disabled=false}),
    btn('この端末の編集をやめる',()=>{if(editing&&!leave())return;if(!confirm('この端末から編集ボタンを消します。また編集するには、専用リンクを開いてください。'))return;key=null;owner=mode=false;mem.set('key',null);drawBar();drawNotes()}));
  bar.replaceChildren(make('p','msg',mode?'直したい文を押してください。':'編集モード（拓也だけに見えます）'),row);
  if(lost.length){const d=make('details');d.append(make('summary',null,`外れた直し ${lost.length}件`),make('p',null,'元の文が変わったため、ページに出ていません。'));
    for(const id of lost){const p=make('p',null,data.edits[id]||'（消した段落）');p.append(' ',btn('この直しを捨てる',async()=>{if(!confirm('この直しを捨てますか？'))return;try{take(await call({a:'reset',id}))}catch(x){tell(why(x))}}));d.append(p)}bar.append(d)}}
function tell(t){const m=bar.querySelector('.msg');if(m)m.textContent=t}
function showAll(){if($('#rest').hidden)$('#quiz button:last-child').click()}
const dirty=()=>editing&&write(editing.e).trim()!==editing.was;
function leave(){if(dirty()&&!confirm('保存していない直しがあります。捨てますか？'))return false;close();return true}
function close(){const{e,tools,id}=editing;editing=null;e.removeAttribute('contenteditable');e.removeAttribute('role');e.removeAttribute('aria-label');tools.remove();blocks.get(id).shown=NaN;apply(data.edits)}
function open(e){const id=idOf.get(e),tools=make('div','tools'),msg=make('p','msg');msg.setAttribute('role','status');
  const send=async(q,b)=>{b.disabled=true;msg.textContent='保存しています…';try{const r=await call(q);data=r;close();take(r);tell('保存しました。')}catch(x){b.disabled=false;msg.textContent=why(x)}};
  const save=btn('保存',ev=>{const t=write(e).trim();if(t.length>2000)return void(msg.textContent='2,000字までです。');if(t===editing.was)return close();if(!t&&!confirm('この文を消しますか？あとで元に戻せます。'))return;send({a:'edit',id,t,orig:blocks.get(id).text.slice(0,2000)},ev.currentTarget)},'main');
  tools.append(save,btn('やめる',leave));
  if(!/^H/.test(e.nodeName)){const b=btn('太字',()=>document.execCommand('bold'));b.onpointerdown=b.onmousedown=ev=>ev.preventDefault();tools.append(b)}
  if(data.edits[id]!=null)tools.append(btn('元の文に戻す',ev=>{const b=ev.currentTarget;if(confirm('最初の文に戻しますか？'))send({a:'reset',id},b)}));
  tools.append(msg);
  if(e.nodeName==='LI')e.parentNode.after(tools);else e.after(tools);
  e.contentEditable='true';e.setAttribute('role','textbox');e.setAttribute('aria-label','本文を直す');e.classList.remove('cut');
  editing={e,id,tools,was:write(e).trim()};try{document.execCommand('styleWithCSS',false,false)}catch{}e.focus()}
document.addEventListener('click',ev=>{if(!mode)return;const e=ev.target.closest('main h1,main h2,main p,main li,main figcaption');if(!e||!idOf.has(e))return;ev.preventDefault();if(editing&&editing.e===e)return;if(editing&&!leave())return;open(e)});
document.addEventListener('beforeinput',ev=>{if(editing&&ev.target===editing.e&&ev.inputType==='insertParagraph'){ev.preventDefault();document.execCommand('insertLineBreak')}});
document.addEventListener('paste',ev=>{if(!editing||!editing.e.contains(ev.target))return;ev.preventDefault();document.execCommand('insertText',false,ev.clipboardData.getData('text/plain').replace(/\s*\n\s*/g,' '))});
document.addEventListener('drop',ev=>{if(editing&&editing.e.contains(ev.target))ev.preventDefault()});
addEventListener('beforeunload',ev=>{if(dirty()||[...document.querySelectorAll('.pen textarea')].some(t=>t.value.trim()))ev.preventDefault()});

/* ---- 質問・独り言 ---- */
const places=new Map;let lastId;
for(const[id,b]of[...blocks])if(/^H[12]$/.test(b.e.nodeName)){let n=b.e.nextElementSibling,quiz=false;while(n&&!n.matches('h1,h2,#rest')){quiz||=n.id==='quiz';n=n.nextElementSibling}
  if(quiz)continue;  // 予想を選ぶ前に、結果を書いた書き込みが見えないようにする
  const box=make('section','talk');box.setAttribute('aria-label','質問・独り言');b.e.parentNode.insertBefore(box,n);
  const list=make('div'),add=btn('＋ 質問・独り言を書く',()=>pen(add,{s:id}),'add');box.append(list,add);places.set(id,{list,add,all:false});lastId=id}
const day=t=>new Intl.DateTimeFormat('ja-JP',{timeZone:'Asia/Tokyo',month:'long',day:'numeric',hour:'2-digit',minute:'2-digit'}).format(t);
function note(n,s){const e=make('article','note'+(n.o?' mine':''));e.dataset.id=n.id;
  if(n.gone){e.append(make('p','x','（この書き込みは消されました）'));return e}
  const h=make('p','by');h.append(make('b',null,n.n));if(n.o&&n.n==='拓也')h.append(make('span','tag','作者'));if(!n.to)h.append(make('span','tag',n.k==='q'?'質問':'独り言'));h.append(make('time',null,day(n.at)));
  e.append(h,make('p','x',n.x));
  const row=make('div','row'),mine=json('kill',{})[n.id];
  if(!closed||owner){const b=btn('返事する',()=>pen(row,{s,to:n.to||n.id}));row.append(b)}
  if(owner||mine)row.append(btn('消す',async ev=>{const b=ev.currentTarget;if(!confirm('この書き込みを消しますか？元には戻せません。'))return;b.disabled=true;try{take(await call({a:'del',id:n.id,kill:mine}))}catch(x){b.disabled=false;b.textContent='消せませんでした。もう一度'}}));
  if(row.children.length)e.append(row);return e}
function drawNotes(){const top=data.notes.filter(n=>!n.to);
  for(const[s,p]of places){p.add.hidden=closed&&!owner;const mine=top.filter(n=>n.s===s||s===lastId&&!places.has(n.s)),show=p.all?mine:mine.slice(-3);
    const open=[...p.list.querySelectorAll('.pen')].map(f=>({f,id:f.closest('.note')?.dataset.id}));  // 書きかけの欄は、描き直しても残す
    p.list.replaceChildren(...(mine.length>show.length?[btn(`前の書き込み ${mine.length-show.length}件を見る`,()=>{p.all=true;drawNotes()},'add')]:[]),...show.map(n=>{const e=note(n,s),kids=data.notes.filter(m=>m.to===n.id);if(kids.length){const d=make('div','kids');d.append(...kids.map(m=>note(m,s)));e.append(d)}return e}));
    for(const{f,id}of open){const e=[...p.list.querySelectorAll('.note')].find(x=>x.dataset.id===id);if(e)e.querySelector(':scope>.row')?.after(f);else p.add.after(f)}}}
let seq=0;
function radios(title,name,items,pick){const f=make('fieldset');f.append(make('legend',null,title));for(const[v,t]of items){const l=make('label'),i=make('input');i.type='radio';i.name=name;i.value=v;i.checked=v===pick;l.append(i,t);f.append(l)}return f}
function pen(after,to){const had=after.nextElementSibling;if(had?.classList.contains('pen'))return had.querySelector('textarea').focus();
  const f=make('form','pen'),u='pen'+ ++seq,id=rid(),kill=long(),last=mem.get('name')||'';
  const kind=to.to?null:radios('種類',u+'k',[['q','質問'],['m','独り言']],'q');
  const who=radios('書く人',u+'w',owner?[['拓也','拓也'],['Claude','Claude'],['','名前を入れる']]:[['匿名','匿名'],['','名前を入れる']],owner?'拓也':last?'':'匿名');
  const name=make('input','name');name.type='text';name.maxLength=20;name.value=owner?'':last;name.placeholder='名前（ニックネーム）';name.setAttribute('aria-label','名前');who.append(name);
  const text=make('textarea');text.maxLength=500;text.setAttribute('aria-label',to.to?'返事':'質問・独り言');text.placeholder=to.to?'返事を書く':'ここが分からない、これはおもしろい、など';
  const msg=make('p','msg');msg.setAttribute('role','status');const go=make('button','main','送る'),row=make('div','row');go.type='submit';
  row.append(go,btn('やめる',()=>{if(text.value.trim()&&!confirm('書きかけの文を捨てますか？'))return;f.remove()}));
  f.append(...(kind?[kind]:[]),who,text,make('p','hint','このページを見た人みんなに見えます。本名や連絡先は書かないでください。500字まで。'),row,msg);
  const pick=n=>f.querySelector(`input[name="${u+n}"]:checked`).value,sync=()=>{name.hidden=pick('w')!==''};who.onchange=()=>{sync();if(!name.hidden)name.focus()};sync();
  f.onsubmit=async ev=>{ev.preventDefault();const n=pick('w')||name.value.trim();if(!n){msg.textContent='名前を入れてください。';return name.focus()}if(!text.value.trim()){msg.textContent=SAY.empty;return text.focus()}
    let c=mem.get('me');if(!c){c=rid();mem.set('me',c)}
    go.disabled=true;msg.textContent='送っています…';
    try{const r=await call({a:'note',id,...to,k:kind?pick('k'):'m',n,x:text.value,c,kill});mem.set('kill',JSON.stringify({...json('kill',{}),[id]:kill}));if(!owner)mem.set('name',pick('w')?'':n);f.remove();take(r)}catch(x){go.disabled=false;msg.textContent=why(x)}};
  after.after(f);text.focus()}

function take(r){data=r;owner=!!r.owner;closed=r.closed;mem.set('edits',JSON.stringify(r.edits));apply(r.edits);drawNotes();drawBar()}
apply(json('edits',{}));  // 前に見たときの直しを先に出して、文がちらつくのを減らす
call(key?{a:'list'}:null).then(r=>{if(given)mem.set('key',key);take(r)}).catch(async e=>{
  if(e.message!=='key'){for(const p of places.values())p.add.replaceWith(make('p','hint','質問・独り言を読み込めませんでした。ページを開き直してください。'));return}
  key=null;if(!given)mem.set('key',null);alert(SAY.key);try{take(await call())}catch{}});
})();
