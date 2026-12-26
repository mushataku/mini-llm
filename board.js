// お話ページの「公開した版の表示」「質問・独り言（だれでも）」と、作者の帯。受け口は board/src/Code.gs、編集の画面は editor.js。$・draw は story.html が持つ
(()=>{
const API='https://script.google.com/macros/s/AKfycbymJRRD9USf1Wn146H5Fc11slBYZTccDlr5SHSiQ3a3nkbAyLRzScTNaXfss51274o/exec';
const SAY={key:'作者用の合言葉が合いませんでした。',busy:'混み合っています。少し待って、もう一度送ってください。',fast:'書き込みが続いたので、少し止めています。10分ほど待ってください。',full:'書き込みがいっぱいです。今は新しく書けません。',closed:'今は、書き込みを止めています。',name:'その名前は使えません。別の名前にしてください。',empty:'文を入れてください。',long:'文が長すぎます。',gone:'相手が、もう消えています。',bad:'うまく読み取れませんでした。',disk:'受け口で保存できませんでした（保存場所がいっぱいのこともあります）。少し待って、もう一度送ってください。',net:'送れませんでした。文は残してあります。もう一度押してください。'};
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
let owner=false,closed=false,editing=false,data=null;
async function call(q){
  let r;try{r=await(await fetch(API,q?{method:'POST',body:JSON.stringify({...q,...(key?{key}:{})})}:{})).json()}catch{throw Error('net')}
  if(r.error)throw Error(r.error);
  return r}
const why=e=>SAY[e.message]||SAY.net;

/* ---- 本文: 公開した版は Markdown。HTML としては読まず、要素を1つずつ作る ---- */
const main=document.querySelector('main'),rest=$('#rest'),yours=$('#yours');
const norm=s=>s.replace(/\s/g,''),mark=s=>norm(s.normalize('NFKC'));
// 図・クイズ・表・下の帯は、本文では1行の目印で指す。名前は story.html の data-fig
const figs=new Map([...main.querySelectorAll('[data-fig]')].map(e=>[mark(e.dataset.fig),e]));
const orig={top:[...main.childNodes].filter(n=>n!==rest),rest:[...rest.childNodes]};
// 見出しの折り返し位置（<wbr>）は Markdown に書けないので、最初の文と同じ文の見出しには story.html の物を使う
const hinted=new Map([...orig.top,...orig.rest].filter(n=>/^H\d$/.test(n.nodeName)).map(n=>[n.textContent,[...n.childNodes].map(c=>c.cloneNode(true))]));
const stash=make('div');stash.hidden=true;document.body.append(stash);  // 本文に無い図の置き場。図を描くコードが見失わないように
const LINK=/^https:\/\/[^\s"<>]+$/;
function inline(s){const out=[],re=/\*\*([^]+?)\*\*|~~([^]+?)~~|\*(?![\s*])([^*\n]+?)\*|\[([^\]\n]*)\]\(((?:[^()\s]|\([^()\s]*\))*)\)/g;let at=0,m;
  const plain=t=>t.split('\n').forEach((x,i)=>{if(i)out.push(make('br'));if(x)out.push(document.createTextNode(x))});
  while(m=re.exec(s)){plain(s.slice(at,m.index));at=re.lastIndex;const[all,b,del,i,label,href]=m;
    if(href==null)out.push(b!=null?wrap('b',b):del!=null?wrap('s',del):wrap('i',i));
    else if(LINK.test(href)){const a=wrap('a',label||href);a.setAttribute('href',href);out.push(a)}
    else plain(all)}
  plain(s.slice(at));return out}
function wrap(tag,text,cls){const e=make(tag,cls);e.append(...inline(text));return e}
// 文節で折り返せない端末（iPhone など）のために、見出しには切れ目を入れる
function phrase(e){const walk=document.createTreeWalker(e,NodeFilter.SHOW_TEXT),texts=[];while(walk.nextNode())texts.push(walk.currentNode);
  for(const n of texts){const parts=n.data.split(/(?<=[ぁ-ん、。？！」])(?<![おご])(?=[一-龠々ァ-ヶA-Za-z0-9「])/);if(parts.length>1)n.replaceWith(...parts.flatMap((x,i)=>i?[make('wbr'),x]:[x]))}return e}
const FIG=/^\s*【\s*(?:図|クイズ|表|リンク)\s*[:：][^】]*】\s*$/,HEAD=/^(#{1,3})\s+(.*\S)\s*$/,HR=/^\s*([-*_])(?:\s*\1){2,}\s*$/,QUOTE=/^\s*>\s?/,UL=/^\s{0,3}[-*+]\s+/,OL=/^\s{0,3}\d+[.)]\s+/;
function chunks(md){const L=md.replace(/\r/g,'').split('\n'),out=[],starts=l=>!l.trim()||[FIG,HEAD,HR,QUOTE,UL,OL].some(r=>r.test(l));let i=0,m;
  while(i<L.length){const l=L[i];
    if(!l.trim())i++;
    else if(FIG.test(l)){out.push({t:'fig',v:l.trim().slice(1,-1).trim(),line:i});i++}
    else if(m=HEAD.exec(l)){out.push({t:'h',n:m[1].length,v:m[2],line:i});i++}
    else if(HR.test(l)){out.push({t:'hr',line:i});i++}
    else if(QUOTE.test(l)){const line=i,v=[];while(i<L.length&&QUOTE.test(L[i]))v.push(L[i++].replace(QUOTE,''));out.push({t:'quote',v:v.join('\n'),line})}
    else if(UL.test(l)||OL.test(l)){const re=UL.test(l)?UL:OL,line=i,v=[];
      while(i<L.length){if(re.test(L[i])&&!HR.test(L[i]))v.push(L[i++].replace(re,''));else if(/^\s{2,}\S/.test(L[i]))v[v.length-1]+='\n'+L[i++].trim();else break}
      out.push({t:re===UL?'ul':'ol',v,line})}
    else{const line=i,v=[l];i++;while(i<L.length&&!starts(L[i]))v.push(L[i++]);out.push({t:'p',v:v.join('\n'),line})}}
  return out}
/** Markdown から、見る人のページの要素を作る。クイズより後ろは、予想を選ぶまで隠れる方に入る */
function render(md){const top=[],low=[],used=new Set;let out=top,small=false;
  const push=(e,c)=>{e.dataset.line=c.line;out.push(e)};  // 行の番号は、編集の画面が左右の位置をそろえるのに使う
  for(const c of chunks(md)){
    if(c.t==='fig'){const k=mark(c.v),f=figs.get(k);
      if(!f||used.has(k)){push(make('p','nofig',f?`この目印は2つあります（2つ目には何も出ません）：${c.v}`:`この目印の図はありません：${c.v}`),c);continue}
      used.add(k);push(f,c);small||=f.matches('.links');if(f.id==='quiz')out=low}
    else if(c.t==='h'){const e=wrap('h'+c.n,c.v),h=!e.firstElementChild&&hinted.get(e.textContent);if(h)e.replaceChildren(...h.map(x=>x.cloneNode(true)));push(h?e:phrase(e),c)}
    else if(c.t==='hr')push(make('hr'),c);
    else if(c.t==='p')push(wrap('p',c.v,small?'small':''),c);
    else if(c.t==='quote')push(wrap('p',c.v,'ask'),c);
    else{const bold=c.t==='ul'&&c.v.every(x=>/^\*\*[^\n]+\*\*\n/.test(x)),e=make(c.t,bold?'why':'');
      for(const x of c.v){const li=make('li'),i=bold?x.indexOf('**\n'):-1;li.append(...(bold?[wrap('b',x.slice(2,i)),...inline(x.slice(i+3))]:inline(x)));e.append(li)}
      push(e,c)}}
  if(low.length)low.splice(low.findIndex(e=>/^H\d$/.test(e.nodeName))+1,0,yours);  // 予想の答え合わせは、最初の見出しのすぐ下
  return{top,rest:low}}

// 節の札。書き込みは札で行き先を覚える。公開した版は版が札を持ち、最初の文は見出しの文から作る
function hash(s){let a=0xdeadbeef,b=0x41c6ce57;for(const ch of s){const c=ch.codePointAt(0);a=Math.imul(a^c,2654435761);b=Math.imul(b^c,1597334677)}a=Math.imul(a^a>>>16,2246822507)^Math.imul(b^b>>>13,3266489909);b=Math.imul(b^b>>>16,2246822507)^Math.imul(a^a>>>13,3266489909);return(4294967296*(2097151&b)+(a>>>0)).toString(36).padStart(11,'0')}
const heads=()=>[...main.querySelectorAll('h1,h2')];
function tag(keys){const used=new Set;heads().forEach((h,i)=>{let k=keys&&keys[i];if(!k||used.has(k)){k=hash(norm(h.textContent));while(used.has(k))k+='x'}used.add(k);h.dataset.s=k})}
/** 本文を差し替える。md が空なら、ページに焼いてある最初の文 */
function show(md,keys){const r=md?render(md):orig;
  main.replaceChildren(...r.top,rest);rest.replaceChildren(...r.rest);
  for(const e of[...figs.values(),yours])if(!main.contains(e))stash.append(e);
  tag(keys);talk();draw()}
let shown=JSON.stringify(['',[]]);
function apply(r){const now=JSON.stringify([r.doc||'',r.keys||[]]);if(now===shown)return;shown=now;show(r.doc,r.keys)}

/* ---- 作者の帯 ---- */
const bar=make('div','own');bar.hidden=true;document.body.append(bar);
function drawBar(){bar.hidden=!owner||editing;document.body.classList.toggle('owned',owner&&!editing);if(!owner)return;
  const row=make('div','row');
  row.append(btn('編集する',edit,'main'),
    btn(closed?'書き込みを再開':'書き込みを止める',async e=>{const b=e.currentTarget;b.disabled=true;try{take(await call({a:'open',v:closed}))}catch(x){tell(why(x))}b.disabled=false}),
    btn('この端末の編集をやめる',()=>{if(!confirm('この端末から編集ボタンを消します。また編集するには、専用リンクを開いてください。'))return;key=null;owner=false;mem.set('key',null);drawBar();drawNotes()}));
  bar.replaceChildren(make('p','msg','編集モード（拓也だけに見えます）'),row)}
function tell(t){const m=bar.querySelector('.msg');if(m)m.textContent=t}
let loading;
async function edit(){tell('開いています…');
  try{loading||=new Promise((ok,ng)=>{const s=make('script');s.src='/*EDITOR*/';s.onload=ok;s.onerror=()=>{loading=null;s.remove();ng(Error('net'))};document.head.append(s)});await loading}
  catch{return tell('編集の画面を読み込めませんでした。もう一度押してください。')}
  if(editing)return;
  try{take(await call({a:'list'}))}catch{}  // つながらなければ、読み込み済みの版から始める
  if(editing)return;editing=true;drawBar();window.storyEditor(ctx)}

/* ---- 質問・独り言 ---- */
const places=new Map,boxes=new Map;let lastId,offline=false;
function box(id){let p=boxes.get(id);if(p)return p;
  const box=make('section','talk');box.setAttribute('aria-label','質問・独り言');
  const list=make('div'),add=btn('＋ 質問・独り言を書く',()=>pen(add,{s:id}),'add');box.append(list,add);boxes.set(id,p={box,list,add,all:false});return p}
function talk(){for(const p of boxes.values())p.box.remove();places.clear();lastId=null;
  for(const h of heads()){let n=h.nextElementSibling,quiz=false;while(n&&!n.matches('h1,h2,#rest')){quiz||=n.id==='quiz';n=n.nextElementSibling}
    if(quiz)continue;  // 予想を選ぶ前に、結果を書いた書き込みが見えないようにする
    const id=h.dataset.s,p=box(id);h.parentNode.insertBefore(p.box,n);places.set(id,p);lastId=id}
  if(data)drawNotes();else if(offline)unread()}
function unread(){for(const p of places.values()){p.add.hidden=true;p.list.replaceChildren(make('p','hint','質問・独り言を読み込めませんでした。ページを開き直してください。'))}}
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
addEventListener('beforeunload',ev=>{if([...document.querySelectorAll('.pen textarea')].some(t=>t.value.trim()))ev.preventDefault()});

function take(r){data=r;owner=!!r.owner;closed=r.closed;mem.set('doc',JSON.stringify({doc:r.doc,keys:r.keys}));if(!editing)apply(r);drawNotes();drawBar()}
tag();talk();
// 最初の文の見出しと札。版が札を引き継ぐ元になる
const first=heads().map(h=>[h.dataset.s,norm(h.textContent)]);
const ctx={call,why,make,btn,rid,mem,json,show,chunks,mark,norm,hash,figs,orig,main,data:()=>data,take,
  pairs:(md,keys)=>md?chunks(md).filter(c=>c.t==='h'&&c.n<3).map((c,i)=>{const t=norm(wrap('p',c.v).textContent);return[keys[i]||hash(t),t]}):first,
  close(){editing=false;shown='';apply(data);drawNotes();drawBar()}};
apply(json('doc',{}));  // 前に見たときの版を先に出して、文がちらつくのを減らす
call(key?{a:'list'}:null).then(r=>{if(given)mem.set('key',key);take(r)}).catch(async e=>{
  if(e.message!=='key'){offline=true;return unread()}
  key=null;if(!given)mem.set('key',null);alert(SAY.key);try{take(await call())}catch{}});
})();
