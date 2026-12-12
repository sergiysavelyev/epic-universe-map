"""Draw the ChronoPark app icon artwork as SVG layers in tools/app-icon/src/.

Original, generic artwork: a coaster track cresting a hill at sunset, with a small train.
No park logos, rides, characters or trademarks. Red is not used (it is the user's route in the app).
The 3D look is computed (render3d.py), flat-shaded polygons, no filters.

Usage: python3 tools/app-icon/make_svgs.py   (needs numpy, pillow, cairosvg)
Then:  python3 tools/app-icon/make_icons.py  to write the Android icons and splash screens.
"""
import io, os, re, sys, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render3d import render, hill
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src')
def W(name, svg): open(os.path.join(OUT, name), 'w').write(svg)
H='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">'
car={'cartop':('#f0a800','#ffe066'),'carside':('#e08e00','#ffc12e'),'carfront':('#e89a00','#ffd04a'),'seat':('#1b2266','#2b3590')}
silver=dict({'top':('#c3c8f0','#ffffff'),'tie':('#7d86d6','#c4c9f5'),'bed':('#9aa2e6','#e3e6ff'),
     'under':('#3a3fa0','#5a62c8'),'side':('#6f78d2','#d9dcff')},**car)
cfg=dict(size=700,light=(-0.4,0.9,0.7),w=0.52,h=0.2,rw=0.11,tie=8,carh=0.2,rows=4,
         yaw=-30,pitch=16,train=(0.40,0.52),k=260,anchor=(0,0.6,0),center=(512,560),pal=silver,
         path=lambda: hill(Hh=1.5,x0=-0.1,up=1.0,down=0.62,x1=-3.2,x2=3.0,n=600))
track,_=render(cfg)
SKY='<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1024" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#3b2fb8"/><stop offset="0.6" stop-color="#7b45d6"/><stop offset="1" stop-color="#ff9a5a"/></linearGradient></defs><rect width="1024" height="1024" fill="url(#sky)"/>'
SUN='<circle cx="660" cy="600" r="190" fill="#ffd36b"/>'
W('background.svg',H+SKY+'</svg>')
W('foreground.svg',H+SUN+track+'</svg>')
W('full.svg',H+SKY+SUN+track+'</svg>')
# dark: same mark, sun a touch deeper so it isn't glaring on black
W('dark.svg',H+SUN.replace('#ffd36b','#ffc24a')+track+'</svg>')
# monochrome: one-colour silhouette, sun separated from the track by a gap
white=re.sub(r'fill="#[0-9a-f]{6}" stroke="#[0-9a-f]{6}"','fill="#fff" stroke="#fff"',track)
black=re.sub(r'fill="#[0-9a-f]{6}" stroke="#[0-9a-f]{6}" stroke-width="[0-9.]+"','fill="#000" stroke="#000" stroke-width="56"',track)
white=re.sub(r'stroke-width="[0-9.]+"','stroke-width="6"',white)
# Monochrome (Android themed icon): track silhouette plus the sun, cut apart by a gap so they don't merge.
import cairosvg
from PIL import Image, ImageDraw, ImageFilter, ImageChops
t=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=(H+white+'</svg>').encode(),output_width=1024,output_height=1024))).split()[-1]
sun=Image.new('L',(1024,1024),0); ImageDraw.Draw(sun).ellipse([470,410,850,790],fill=255)
a=ImageChops.lighter(ImageChops.subtract(sun,t.filter(ImageFilter.MaxFilter(49))),t)
im=Image.new('RGBA',(1024,1024),(255,255,255,0)); im.putalpha(a)
b=io.BytesIO(); im.save(b,'PNG'); d=base64.b64encode(b.getvalue()).decode()
W('monochrome.svg','<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1024 1024" width="1024" height="1024"><image width="1024" height="1024" xlink:href="data:image/png;base64,'+d+'"/></svg>')
# Android shows only the middle 2/3 of the 108dp background layer, so its sky is squeezed to keep the warm horizon visible.
W('background-android.svg',H+SKY.replace('offset="0" ','offset="0.1667" ').replace('offset="0.6"','offset="0.5667"').replace('offset="1"','offset="0.8333"')+'</svg>')
