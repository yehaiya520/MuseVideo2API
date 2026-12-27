// Original canvas illustration for the empty preview.
(()=>{
 const c=document.getElementById('mvArt'),g=c.getContext('2d');
 let seed=952;const rand=()=>((seed=seed*16807%2147483647)/2147483647);
 function fill(x,y,w,h,color){g.fillStyle=color;g.fillRect(x,y,w,h)}
 function grad(y,end,colors){let f=g.createLinearGradient(0,y,0,end);colors.forEach((v,i)=>f.addColorStop(i/(colors.length-1),v));return f}
 function path(d,color){g.fillStyle=color;g.fill(new Path2D(d))}
 function circle(x,y,r,color){g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fillStyle=color;g.fill()}
 fill(0,0,1600,900,grad(0,570,['#343361','#786aa9','#d798be','#ffb69a','#ffddae']));
 let glow=g.createRadialGradient(1030,354,70,1030,354,470);
 glow.addColorStop(0,'#ffcf90bd');glow.addColorStop(1,'#ffaf8000');circle(1030,354,470,glow);
 for(let i=0;i<230;i++)circle(rand()*1600,rand()*250,rand()*1.6,'#fff8');
 circle(1030,354,117,grad(240,465,['#fffadd','#ffdbab']));
 for(let i=0;i<80;i++){let x=rand()*1800-100,y=115+rand()*330,w=20+rand()*350;path('M'+x+' '+y+'q'+w/2+' -'+rand()*14+' '+w+' -3z','#ffdfce30')}
 function ridge(points,hue,rough,trees){
  let p=new Path2D();p.moveTo(0,600);
  function edge(a,b,y,z,v){
   if(b-a<=2){p.lineTo(b,z);if(trees&&rand()<.6){let h=rand()*trees;p.lineTo(b+2,z-h);p.lineTo(b+5,z+3)}return}
   let x=(a+b)/2,m=(y+z)/2+(rand()-.5)*v;
   edge(a,x,y,m,v*.58);edge(x,b,m,z,v*.58)
  }
  points.slice(1).forEach(([x,y],i)=>edge(points[i][0],x,points[i][1],y,rough));
  p.lineTo(1600,600);p.closePath();g.fillStyle=hue;g.fill(p);
 }
 ridge([[0,200],[420,343],[530,296],[840,471],[914,432],[1030,474],[1330,334],[1600,221]],grad(300,535,['#987caa','#f5b6aa']),90);
 ridge([[0,255],[310,351],[380,342],[775,513],[930,488],[1070,521],[1300,390],[1390,364],[1600,210]],grad(307,546,['#76699c','#df9eac']),53);
 ridge([[0,320],[341,414],[647,512],[809,541],[1110,540],[1370,436],[1600,302]],grad(350,560,['#514b83','#be88a5']),42,8);
 ridge([[0,276],[204,405],[452,475],[744,566],[1110,555],[1450,453],[1600,361]],grad(340,565,['#34355f','#926d97']),40,17);
 ridge([[0,400],[280,502],[593,570],[1024,573],[1290,561],[1600,454]],grad(405,580,['#1a203e','#5f547c']),30,24);
 for(let i=0;i<325;i++){let dx=rand()*i*.13;g.drawImage(c,0,574-i*.86,1600,1,dx*-1,575+i,1600+dx*2,1)}
 fill(0,575,1600,325,grad(575,900,['#e89fa645','#262347e3']));
 for(let i=0;i<2300;i++){let y=rand()*325;fill(rand()*1600,575+y,rand()*80,.4+rand()*2,rand()<.5?'#ffdaca38':'#3025553a')}
 for(let i=0;i<480;i++){let y=rand()*250;fill(1030+(rand()+rand()-1)*(40+y*.8),575+y,rand()*38+2,rand()*3,'#ffdda998')}
 path('M0 501L85 538 220 562 400 582 0 581Z M1600 493L1450 555 1270 579 1600 577Z','#212240');
 for(let [x,y,s] of [[689,292,1],[754,258,.68],[637,254,.48],[798,304,.44],[580,304,.31]]){g.save();g.translate(x,y);g.scale(s,s);path('M-29 -8Q-11 -9 0 3Q15 -13 34 -14Q13 -8 0 9Q-10 -3 -29 -8','#39355a');g.restore()}
 g.translate(960,677);
 path('M-119 -21Q-7 -3 115 -21L80 0H-79Z','#17182f');
 path('M-4 -12L0 -169L7 -12Z','#17182f');
 path('M6 -164Q90 -99 75 -33L7 -21Z',grad(-160,-20,['#fcab6e','#ce4336']));
 path('M-6 -139L-11 -29L-71 -37Z','#ffcc93');
 path('M-86 -18L-64 -39H-30L-17 -15Z','#24223c');
 for(let i=0;i<60;i++)fill(rand()*160-90,rand()*45,rand()*48,rand()*3,'#17182f8a');
 g.resetTransform();
 let px=g.getImageData(0,0,1600,900);
 for(let i=0;i<px.data.length;i+=4){let n=(rand()-.5)*13;for(let j=0;j<3;j++)px.data[i+j]+=n}
 g.putImageData(px,0,0);
})();
