/* "You are here" markers: the styles a person can pick for their own GPS position, drawn on a 2D canvas.
 * No DOM, no park data: the caller passes a CanvasRenderingContext2D, the screen spot, the facing direction on screen
 * and a ring(rpx) callback that traces a ground circle of about rpx screen pixels (an ellipse when the map is tilted).
 * Same code for the map, the picker tiles in Layers and the mobile apps. Never red: red is the person's route.
 * Animations take t (seconds); the caller holds t still when the map is idle or reduced motion is on.
 * Unit tests: tests/test_markers.mjs. Inlined into the app by build.py.
 */
const PARKMARK = (() => {
const TAU = Math.PI * 2;
function disc(ctx, x, y, r, fill) { ctx.fillStyle = fill; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill(); }
// a soft cone of light toward where the person faces
function beam(o, col, len, a0) { const { ctx, x, y, dir: d } = o; if (!d) return; const ang = Math.atan2(d[1], d[0]), w = 0.42;
  const gr = ctx.createRadialGradient(x, y, 4, x, y, len); gr.addColorStop(0, `rgba(${col},${a0})`); gr.addColorStop(1, `rgba(${col},0)`);
  ctx.fillStyle = gr; ctx.beginPath(); ctx.moveTo(x, y); ctx.arc(x, y, len, ang - w, ang + w); ctx.closePath(); ctx.fill(); }
// a pool of light on the ground (night)
function pool(o, col, rpx, a) { const { ctx, x, y } = o; ctx.save(); ctx.globalCompositeOperation = 'lighter'; o.ring(rpx);
  const gr = ctx.createRadialGradient(x, y, 0, x, y, rpx); gr.addColorStop(0, `rgba(${col},${a})`); gr.addColorStop(1, `rgba(${col},0)`);
  ctx.fillStyle = gr; ctx.fill(); ctx.restore(); }

// Glass halo: the familiar dot, made glossy blue-violet with a breathing ring and a light beam for heading
function halo(o,t,N){const {ctx,x,y}=o;
  if(N){pool(o,'110,130,255',46,.45)}
  beam(o,N?'140,160,255':'79,124,255',58,N?.8:.6);
  const b=0.5+0.5*Math.sin(t*TAU/2.2);ctx.strokeStyle=`rgba(${N?'160,175,255':'79,124,255'},${0.25+0.35*(1-b)})`;ctx.lineWidth=2;ctx.beginPath();ctx.arc(x,y,14+b*6,0,TAU);ctx.stroke();
  ctx.save();ctx.shadowColor=N?'rgba(120,140,255,.9)':'rgba(0,0,0,.3)';ctx.shadowBlur=N?16:6;ctx.shadowOffsetY=N?0:2;disc(ctx,x,y,11,'#fff');ctx.restore();
  const gr=ctx.createLinearGradient(x-8,y-8,x+8,y+8);gr.addColorStop(0,'#5fa2ff');gr.addColorStop(1,'#7a5cff');disc(ctx,x,y,8,gr);
  ctx.fillStyle='rgba(255,255,255,.55)';ctx.beginPath();ctx.ellipse(x-2.6,y-3,3.2,1.8,-0.6,0,TAU);ctx.fill()}

// Comet: a bright core with a sparkling tail that streams behind the way you walk
function comet(o,t,N){const {ctx,x,y}=o;const d=o.dir||[0.6,-0.8];const bx=-d[0],by=-d[1],px=-by,py=bx;
  ctx.save();if(N)ctx.globalCompositeOperation='lighter';
  const n=16,L=54;for(let i=n;i>=1;i--){const f=i/n,w=Math.sin(t*3+i*0.7)*2.2*f;const cx=x+bx*L*f+px*w,cy=y+by*L*f+py*w;
    const r=7*(1-f)+1.2;const c0=[52,224,255],c1=[138,92,255];const c=c0.map((v,j)=>Math.round(v+(c1[j]-v)*f));ctx.fillStyle=`rgba(${c},${(N?.75:.6)*(1-f)+.08})`;ctx.beginPath();ctx.arc(cx,cy,r,0,TAU);ctx.fill()}
  for(let j=0;j<6;j++){const u=((t*0.9+j/6)%1);const cx=x+bx*L*u+px*Math.sin(j*2.1+t)*7,cy=y+by*L*u+py*Math.sin(j*2.1+t)*7;const a=(1-u)*(0.5+0.5*Math.sin(t*9+j));ctx.fillStyle=`rgba(255,255,255,${a})`;ctx.beginPath();ctx.arc(cx,cy,1.4,0,TAU);ctx.fill()}
  const gl=ctx.createRadialGradient(x,y,0,x,y,N?26:18);gl.addColorStop(0,'rgba(120,235,255,.9)');gl.addColorStop(1,'rgba(52,224,255,0)');ctx.fillStyle=gl;ctx.beginPath();ctx.arc(x,y,N?26:18,0,TAU);ctx.fill();ctx.restore();
  ctx.save();ctx.shadowColor=N?'rgba(80,230,255,1)':'rgba(0,60,120,.35)';ctx.shadowBlur=N?14:5;disc(ctx,x,y,8,'#fff');ctx.restore();const cg=ctx.createRadialGradient(x-1.5,y-1.5,0.5,x,y,5.4);cg.addColorStop(0,'#e9fbff');cg.addColorStop(1,'#22c6f0');disc(ctx,x,y,5.4,cg)}

// Balloon: a little yellow balloon floating above your spot on a string, bobbing gently; it glows like a lantern at night
function balloon(o,t,N){const {ctx,x,y}=o;const bob=Math.sin(t*1.7)*3,sw=Math.sin(t*1.1)*3;const bx=x+sw,by=y-38+bob;
  if(N){pool(o,'255,200,90',44,.4)}
  beam(o,N?'255,210,110':'255,180,40',52,N?.55:.5);
  const sh=1-(bob+3)/12;ctx.fillStyle=`rgba(0,0,0,${0.18+0.1*sh})`;ctx.beginPath();ctx.ellipse(x,y,7+3*sh,2.8+1.2*sh,0,0,TAU);ctx.fill();
  disc(ctx,x,y,3.4,'#fff');disc(ctx,x,y,2,N?'#5b6fae':'#1e2a4a');
  ctx.strokeStyle=N?'rgba(230,235,255,.8)':'rgba(40,50,70,.75)';ctx.lineWidth=1.2;ctx.beginPath();ctx.moveTo(x,y);ctx.quadraticCurveTo(x-6+sw*0.3,(y+by)/2+4,bx,by+14);ctx.stroke();
  ctx.save();if(N){ctx.globalCompositeOperation='lighter';const gl=ctx.createRadialGradient(bx,by,4,bx,by,34);gl.addColorStop(0,'rgba(255,205,90,.75)');gl.addColorStop(1,'rgba(255,190,60,0)');ctx.fillStyle=gl;ctx.beginPath();ctx.arc(bx,by,34,0,TAU);ctx.fill()}ctx.restore();
  ctx.save();ctx.shadowColor=N?'rgba(255,200,80,.9)':'rgba(0,0,0,.25)';ctx.shadowBlur=N?14:6;ctx.shadowOffsetY=N?0:3;
  const gr=ctx.createRadialGradient(bx-4,by-5,1,bx,by,15);gr.addColorStop(0,N?'#fffbe6':'#fff3c4');gr.addColorStop(0.45,'#ffd45a');gr.addColorStop(1,N?'#ffb21e':'#e9a300');ctx.fillStyle=gr;ctx.beginPath();ctx.ellipse(bx,by,11.5,13.5,0,0,TAU);ctx.fill();ctx.restore();
  ctx.fillStyle=N?'#ffb21e':'#d99600';ctx.beginPath();ctx.moveTo(bx,by+12.5);ctx.lineTo(bx-2.6,by+16);ctx.lineTo(bx+2.6,by+16);ctx.closePath();ctx.fill();
  ctx.fillStyle='rgba(255,255,255,.7)';ctx.beginPath();ctx.ellipse(bx-4.5,by-5.5,2.6,4.4,0.5,0,TAU);ctx.fill()}

// Beacon: a sleek navigation arrow that points where you face, with sonar rings rippling out on the ground
function beacon(o,t,N){const {ctx,x,y}=o;
  ctx.save();if(N)ctx.globalCompositeOperation='lighter';for(let j=0;j<2;j++){const u=((t/2.4)+j/2)%1;o.ring(10+u*44);ctx.strokeStyle=`rgba(${N?'90,235,255':'20,190,225'},${(1-u)*(N?.8:.7)})`;ctx.lineWidth=2.2*(1-u)+0.6;ctx.stroke()}ctx.restore();
  if(N){pool(o,'60,200,255',36,.35)}
  const d=o.dir||[0,-1];const ang=Math.atan2(d[1],d[0])+Math.PI/2;ctx.save();ctx.translate(x,y);ctx.rotate(ang);
  ctx.shadowColor=N?'rgba(60,220,255,1)':'rgba(0,0,0,.35)';ctx.shadowBlur=N?16:6;ctx.shadowOffsetY=N?0:2;
  const sh=()=>{ctx.beginPath();ctx.moveTo(0,-16);ctx.lineTo(12,12);ctx.lineTo(0,5);ctx.lineTo(-12,12);ctx.closePath()};
  sh();ctx.fillStyle='#fff';ctx.lineJoin='round';ctx.lineWidth=5;ctx.strokeStyle='#fff';ctx.stroke();ctx.fill();ctx.shadowBlur=0;ctx.shadowColor='transparent';
  const gr=ctx.createLinearGradient(0,-16,0,12);gr.addColorStop(0,'#22d3ee');gr.addColorStop(1,'#6d6cff');sh();ctx.fillStyle=gr;ctx.fill();
  ctx.beginPath();ctx.moveTo(0,-16);ctx.lineTo(0,5);ctx.lineTo(-12,12);ctx.closePath();ctx.fillStyle='rgba(255,255,255,.22)';ctx.fill();ctx.restore()}

// Snowflake (winter season and winter holidays): a frosty six-point flake that turns slowly, snow drifting around it
function flake(o,t,N){const {ctx,x,y}=o;
  if(N){pool(o,'170,210,255',44,.4)}
  beam(o,N?'190,220,255':'120,170,255',54,N?.6:.5);
  for(let j=0;j<9;j++){const u=(t*0.35+j/9)%1,ax=x+Math.sin(j*2.7)*22+Math.sin(t*1.3+j)*3,ay=y-34+u*40;ctx.fillStyle=`rgba(255,255,255,${(N?.95:.9)*Math.sin(u*Math.PI)})`;ctx.beginPath();ctx.arc(ax,ay,1.2+(j%3)*0.5,0,TAU);ctx.fill()}
  ctx.save();ctx.shadowColor=N?'rgba(120,170,255,.9)':'rgba(30,60,120,.35)';ctx.shadowBlur=N?10:6;ctx.shadowOffsetY=N?0:2;
  const g=ctx.createRadialGradient(x-3,y-4,1,x,y,12);g.addColorStop(0,'#ffffff');g.addColorStop(1,N?'#5f8fe8':'#7fb0ff');disc(ctx,x,y,12,g);ctx.restore();
  ctx.save();ctx.translate(x,y);ctx.rotate(t*0.5);ctx.strokeStyle='#fff';ctx.lineCap='round';ctx.lineWidth=1.8;
  for(let i=0;i<6;i++){ctx.save();ctx.rotate(i*Math.PI/3);ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(0,-8.5);ctx.moveTo(0,-5);ctx.lineTo(-2.6,-7.4);ctx.moveTo(0,-5);ctx.lineTo(2.6,-7.4);ctx.stroke();ctx.restore()}
  ctx.restore();disc(ctx,x,y,1.8,'#fff')}

// Sparkler star (patriotic and civic holidays): a white star ringed in blue with gold sparks bursting from it
function star(o,t,N){const {ctx,x,y}=o;
  if(N){pool(o,'255,215,120',42,.35)}
  beam(o,N?'200,210,255':'60,100,220',54,N?.55:.5);
  ctx.save();if(N)ctx.globalCompositeOperation='lighter';for(let j=0;j<12;j++){const u=((t*0.8)+j*0.083)%1,a=j/12*TAU+Math.floor((t*0.8)+j*0.083)*0.9,r0=13+u*16;const X=x+Math.cos(a)*r0,Y=y+Math.sin(a)*r0;ctx.strokeStyle=`rgba(${j%2?'255,214,102':'255,255,255'},${(1-u)*(N?1:.9)})`;ctx.lineWidth=1.6;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(X,Y);ctx.lineTo(X-Math.cos(a)*4,Y-Math.sin(a)*4);ctx.stroke()}ctx.restore();
  ctx.save();ctx.shadowColor=N?'rgba(120,150,255,.9)':'rgba(0,0,0,.3)';ctx.shadowBlur=N?14:6;ctx.shadowOffsetY=N?0:2;const g=ctx.createLinearGradient(x-12,y-12,x+12,y+12);g.addColorStop(0,'#3d6bff');g.addColorStop(1,'#1f3fae');disc(ctx,x,y,12.5,g);ctx.restore();
  ctx.save();ctx.translate(x,y);ctx.rotate(Math.sin(t*1.2)*0.12);ctx.beginPath();for(let i=0;i<10;i++){const r=i%2?3.6:8.6,a=-Math.PI/2+i*Math.PI/5;ctx.lineTo(Math.cos(a)*r,Math.sin(a)*r)}ctx.closePath();ctx.fillStyle='#fff';ctx.fill();ctx.restore()}

// Maple leaf (autumn holidays such as Thanksgiving): an amber leaf that twirls a little over a soft glow
function leaf(o,t,N){const {ctx,x,y}=o;
  if(N){pool(o,'255,170,70',42,.38)}
  beam(o,N?'255,200,120':'230,140,30',54,N?.55:.5);
  ctx.save();ctx.shadowColor=N?'rgba(255,180,90,.9)':'rgba(0,0,0,.3)';ctx.shadowBlur=N?14:6;ctx.shadowOffsetY=N?0:2;disc(ctx,x,y,12.5,'#fff');ctx.restore();
  ctx.save();ctx.translate(x,y+0.5);ctx.rotate(Math.sin(t*1.4)*0.25);ctx.scale(1+0.06*Math.sin(t*2.8),1);
  const pts=[[0,-9],[2,-5],[5.5,-7],[4.6,-2.6],[8.6,-2.2],[6,1.2],[7.2,3.6],[2.6,3.2],[1,5.4],[0,4.6],[-1,5.4],[-2.6,3.2],[-7.2,3.6],[-6,1.2],[-8.6,-2.2],[-4.6,-2.6],[-5.5,-7],[-2,-5]];
  ctx.beginPath();pts.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.closePath();const g=ctx.createLinearGradient(0,-9,0,6);g.addColorStop(0,'#ffb52e');g.addColorStop(1,'#e8771a');ctx.fillStyle=g;ctx.fill();
  ctx.strokeStyle='rgba(255,240,210,.85)';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(0,7.5);ctx.lineTo(0,-6);ctx.moveTo(0,0);ctx.lineTo(4.5,-3);ctx.moveTo(0,0);ctx.lineTo(-4.5,-3);ctx.stroke();ctx.restore()}

// Pumpkin lantern (Halloween): a round pumpkin with a friendly carved face that flickers like candlelight
function pumpkin(o,t,N){const {ctx,x,y}=o;const fl=0.75+0.25*Math.sin(t*11)*Math.sin(t*4.3);
  if(N){pool(o,'255,160,40',46,.45*fl)}
  beam(o,N?'255,190,90':'230,130,20',54,N?.55:.5);
  ctx.fillStyle='rgba(0,0,0,.25)';ctx.beginPath();ctx.ellipse(x,y+3,10,3.6,0,0,TAU);ctx.fill();
  const py=y-6;ctx.save();ctx.shadowColor=N?`rgba(255,150,40,${fl})`:'rgba(0,0,0,.3)';ctx.shadowBlur=N?18:6;ctx.shadowOffsetY=N?0:2;
  const g=ctx.createRadialGradient(x-4,py-4,1,x,py,14);g.addColorStop(0,'#ffc266');g.addColorStop(1,'#f07d14');ctx.fillStyle=g;
  ctx.beginPath();ctx.ellipse(x-5,py,7.5,9.5,0,0,TAU);ctx.ellipse(x+5,py,7.5,9.5,0,0,TAU);ctx.fill();ctx.beginPath();ctx.ellipse(x,py,8,10,0,0,TAU);ctx.fill();ctx.restore();
  ctx.strokeStyle='rgba(180,80,0,.35)';ctx.lineWidth=1;ctx.beginPath();ctx.ellipse(x,py,4,9.6,0,0,TAU);ctx.stroke();
  ctx.fillStyle='#6b8f3a';ctx.beginPath();ctx.roundRect?ctx.roundRect(x-1.4,py-13,2.8,4.5,1):ctx.rect(x-1.4,py-13,2.8,4.5);ctx.fill();
  const face=N?`rgba(255,${200+40*fl|0},120,1)`:'#5a2a00';ctx.fillStyle=face;
  ctx.beginPath();ctx.moveTo(x-6,py-1.5);ctx.lineTo(x-3,py-5);ctx.lineTo(x-1.4,py-1.5);ctx.closePath();ctx.moveTo(x+6,py-1.5);ctx.lineTo(x+3,py-5);ctx.lineTo(x+1.4,py-1.5);ctx.closePath();ctx.fill();
  ctx.beginPath();ctx.moveTo(x-6,py+2);ctx.quadraticCurveTo(x,py+8,x+6,py+2);ctx.quadraticCurveTo(x,py+5,x-6,py+2);ctx.fill()}

// Lucky clover: four bright leaves on a white badge that sway a little
function clover(o,t,N){const {ctx,x,y}=o;
  if(N)pool(o,'120,240,150',42,.35);
  beam(o,N?'150,255,180':'40,190,90',54,N?.5:.45);
  ctx.save();ctx.shadowColor=N?'rgba(120,240,150,.85)':'rgba(0,0,0,.3)';ctx.shadowBlur=N?12:6;ctx.shadowOffsetY=N?0:2;disc(ctx,x,y,12.5,'#fff');ctx.restore();
  ctx.save();ctx.translate(x,y);ctx.rotate(Math.sin(t*1.3)*0.22);
  const g=ctx.createLinearGradient(-8,-8,8,8);g.addColorStop(0,'#8ef05a');g.addColorStop(1,'#22c55e');ctx.fillStyle=g;
  for(let i=0;i<4;i++){ctx.save();ctx.rotate(Math.PI/4+i*Math.PI/2);ctx.beginPath();ctx.moveTo(0,0);ctx.bezierCurveTo(-5.6,-2.2,-5.4,-8.6,-1.6,-8.6);ctx.quadraticCurveTo(0,-8.6,0,-6.6);ctx.quadraticCurveTo(0,-8.6,1.6,-8.6);ctx.bezierCurveTo(5.4,-8.6,5.6,-2.2,0,0);ctx.fill();ctx.restore()}
  ctx.strokeStyle='#22c55e';ctx.lineWidth=1.6;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(0,0);ctx.quadraticCurveTo(2,4,1,8);ctx.stroke();
  ctx.fillStyle='rgba(255,255,255,.45)';ctx.beginPath();ctx.ellipse(-3.6,-3.6,1.6,1,-0.8,0,TAU);ctx.fill();ctx.restore()}

// Jellyfish: a see-through glowing bell that drifts above your spot, its tentacles waving
function jelly(o,t,N){const {ctx,x,y}=o;const bob=Math.sin(t*1.5)*2.5,pulse=1+0.07*Math.sin(t*3),bx=x,by=y-22+bob;
  if(N)pool(o,'140,120,255',44,.4);
  beam(o,N?'170,150,255':'110,90,240',52,N?.5:.45);
  ctx.fillStyle='rgba(0,0,0,.18)';ctx.beginPath();ctx.ellipse(x,y,8,3,0,0,TAU);ctx.fill();
  ctx.lineCap='round';for(let i=0;i<5;i++){const ox=(i-2)*3.2;ctx.strokeStyle=N?'rgba(200,190,255,.85)':'rgba(130,110,240,.75)';ctx.lineWidth=1.6;ctx.beginPath();ctx.moveTo(bx+ox,by+2);
    for(let j=1;j<=4;j++){ctx.lineTo(bx+ox+Math.sin(t*3+i+j*0.9)*2*(j/4),by+2+j*4.2)}ctx.stroke()}
  ctx.save();if(N){ctx.shadowColor='rgba(170,150,255,1)';ctx.shadowBlur=16}else{ctx.shadowColor='rgba(40,20,120,.3)';ctx.shadowBlur=6;ctx.shadowOffsetY=2}
  const g=ctx.createRadialGradient(bx-3,by-6,1,bx,by-2,13);g.addColorStop(0,'rgba(255,255,255,.95)');g.addColorStop(0.5,N?'rgba(180,165,255,.9)':'rgba(160,140,255,.92)');g.addColorStop(1,N?'rgba(110,90,255,.85)':'rgba(100,80,240,.9)');ctx.fillStyle=g;
  ctx.beginPath();ctx.moveTo(bx-12*pulse,by+2);ctx.bezierCurveTo(bx-12*pulse,by-14,bx+12*pulse,by-14,bx+12*pulse,by+2);
  for(let i=0;i<4;i++){const x0=bx+12*pulse-(i+0.5)*6*pulse;ctx.quadraticCurveTo(x0,by+5,x0-3*pulse,by+2)}ctx.closePath();ctx.fill();ctx.restore();
  ctx.fillStyle='rgba(255,255,255,.6)';ctx.beginPath();ctx.ellipse(bx-4,by-6,2.4,3.6,0.5,0,TAU);ctx.fill();
  disc(ctx,x,y,3,'#fff');disc(ctx,x,y,1.8,N?'#8f7dff':'#5b45e0')}

// Snail: a cheerful snail with a swirly shell, inching along the way you walk
function snail(o,t,N){const {ctx,x,y}=o;const d=o.dir||[1,0];const f=d[0]<-0.05?-1:1,st=1+0.05*Math.sin(t*2.2);
  if(N)pool(o,'255,200,120',40,.35);
  beam(o,N?'255,220,150':'230,150,40',52,N?.5:.45);
  ctx.fillStyle='rgba(0,0,0,.22)';ctx.beginPath();ctx.ellipse(x,y+2,14,3.6,0,0,TAU);ctx.fill();
  ctx.save();ctx.translate(x,y);ctx.scale(f,1);
  ctx.save();if(N){ctx.shadowColor='rgba(255,210,140,.9)';ctx.shadowBlur=12}
  const bg=ctx.createLinearGradient(0,-6,0,2);bg.addColorStop(0,N?'#e6ecff':'#dfe6f5');bg.addColorStop(1,N?'#b8c4e8':'#a9b6d6');ctx.fillStyle=bg;
  ctx.beginPath();ctx.moveTo(-13*st,1.5);ctx.quadraticCurveTo(-4,-2,6*st,-1);ctx.quadraticCurveTo(10*st,-9,13*st,-6);ctx.quadraticCurveTo(14.5*st,0,11*st,1.8);ctx.closePath();ctx.fill();ctx.restore();
  ctx.strokeStyle=N?'#d7defa':'#8b98bd';ctx.lineWidth=1.2;ctx.lineCap='round';const ex=11*st;
  ctx.beginPath();ctx.moveTo(ex,-6);ctx.lineTo(ex+1.5,-12+Math.sin(t*2)*0.8);ctx.moveTo(ex-2,-6);ctx.lineTo(ex-2.4,-11.5);ctx.stroke();
  disc(ctx,ex+1.5,-12.4+Math.sin(t*2)*0.8,1.5,N?'#fff':'#1e2a4a');disc(ctx,ex-2.4,-11.8,1.3,N?'#fff':'#1e2a4a');
  ctx.save();ctx.shadowColor=N?'rgba(255,190,90,.9)':'rgba(0,0,0,.3)';ctx.shadowBlur=N?12:5;ctx.shadowOffsetY=N?0:2;
  const sg=ctx.createRadialGradient(-3,-11,1,-2,-8,11);sg.addColorStop(0,'#ffe08a');sg.addColorStop(1,'#f59e0b');disc(ctx,-2,-8,9.5,sg);ctx.restore();
  ctx.strokeStyle='rgba(255,255,255,.9)';ctx.lineWidth=1.6;ctx.beginPath();for(let a=0;a<4.4*Math.PI;a+=0.25){const r=0.7+a*0.55;const X=-2+Math.cos(a+t*0.3)*r,Y=-8+Math.sin(a+t*0.3)*r;a?ctx.lineTo(X,Y):ctx.moveTo(X,Y)}ctx.stroke();
  ctx.restore()}

// Snowman: three snowballs with a blue scarf and a carrot nose, rocking gently
function snowman(o,t,N){const {ctx,x,y}=o;const r=Math.sin(t*1.6)*0.08;
  if(N)pool(o,'170,210,255',44,.4);
  beam(o,N?'190,220,255':'120,170,255',54,N?.55:.5);
  for(let j=0;j<6;j++){const u=(t*0.3+j/6)%1;disc(ctx,x+Math.sin(j*2.3)*20+Math.sin(t+j)*2,y-38+u*42,1.3,`rgba(255,255,255,${Math.sin(u*Math.PI)*(N?.95:.85)})`)}
  ctx.fillStyle='rgba(0,0,0,.2)';ctx.beginPath();ctx.ellipse(x,y+1,10,3.4,0,0,TAU);ctx.fill();
  ctx.save();ctx.translate(x,y);ctx.rotate(r);
  ctx.save();ctx.shadowColor=N?'rgba(160,200,255,.9)':'rgba(30,50,100,.35)';ctx.shadowBlur=N?12:5;ctx.shadowOffsetY=N?0:2;
  const sb=(cy,rr)=>{const g=ctx.createRadialGradient(-rr*0.35,cy-rr*0.4,1,0,cy,rr);g.addColorStop(0,'#ffffff');g.addColorStop(1,N?'#b9cdf5':'#c9d6ef');disc(ctx,0,cy,rr,g)};
  sb(-7,8.5);sb(-19,6.6);sb(-29,5);ctx.restore();
  ctx.fillStyle='#2f6bff';ctx.beginPath();ctx.roundRect?ctx.roundRect(-6.4,-25.8,12.8,3.2,1.6):ctx.rect(-6.4,-25.8,12.8,3.2);ctx.fill();ctx.fillRect(2.4,-24,3,7);
  ctx.fillStyle='#ff9f1c';ctx.beginPath();ctx.moveTo(0,-29.5);ctx.lineTo(6.5,-28.4);ctx.lineTo(0,-27.6);ctx.closePath();ctx.fill();
  disc(ctx,-1.9,-31,0.95,'#1e2a4a');disc(ctx,1.9,-31,0.95,'#1e2a4a');disc(ctx,0,-19,0.95,'#1e2a4a');disc(ctx,0,-15.5,0.95,'#1e2a4a');
  ctx.restore()}

// Sleigh: a little gold-trimmed blue sleigh full of presents that glides above you with a trail of stars
function sleigh(o,t,N){const {ctx,x,y}=o;const d=o.dir||[1,0];const f=d[0]<-0.05?-1:1;const bob=Math.sin(t*1.8)*2.4,sy=y-20+bob;
  if(N)pool(o,'255,215,120',44,.38);
  beam(o,N?'255,225,150':'60,100,220',54,N?.5:.45);
  ctx.fillStyle='rgba(0,0,0,.18)';ctx.beginPath();ctx.ellipse(x,y,12,3.2,0,0,TAU);ctx.fill();disc(ctx,x,y,3,'#fff');disc(ctx,x,y,1.8,N?'#5b6fae':'#1e2a4a');
  ctx.save();ctx.translate(x,sy);ctx.scale(f,1);
  ctx.save();if(N)ctx.globalCompositeOperation='lighter';for(let j=0;j<7;j++){const u=(t*0.7+j/7)%1;const X=-14-u*26,Y=4+Math.sin(u*6+j)*3+u*6;ctx.fillStyle=`rgba(255,${210+j*5},120,${(1-u)*(N?1:.85)})`;star5(ctx,X,Y,1.2+(1-u)*1.6)}ctx.restore();
  ctx.fillStyle='#22d3ee';ctx.fillRect(-4,-12,6,5);ctx.fillStyle='#ffc940';ctx.fillRect(2,-14,5.5,7);ctx.fillStyle='#8ef05a';ctx.fillRect(-9,-10,5,3.5);
  ctx.fillStyle='rgba(255,255,255,.85)';ctx.fillRect(-1.4,-12,1,5);ctx.fillRect(4.3,-14,1,7);
  ctx.save();ctx.shadowColor=N?'rgba(120,150,255,.9)':'rgba(0,0,0,.3)';ctx.shadowBlur=N?12:5;ctx.shadowOffsetY=N?0:2;
  const g=ctx.createLinearGradient(0,-9,0,4);g.addColorStop(0,'#4f7cff');g.addColorStop(1,'#2a3fae');ctx.fillStyle=g;
  ctx.beginPath();ctx.moveTo(-13,-9);ctx.lineTo(8,-9);ctx.quadraticCurveTo(12,-9,12,-14);ctx.quadraticCurveTo(15.5,-12,13,-4);ctx.quadraticCurveTo(11,2,4,2);ctx.lineTo(-10,2);ctx.quadraticCurveTo(-14,2,-13,-9);ctx.closePath();ctx.fill();ctx.restore();
  ctx.strokeStyle='#ffc940';ctx.lineWidth=1.4;ctx.beginPath();ctx.moveTo(-12,-6.5);ctx.lineTo(9,-6.5);ctx.stroke();
  ctx.lineWidth=1.8;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(-8,2);ctx.lineTo(-8,5.5);ctx.moveTo(5,2);ctx.lineTo(5,5.5);ctx.moveTo(-14,5.5);ctx.lineTo(10,5.5);ctx.quadraticCurveTo(15,5.5,15,1.5);ctx.stroke();
  ctx.restore()}
function star5(ctx,x,y,r){ctx.beginPath();for(let i=0;i<10;i++){const rr=i%2?r*0.45:r,a=-Math.PI/2+i*Math.PI/5;ctx.lineTo(x+Math.cos(a)*rr,y+Math.sin(a)*rr)}ctx.closePath();ctx.fill()}

// Ghost: a friendly little ghost that floats and sways above your spot
function ghost(o,t,N){const {ctx,x,y}=o;const bob=Math.sin(t*1.7)*2.6,gx=x+Math.sin(t*1.1)*1.5,gy=y-20+bob;
  if(N)pool(o,'190,210,255',44,.4);
  beam(o,N?'200,215,255':'150,110,240',52,N?.5:.45);
  ctx.fillStyle=`rgba(0,0,0,${0.2-bob*0.015})`;ctx.beginPath();ctx.ellipse(x,y,8-bob*0.3,3,0,0,TAU);ctx.fill();
  ctx.save();if(N){ctx.shadowColor='rgba(190,210,255,1)';ctx.shadowBlur=18}else{ctx.shadowColor='rgba(40,30,90,.3)';ctx.shadowBlur=6;ctx.shadowOffsetY=2}
  const g=ctx.createRadialGradient(gx-3,gy-8,1,gx,gy-2,15);g.addColorStop(0,'#ffffff');g.addColorStop(1,N?'#cdd8ff':'#e3e3f3');ctx.fillStyle=g;
  ctx.beginPath();ctx.moveTo(gx-10,gy+9);ctx.lineTo(gx-10,gy-4);ctx.bezierCurveTo(gx-10,gy-18,gx+10,gy-18,gx+10,gy-4);ctx.lineTo(gx+10,gy+9);
  for(let i=0;i<4;i++){const x0=gx+10-(i+1)*5;ctx.quadraticCurveTo(x0+2.5,gy+9-3.2-Math.sin(t*4+i)*1.2,x0,gy+9)}ctx.closePath();ctx.fill();ctx.restore();
  ctx.fillStyle='#2a2350';ctx.beginPath();ctx.ellipse(gx-3.4,gy-4,1.6,2.3,0,0,TAU);ctx.ellipse(gx+3.4,gy-4,1.6,2.3,0,0,TAU);ctx.fill();
  ctx.beginPath();ctx.ellipse(gx,gy+1.5,1.6,1.9,0,0,TAU);ctx.fill();
  disc(ctx,gx-6,gy-1,1.6,'rgba(160,140,255,.35)');disc(ctx,gx+6,gy-1,1.6,'rgba(160,140,255,.35)')}

// id, name, colour of the accuracy ring, when it is seasonal: the pack season/holiday styles it stands for,
// and dy: how far its middle sits above the GPS spot (tall ones such as the balloon float higher), used to centre picker tiles and keep labels clear
const LIST = [
  { id: 'halo', name: 'Glass halo', draw: halo, acc: '91,124,255', k: 1.27, dy: 0 },
  { id: 'comet', name: 'Comet', draw: comet, acc: '52,200,255', k: 0.85, dy: 0 },
  { id: 'balloon', name: 'Balloon', draw: balloon, acc: '255,201,64', k: 0.81, dy: 24 },
  { id: 'beacon', name: 'Beacon', draw: beacon, acc: '34,211,238', k: 0.89, dy: 0 },
  { id: 'clover', name: 'Lucky clover', draw: clover, acc: '60,200,110', k: 1.14, dy: 0 },
  { id: 'jelly', name: 'Jellyfish', draw: jelly, acc: '140,120,255', k: 0.97, dy: 14 },
  { id: 'snail', name: 'Snail', draw: snail, acc: '245,158,11', k: 1.26, dy: 5 },
  { id: 'flake', name: 'Snowflake', draw: flake, acc: '127,176,255', k: 0.65, dy: 0, season: ['winter'] },
  { id: 'snowman', name: 'Snowman', draw: snowman, acc: '127,176,255', k: 0.82, dy: 15, season: ['winter'] },
  { id: 'sleigh', name: 'Sleigh', draw: sleigh, acc: '79,124,255', k: 0.75, dy: 12, season: ['winter'] },
  { id: 'star', name: 'Sparkler star', draw: star, acc: '61,107,255', k: 1.04, dy: 0, season: ['patriotic', 'civic'] },
  { id: 'leaf', name: 'Maple leaf', draw: leaf, acc: '240,150,40', k: 1.14, dy: 0, season: ['autumn'] },
  { id: 'pumpkin', name: 'Pumpkin lantern', draw: pumpkin, acc: '240,125,20', k: 1.19, dy: 5, season: ['halloween'] },
  { id: 'ghost', name: 'Ghost', draw: ghost, acc: '150,110,240', k: 1.31, dy: 14, season: ['halloween'] },
];
const BY = Object.fromEntries(LIST.map(m => [m.id, m]));
const DEFAULT = 'halo', SIZE = 1.3;
// k evens out the sizes: every marker's drawn body (no beam or glow) fills about the same 28 px box at scale 1
// (geometric mean of its width and height), so switching styles never makes you look bigger or smaller.
// Measured with tests/markersize.py; rerun it after changing a drawing.

// Which marker to show: the person's pick, or with Seasonal on, a marker for the active season or holiday
// (season = PLANSETUP.seasonFor result {id, style, holiday}). Christmas Eve/Day bring the sleigh, other winter days the snowman.
function pick(pref, season) {
  const own = BY[pref && pref.id] ? pref.id : DEFAULT;
  if (!pref || pref.seasonal === false || !season || !season.style) return own;
  if (BY[own].season && BY[own].season.includes(season.style)) return own;
  if (season.style === 'winter') return /christmas/i.test(season.id || '') ? 'sleigh' : 'snowman';
  const m = LIST.find(m => m.season && m.season.includes(season.style));
  return m ? m.id : own;
}

// Draw marker id at (x, y). o: {x, y, dir:[dx,dy]|null, ring(rpx), acc(): traces the GPS accuracy circle or null, t, night, scale}
function draw(ctx, id, o) {
  const m = BY[id] || BY[DEFAULT], N = !!o.night, t = o.t || 0, Z = (o.scale || 1) * SIZE * (m.k || 1);
  const q = { ctx, x: o.x, y: o.y, dir: o.dir || null, ring: o.ring || (r => { ctx.beginPath(); ctx.ellipse(o.x, o.y, r, r * 0.6, 0, 0, TAU); }) };
  ctx.save();
  if (o.acc) { o.acc(); ctx.fillStyle = `rgba(${m.acc},.12)`; ctx.fill(); ctx.strokeStyle = `rgba(${m.acc},.4)`; ctx.lineWidth = 1; ctx.stroke(); }
  ctx.translate(o.x, o.y); ctx.scale(Z, Z); ctx.translate(-o.x, -o.y);
  m.draw(q, t, N);
  ctx.restore();
}
// screen box [x0, y0, x1, y1] a marker covers at scale 1, so map labels can keep clear of it
function box(id, x, y) { const m = BY[id] || BY[DEFAULT], k = SIZE * (m.k || 1), h = (m.dy * 2 + 16) * k, w = 18 * k; return [x - w, y - h, x + w, y + 14 * k]; }

return { LIST: LIST.map(({ id, name, season, dy, k }) => ({ id, name, seasonal: !!season, season: season || null, dy, k })), DEFAULT, pick, draw, box, has: id => !!BY[id] };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKMARK;
