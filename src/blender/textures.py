# Original, procedurally drawn tileable textures (512 px = 8 m x 8 m for walls)
from PIL import Image, ImageDraw, ImageFilter
import random, math
R=random.Random(42); S=512
def noise(img,amt,seed=1):
    r=random.Random(seed);px=img.load()
    for y in range(S):
        for x in range(S):
            c=px[x,y];d=r.randint(-amt,amt);px[x,y]=tuple(max(0,min(255,v+d)) for v in c[:3])
    return img
def save(img,n): img.convert('RGB').save(f'tex/{n}.jpg',quality=86)

def windows(base,frame,glass,bay=256,floor=256,ww=96,wh=150,arch=False,sill=None,seed=1):
    img=Image.new('RGB',(S,S),base);noise(img,7,seed);d=ImageDraw.Draw(img)
    for fy in range(0,S,floor):
        for bx in range(0,S,bay):
            x0=bx+(bay-ww)//2;y0=fy+(floor-wh)//2+10;x1=x0+ww;y1=y0+wh
            d.rectangle([x0-8,y0-8,x1+8,y1+8],fill=frame)
            if arch: d.ellipse([x0-8,y0-8-ww//2,x1+8,y0-8+ww//2],fill=frame);d.ellipse([x0,y0-ww//2,x1,y0+ww//2],fill=glass)
            d.rectangle([x0,y0,x1,y1],fill=glass)
            d.line([((x0+x1)//2,y0),((x0+x1)//2,y1)],fill=frame,width=6)
            d.line([(x0,(y0+y1)//2),(x1,(y0+y1)//2)],fill=frame,width=5)
            # sky reflection
            d.polygon([(x0,y0),(x0+ww//2,y0),(x0,y0+wh//2)],fill=tuple(min(255,c+25) for c in glass))
            if sill: d.rectangle([x0-14,y1+8,x1+14,y1+20],fill=sill)
        d.rectangle([0,fy+floor-14,S,fy+floor-4],fill=tuple(max(0,c-18) for c in base))
    return img.filter(ImageFilter.SMOOTH)

# Celestial Park: warm stucco, arched windows, teal-gold trim
save(windows((238,228,206),(200,172,112),(120,150,160),ww=80,wh=128,arch=True,sill=(214,196,156),seed=2),'wall_celestial')
# Ministry / Paris: limestone, tall windows, iron balcony line
img=windows((226,214,190),(188,174,148),(86,104,118),ww=78,wh=160,sill=(60,60,64),seed=3);d=ImageDraw.Draw(img)
for fy in range(0,S,256):
    for x in range(0,S,12): d.line([(x,fy+228),(x,fy+246)],fill=(50,50,55),width=2)
    d.line([(0,fy+228),(S,fy+228)],fill=(50,50,55),width=3)
for y in range(0,S,32): d.line([(0,y),(S,y)],fill=(205,192,168),width=1)
save(img,'wall_ministry')
# Berk: vertical timber planks with dark beams, small shuttered windows
img=Image.new('RGB',(S,S),(150,108,70));d=ImageDraw.Draw(img)
for x in range(0,S,32):
    c=R.randint(-18,18);d.rectangle([x,0,x+30,S],fill=(150+c,108+c,70+c//2));d.line([(x,0),(x,S)],fill=(92,62,38),width=3)
    for k in range(6): yy=R.randint(0,S);d.ellipse([x+8,yy,x+16,yy+8],fill=(110,78,48))
for y in (0,256): d.rectangle([0,y,S,y+22],fill=(78,52,32))
for bx in (96,352):
    for fy in (80,336): d.rectangle([bx,fy,bx+64,fy+70],fill=(40,32,26));d.rectangle([bx-22,fy,bx-4,fy+70],fill=(112,70,40));d.rectangle([bx+68,fy,bx+86,fy+70],fill=(112,70,40))
noise(img,6,4);save(img,'wall_berk')
# Dark Universe: dark stone blocks, narrow gothic windows
img=Image.new('RGB',(S,S),(96,90,92));d=ImageDraw.Draw(img)
for row,y in enumerate(range(0,S,32)):
    off=0 if row%2 else 32
    for x in range(-64,S,64):
        c=R.randint(-14,14);d.rectangle([x+off+2,y+2,x+off+62,y+30],fill=(98+c,92+c,94+c))
for bx in (100,356):
    for fy in (60,316): d.rectangle([bx,fy+30,bx+50,fy+170],fill=(36,40,52));d.ellipse([bx,fy,bx+50,fy+60],fill=(36,40,52));d.rectangle([bx+4,fy+34,bx+46,fy+166],outline=(150,120,70),width=3)
noise(img,6,5);save(img,'wall_dark')
# Super Nintendo World: bright painted blocks (original pattern)
img=Image.new('RGB',(S,S),(236,186,86));d=ImageDraw.Draw(img)
for y in range(0,S,64):
    for x in range(0,S,64):
        c=R.choice([(236,186,86),(226,170,70),(240,196,104)]);d.rectangle([x+3,y+3,x+61,y+61],fill=c);d.rectangle([x+3,y+3,x+61,y+61],outline=(196,140,56),width=3)
noise(img,5,6);save(img,'wall_snw')
# generic: light concrete panels with ribbon windows
img=windows((220,214,204),(176,174,170),(104,124,134),bay=128,ww=84,wh=74,seed=7);save(img,'wall_generic')
# roofs
def roof(base,var,step,name,seed):
    img=Image.new('RGB',(S,S),base);d=ImageDraw.Draw(img);r=random.Random(seed)
    for row,y in enumerate(range(0,S,step)):
        off=0 if row%2 else step
        for x in range(-2*step,S,2*step):
            c=r.randint(-var,var);d.rectangle([x+off+1,y+1,x+off+2*step-1,y+step-1],fill=tuple(max(0,min(255,v+c)) for v in base))
            d.line([(x+off,y+step-1),(x+off+2*step,y+step-1)],fill=tuple(max(0,v-35) for v in base),width=2)
    noise(img,5,seed);save(img,name)
roof((58,126,122),14,16,'roof_teal',11)      # patina copper
roof((104,72,46),16,14,'roof_wood',12)       # timber shingles
roof((92,104,120),8,24,'roof_zinc',13)       # Paris zinc
roof((60,56,66),10,16,'roof_slate',14)       # dark slate
roof((64,126,196),10,20,'roof_blue',15)      # bright blue
img=Image.new('RGB',(S,S),(168,164,156));noise(img,16,16);save(img.filter(ImageFilter.SMOOTH),'roof_flat')
img=Image.new('RGB',(S,S),(210,170,80));noise(img,10,17);save(img,'gold')
# ground: pavers, grass, rock
img=Image.new('RGB',(S,S),(234,222,196));d=ImageDraw.Draw(img)
for row,y in enumerate(range(0,S,32)):
    off=0 if row%2 else 24
    for x in range(-48,S,48): c=R.randint(-10,10);d.rectangle([x+off+1,y+1,x+off+47,y+31],fill=(234+c,222+c,196+c))
noise(img,5,18);save(img,'pave')
img=Image.new('RGB',(S,S),(118,168,88));px=img.load()
for i in range(26000):
    x,y=R.randrange(S),R.randrange(S);c=R.choice([(96,150,70),(136,186,100),(108,160,78),(150,196,112)]);px[x,y]=c
save(img.filter(ImageFilter.SMOOTH),'grass')
img=Image.new('RGB',(S,S),(150,128,100));d=ImageDraw.Draw(img)
for i in range(240):
    x,y=R.randrange(S),R.randrange(S);rr=R.randint(10,46);c=R.randint(-24,24);d.ellipse([x-rr,y-rr,x+rr,y+rr],fill=(150+c,128+c,100+c))
noise(img,8,19);save(img.filter(ImageFilter.SMOOTH),'rock')
img=Image.new('RGB',(S,S),(196,206,184));noise(img,6,20);save(img,'ground')
print('textures done')
