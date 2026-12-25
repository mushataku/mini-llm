// 章の開け閉め。開け閉めそのものは details 要素の働きで、ここは足りない分だけを足す:
// リンクの飛び先を開く・開いた図を描き直す・開いていた章を覚える・まとめて開く
const folds=[...document.querySelectorAll('details')],chapters=folds.filter(d=>d.className==='ch'),KEEP='open:'+location.pathname;
const recall=()=>{try{return sessionStorage.getItem(KEEP)||''}catch{return''}},keep=()=>{try{sessionStorage.setItem(KEEP,folds.map(d=>+d.open).join(''))}catch{}};
function reveal(hash){let e=document.getElementById(decodeURIComponent(hash.slice(1))),fresh=false;for(;e;e=e.parentElement)if(e.tagName==='DETAILS'&&!e.open)fresh=e.open=true;if(fresh)drawAll()}

// 読み直しや「戻る」では、開いていた章をそのまま開く。はじめて来たときは、リンクが指す章だけを開く
{const was=recall(),back=performance.getEntriesByType('navigation')[0]?.type!=='navigate';if(was.length===folds.length)folds.forEach((d,i)=>d.open=was[i]==='1');if(!back||!was)reveal(location.hash)}
drawAll();

// 隠れているあいだは字の幅を測れないので、開いたら描き直す
let due=0;for(const d of folds)d.addEventListener('toggle',()=>{keep();allLabel();if(d.open&&!due)due=requestAnimationFrame(()=>{due=0;drawAll()})});
addEventListener('pagehide',keep);  // toggle の知らせは少し遅れて来るので、閉じてすぐ離れたときのために
// 先に開いてからブラウザに飛ばせると、位置がずれない
document.addEventListener('click',e=>{const a=e.target.closest('a[href^="#"]');if(!a)return;
  if(a.className==='shut'){e.preventDefault();const d=a.closest('details'),s=d.querySelector('summary');d.open=false;s.focus({preventScroll:true});s.scrollIntoView({block:'center'})}else reveal(a.hash)});
addEventListener('hashchange',()=>reveal(location.hash));

const all=$('#all');all.parentElement.hidden=false;
function allLabel(){all.textContent=chapters.every(d=>d.open)?'全部の章を閉じる':'全部の章を開く'}
all.onclick=()=>{const open=!chapters.every(d=>d.open);for(const d of chapters)d.open=open;allLabel();drawAll()};allLabel();
let printed=[];addEventListener('beforeprint',()=>{printed=folds.filter(d=>!d.open);for(const d of printed)d.open=true;drawAll()});addEventListener('afterprint',()=>{for(const d of printed)d.open=false});
