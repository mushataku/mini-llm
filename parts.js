// clock-1.html と how-it-works.html が共有する部品。D（build.py が流し込む値）・NAME（輪の呼び名）・MARK（動く輪で印をつける数字）・drawAll は各ページが持つ
const $=s=>document.querySelector(s),NS='http://www.w3.org/2000/svg';
const pct=x=>(x*100).toFixed(x>0&&x<.1?1:0)+'%',num=x=>x.toLocaleString('ja-JP');
function el(p,n,a,t){const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);if(t!=null)e.textContent=t;p.append(e);return e}
// o: max=縦の上限(既定は割合の1) zones=区間の帯と名前 marks=縦の目印 tags=線のそばの名札
function lines(box,xs,series,o={}){
  box.textContent='';const W=Math.max(box.clientWidth,200),M=o.max||1,F=o.max?v=>v.toFixed(1):pct,H=o.zones||o.marks?300:260,L=42,R=10,T=o.zones||o.marks?46:10,B=40,mx=xs[xs.length-1];
  const X=v=>L+(W-L-R)*v/mx,Y=v=>T+(H-T-B)*(1-v/M),s=el(box,'svg',{viewBox:`0 0 ${W} ${H}`,height:H,'aria-hidden':'true'});
  const word=(x,y,t,a={})=>{const w=t.length*6+2;el(s,'text',{x:Math.max(L+w,Math.min(W-w,x)),y,'text-anchor':'middle',...a},t)};
  (o.zones||[]).forEach((z,i)=>{if(i%2===0)el(s,'rect',{x:X(z.a),y:T,width:X(z.b)-X(z.a),height:H-T-B,fill:'var(--line)',opacity:.45});word(X((z.a+z.b)/2),i%2?36:16,z.t,{style:'fill:var(--ink)'})});
  for(const f of[0,.25,.5,.75,1]){const v=f*M;el(s,'line',{x1:L,x2:W-R,y1:Y(v),y2:Y(v),stroke:'var(--line)'});el(s,'text',{x:L-6,y:Y(v)+4,'text-anchor':'end'},o.max?num(v):f*100+'%')}
  (o.marks||[]).forEach((m,i)=>{el(s,'line',{x1:X(m.x),x2:X(m.x),y1:i%2?40:20,y2:H-B,stroke:'var(--ctl)','stroke-dasharray':'4 3'});word(X(m.x),i%2?36:16,m.t,{style:'fill:var(--ink)'})});
  for(let v=0;v<=mx;v+=mx/(W<420?2:5))el(s,'text',{x:X(v),y:H-22,'text-anchor':v===0?'start':v>=mx?'end':'middle'},num(v));
  el(s,'text',{x:(L+W-R)/2,y:H-4,'text-anchor':'middle'},'学習した回数');
  for(const q of series)el(s,'polyline',{points:q.y.map((v,i)=>X(xs[i])+','+Y(v)).join(' '),fill:'none',stroke:q.c,'stroke-width':2,'stroke-linejoin':'round'});
  for(const q of o.tags||[])word(X(q.x),Y(q.y),q.t,{style:'fill:var(--ink);paint-order:stroke;stroke:var(--card);stroke-width:4px'});
  const cr=el(s,'line',{y1:T,y2:H-B,stroke:'var(--ctl)',visibility:'hidden'}),tip=document.createElement('div');tip.className='tip';box.append(tip);
  let cur=0;const show=i=>{cur=i=Math.max(0,Math.min(xs.length-1,i));cr.setAttribute('x1',X(xs[i]));cr.setAttribute('x2',X(xs[i]));cr.setAttribute('visibility','visible');
    tip.textContent='';for(const t of[num(xs[i])+'回',...series.map(q=>q.n+' '+F(q.y[i]))]){const d=document.createElement('div');d.textContent=t;tip.append(d)}
    tip.style.display='block';tip.style.left=Math.max(0,Math.min(W-tip.offsetWidth,X(xs[i])+10))+'px';tip.style.top='60px'};
  const hide=()=>{tip.style.display='none';cr.setAttribute('visibility','hidden')};
  box.onpointermove=box.onpointerdown=e=>show(Math.round((e.clientX-box.getBoundingClientRect().left-L)/(W-L-R)*(xs.length-1)));
  box.onpointerleave=hide;box.onblur=hide;box.onkeydown=e=>{const d={ArrowLeft:-1,ArrowRight:1}[e.key];if(d){e.preventDefault();show(cur+d)}};
}
const C=D.curves;
// 輪
const inv=k=>{for(let i=1;i<D.P;i++)if(i*k%D.P===1)return i};
const order=D.ks.map(k=>{const v=inv(k);return Array.from({length:D.P},(_,j)=>j*v%D.P)});
const cvs=D.ks.map((k,i)=>{const d=document.createElement('div'),c=document.createElement('canvas');c.setAttribute('role','img');c.setAttribute('aria-label',`${NAME}${i+1}での数字の置き場所`);d.append(c,`${NAME}${i+1}（${k}回転）`);$('#rings').append(d);return c});
const lim=D.ks.map((_,i)=>Math.max(...D.frames.flatMap(f=>f[i].flat().map(Math.abs)))*1.06);
let pos=0,raf=0,lastT=0;
// 時計 i の向きから見た点 pts を1枚に描く。hi の数字は大きい点と名札で示す
function ring(c,pts,i,hi=[]){
  const r=devicePixelRatio||1,S=c.clientWidth,cs=getComputedStyle(document.documentElement);if(!S)return;const px=Math.round(S*r);if(c.width!==px||c.height!==px)c.width=c.height=px;
  const g=c.getContext('2d');g.setTransform(r,0,0,r,0,0);g.clearRect(0,0,S,S);
  const p=pts.map(q=>q.map(v=>S/2+v/lim[i]*S/2));
  g.strokeStyle=cs.getPropertyValue('--s1');g.globalAlpha=.55;g.lineWidth=1;g.beginPath();order[i].forEach((n,j)=>g[j?'lineTo':'moveTo'](...p[n]));g.closePath();g.stroke();
  g.globalAlpha=1;g.fillStyle=cs.getPropertyValue('--s1');for(const q of p){g.beginPath();g.arc(q[0],q[1],1.8,0,7);g.fill()}
  g.font='700 14px sans-serif';g.textAlign='center';g.textBaseline='middle';
  for(const n of hi){const [x,y]=p[n];g.fillStyle=cs.getPropertyValue('--s2');g.beginPath();g.arc(x,y,6,0,7);g.fill();g.fillStyle=cs.getPropertyValue('--ink');const d=Math.hypot(x-S/2,y-S/2)||1,q=d*.22<14?1+16/d:.78;g.fillText(n,S/2+(x-S/2)*q,S/2+(y-S/2)*q)}  // 真ん中に近い点の名札は、印に重なるので外側へ出す
}
function rings(){
  const a=Math.floor(pos),b=Math.min(a+1,D.steps.length-1),w=pos-a;
  const step=D.steps[a],ci=C.step.indexOf(step);
  $('#now').textContent=`${num(step)}回目　初めて見る問題の正解率 ${pct(C.test[ci])}`;$('#t').value=Math.round(pos);
  cvs.forEach((c,i)=>ring(c,D.frames[a][i].map((q,n)=>[0,1].map(j=>q[j]*(1-w)+D.frames[b][i][n][j]*w)),i,MARK));
}
function stop(){cancelAnimationFrame(raf);raf=0;$('#play').textContent=pos>=D.steps.length-1?'もう一度':'再生'}
function tick(t){pos=Math.min(D.steps.length-1,pos+Math.max(0,Math.min(250,t-lastT))/1000*6);lastT=t;rings();if(pos>=D.steps.length-1)return stop();raf=requestAnimationFrame(tick)}
$('#t').max=D.steps.length-1;$('#t').oninput=e=>{stop();pos=+e.target.value;rings();stop()};
$('#play').onclick=()=>{if(raf)return stop();if(pos>=D.steps.length-1)pos=0;$('#play').textContent='止める';lastT=performance.now();raf=requestAnimationFrame(tick)};
// 量
function sweep(){const box=$('#c3');box.textContent='';const S=D.sweep,W=Math.max(box.clientWidth,200),H=280,L=56,R=14,T=12,B=42;
  const vs=S.map(q=>q.step??q.ran),lo=Math.floor(Math.log2(Math.min(...vs)/1000)),hi=Math.ceil(Math.log2(Math.max(...vs)/1000)),fr=[...new Set(S.map(q=>q.frac))].sort();
  const X=f=>L+18+(W-L-R-36)*(f-fr[0])/(fr[fr.length-1]-fr[0]),Y=v=>T+(H-T-B)*(1-(Math.log2(v/1000)-lo)/(hi-lo));
  const s=el(box,'svg',{viewBox:`0 0 ${W} ${H}`,height:H,role:'img','aria-label':'教える問題の割合と、分かるまでの回数。割合が多いほど早い'});
  for(let e=lo;e<=hi;e++){const v=1000*2**e;el(s,'line',{x1:L,x2:W-R,y1:Y(v),y2:Y(v),stroke:'var(--line)'});el(s,'text',{x:L-6,y:Y(v)+4,'text-anchor':'end'},num(v))}
  fr.forEach(f=>el(s,'text',{x:X(f),y:H-22,'text-anchor':'middle'},Math.round(f*100)+(W<300?'':'%')));el(s,'text',{x:(L+W-R)/2,y:H-4,'text-anchor':'middle'},'答えを見せた問題の割合'+(W<300?'（%）':''));
  S.forEach(q=>{const x=X(q.frac)+(q.seed-1)*Math.min(9,W/60),c=q.step!=null?el(s,'circle',{cx:x,cy:Y(q.step),r:5,fill:'var(--s1)',stroke:'var(--card)','stroke-width':1.5}):el(s,'circle',{cx:x,cy:Y(q.ran),r:4,fill:'none',stroke:'var(--s2)','stroke-width':2});
    el(c,'title',{},`${Math.round(q.frac*100)}%・${q.step!=null?num(q.step)+'回で分かった':num(q.ran)+'回でも分からず'}`)});
}
(function(){const by={};for(const q of D.sweep)(by[q.frac]??=[]).push(q);const fr=Object.keys(by).sort((a,b)=>a-b);
  const t=$('#tbl'),row=(c,x)=>{const r=t.insertRow();x.forEach(v=>{const e=document.createElement(c);e.textContent=v;r.append(e)})};
  row('th',['見せた割合','AIごとの、分かるまでの回数']);fr.forEach(f=>row('td',[Math.round(f*100)+'%',by[f].map(q=>q.step!=null?num(q.step):num(q.ran)+'でも分からず').join('、')]));})();
let rw=innerWidth;addEventListener('resize',()=>{if(innerWidth!==rw){rw=innerWidth;drawAll()}});
matchMedia('(prefers-color-scheme:dark)').addEventListener('change',drawAll);
addEventListener('scroll',()=>{let n='';document.querySelectorAll('h2').forEach(h=>{if(h.offsetParent&&h.getBoundingClientRect().top<80)n=h.closest('details:not([open])')?'章の一覧':h.textContent});$('#sec').textContent=n?'｜'+n:''},{passive:true});
