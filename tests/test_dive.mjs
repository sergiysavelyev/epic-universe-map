// The dive from the clouds (src/core/dive.js): looks per light and weather, cloud pictures, and the flight itself.
import test from 'node:test';import assert from 'node:assert/strict';import {createRequire} from 'node:module';
const require=createRequire(import.meta.url),D=require('../src/core/dive.js'),SUN=require('../src/core/sun.js'),SKY=require('../src/core/sky.js');
const lum=c=>0.3*c[0]+0.59*c[1]+0.11*c[2],day=SUN.light(45),night=SUN.light(-30),dusk=SUN.light(1);
const sky=(text,pop=0)=>SKY.classify({text,pop});

test('the sky follows the light: bright by day, warm at sunset, dark blue at night',()=>{
  const d=D.look(day,sky('Sunny')),s=D.look(dusk,sky('Sunny')),n=D.look(night,sky('Clear'));
  assert.ok(lum(d.lit)>240&&d.top[2]>d.top[0],'white clouds, blue air');
  assert.ok(s.low[0]>s.low[2]+40,'warm low sky');
  assert.ok(lum(n.lit)<140&&lum(n.top)<30&&n.top[2]>n.top[0],'night is dark and blue, not brown');
});
test('the sky follows the weather: greyer, darker and more closed as it gets worse',()=>{
  const L=['Sunny','Partly Cloudy','Cloudy'].map(t=>D.look(day,sky(t))),r=D.look(day,sky('Rain Showers',90)),t=D.look(day,sky('Showers And Thunderstorms',90));
  assert.ok(L[0].cover<L[1].cover&&L[1].cover<L[2].cover&&t.cover>=r.cover&&t.cover<=0.95);
  assert.ok(lum(L[0].lit)>lum(r.lit)&&lum(r.lit)>lum(t.lit));
  assert.ok(r.rain>0&&!r.storm&&t.storm>0&&!L[2].rain);
  assert.ok(D.look(day,sky('Dense Fog')).haze>L[0].haze);
  const nr=D.look(night,sky('Rain',90)),nc=D.look(night,sky('Clear'));assert.ok(lum(nr.lit)<lum(nc.lit),'no moonlight through rain clouds');
});
test('no forecast is a fair sky, and every look stays inside the colour range',()=>{
  assert.deepEqual(D.look(day,null),D.look(day,{}));
  for(let a=-90;a<=90;a+=5)for(const c of [0,0.5,1])for(const st of [0,1]){const l=D.look(SUN.light(a),{cloud:c,rain:st,storm:st,fog:c});
    for(const k of ['top','low','lit','shade'])for(const v of l[k])assert.ok(v>=0&&v<=255);assert.ok(l.cover>=0&&l.cover<=1&&l.haze>=0&&l.haze<=1)}
});
test('the same look keeps its picture, another one gets a new one',()=>{
  assert.equal(D.lookKey(D.look(day,null)),D.lookKey(D.look(SUN.light(50),null)));
  assert.notEqual(D.lookKey(D.look(day,null)),D.lookKey(D.look(night,null)));
  assert.notEqual(D.lookKey(D.look(day,sky('Rain',90))),D.lookKey(D.look(day,sky('Showers And Thunderstorms',90))));
});
test('cloud pictures: repeatable, with gaps when fair and closed when overcast, edges always clear',()=>{
  const n=96,a=D.shape(n,7),b=D.shape(n,7);assert.deepEqual(a.h,b.h);assert.deepEqual(a.l,b.l);
  const share=(cover,clear)=>{const o=D.colour(a,D.look(day,null),new Uint8ClampedArray(n*n*4),cover,clear);let s=0;for(let i=3;i<o.length;i+=4)s+=o[i];return {o,s:s/(n*n*255)}};
  const fair=share(0.45,0),full=share(0.95,0),open=share(0.95,1);
  assert.ok(fair.s>0.1&&fair.s<0.75,'fair '+fair.s);assert.ok(full.s>fair.s&&open.s<full.s);
  for(let i=0;i<n;i++)for(const k of [i,(n-1)*n+i,i*n,i*n+n-1])assert.ok(full.o[k*4+3]<12,'no hard edge');
});
test('the flight: hidden at the start, only ever goes down, ends exactly at the final view with nothing left over',()=>{
  const lk=D.look(day,sky('Showers And Thunderstorms',90)),hi=0.1,a=D.frame(0,lk,hi),z=D.frame(1,lk,hi);
  assert.equal(a.air,1);assert.ok(Math.abs(a.cam.zoom-hi)<1e-9);assert.equal(a.flash,0);
  assert.ok(Math.abs(z.cam.zoom-1)<1e-9&&Math.abs(z.cam.tilt-1)<1e-9&&Math.abs(z.cam.turn)<1e-9);assert.equal(z.air,0);assert.equal(z.rain.opacity,0);assert.equal(z.flash,0);
  for(const l of z.layers)assert.ok(l.opacity<0.005);
  let p=a;for(let i=1;i<=200;i++){const f=D.frame(i/200,lk,hi);assert.ok(f.cam.zoom>=p.cam.zoom-1e-12&&f.air<=p.air+1e-12&&f.cam.tilt<=1);assert.ok(f.cam.zoom/p.cam.zoom<1.12,'no jump');f.layers.forEach((l,k)=>assert.ok(l.scale>=p.layers[k].scale-1e-9&&l.scale<=9));p=f}
});
test('it starts from about the same height wherever it lands, and it is short',()=>{
  assert.ok(D.start(400)<D.start(1600));assert.ok(D.start(1)>=0.05&&D.start(1e6)<=0.3);
  assert.ok(D.MS.full<=2000&&D.MS.quick<=1000);
});
