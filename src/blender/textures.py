# Original, procedurally drawn tileable ground textures (512 px tiles). Buildings use vertex colours, no textures.
from PIL import Image, ImageDraw, ImageFilter
import random, math
R=random.Random(42); S=512
# (the committed pave, grass and rock tiles were drawn by an earlier version of this script that also drew
#  wall textures, so rerunning it gives slightly different, equivalent tiles)
def noise(img,amt,seed=1):
    r=random.Random(seed);px=img.load()
    for y in range(S):
        for x in range(S):
            c=px[x,y];d=r.randint(-amt,amt);px[x,y]=tuple(max(0,min(255,v+d)) for v in c[:3])
    return img
def save(img,n): img.convert('RGB').save(f'tex/{n}.jpg',quality=86)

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
# walkways: light, fine pavers (vertex colours tint them toward the park's path tones)
img=Image.new('RGB',(S,S),(244,241,234));d=ImageDraw.Draw(img)
for row,y in enumerate(range(0,S,24)):
    off=0 if row%2 else 16
    for x in range(-32,S,32): c=R.randint(-6,6);d.rectangle([x+off+1,y+1,x+off+31,y+23],fill=(244+min(c,11),241+c,234+c))
noise(img,4,21);save(img,'path')
print('textures done')
