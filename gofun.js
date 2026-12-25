// 5分コースの図。how.js の部品と F を使う。本文の図とは別の箱に描き、どの図もここだけで意味が通るように名前を直接書く
const BOLD={style:INK+HALO+';font-weight:700'},LAST=D.frames.length-1;
Object.assign(F,{
  k1:b=>{b.innerHTML='<div class="two"><div></div><div></div></div>';const[p,q]=b.firstChild.children;for(const[x,t]of[[p,'1周12時間の時計'],[q,`1周${D.P}時間の時計`]]){const c=document.createElement('p');c.className='back';c.textContent=t;const d=document.createElement('div');x.append(d,c)}
    F.d12(p.firstChild);const d=q.firstChild;d.style.cssText=p.firstChild.style.cssText;dial(d,D.P,100,30);const s=d.firstChild;text(s,74,122,'100時',BOLD);text(s,140,102,'30時間');text(s,204,130,'17時',BOLD)},
  // つまみを1、2、3と回すと、答えの棒が6の線に届く
  k2:b=>{const rh=62,top=30,[s,W]=sheet(b,top+3*rh,'つまみを1、2、3と回すと、答えは2、4、6になり、正解の6とのずれは4、2、0と減る'),L=100,u=(W-L-8)/6,goal=L+6*u;
    line(s,goal,20,goal,top+3*rh-14,ORANGE,2,DASH);text(s,goal,14,'正解 6',{'text-anchor':'end'});
    [1,2,3].forEach((w,i)=>{const y=top+i*rh+20,t=(w-2)*.8,end=L+2*w*u;el(s,'circle',{cx:74,cy:y,r:18,fill:'none',stroke:BLUE,'stroke-width':3});line(s,74+11*Math.sin(t),y-11*Math.cos(t),74+18*Math.sin(t),y-18*Math.cos(t),BLUE,4);text(s,74,y+6,w,BOLD);text(s,20,y+5,i?'':'つまみ',{'text-anchor':'middle'});
      if(i)text(s,20,y-26,'回す ↓');el(s,'rect',{x:L,y:y-14,width:2*w*u,height:28,rx:4,fill:'none',stroke:BLUE,'stroke-width':2});text(s,L+w*u,y+5,'答え '+2*w);
      if(w<3)text(s,(end+goal)/2,y+5,'ずれ '+(6-2*w));else text(s,L+3*u,y+30,'ずれなし')})},
  k3:c=>{if(c.width!==tiles.width)c.width=c.height=tiles.width;const g=c.getContext('2d');g.clearRect(0,0,c.width,c.width);g.drawImage(tiles,0,0)},
  k5:b=>growth(b,[5000,7200],{to:10000,xt:XT,label:'見せた問題は200回で100%。隠した問題は5000回で17%、そこから急に上がって7200回で100%',head:'急に解けた',
    pts:[[200,C.train,'200回で丸暗記',0,-12],[5000,C.test,'まだ '+at(C.test,5000),-8,-12,'end'],[7200,C.test,'全問正解',4,24,'start']],tags:[[2600,.88,'見せた問題'],[8600,.55,'隠した問題']]}),
  k6:()=>document.querySelectorAll('.duo canvas').forEach((c,i)=>ring(c,D.frames[i?LAST:0][0],0)),
  k7:b=>{b.style.cssText='max-width:300px;margin:0 auto';dial(b,12,10,5);const s=b.firstChild;text(s,76,130,'10時',BOLD);text(s,76,148,'300°');text(s,140,102,'＋150°');text(s,198,162,'3時',BOLD);text(s,198,180,'90°');
    const p=document.createElement('p');p.className='sum';p.innerHTML='<span>300° ＋ 150° ＝ 450°</span><span>450° − 360° ＝ 90°</span>';b.append(p)},
  k8:b=>{waves(b,3,'3つを重ねると','0時')},
  k9:b=>{b.textContent='';for(const[t,q,e]of[['そのまま',D.cut.whole,0],['輪を消す',D.cut.no_ring,2],['輪だけ残す',D.cut.only_ring,1]]){const r=document.createElement('div');r.className='trial';r.innerHTML=`<canvas aria-hidden="true"></canvas><div><p>${t}</p><div class="hb"><i class="o" style="width:${q*100}%"></i><span>${pct(q)}</span></div></div>`;b.append(r);ring(r.firstChild,D.cutE[e][0],0)}},
  k10:b=>growth(b,null,{top:20,to:10000,xt:XT,lines:[[C.share,BLUE],[C.test,ORANGE]],label:'4000回で、正解率は9.6%、輪の割合は22%。正解率が急に上がる前から、輪の割合は増えている',
    pts:[[4000,C.share,'4,000回で '+at(C.share,4000),8,-12,'end'],[4000,C.test,at(C.test,4000),0,18]],tags:[[5500,.72,'正解率','end'],[8900,.58,'輪の割合']]}),
});
