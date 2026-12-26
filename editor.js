// お話の編集の画面（作者だけ）。左が Markdown、右が見る人のページと同じ表示。board.js が「編集する」で読み込む。force・ring は story.html が持つ
(()=>{
const icon=d=>`<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
const line=d=>icon(`<path d="${d}"/>`);
const ICON={
  link:line('M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1'),
  ul:line('M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01'),
  ol:icon('<path d="M10 6h10M10 12h10M10 18h10"/><text x="2" y="9">1</text><text x="2" y="21">2</text>'),
  quote:line('M5 7h5v5c0 3-2 5-4 5M14 7h5v5c0 3-2 5-4 5'),
  hr:line('M3 12h18'),
  undo:line('M9 7l-5 5 5 5M4 12h10a5 5 0 0 1 5 5'),
  redo:line('M15 7l5 5-5 5M20 12H10a5 5 0 0 0-5 5')};
const tool=(name,action,title,face)=>({name,action,title,className:'tool',...(ICON[face]?{icon:ICON[face]}:{text:face})});
const toolbar=()=>[
  tool('h1',EasyMDE.toggleHeading1,'見出し1','H1'),tool('h2',EasyMDE.toggleHeading2,'見出し2','H2'),tool('h3',EasyMDE.toggleHeading3,'見出し3','H3'),'|',
  tool('bold',EasyMDE.toggleBold,'太字','B'),tool('italic',EasyMDE.toggleItalic,'斜体','I'),tool('strikethrough',EasyMDE.toggleStrikethrough,'取り消し線','S'),tool('link',EasyMDE.drawLink,'リンク','link'),'|',
  tool('unordered-list',EasyMDE.toggleUnorderedList,'箇条書き','ul'),tool('ordered-list',EasyMDE.toggleOrderedList,'番号つきの箇条書き','ol'),tool('quote',EasyMDE.toggleBlockquote,'引用','quote'),tool('horizontal-rule',EasyMDE.drawHorizontalRule,'区切り線','hr'),'|',
  tool('undo',EasyMDE.undo,'元に戻す','undo'),tool('redo',EasyMDE.redo,'やり直す','redo')];

/** ページに焼いてある最初の文を、編集できる形にする */
function toMarkdown(orig){
  const text=n=>[...n.childNodes].map(c=>c.nodeType===3?c.data:c.nodeName==='BR'?'\n':c.nodeName==='B'?`**${text(c)}**`:c.nodeName==='A'?`[${text(c)}](${c.getAttribute('href')})`:text(c)).join('');
  return[...orig.top,...orig.rest].filter(n=>n.nodeType===1&&n.id!=='yours').map(n=>{
    if(n.dataset.fig)return`【${n.dataset.fig}】`;
    if(/^H\d$/.test(n.nodeName))return'#'.repeat(+n.nodeName[1])+' '+text(n);
    if(n.nodeName==='UL')return[...n.children].map(li=>'- '+(n.matches('.why')?text(li).replace(/^\*\*[^]*?\*\*/,'$&\n  '):text(li))).join('\n');
    return(n.matches('.ask')?'> ':'')+text(n)}).join('\n\n')+'\n'}

/** 新しい見出しに、前の版の札を引き継ぐ。同じ文を先に当て、残りは前後の見出しの間にある順で当てる（文を直した見出し） */
function inherit(old,texts,hash){
  const keys=texts.map(()=>null),left=new Set(old.keys()),at=k=>old.findIndex(p=>p[0]===k);
  const give=(i,j)=>{if(j==null)return;keys[i]=old[j][0];left.delete(j)};
  texts.forEach((t,i)=>give(i,[...left].find(j=>old[j][1]===t)));
  let floor=-1;
  texts.forEach((t,i)=>{
    if(!keys[i]){const next=keys.slice(i+1).find(k=>k),ceil=next?at(next):old.length;give(i,[...left].find(j=>j>floor&&j<ceil))}
    if(keys[i])floor=at(keys[i])});
  const used=new Set;
  return keys.map((k,i)=>{k||=hash(texts[i]);while(used.has(k))k+='x';used.add(k);return k})}

window.storyEditor=ctx=>{
const{make,btn,rid,mem,call,why,main,figs,mark,chunks}=ctx;

/* ---- 画面 ---- */
const ed=make('div','ed');ed.setAttribute('role','dialog');ed.setAttribute('aria-label','お話の編集');
const top=make('div','ed-top'),tabs=make('div','ed-tabs'),msg=make('p','msg'),acts=make('div','ed-acts'),hist=make('div','ed-hist'),panes=make('div','ed-panes'),write=make('div','ed-write'),view=make('div','ed-view off'),area=make('textarea');
msg.setAttribute('role','status');hist.hidden=true;
const say=t=>{msg.textContent=t};
const tab=(name,pane)=>{const b=btn(name,()=>{for(const p of[write,view])p.classList.toggle('off',p!==pane);for(const x of tabs.children)x.setAttribute('aria-pressed',x===b);sync(pane===view?0:1)});b.setAttribute('aria-pressed',pane===write);return b};
tabs.append(tab('編集',write),tab('表示',view));
acts.append(btn('下書き保存',()=>save(true)),btn('公開する',()=>publish(),'main'),btn('前の版',()=>versions()),btn('閉じる',()=>close()));
top.append(tabs,acts,msg);write.append(area);panes.append(write,view);ed.append(top,hist,panes);
const place=document.createComment('main');main.before(place);view.append(main);
document.body.append(ed);document.body.classList.add('editing');

const mde=new EasyMDE({element:area,autoDownloadFontAwesome:false,spellChecker:false,nativeSpellcheck:false,status:false,indentWithTabs:false,unorderedListStyle:'-',toolbar:toolbar(),
  promptURLs:true,promptTexts:{link:'リンク先の URL（https://…）を入れてください'},insertTexts:{horizontalRule:['','\n\n---\n\n']},
  shortcuts:{toggleSideBySide:null,toggleFullScreen:null,togglePreview:null,drawImage:null,toggleCodeBlock:null,toggleCheckList:null}});
const cm=mde.codemirror,scroller=cm.getScrollerElement();
cm.getInputField().setAttribute('aria-label','本文（Markdown）');
cm.setOption('viewportMargin',Infinity);  // 全部の行を組んで、行の高さを見積もりでなく実寸にする（左右の位置合わせに使う）

/* ---- 文と、左右の位置 ---- */
const initial=()=>toMarkdown(ctx.orig);
const d=ctx.data(),kept=ctx.json('edit',null);
// was は、この端末が知っている下書きの id。返事が来なかった保存の id も足していく
let base,was,dirty=!!kept,quiet=true,timer,drawing,composing=false,queue=Promise.resolve(),sent=null;
if(kept){mde.value(kept.text);base=kept.base;was=kept.was;say('この端末に残っていた、まだ送れていない文を開きました。')}
else if(d.draft){mde.value(d.draft.text);base=d.draft.base;was=[d.draft.id];say('下書きの続きから開きました。')}
else{mde.value(d.doc||initial());base=d.v;was=['']}
if(base!==d.v)say(msg.textContent+'このあと、別の端末で公開されています。公開の前に「前の版」を見てください。');
cm.clearHistory();quiet=false;
function preview(){const at=view.scrollTop;ctx.show(mde.value()||' ');force();ring();view.scrollTop=at}
preview();
// 左右は、同じ段落どうしが並ぶように合わせる
function sync(from){
  const panel=[scroller,view],max=panel.map(p=>p.scrollHeight-p.clientHeight),zero=view.getBoundingClientRect().top-view.scrollTop;
  const points=[[0,0]];
  for(const e of view.querySelectorAll('[data-line]')){if(!e.offsetParent)continue;const p=[cm.heightAtLine(+e.dataset.line,'local'),e.getBoundingClientRect().top-zero],l=points[points.length-1];
    if(p[0]>l[0]&&p[1]>l[1]&&p[0]<max[0]&&p[1]<max[1])points.push(p)}
  points.push(max);
  const to=1-from,y=panel[from].scrollTop,i=Math.max(1,points.findIndex(p=>p[from]>=y)),a=points[i-1],b=points[i]||points[i-1];
  panel[to].scrollTop=a[to]+(b[to]-a[to])*Math.min(1,(y-a[from])/(b[from]-a[from]||1))}
let lead=0;
[write,view].forEach((p,i)=>{for(const t of['pointerenter','pointerdown','touchstart','wheel','focusin'])p.addEventListener(t,()=>{lead=i},{passive:true})});
cm.on('scroll',()=>{if(lead===0)sync(0)});
view.addEventListener('scroll',()=>{if(lead===1)sync(1)},{passive:true});
view.addEventListener('click',ev=>{const a=ev.target.closest('a');if(a){ev.preventDefault();window.open(a.href,'_blank','noopener')}});

/* ---- 下書き ---- */
const keep=()=>mem.set('edit',JSON.stringify({text:mde.value(),base,was}));
const later=()=>{clearTimeout(timer);timer=setTimeout(()=>composing?later():save(false),2000)};
cm.on('change',()=>{clearTimeout(drawing);drawing=setTimeout(preview,150);lead=0;if(quiet)return;dirty=true;keep();say('入力しています…');later()});
cm.getWrapperElement().addEventListener('compositionstart',()=>{composing=true});
cm.getWrapperElement().addEventListener('compositionend',()=>{composing=false});
const run=f=>queue=queue.then(f).catch(x=>say(why(x)));
/** 送れた文と今の文が同じなら、端末に残した控えを消す */
function settled(text){if(mde.value()!==text)return keep();dirty=false;mem.set('edit',null)}
function save(asked){clearTimeout(timer);return run(async()=>{
  if(!dirty&&!asked)return;
  const text=mde.value(),id=rid(),send=force=>call({a:'draft',id,text,base,was,force});
  was=[...was,id];if(dirty)keep();
  let r;
  try{r=await send(false)}catch(x){
    if(x.message!=='draft')return say(`下書きを保存できません。${why(x)}`);
    if(!asked||!confirm('別の端末で保存した下書きがあります。こちらの文で上書きしますか？'))return say('別の端末の下書きがあるので、自動では保存していません。「下書き保存」を押すと上書きできます。');
    try{r=await send(true)}catch(y){return say(`下書きを保存できません。${why(y)}`)}}
  was=[id];ctx.take(r);settled(text);say('下書きを保存しました（見る人には出ません）。')})}

/* ---- 公開 ---- */
const others=r=>r.draft?'別の端末の下書きは、消さずに残しています。':'';
/** 公開の前に目印を確かめる。stop は公開できない理由、ask は確かめてから公開する物 */
function check(text){
  const blocks=chunks(text),marks=blocks.filter(c=>c.t==='fig').map(c=>mark(c.v)),ask=[],stop=[];
  for(const[k,e]of figs){const n=marks.filter(m=>m===k).length,quiz=e.id==='quiz';
    if(n!==1)(quiz?stop:ask).push(`${n?'目印が2つ以上あります':'目印がありません'}：${e.dataset.fig}`)}
  for(const c of blocks)if(c.t==='fig'&&!figs.has(mark(c.v)))ask.push(`この目印の図はありません：${c.v}`);
  const quizAt=marks.findIndex(k=>figs.get(k)?.id==='quiz');
  for(const k of marks.slice(0,Math.max(0,quizAt)))if(figs.get(k)?.hasAttribute('data-late'))stop.push(`予想クイズより前に、結果の図があります：${figs.get(k).dataset.fig}`);
  if(!blocks.some(c=>c.t==='h'&&c.n<3))ask.push('見出し1か2が1つもないので、質問・独り言の欄が出なくなります');
  return{stop,ask}}
function publish(){clearTimeout(timer);return run(async()=>{
  const text=mde.value(),{stop,ask}=check(text);
  if(stop.length){say('公開していません。'+stop[0]);return alert(`このままでは公開できません。\n\n${stop.join('\n')}`)}
  if(ask.length&&!confirm(`${ask.join('\n')}\n\nこのまま公開しますか？`))return say('公開していません。');
  const now=ctx.data(),keys=inherit(ctx.pairs(now.doc,now.keys),ctx.pairs(text,[]).map(p=>p[1]),ctx.hash);
  if(sent?.text!==text)sent={text,id:rid()};  // 返事が来なかった公開の押し直しは、同じ版として扱う
  const send=force=>call({a:'publish',id:sent.id,text,keys,base,was,force});
  say('公開しています…');
  let r;
  try{r=await send(false)}catch(x){
    if(x.message!=='moved')return say(`公開できません。${why(x)}`);
    if(!confirm('別の端末で先に公開されています。このまま公開すると、その版の上に重ねます（前の版は「前の版」に残ります）。公開しますか？'))return say('公開していません。');
    try{r=await send(true)}catch(y){return say(`公開できません。${why(y)}`)}}
  const id=sent.id;sent=null;base=r.v;was=[''];ctx.take(r);
  if(r.v!==id)return say('この文は前に公開できていて、今はそのあとの版が出ています。もう一度「公開する」を押すと、この文が出ます。');
  settled(text);say('公開しました。見る人のページに出ています。'+others(r))})}

/* ---- 前の版 ---- */
const when=t=>new Intl.DateTimeFormat('ja-JP',{timeZone:'Asia/Tokyo',month:'long',day:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit'}).format(t);
function load(text){quiet=true;mde.value(text);quiet=false;dirty=false;mem.set('edit',null);clearTimeout(timer)}
function versions(){if(!hist.hidden){hist.hidden=true;return}
  return run(async()=>{ctx.take(await call({a:'list'}));list();hist.hidden=false})}
function list(){
  const r=ctx.data(),rows=r.history.map((h,i)=>{const p=make('p',null,`${when(h.at)}　${h.original?'最初の文':h.n.toLocaleString('ja-JP')+'字'}`);
    p.append(i?btn('この版に戻す',()=>restore(h.id)):make('span','tag','公開中'));return p});
  const acts=make('div','row');
  if(r.doc)acts.append(btn('ページの最初の文に戻す',()=>restore('')));
  if(r.draft||dirty)acts.append(btn('下書きを捨てる',()=>discard()));
  hist.replaceChildren(make('p','hint',rows.length?'戻すと、その版が見る人に出ます。版は直近の6つまで残ります。':'まだ一度も公開していません。'),...rows,acts)}
function restore(v){if(!confirm('この版を、見る人に出しますか？編集欄の文もこの版に置き換わります（この端末の下書きは消えます）。'))return;
  clearTimeout(timer);return run(async()=>{
    let r;try{r=await call({a:'restore',v,id:rid(),base:ctx.data().v,was})}catch(x){
      if(x.message!=='moved')return say(`戻せません。${why(x)}`);
      ctx.take(await call({a:'list'}));list();return say('別の端末で先に公開されていました。一覧を取り直したので、もう一度選んでください。')}
    ctx.take(r);base=r.v;was=[''];load(r.doc||initial());hist.hidden=true;say('前の版に戻しました。'+others(r))})}
function discard(){const d=ctx.data().draft;if(!confirm(`${d&&!was.includes(d.id)?'別の端末で保存した下書きがあります。':''}下書きを捨てて、公開中の文に戻しますか？`))return;
  clearTimeout(timer);return run(async()=>{
    let r;try{r=await call({a:'draft',id:rid(),text:null,was,force:true})}catch(x){return say(`捨てられません。${why(x)}`)}
    ctx.take(r);base=r.v;was=[''];load(r.doc||initial());hist.hidden=true;say('下書きを捨てました。')})}

/* ---- 終わる ---- */
const hotkey=ev=>{if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='s'){ev.preventDefault();save(true)}};
const guard=ev=>{if(dirty)ev.preventDefault()};
document.addEventListener('keydown',hotkey,true);addEventListener('beforeunload',guard);
async function close(){
  if(dirty)await save(false);
  await queue;
  if(dirty&&!confirm('下書きを送れていません。文はこの端末に残ります。閉じますか？'))return;
  clearTimeout(timer);clearTimeout(drawing);
  document.removeEventListener('keydown',hotkey,true);removeEventListener('beforeunload',guard);
  place.replaceWith(main);ed.remove();document.body.classList.remove('editing');ctx.close()}
};
})();
