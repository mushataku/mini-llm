// 解説ページだけの図。F に「箱の id -> 描く関数」を並べ、幅が変わったら全部描き直す
const INK='fill:var(--ink);font-size:14px',HALO=';paint-order:stroke;stroke:var(--card);stroke-width:4px',BLUE='var(--s1)',ORANGE='var(--s2)',GRAY='var(--ctl)',BLACK='var(--ink)';
// 字を書く。図の外へ出たぶんだけ、内側へ戻す
function text(s,x,y,t,a={}){const e=el(s,'text',{x,y,'text-anchor':'middle',style:INK+HALO,...a},t),b=e.getBBox(),w=s.viewBox.baseVal.width,d=b.x<1?1-b.x:b.x+b.width>w-1?w-1-b.x-b.width:0;if(d)e.setAttribute('x',x+d);return e}
function sheet(box,h,label){box.textContent='';const w=Math.max(box.clientWidth,200);return[el(box,'svg',{viewBox:`0 0 ${w} ${h}`,height:h,role:'img','aria-label':label}),w]}
const line=(s,x1,y1,x2,y2,c=GRAY,w=1.5,o={})=>el(s,'line',{x1,y1,x2,y2,stroke:c,'stroke-width':w,'stroke-linecap':'round',...o}),DASH={'stroke-dasharray':'4 4'};
const fx=(v,n=2)=>v.toFixed(n).replace('-','−'),rad=d=>d*Math.PI/180;
function arrow(s,x1,y1,x2,y2,c,w=3){const t=Math.atan2(y2-y1,x2-x1);line(s,x1,y1,x2,y2,c,w);el(s,'path',{d:`M${x2} ${y2}L${x2-11*Math.cos(t-.4)} ${y2-11*Math.sin(t-.4)}L${x2-11*Math.cos(t+.4)} ${y2-11*Math.sin(t+.4)}Z`,fill:c})}

// 輪を写した点を、0が右・左回りになるように回す（写す向きは決まっていないので、ほかの図にそろえる）。キャンバスは下がプラス
D.ks.forEach((_,i)=>{const q=D.frames[D.frames.length-1][i],a=Math.atan2(q[0][1],q[0][0]),c=Math.cos(a),d=Math.sin(a),turn=Math.sign(q[0][0]*q[1][1]-q[0][1]*q[1][0]);
  for(const f of[...D.frames,...D.cutE])f[i]=f[i].map(([x,y])=>[x*c+y*d,-turn*(y*c-x*d)]);lim[i]=Math.max(...D.frames.flatMap(f=>f[i].flat().map(Math.abs)))*1.06});

// 0時を右に置き、左回りに数える輪。o.hours=数字を書く o.arms=[角度,名前,色] o.arc=[始め,終わり,名前]
function plane(box,o){const[s,W]=sheet(box,o.h||300,o.label),H=o.h||300,R=Math.min(104,(W-84)/2),X=x=>W/2+x*R,Y=y=>H/2-y*R,at=(d,r=1)=>[X(r*Math.cos(rad(d))),Y(r*Math.sin(rad(d)))];
  line(s,X(-1.12),Y(0),X(1.12),Y(0),'var(--line)');line(s,X(0),Y(-1.12),X(0),Y(1.12),'var(--line)');el(s,'circle',{cx:X(0),cy:Y(0),r:R,fill:'none',stroke:GRAY});
  if(o.hours!==false)for(let i=0;i<12;i++){const p=at(i*30),q=at(i*30,1.19);el(s,'circle',{cx:p[0],cy:p[1],r:3,fill:GRAY});text(s,q[0],q[1]+5,i)}
  o.more?.(s,X,Y,at);
  if(o.arc){const[a,b]=o.arc,r=.26,p=at(a,r),q=at(b,r),big=b-a>180?1:0;el(s,'path',{d:`M${p}A${r*R} ${r*R} 0 ${big} 0 ${q}`,fill:'none',stroke:ORANGE,'stroke-width':3});el(s,'circle',{cx:q[0],cy:q[1],r:5,fill:ORANGE})}
  for(const[d,t,c,r=1]of o.arms||[]){const p=at(d,r);arrow(s,X(0),Y(0),p[0],p[1],c)}
  for(const[x,y,t]of o.notes||[])text(s,X(x),Y(y)+5,t)}
// 横と縦の軸のグラフ。o.x,o.y=範囲 o.f=[関数,色] o.pts=[横,縦,名前,右下へずらす量]
function graph(box,o){const H=o.h||230,[s,W]=sheet(box,H,o.label),L=40,X=v=>L+(W-L-14)*(v-o.x[0])/(o.x[1]-o.x[0]),Y=v=>26+(H-26-44)*(1-(v-o.y[0])/(o.y[1]-o.y[0]));
  for(const v of o.yt){line(s,L,Y(v),W-14,Y(v),'var(--line)',1);text(s,L-6,Y(v)+5,fx(v,0),{'text-anchor':'end'})}
  for(const v of o.xt)text(s,X(v),H-24,o.xf?o.xf(v):fx(v,0));
  line(s,L,Y(Math.max(0,o.y[0])),W-14,Y(Math.max(0,o.y[0])));if(o.x[0]<0)line(s,X(0),26,X(0),H-44);
  text(s,W-2,H-4,o.xl,{'text-anchor':'end'});text(s,4,14,o.yl,{'text-anchor':'start'});
  for(const[f,c,dash]of o.f){const p=[];for(let i=0;i<=200;i++){const v=o.x[0]+(o.x[1]-o.x[0])*i/200,y=f(v);if(y<=o.y[1]+1e-9&&y>=o.y[0]-1e-9)p.push(X(v)+','+Y(y))}el(s,'polyline',{points:p.join(' '),fill:'none',stroke:c,'stroke-width':2.5,...(dash?DASH:{})})}
  o.more?.(s,X,Y);
  for(const[x,y,t,dx=10,dy=-8,an='start']of o.pts||[]){el(s,'circle',{cx:X(x),cy:Y(y),r:5,fill:ORANGE});if(t)text(s,X(x)+dx,Y(y)+dy,t,{'text-anchor':an})}}
// 縦棒の図。v=値 names=下の名前 best=色を変える番号
function bars(box,v,names,best,label,show){const H=220,[s,W]=sheet(box,H,label),lo=Math.min(0,...v),hi=Math.max(...v),w=W/v.length,Y=y=>30+(H-84)*(hi-y)/(hi-lo);line(s,0,Y(0),W,Y(0));
  v.forEach((y,i)=>{const c=w*(i+.5);el(s,'rect',{x:c-w*.35,width:w*.7,y:Math.min(Y(y),Y(0)),height:Math.max(1,Math.abs(Y(y)-Y(0))),fill:i===best?ORANGE:BLUE});if(show(i))text(s,c,y<0?Y(y)+17:Y(y)-7,fx(y,Number.isInteger(y)?0:2));text(s,c,H-6,names[i])})}

// 時計の文字盤。a から b 進める
function dial(box,N,a,b){const[s]=sheet(box,280,`1周${N}の時計。${a}から${b}進むと${(a+b)%N}`);s.setAttribute('viewBox','0 0 280 280');const P=(v,r)=>{const t=v/N*2*Math.PI;return[140+r*Math.sin(t),140-r*Math.cos(t)]};
  const ln=(v,r0,r1,o)=>{const[p,q]=[P(v,r0),P(v,r1)];return el(s,'line',{x1:p[0],y1:p[1],x2:q[0],y2:q[1],...o})};
  el(s,'circle',{cx:140,cy:140,r:112,fill:'none',stroke:GRAY});
  for(let i=0;i<N;i++){const big=N<20||i%20===0;ln(i,big?102:107,112,{stroke:GRAY});if(big){const p=P(i,128);text(s,p[0],p[1]+5,i)}}
  ln(a,0,92,{stroke:BLUE,'stroke-width':4,'stroke-linecap':'round'});
  if(b){const p=P(a,64),q=P(a+b,64);el(s,'path',{d:`M${p}A64 64 0 ${b/N>.5?1:0} 1 ${q}`,fill:'none',stroke:ORANGE,'stroke-width':4});el(s,'circle',{cx:q[0],cy:q[1],r:6,fill:ORANGE})}
  ln(a+b,0,92,{stroke:BLACK,'stroke-width':b?4:2,'stroke-linecap':'round'});const e=P(a+b,92);el(s,'circle',{cx:e[0],cy:e[1],r:6,fill:BLACK})}

const loss=w=>(2*w-6)**2,slope=w=>4*(2*w-6),valley=(id,o)=>graph($(id),{x:[0,6],y:[0,36],xt:[0,1,2,3,4,5,6],yt:[0,16,36],xl:'つまみ',yl:'誤差',f:[[loss,GRAY]],...o});
const P10=[.5,-Math.sqrt(3)/2],hour=['10時の点','5時の点'];
const F={
  d12:b=>{b.style.cssText='max-width:300px;margin:0 auto';dial(b,12,10,5);const s=b.firstChild;text(s,76,128,'10時',{style:INK+HALO+';font-weight:700'});text(s,140,102,'5時間');text(s,196,162,'3時',{style:INK+HALO+';font-weight:700'})},
  machine:b=>{const[s,W]=sheet(b,130,'2を入れると、つまみ1をかけて、2が出る'),m=W/2;el(s,'rect',{x:m-52,y:16,width:104,height:96,rx:8,fill:'none',stroke:GRAY,'stroke-width':1.5});el(s,'circle',{cx:m,cy:60,r:24,fill:'none',stroke:BLUE,'stroke-width':3});line(s,m,60,m-13,45,BLUE,3);text(s,m,104,'つまみ 1');
    text(s,m-88,50,'入れる数');text(s,m-88,72,'2',{style:INK+';font-size:20px'});arrow(s,m-76,66,m-56,66,GRAY,2);text(s,m+88,50,'答え');text(s,m+92,72,'2',{style:INK+';font-size:20px'});arrow(s,m+54,66,m+76,66,GRAY,2)},
  valley:()=>valley('#valley',{label:'つまみ0から6までの誤差。36、16、4、0、4、16、36の谷の形',pts:[[0,36,''],[1,16,'16'],[2,4,'4'],[3,0,'0',0,-10,'middle'],[4,4,'4',-10,-8,'end'],[5,16,'16',-10,-8,'end'],[6,36,'36',-10,6,'end']],more:(s,X,Y)=>text(s,X(3),Y(11),'谷の底')}),
  zoom:b=>graph(b,{x:[.9,1.2],y:[12,18],xt:[.9,1,1.1,1.2],xf:v=>v.toFixed(1),yt:[12,14,16,18],xl:'つまみ',yl:'誤差（一部を拡大）',label:'つまみ1で誤差16、1.1で14.44',f:[[loss,GRAY]],pts:[[1,16,'16'],[1.1,14.44,'14.44']],more:(s,X,Y)=>{line(s,X(1),Y(16),X(1),Y(14.44),BLUE,2,DASH);line(s,X(1),Y(14.44),X(1.1),Y(14.44),BLUE,2,DASH);text(s,X(1.05),Y(14.44)+18,'0.1増やす');text(s,X(1)-6,Y(15.2)+5,'1.56減る',{'text-anchor':'end'})}}),
  tangent:()=>valley('#tangent',{label:'つまみ1の所で谷に触れる、傾き−16の線',f:[[loss,GRAY],[w=>16-16*(w-1),BLUE]],pts:[[1,16,'']],more:(s,X,Y)=>text(s,X(1.3),Y(20),'青い線の傾きは −16',{'text-anchor':'start'})}),
  dotfig:b=>{const[s,W]=sheet(b,150,'2かける4と、3かける5を足すと23'),m=W/2,q=[-60,60];q.forEach((d,i)=>{const[x,y]=[[2,4],[3,5]][i];[x,y].forEach((v,j)=>{el(s,'rect',{x:m+d-20,y:10+j*36,width:40,height:30,rx:4,fill:'none',stroke:j?BLUE:GRAY,'stroke-width':1.5});text(s,m+d,31+j*36,v)});text(s,m+d+26,48,'かける',{'text-anchor':'start'});text(s,m+d,102,`↓ ${x*y}`)});text(s,m,102,'足す');text(s,m,138,'8 と 15 を足して 23',{style:INK+';font-weight:700'})},
  matfig:b=>{const[s,W]=sheet(b,170,'並び2、3と、行列の1列目4、5、2列目1、0'),m=W/2-10,c=(x,y,t,k)=>{el(s,'rect',{x,y,width:36,height:30,rx:4,fill:'none',stroke:k,'stroke-width':2});text(s,x+18,y+21,t)};text(s,m-68,16,'入れる並び');text(s,m+44,16,'つまみの表');c(m-86,36,2,GRAY);c(m-86,72,3,GRAY);c(m+2,36,4,BLUE);c(m+2,72,5,BLUE);c(m+50,36,1,ORANGE);c(m+50,72,0,ORANGE);
    text(s,m+20,122,'↓');text(s,m+68,122,'↓');c(m+2,132,23,BLUE);c(m+50,132,2,ORANGE);text(s,m-68,152,'内積');text(s,m-24,57,'×');text(s,m-24,93,'×')},
  relufig:b=>graph(b,{x:[-4,4],y:[0,4],xt:[-4,-2,0,2,4],yt:[0,2,4],xl:'入れる数',yl:'出る数',label:'マイナスは0、プラスはそのまま',f:[[u=>Math.max(0,u),BLUE]],pts:[[3,3,'3を入れると3',-10,-4,'end'],[-2,0,'−2を入れると0',0,-12,'middle']]}),
  bendfig:b=>graph(b,{x:[-4,4],y:[-24,24],xt:[-4,-2,0,2,4],yt:[-24,0,24],xl:'入れる数',yl:'出る数',label:'曲げないと1本の直線、曲げると折れ線',f:[[u=>6*u,GRAY,1],[u=>Math.max(0,2*u)*3,BLUE]],more:(s,X,Y)=>{text(s,X(-2.6)+8,Y(-19)+2,'曲げない（6倍）',{'text-anchor':'start'});text(s,X(-2.2),Y(0)-10,'曲げる')}}),
  grid12:b=>{b.style.cssText='max-width:320px;margin:0 auto';const[s,W]=sheet(b,b.clientWidth+22,'12かける12のマス目。10時の5時間後は、そのうちの1マス'),z=(W-24)/12;for(let i=0;i<12;i++)for(let j=0;j<12;j++)el(s,'rect',{x:22+i*z+1,y:20+j*z+1,width:z-2,height:z-2,fill:i===10&&j===5?ORANGE:'var(--line)'});
    text(s,22,14,'はじめの時刻 0〜11 →',{'text-anchor':'start'});text(s,22+9.5*z,20+5.5*z+5,'10時の5時間後 →',{'text-anchor':'end'});text(s,22,W+15,'↓ 進む時間 0〜11',{'text-anchor':'start'})},
  twoclock:b=>{b.innerHTML='<div class="two"><div></div><div></div></div>';const[p,q]=b.firstChild.children;p.style.cssText=q.style.cssText='max-width:260px;width:100%;margin:0 auto';dial(p,12,10,0);plane(q,{h:260,label:'0時が右、左回り。10時は右下',arms:[[300,'',BLUE]]});for(const x of[p,q]){const c=document.createElement('p');c.className='back';c.textContent=x===p?'0時が上、右回り':'0時が右、左回り';x.append(c)}},
  cosfig:b=>plane(b,{label:'300度の点の横の位置は0.5',more:(s,X,Y)=>{el(s,'path',{d:`M${X(0)} ${Y(0)}L${X(1)} ${Y(0)}L${X(.5)} ${Y(P10[1])}Z`,fill:BLUE,opacity:.2});line(s,X(.5),Y(P10[1]),X(.5),Y(0),ORANGE,2.5,DASH);line(s,X(0),Y(0),X(.5),Y(0),ORANGE,5)},arms:[[300,'',BLUE]],notes:[[.3,.14,'横 0.5']]}),
  sinfig:b=>plane(b,{label:'300度の点の縦の位置は−0.87',more:(s,X,Y)=>{line(s,X(0),Y(0),X(.5),Y(0),GRAY,3);line(s,X(.5),Y(0),X(.5),Y(P10[1]),ORANGE,5)},arms:[[300,'',BLUE]],notes:[[.26,.12,'0.5'],[.78,-.32,'縦'],[-.02,-.52,'長さ1']]}),
  plane12:b=>plane(b,{label:'12個の数字が輪の上に並ぶ。10は右下、5は左上',arms:[[300,'',BLUE],[150,'',BLUE]],notes:[[-.14,-.5,'(0.5, −0.87)'],[-.3,.52,'(−0.87, 0.5)']]}),
  scorefig:b=>bars(b,[2,2,-4],['10','5','＝'],-1,'点数は、10が2、5が2、＝が−4',()=>1),
  expfig:b=>graph(b,{x:[-4,2],y:[0,8],xt:[-4,-2,0,2],yt:[0,4,8],xl:'点数 s',yl:'eのs乗',label:'eのs乗。右へ行くほど急に増え、左でも0にはならない',f:[[Math.exp,BLUE]],pts:[[-4,Math.exp(-4),'0.02',4,-10],[0,1,'1',-4,-10,'end'],[1,Math.E,'2.72',-10,-4,'end'],[2,Math.E**2,'7.39',-10,4,'end']]}),
  rotfig:b=>plane(b,{label:'300度の矢印を150度回すと、90度の矢印になる',arc:[300,450],arms:[[300,'',BLUE],[90,'',BLACK]],notes:[[.66,.26,'150度回す'],[-.06,-.56,'はじめ'],[-.2,.62,'あと']]}),
  splitfig:b=>plane(b,{label:'10時の点は、横0.5と縦−0.87の矢印の和',more:(s,X,Y)=>{arrow(s,X(0),Y(0),X(.5),Y(0),ORANGE);arrow(s,X(.5),Y(0),X(.5),Y(P10[1]),ORANGE)},arms:[[300,'',BLUE]],notes:[[.25,.14,'横 0.5'],[.86,-.4,'縦 −0.87'],[-.12,-.6,'10時の点']]}),
  axisfig:b=>plane(b,{label:'横の矢印は150度、縦の矢印は240度へ回る',more:(s,X,Y)=>{line(s,X(0),Y(0),X(1),Y(0),BLUE,3,DASH);line(s,X(0),Y(0),X(0),Y(1),ORANGE,3,DASH)},arms:[[150,'',BLUE],[240,'',ORANGE]],notes:[[.56,.12,'横（前）'],[.3,.72,'縦（前）'],[-.55,-.12,'横（あと）'],[.1,-.62,'縦（あと）']]}),
  ansfig:b=>plane(b,{label:'横0、縦1の点は、3時の点',arms:[[90,'',BLACK]],notes:[[.4,.62,'(0, 1)']]}),
  cand12:b=>bars(b,Array.from({length:12},(_,c)=>{const v=Math.sin(rad(30*c));return Math.abs(v)<1e-9?0:Math.abs(Math.abs(v)-1)<1e-9?Math.round(v):v}),Array.from({length:12},(_,c)=>c),3,'12個の候補の点数。3時が1でいちばん高い',i=>[3,9].includes(i)),
  lossfig:b=>graph(b,{x:[0,1],y:[0,5],xt:[0,.5,1],xf:v=>v,yt:[0,2,4],xl:'正解の確率',yl:'誤差',label:'確率1で誤差0。確率が0に近いほど、誤差は大きい',f:[[p=>p>0?-Math.log(p):99,BLUE]],pts:[[.18,-Math.log(.18),'確率0.18なら 1.71'],[1,0,'確率1なら 0',-4,-24,'end']]}),
  decayfig:b=>graph(b,{x:[0,5000],y:[0,2],xt:[0,1000,3000,5000],xf:num,yt:[0,1,2],xl:'学習した回数',yl:'つまみの値',label:'2から始めて、1000回で0.74、だんだん0に近づく',f:[[n=>2*.999**n,BLUE]],pts:[[1000,2*.999**1000,(2*.999**1000).toFixed(2)+'（2の0.368倍）']]}),
  shadowfig:b=>{const[s,W]=sheet(b,200,'点(4,1)から矢印の線へ下ろすと、影の位置は3.2'),u=Math.min(36,(W-90)/5),X=x=>30+x*u,Y=y=>176-y*u;line(s,X(0),Y(0),X(4.6),Y(0),'var(--line)');line(s,X(0),Y(0),X(0),Y(4.4),'var(--line)');text(s,X(0)-10,Y(0)+14,'0');line(s,X(0),Y(0),X(3),Y(4),GRAY,1.5);line(s,X(0),Y(0),X(1.92),Y(2.56),ORANGE,5);arrow(s,X(0),Y(0),X(.6),Y(.8),BLACK);line(s,X(4),Y(1),X(1.92),Y(2.56),GRAY,1.5,DASH);
    el(s,'circle',{cx:X(4),cy:Y(1),r:6,fill:BLUE});el(s,'circle',{cx:X(1.92),cy:Y(2.56),r:6,fill:ORANGE});text(s,X(4)+10,Y(1)+5,'点 (4, 1)',{'text-anchor':'start'});text(s,X(1.92)+20,Y(2.56)-2,'影。ここまで3.2',{'text-anchor':'start'});text(s,X(.6)+14,Y(.8)+18,'長さ1の矢印',{'text-anchor':'start'})},
  wave1:b=>{const[s,W]=sheet(b,190,'4回転の輪だけの点数。17時が1、45時が0.998'),X=c=>6+(W-12)*(c+.5)/D.P,Y=v=>98-60*v;line(s,4,98,W-4,98);for(let c=0;c<D.P;c++){const v=Math.cos(2*Math.PI*4*(c-17)/D.P);el(s,'rect',{x:X(c)-.8,width:Math.max(1.6,W/220),y:Math.min(98,Y(v)),height:Math.max(.5,Math.abs(60*v)),fill:c===17?ORANGE:BLUE})}
    text(s,X(17),14,'正解 17時');text(s,X(17),32,'1');text(s,X(45),14,'45時');text(s,X(45),32,'0.998');text(s,4,184,'候補 0時',{'text-anchor':'start'});text(s,W-4,184,'112時',{'text-anchor':'end'})}
};
F.d113=stepper(['a113','b113'],(a,b)=>{dial($('#d113'),D.P,a,b);const t=a+b;$('#a113').setAttribute('aria-valuetext',a+'時');$('#b113').setAttribute('aria-valuetext',b+'時間');
  $('#o113').textContent=`${a}時の${b}時間後　${a} ＋ ${b} ＝ ${t}。`+(t>=D.P?`${D.P}以上なので、${D.P}を引いて `:'1周していないので、そのまま ')+`${t%D.P}時`});
function stepper(ids,draw){const q=ids.map(i=>$('#'+i));const go=()=>{for(const e of q){e.previousElementSibling.disabled=+e.value<=+e.min;e.nextElementSibling.disabled=+e.value>=+e.max}draw(...q.map(e=>+e.value))};
  for(const e of q){e.oninput=go;e.previousElementSibling.onclick=()=>{e.value=+e.value-1;go()};e.nextElementSibling.onclick=()=>{e.value=+e.value+1;go()}}return go}

// つまみ1個の学習
const T0=1,RATE=.05;let w=T0,n=0;
F.toy=()=>{valley('#toy',{h:260,label:`つまみ ${fx(w,3)}、誤差 ${fx(loss(w),3)}`,f:[[loss,GRAY],[v=>Math.abs(v-w)<.6?loss(w)+slope(w)*(v-w):-1,BLUE]],pts:[[w,loss(w),'']],more:(s,X,Y)=>text(s,X(3),Y(24),`傾き ${fx(slope(w),3)}`)});
  const done=loss(w)<1e-4;$('#toyout').textContent=`${n}回目　つまみ ${fx(w,3)}、答え ${fx(2*w,3)}、誤差 ${fx(loss(w),3)}`+(done?'。ほとんど0になりました。':'');$('#toygo').disabled=done};
$('#toygo').onclick=()=>{w-=RATE*slope(w);n++;F.toy()};$('#toyreset').onclick=()=>{w=T0;n=0;F.toy()};

// 見せた問題のマス目
const bits=Uint8Array.from(atob(D.seen),x=>x.charCodeAt(0)),seen=(a,b)=>{const i=a*D.P+b;return bits[i>>3]>>(7-i%8)&1};
let ga=100,gb=30;const tiles=document.createElement('canvas'),v=k=>getComputedStyle(document.documentElement).getPropertyValue(k),z=4;
function paint(){tiles.width=tiles.height=D.P*z;const g=tiles.getContext('2d'),on=v('--s1'),off=v('--line');for(let a=0;a<D.P;a++)for(let b=0;b<D.P;b++){g.fillStyle=seen(a,b)?on:off;g.fillRect(a*z,b*z,z-1,z-1)}}
function grid(){const c=$('#grid'),g=c.getContext('2d');if(c.width!==D.P*z)c.width=c.height=D.P*z;g.clearRect(0,0,c.width,c.width);g.drawImage(tiles,0,0);
  g.strokeStyle=v('--s2');g.lineWidth=4;g.strokeRect(ga*z-6,gb*z-6,15,15);$('#gridout').textContent=`${ga}時の${gb}時間後：${seen(ga,gb)?'見せた問題':'隠した問題'}`}
{const lim=v=>Math.max(0,Math.min(D.P-1,v)),c=$('#grid');c.onpointerdown=c.onpointermove=e=>{const r=c.getBoundingClientRect();ga=lim(Math.floor((e.clientX-r.left)/r.width*D.P));gb=lim(Math.floor((e.clientY-r.top)/r.height*D.P));grid()};
c.onkeydown=e=>{const d={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];if(d){e.preventDefault();ga=lim(ga+d[0]);gb=lim(gb+d[1]);grid()}}}

// 埋め込みの128個の数と、113個の候補の点数
{const m=Math.max(...D.e100.map(Math.abs));for(const q of D.e100){const i=document.createElement('i');i.style.cssText=`background:var(--${q>0?'s1':'s2'});opacity:${(.12+.88*Math.abs(q)/m).toFixed(2)}`;$('#cells').append(i)}}
F.score=b=>{const[s,W]=sheet(b,130,'113個の候補の点数。17時がいちばん高い'),lo=Math.min(...D.score),hi=Math.max(...D.score),best=D.score.indexOf(hi),u=(W-8)/D.P;
  D.score.forEach((q,i)=>{const h=2+72*(q-lo)/(hi-lo);el(s,'rect',{x:4+i*u,y:102-h,width:u*.7,height:h,fill:i===best?ORANGE:BLUE})});
  text(s,4+best*u,18,`${best}時がいちばん高い`,{'text-anchor':'start'});text(s,4,124,'0時',{'text-anchor':'start'});text(s,W-4,124,D.P-1+'時',{'text-anchor':'end'})};

// 折れ目を増やす。0.25きざみなどの点を結んだ折れ線
let nf=1;F.folds=b=>{const m=nf+1,seg=u=>{const h=2/m,i=Math.min(m-1,Math.floor((u+1)/h)),a=-1+i*h;return a*a+(2*a+h)*(u-a)};graph(b,{x:[-1,1],y:[0,1],xt:[-1,0,1],yt:[0,1],xl:'入れる数',yl:'出る数',label:`2乗の曲線と、折れ目${nf}個の折れ線`,f:[[u=>u*u,GRAY],[seg,BLUE]]});
  $('#foldout').textContent=`灰色が2乗の曲線、青が折れ線。いちばん離れた所のずれは ${(1/m/m).toFixed(3)}`};
const pick=(id,go)=>document.querySelectorAll(id+' button').forEach((b,i,all)=>b.onclick=()=>{all.forEach(x=>x.setAttribute('aria-pressed',x===b));go(i)});
pick('#fseg',i=>{nf=[1,3,7][i];F.folds($('#folds'))});

// 暗記と仕組みの考え方の図
F.figA=()=>{const box=(s,x,y,w,h,t,o={})=>{el(s,'rect',{x,y,width:w,height:h,rx:6,fill:'var(--card)',stroke:GRAY,...o});text(s,x+w/2,y+h/2+5,t)},S=(id,l)=>{$(id).textContent='';return el($(id),'svg',{viewBox:'0 0 260 220',role:'img','aria-label':l})},
  q=[['3と5','8'],['60と60','7'],['100と30','17'],['112と1','0']],hd=(s,t,u)=>{text(s,130,18,t,{style:INK+';font-weight:700'});text(s,130,212,u)},hot={stroke:BLUE,'stroke-width':2};
  const a=S('#figA','暗記は、問題ごとに別の用意をする'),b=S('#figB','仕組みは、1つの用意を全部の問題で使う');hd(a,'暗記','問題が増えるほど、用意も増える');hd(b,'仕組み','1つの用意を、全部の問題で使う');
  q.forEach(([x,r],i)=>{const y=32+i*42;line(a,76,y+15,216,y+15);box(a,2,y,74,30,x);box(a,96,y,78,30,`用意${i+1}`,hot);box(a,216,y,42,30,r);line(b,76,y+15,94,110);line(b,176,110,216,y+15);box(b,2,y,74,30,x);box(b,216,y,42,30,r)});box(b,94,80,82,60,'用意1つ',hot)};

// 正解率のグラフに、読む場所を直接書き込む
function growth(box,zone,o={}){const T=o.top||58,H=T+212,[s,W]=sheet(box,H,o.label),L=44,X=n=>L+(W-L-10)*n/o.to,Y=q=>T+166*(1-q);
  if(zone)el(s,'rect',{x:X(zone[0]),y:T,width:X(zone[1])-X(zone[0]),height:166,fill:'var(--line)',opacity:.6});
  for(const q of[0,.5,1]){line(s,L,Y(q),W-10,Y(q),'var(--line)',1);text(s,L-6,Y(q)+5,q*100+'%',{'text-anchor':'end'})}for(const n of o.xt)text(s,X(n),H-26,num(n));text(s,W-4,H-6,'学習した回数',{'text-anchor':'end'});
  for(const[q,c]of o.lines||[[C.train,BLUE],[C.test,ORANGE]])el(s,'polyline',{points:C.step.map((n,i)=>[n,q[i]]).filter(p=>p[0]<=o.to).map(p=>X(p[0])+','+Y(p[1])).join(' '),fill:'none',stroke:c,'stroke-width':2.5});
  for(const[n,q,t,dx,dy,an]of o.pts){const y=q[C.step.indexOf(n)];el(s,'circle',{cx:X(n),cy:Y(y),r:5,fill:q===C.test?ORANGE:BLUE});text(s,X(n)+dx,Y(y)+dy,t,{'text-anchor':an||'middle'})}
  for(const[n,q,t,an]of o.tags||[])text(s,X(n),Y(q),t,{'text-anchor':an||'middle'});
  if(o.head)text(s,(X(zone[0])+X(zone[1]))/2,20,o.head,{style:INK+';font-weight:700'})}
const at=(q,n)=>pct(q[C.step.indexOf(n)]),XT=[0,5000,10000];
F.g1=b=>growth(b,null,{to:10000,xt:XT,label:'5000回で、見せた問題は100%、隠した問題は低い',pts:[[5000,C.train,'見せた問題 100%',0,-12],[5000,C.test,'隠した問題 '+at(C.test,5000),-10,-12,'end']]});
F.g2=b=>growth(b,[0,200],{to:1000,xt:[0,200,1000],label:'200回で、見せた問題だけが100%になる',head:'① 暗記',pts:[[200,C.train,'200回で 100%',12,-12,'start'],[200,C.test,'隠した問題は '+at(C.test,200),12,-12,'start']]});
F.g3=b=>growth(b,[200,5000],{to:10000,xt:XT,label:'200回から5000回まで、隠した問題は低いまま',head:'② 長い停滞',pts:[[1000,C.test,at(C.test,1000),0,-12],[4000,C.test,at(C.test,4000),0,-12]]});

// 輪を重ねる
const ex=[0,30,100,17];let nw=1;
function waves(box,nw,title,first='候補 0時'){const K=D.ks,rh=58,top=22,H=top+3*rh+190,[s,W]=sheet(box,H,`輪${nw}つぶんの波を重ねた図。正解の17時がいちばん高い`),X=q=>4+(W-8)*q/(D.P-1),f=(k,x)=>Math.cos(2*Math.PI*k*(x-17)/D.P),sum=x=>K.slice(0,nw).reduce((t,k)=>t+f(k,x),0)/nw;
  el(s,'line',{x1:X(17),x2:X(17),y1:18,y2:top+3*rh+8,stroke:ORANGE,'stroke-width':2,'stroke-dasharray':'4 3'});text(s,X(17),14,'正解 17時');
  K.forEach((k,i)=>{const y=top+i*rh+38,on=i<nw,p=[];for(let x=0;x<=D.P-1;x+=.25)p.push(X(x)+','+(y-15*f(k,x)));el(s,'polyline',{points:p.join(' '),fill:'none',stroke:on?BLUE:GRAY,opacity:on?1:.6,'stroke-width':1.5});text(s,W-4,y-21,`${k}回転の輪`+(on?'':'（まだ重ねない）'),{'text-anchor':'end'})});
  let b=-1;for(let x=0;x<D.P;x++)if(x!==17&&(b<0||sum(x)>sum(b)+1e-9))b=x;
  const y0=top+3*rh+106,h=64;text(s,W-4,y0-h-14,title,{style:INK+HALO+';font-weight:700','text-anchor':'end'});line(s,4,y0,W-4,y0);
  for(let x=0;x<D.P;x++){const q=sum(x);el(s,'rect',{x:X(x)-Math.min(2,W/300),y:q>0?y0-h*q:y0,width:Math.min(4,W/150),height:Math.max(.5,h*Math.abs(q)),fill:x===17?ORANGE:BLUE})}
  text(s,4,H-4,first,{'text-anchor':'start'});text(s,W-4,H-4,D.P-1+'時',{'text-anchor':'end'});
  return[b,sum(b)]}
F.waves=box=>{const[b,q]=waves(box,nw,nw>1?`${nw}つを重ねた点数`:'輪1つの点数');
  $('#wout').textContent=`正解の17時は1点。2番目に高い候補は${q.toFixed(3)}点（${b}時など）。`+['ほとんど差がありません。','まぎらわしい山が減りました。','正解だけが、はっきり高く残りました。'][nw-1]}
pick('#wseg',i=>{nw=i+1;F.waves($('#waves'))});

// 輪を抜く
const cuts=[['そのまま',D.cut.whole,0],['輪だけ残して、ほかを全部消す',D.cut.only_ring,1],['輪を抜く（点が真ん中に集まる）',D.cut.no_ring,2]].map(([t,q,e])=>{
  const d=document.createElement('div'),p=document.createElement('p');p.textContent=t;d.append(p);$('#cut').append(d);const r=document.createElement('div');r.className='r';
  const cs=D.ks.map((k,i)=>{const c=document.createElement('canvas');c.setAttribute('role','img');c.setAttribute('aria-label',`${t}：${k}回転の輪の平面`);r.append(c);return c});d.append(r);
  const h=document.createElement('div');h.className='hb';h.style.gridTemplateColumns='1fr 3em';h.innerHTML=`<i class="${e===2?'o':''}" style="width:${q*100}%"></i><span>${pct(q)}</span>`;d.append(h);return[cs,e]});

// 描き直し
const xs=C.step;
function wide(){document.querySelectorAll('.eq,.calc,.pair').forEach(e=>{if(e.scrollWidth>e.clientWidth+1){e.tabIndex=0;e.setAttribute('role','region');e.setAttribute('aria-label','式。横に動かせます')}else for(const a of['tabindex','role','aria-label'])e.removeAttribute(a)})}
function wideTables(){document.querySelectorAll('.scroll').forEach(e=>e.toggleAttribute('data-wide',e.scrollWidth>e.clientWidth+1))}
// 上下に並べた式: 名前へ引く線を、文字の中央に合わせる（文字の幅は、開いてみないと決まらない）
function aim(){document.querySelectorAll('.pg').forEach(p=>{const mid=e=>{const r=e.getBoundingClientRect();return(r.left+r.right)/2},le=[...p.querySelectorAll('.le')],all=[...p.querySelectorAll('.up,.ul,.dn,.dl')];if(!p.clientWidth)return;
  for(const e of all)e.style.margin=e.style.minWidth='';
  const todo=all.map(e=>{const r=e.getBoundingClientRect(),up=e.className[0]==='u',col=e.style.gridColumn.split('/').map(Number),j=up?(col[1]?col[1]-3:col[0]-2)/2:(col[0]-3)/2;return[e,up,mid(le[j])-(up?r.right:r.left)]});
  for(const[e,up,d]of todo){if(up)e.style.marginRight=-d+'px';else e.style.marginLeft=d+'px';if(/up|dn/.test(e.className))e.style.minWidth=`calc(100% ${up?'+':'-'} ${d}px)`}})}
function drawAll(){paint();aim();wideTables();for(const id in F)F[id]($('#'+id));wide();grid();rings();ring($('#r1'),D.frames[D.frames.length-1][0],0,ex);cuts.forEach(([cs,e])=>cs.forEach((c,i)=>ring(c,D.cutE[e][i],i)));
  lines($('#cn'),xs,[{n:'忘れる力あり',c:BLUE,y:D.norm},{n:'忘れる力なし',c:'var(--s3)',y:D.norm0}],{max:80,tags:[{x:6000,y:67,t:'忘れる力なし'},{x:3400,y:42,t:'忘れる力あり'}]});
  lines($('#c1'),xs,[{n:'見せた問題',c:BLUE,y:C.train},{n:'隠した問題',c:ORANGE,y:C.test},{n:'忘れる力なし',c:'var(--s3)',y:C.nowd}],
    {zones:[{a:0,b:200,t:'①暗記'},{a:200,b:5000,t:'②長い停滞'},{a:5000,b:D.grok,t:'③急に解ける'},{a:D.grok,b:10000,t:'④満点のまま'}],tags:[{x:2500,y:.92,t:'見せた問題'},{x:2500,y:.16,t:'隠した問題'},{x:8600,y:.07,t:'忘れる力なし'}]});
  const marks=[{x:4000,t:'4,000回'},{x:D.grok,t:num(D.grok)+'回で99%'}];lines($('#u1'),xs,[{n:'正解率',c:ORANGE,y:C.test}],{marks});lines($('#u2'),xs,[{n:'輪の割合',c:BLUE,y:C.share}],{marks});sweep()}
// 上の帯に、いまのステップも出す
addEventListener('scroll',()=>{let n='';for(const h of document.querySelectorAll('h2,h3')){if(h.closest('details:not([open])')&&h.tagName==='H3')continue;if(h.getBoundingClientRect().top>=80)break;n=h.querySelector('.no')?.textContent||''}$('#now-step').textContent=n?'｜'+n:''},{passive:true});
