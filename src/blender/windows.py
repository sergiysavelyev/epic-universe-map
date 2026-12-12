# Window atlas for the 3D model: original, procedurally drawn, generic window designs (no signs, text,
# logos or characters). 1024 x 1024 px, a 4 x 4 grid of 256 px cells; gen.py maps each window quad onto
# one cell (CELLS below must match the cell numbers used in the park's model.json).
# Each design is drawn at its real proportions, then fitted into its square cell (the quad restores them).
from PIL import Image, ImageDraw, ImageFilter
import random
R = random.Random(7)
A = 1024; C = 256
atlas = Image.new('RGB', (A, A), (200, 196, 188))

def glass(d, box, tint=(46, 64, 86), sky=(150, 180, 205), bars=None, frame=(240, 236, 228), fw=4):
    """Glazing: dark at the bottom, sky reflection toward the top, a soft diagonal glint, glazing bars."""
    x0, y0, x1, y1 = box; h = max(1, y1 - y0)
    for y in range(y0, y1):
        t = (y - y0) / h; k = max(0.0, 1 - t * 1.6)
        c = tuple(int(tint[i] * (1 - k * 0.7) + sky[i] * k * 0.7) for i in range(3))
        d.line([(x0, y), (x1, y)], fill=c)
    w = x1 - x0
    for i in range(int(w * 0.18)):   # glint band
        xx = x0 + int(w * 0.25) + i
        d.line([(xx, y1 - 1), (min(x1, xx + int(h * 0.5)), y0 + int(h * 0.5))], fill=tuple(min(255, int(v * 1.25 + 12)) for v in tint))
    if bars:
        cols, rows = bars
        for k in range(1, cols): xx = x0 + w * k // cols; d.rectangle([xx - fw // 2, y0, xx + fw // 2, y1], fill=frame)
        for k in range(1, rows): yy = y0 + h * k // rows; d.rectangle([x0, yy - fw // 2, x1, yy + fw // 2], fill=frame)
    d.rectangle([x0, y0, x1, y1], outline=frame, width=fw)

def cell(idx, img):
    x = (idx % 4) * C; y = (idx // 4) * C
    atlas.paste(img.resize((C, C), Image.LANCZOS), (x, y))

def paris(shutter, balcony=False):
    # 2.4 m wide x 2.9 m tall: stone surround, tall casement with a fanlight, louvred shutters
    W, H = 240, 290; im = Image.new('RGB', (W, H), (226, 216, 196)); d = ImageDraw.Draw(im)
    d.rectangle([52, 10, 188, 282], fill=(238, 230, 214))                 # moulded surround
    d.rectangle([60, 18, 180, 274], fill=(196, 186, 168))
    glass(d, (66, 24, 174, 270), bars=(2, 4), frame=(236, 232, 224), fw=5)
    d.rectangle([66, 24, 174, 34], fill=(110, 104, 96))                    # head shadow (reveal)
    d.rectangle([66, 24, 74, 270], fill=(132, 124, 112))
    for sx in (6, 186):                                                   # shutters with louvres
        d.rectangle([sx, 22, sx + 48, 272], fill=shutter)
        dk = tuple(int(v * 0.72) for v in shutter)
        for yy in range(30, 268, 9): d.line([(sx + 4, yy), (sx + 44, yy)], fill=dk, width=3)
        d.rectangle([sx, 22, sx + 48, 272], outline=dk, width=3)
    d.rectangle([44, 270, 196, 286], fill=(244, 238, 226))                # sill
    if balcony:                                                           # wrought-iron rail across the lower third
        d.rectangle([44, 188, 196, 194], fill=(40, 42, 46))
        for xx in range(48, 196, 10): d.line([(xx, 194), (xx, 270)], fill=(40, 42, 46), width=3)
        for xx in range(53, 196, 20): d.ellipse([xx - 5, 214, xx + 5, 232], outline=(40, 42, 46), width=2)
        d.rectangle([44, 266, 196, 272], fill=(40, 42, 46))
    return im

def hotel():
    # 1.6 x 2.3 m: light frame, 2 x 3 panes, cream reveal
    W, H = 160, 230; im = Image.new('RGB', (W, H), (232, 222, 200)); d = ImageDraw.Draw(im)
    d.rectangle([14, 12, 146, 214], fill=(214, 202, 178))
    glass(d, (22, 20, 138, 206), tint=(52, 78, 102), sky=(170, 196, 216), bars=(2, 3), frame=(244, 240, 232), fw=5)
    d.rectangle([22, 20, 138, 28], fill=(120, 112, 98))
    d.rectangle([8, 210, 152, 222], fill=(246, 240, 228))
    return im

def strip():
    # vertical glass bay: blue-grey curtain wall with slim mullions and floor lines
    W, H = 200, 400; im = Image.new('RGB', (W, H), (60, 84, 108)); d = ImageDraw.Draw(im)
    glass(d, (0, 0, W - 1, H - 1), tint=(48, 72, 98), sky=(140, 172, 200), bars=(3, 5), frame=(196, 204, 210), fw=4)
    return im

def celestial():
    # 1.6 x 2.8 m arched window with a champagne frame
    W, H = 160, 280; im = Image.new('RGB', (W, H), (238, 230, 214)); d = ImageDraw.Draw(im)
    d.rectangle([16, 70, 144, 266], fill=(214, 190, 140)); d.ellipse([16, 8, 144, 136], fill=(214, 190, 140))
    gl = Image.new('RGB', (W, H)); gd = ImageDraw.Draw(gl); glass(gd, (24, 16, 136, 258), tint=(44, 66, 90), sky=(160, 190, 214), bars=(2, 4), frame=(226, 204, 156), fw=5)
    m = Image.new('L', (W, H), 0); md = ImageDraw.Draw(m); md.rectangle([24, 72, 136, 258], fill=255); md.ellipse([24, 16, 136, 128], fill=255)
    im.paste(gl, (0, 0), m); d.rectangle([10, 260, 150, 272], fill=(246, 240, 228))
    return im

def shop():
    # 3.2 x 3.2 m shopfront: transom, two glass leaves and a central door
    W, H = 320, 320; im = Image.new('RGB', (W, H), (60, 58, 56)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, H], fill=(70, 66, 62))
    glass(d, (14, 14, 306, 80), tint=(56, 72, 90), sky=(150, 176, 196), bars=(4, 1), frame=(70, 66, 62), fw=6)
    glass(d, (14, 92, 116, 296), tint=(70, 76, 80), sky=(170, 186, 196), frame=(70, 66, 62), fw=6)
    glass(d, (204, 92, 306, 296), tint=(70, 76, 80), sky=(170, 186, 196), frame=(70, 66, 62), fw=6)
    glass(d, (128, 92, 192, 306), tint=(60, 66, 72), sky=(150, 168, 180), bars=(1, 2), frame=(70, 66, 62), fw=6)
    for x0 in (20, 210):   # warm interior hint at the bottom of the shop glass
        d.rectangle([x0, 250, x0 + 90, 290], fill=(150, 128, 96))
    d.rectangle([0, 306, W, H], fill=(120, 116, 110))
    return im

def berk():
    # 1.2 x 1.3 m small timber window with plank shutters
    W, H = 240, 200; im = Image.new('RGB', (W, H), (150, 112, 74)); d = ImageDraw.Draw(im)
    d.rectangle([62, 22, 178, 180], fill=(92, 64, 40))
    glass(d, (72, 32, 168, 170), tint=(40, 44, 46), sky=(120, 130, 128), bars=(2, 2), frame=(96, 68, 42), fw=6)
    for sx in (8, 182):
        d.rectangle([sx, 26, sx + 50, 176], fill=(122, 84, 52))
        for xx in range(sx, sx + 50, 12): d.line([(xx, 26), (xx, 176)], fill=(96, 64, 38), width=2)
        d.line([(sx, 46), (sx + 50, 156)], fill=(96, 64, 38), width=5)
    d.rectangle([54, 178, 186, 192], fill=(110, 78, 48))
    return im

def gothic():
    # 1.0 x 2.6 m narrow pointed-arch window with leaded panes
    W, H = 120, 300; im = Image.new('RGB', (W, H), (130, 122, 114)); d = ImageDraw.Draw(im)
    d.polygon([(10, 300), (10, 80), (60, 6), (110, 80), (110, 300)], fill=(108, 100, 92))
    gl = Image.new('RGB', (W, H)); gd = ImageDraw.Draw(gl)
    glass(gd, (18, 14, 102, 290), tint=(38, 46, 62), sky=(110, 120, 140), bars=(2, 6), frame=(70, 66, 62), fw=3)
    for k in range(-300, 300, 22): gd.line([(k, 0), (k + 300, 300)], fill=(70, 66, 62), width=1)
    m = Image.new('L', (W, H), 0); md = ImageDraw.Draw(m); md.polygon([(18, 290), (18, 84), (60, 16), (102, 84), (102, 290)], fill=255)
    im.paste(gl, (0, 0), m)
    return im

def square():
    # 1.4 x 1.4 m bright square window
    W, H = 200, 200; im = Image.new('RGB', (W, H), (246, 242, 232)); d = ImageDraw.Draw(im)
    glass(d, (22, 22, 178, 178), tint=(50, 80, 120), sky=(160, 196, 226), bars=(2, 2), frame=(250, 248, 242), fw=8)
    d.rectangle([22, 22, 178, 32], fill=(120, 116, 108))
    return im

def ribbon():
    # 1.5 m wide panel of a modern glass band
    W, H = 150, 200; im = Image.new('RGB', (W, H)); d = ImageDraw.Draw(im)
    glass(d, (0, 0, W - 1, H - 1), tint=(46, 66, 88), sky=(150, 180, 206), bars=(1, 2), frame=(200, 204, 206), fw=5)
    d.rectangle([0, 0, W, 8], fill=(90, 96, 100))
    return im

CELLS = {0: paris((112, 138, 120)), 1: paris((128, 74, 68)), 2: paris((92, 112, 132), balcony=True), 3: paris((226, 216, 196)),
         4: hotel(), 5: strip(), 6: celestial(), 7: shop(), 8: berk(), 9: gothic(), 10: square(), 11: ribbon()}
for k, im in CELLS.items(): cell(k, im)
atlas.save('tex/windows.jpg', quality=88)
print('window atlas: %d designs' % len(CELLS))
