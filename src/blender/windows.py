# Window atlas for the 3D model: original, procedurally drawn, generic window designs (no signs, text,
# logos or characters). 1024 x 1024 px, a 4 x 4 grid of 256 px cells, the last one split in four small doors (16 to 19); gen.py maps each window quad onto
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

def mullion():
    # 1.6 x 2.2 m stone-mullioned window: hood mould, two leaded lights with a transom
    W, H = 160, 220; im = Image.new('RGB', (W, H), (122, 118, 110)); d = ImageDraw.Draw(im)
    d.rectangle([4, 4, 156, 22], fill=(150, 146, 136)); d.rectangle([0, 18, 160, 24], fill=(104, 100, 94))   # hood mould
    d.rectangle([10, 26, 150, 206], fill=(142, 138, 128))                                                     # stone surround
    for x0, x1 in ((18, 76), (84, 142)):
        gl = Image.new('RGB', (W, H)); gd = ImageDraw.Draw(gl)
        glass(gd, (x0, 32, x1, 198), tint=(34, 40, 50), sky=(104, 114, 128), bars=(2, 5), frame=(58, 56, 54), fw=2)
        for k in range(-200, 200, 14): gd.line([(x0 + k, 32), (x0 + k + 166, 198)], fill=(58, 56, 54), width=1)
        m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).rectangle([x0, 32, x1, 198], fill=255); im.paste(gl, (0, 0), m)
        d.rectangle([x0, 32, x1, 198], outline=(150, 146, 136), width=3)
    d.rectangle([76, 26, 84, 206], fill=(150, 146, 136)); d.rectangle([10, 90, 150, 96], fill=(150, 146, 136))   # mullion, transom
    d.rectangle([4, 204, 156, 214], fill=(160, 156, 146))                                                     # sill
    return im

def balcony():
    # 2.4 x 2.6 m small casement behind a dark timber balcony on brackets
    W, H = 240, 260; im = Image.new('RGB', (W, H), (128, 122, 112)); d = ImageDraw.Draw(im)
    d.rectangle([58, 14, 182, 150], fill=(70, 54, 40))
    glass(d, (68, 24, 172, 142), tint=(36, 38, 42), sky=(112, 116, 118), bars=(2, 3), frame=(76, 58, 42), fw=5)
    d.rectangle([6, 142, 234, 156], fill=(66, 50, 36))                                                        # top rail
    for xx in range(12, 232, 18): d.rectangle([xx, 156, xx + 8, 214], fill=(84, 64, 46))                      # balusters
    d.rectangle([6, 212, 234, 226], fill=(60, 46, 34))                                                        # deck edge
    for bx in (20, 112, 204): d.polygon([(bx, 226), (bx + 16, 226), (bx + 16, 256), (bx + 8, 256)], fill=(56, 42, 30))
    return im

def door():
    # 2.2 x 3.2 m arched plank door in a rubble-stone surround
    import math
    W, H = 220, 320; im = Image.new('RGB', (W, H), (112, 108, 100)); d = ImageDraw.Draw(im)
    for k in range(9):                                                                                        # voussoirs
        a0 = 3.1416 * k / 9; a1 = 3.1416 * (k + 1) / 9
        pts = [(110 - 104 * math.cos(a0), 112 - 104 * math.sin(a0)), (110 - 104 * math.cos(a1), 112 - 104 * math.sin(a1)),
               (110 - 76 * math.cos(a1), 112 - 76 * math.sin(a1)), (110 - 76 * math.cos(a0), 112 - 76 * math.sin(a0))]
        d.polygon(pts, fill=(150, 146, 136) if k % 2 else (132, 128, 120), outline=(90, 86, 80))
    for yy in range(112, 320, 34):
        for side in (0, 1):
            x0 = 6 if side == 0 else 186
            d.rectangle([x0, yy, x0 + 28, yy + 30], fill=(146, 142, 132) if (yy // 34 + side) % 2 else (128, 124, 116), outline=(90, 86, 80))
    d.rectangle([34, 112, 186, 320], fill=(58, 40, 28)); d.ellipse([34, 36, 186, 188], fill=(58, 40, 28))
    for xx in range(42, 186, 24): d.line([(xx, 60 if 60 < xx < 160 else 90), (xx, 316)], fill=(40, 28, 20), width=3)
    for yy in (150, 250): d.rectangle([40, yy, 180, yy + 8], fill=(30, 28, 26))                               # iron straps
    d.rectangle([0, 312, 220, 320], fill=(96, 92, 86))
    return im

def glass_door():
    # 2.4 x 2.7 m glazed double door with a fanlight and pull handles
    W, H = 240, 270; im = Image.new('RGB', (W, H), (92, 88, 82)); d = ImageDraw.Draw(im)
    glass(d, (12, 10, 228, 56), tint=(56, 72, 90), sky=(150, 176, 196), bars=(2, 1), frame=(92, 88, 82), fw=8)
    for x0, x1 in ((12, 117), (123, 228)): glass(d, (x0, 68, x1, 262), tint=(58, 70, 80), sky=(156, 178, 190), frame=(92, 88, 82), fw=10); d.rectangle([x0 + 6, 236, x1 - 6, 258], fill=(112, 108, 100))
    for x in (106, 129): d.rectangle([x, 140, x + 5, 190], fill=(214, 210, 200))
    return im

def timber_door():
    # 2.2 x 2.7 m panelled timber double door in a plain timber frame
    W, H = 220, 270; im = Image.new('RGB', (W, H), (84, 58, 38)); d = ImageDraw.Draw(im)
    for x0, x1 in ((14, 107), (113, 206)):
        d.rectangle([x0, 14, x1, 266], fill=(126, 86, 54), outline=(66, 44, 28), width=4)
        for y0, y1 in ((28, 108), (122, 186), (200, 252)): d.rectangle([x0 + 14, y0, x1 - 14, y1], fill=(106, 71, 44), outline=(72, 48, 30), width=4)
        glass(d, (x0 + 16, 30, x1 - 16, 106), tint=(50, 54, 56), sky=(126, 138, 140), bars=(2, 2), frame=(92, 62, 40), fw=5)
    for x in (96, 118): d.rectangle([x, 146, x + 6, 170], fill=(196, 170, 110))
    return im

def steel_door():
    # 1.3 x 2.3 m plain service door
    W, H = 130, 230; im = Image.new('RGB', (W, H), (104, 106, 106)); d = ImageDraw.Draw(im)
    d.rectangle([9, 9, 121, 230], fill=(142, 146, 146)); d.rectangle([9, 9, 121, 14], fill=(86, 88, 90)); d.rectangle([14, 200, 116, 226], fill=(166, 168, 168))
    d.rectangle([98, 116, 112, 122], fill=(60, 62, 64)); d.line([(9, 14), (9, 230)], fill=(86, 88, 90), width=3)
    return im

def display():
    # 3.2 x 3.2 m shop window without a door: transom and three panes above a panelled stall riser
    W, H = 320, 320; im = Image.new('RGB', (W, H), (70, 66, 62)); d = ImageDraw.Draw(im)
    glass(d, (14, 14, 306, 80), tint=(56, 72, 90), sky=(150, 176, 196), bars=(4, 1), frame=(70, 66, 62), fw=8)
    glass(d, (14, 92, 306, 266), tint=(70, 76, 80), sky=(170, 186, 196), bars=(3, 1), frame=(70, 66, 62), fw=8)
    for k in range(3): d.rectangle([24 + k * 98, 226, 96 + k * 98, 258], fill=(150, 128, 96)); d.rectangle([20 + k * 98, 276, 100 + k * 98, 308], fill=(90, 84, 78))
    return im

CELLS = {0: paris((112, 138, 120)), 1: paris((128, 74, 68)), 2: paris((92, 112, 132), balcony=True), 3: paris((226, 216, 196)),
         4: hotel(), 5: strip(), 6: celestial(), 7: shop(), 8: berk(), 9: gothic(), 10: square(), 11: ribbon(),
         12: mullion(), 13: balcony(), 14: door()}
for k, im in CELLS.items(): cell(k, im)
# four small designs share the last cell (gen.py cells 16 to 19), 128 px each
for k, im in enumerate((glass_door(), timber_door(), steel_door(), display())): atlas.paste(im.resize((128, 128), Image.LANCZOS), (768 + 128 * (k % 2), 768 + 128 * (k // 2)))
atlas.save('tex/windows.jpg', quality=88)
print('window atlas: %d designs' % (len(CELLS) + 4))
