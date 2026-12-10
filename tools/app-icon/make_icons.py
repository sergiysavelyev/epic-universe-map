"""Draw the app's launcher icons and splash screens for the Android project.

The artwork is an original, generic design (a map pin with a dashed walking
route), not park branding. Colours are the app shell's, not a park's.

Usage, from the repo root:
    python3 tools/app-icon/make_icons.py apps/mobile/android/app/src/main/res
Needs Pillow (pip install pillow).
"""
import math, os, sys
from PIL import Image, ImageDraw

BG = (10, 15, 36)          # #0a0f24, the app shell's deep night blue (matches the home screen)
PIN = (246, 239, 222)      # warm off-white
ROUTE = (224, 52, 43)      # #e0342b, the "your route" red used in the map
SS = 4                     # supersampling for smooth edges


def foreground(px, with_bg=False, round_mask=False, scale=1.0):
    """Adaptive-icon foreground on a 108-unit canvas (safe zone: 66-unit circle)."""
    n = px * SS
    u = n / 108.0
    img = Image.new('RGBA', (n, n), BG + (255,) if with_bg else (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = 54
    k = scale

    def P(x, y):
        return ((c + (x - c) * k) * u, (c + (y - c) * k) * u)

    # dashed walking route from lower left up to the pin's tip (cubic curve)
    p0, p1, p2, p3 = (30, 84), (42, 88), (44, 74), (54, 73)
    curve = []
    for i in range(201):
        t = i / 200
        a, b, cc, dd = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        curve.append((a * p0[0] + b * p1[0] + cc * p2[0] + dd * p3[0],
                      a * p0[1] + b * p1[1] + cc * p2[1] + dd * p3[1]))
    w = 3.6 * u * k
    dash, gap, run, on, cur = 3.0, 7.0, 3.0, False, [curve[0]]
    def stroke(line):
        if len(line) > 1:
            d.line([P(*q) for q in line], fill=ROUTE, width=max(1, int(w)), joint='curve')
            for q in (line[0], line[-1]):
                x, y = P(*q); d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=ROUTE)
    for q0, q1 in zip(curve, curve[1:]):
        run += math.dist(q0, q1)
        if on:
            cur.append(q1)
        if run >= (dash if on else gap):
            if on:
                stroke(cur)
            on, run, cur = not on, 0.0, [q1]
    if on:
        stroke(cur)
    sx, sy = P(*p0)
    r = 3.6 * u * k
    d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=ROUTE)

    # map pin: circle head plus a point at (54, 72)
    hx, hy, hr = 54, 44, 15
    tip = (54, 73)
    ang = math.asin(hr / (tip[1] - hy))
    left = (hx - hr * math.cos(ang), hy + hr * math.sin(ang))
    right = (hx + hr * math.cos(ang), hy + hr * math.sin(ang))
    d.polygon([P(*left), P(*right), P(*tip)], fill=PIN)
    a0, b0 = P(hx - hr, hy - hr), P(hx + hr, hy + hr)
    d.ellipse([a0, b0], fill=PIN)
    a1, b1 = P(hx - 6, hy - 6), P(hx + 6, hy + 6)
    d.ellipse([a1, b1], fill=BG)

    img = img.resize((px, px), Image.LANCZOS)
    if round_mask:
        m = Image.new('L', (px * SS, px * SS), 0)
        ImageDraw.Draw(m).ellipse([0, 0, px * SS - 1, px * SS - 1], fill=255)
        img.putalpha(m.resize((px, px), Image.LANCZOS))
    return img


def aurora(w, h):
    """Soft glows like the app's home background: indigo top left, cyan right, violet bottom."""
    img = Image.new('RGB', (w, h), BG)
    sw, sh = max(1, w // 8), max(1, h // 8)
    small = Image.new('RGB', (sw, sh), BG)
    px = small.load()
    glows = [((0.10, -0.05), (0.70, 0.45), (99, 102, 241), 0.50), ((1.05, 0.35), (0.55, 0.40), (6, 182, 212), 0.26),
             ((0.40, 1.10), (0.80, 0.50), (168, 85, 247), 0.36)]
    for y in range(sh):
        for x in range(sw):
            r, g, b = BG
            for (cx, cy), (rx, ry), col, a in glows:
                dx, dy = (x / sw - cx) / rx, (y / sh - cy) / ry
                t = max(0.0, 1 - math.sqrt(dx * dx + dy * dy) / 0.7) * a
                r, g, b = r + (col[0] - r) * t, g + (col[1] - g) * t, b + (col[2] - b) * t
            px[x, y] = (int(r), int(g), int(b))
    return small.resize((w, h), Image.BICUBIC)


def splash(w, h):
    img = aurora(w, h)
    s = int(min(w, h) * 0.6)
    icon = foreground(s)
    img.paste(icon, ((w - s) // 2, (h - s) // 2), icon)
    return img


def main(res):
    dens = {'mdpi': 1, 'hdpi': 1.5, 'xhdpi': 2, 'xxhdpi': 3, 'xxxhdpi': 4}
    for name, f in dens.items():
        d = os.path.join(res, f'mipmap-{name}')
        os.makedirs(d, exist_ok=True)
        foreground(int(108 * f)).save(os.path.join(d, 'ic_launcher_foreground.png'))
        # legacy icons (pre-Android 8 launchers): full-bleed square and round
        legacy = int(48 * f)
        foreground(legacy, with_bg=True, scale=1.2).save(os.path.join(d, 'ic_launcher.png'))
        foreground(legacy, with_bg=True, round_mask=True, scale=1.2).save(os.path.join(d, 'ic_launcher_round.png'))
    sizes = {'mdpi': (320, 480), 'hdpi': (480, 800), 'xhdpi': (720, 1280), 'xxhdpi': (960, 1600), 'xxxhdpi': (1280, 1920)}
    for name, (w, h) in sizes.items():
        for orient, (W, H) in (('port', (w, h)), ('land', (h, w))):
            d = os.path.join(res, f'drawable-{orient}-{name}')
            os.makedirs(d, exist_ok=True)
            splash(W, H).save(os.path.join(d, 'splash.png'))
    splash(480, 320).save(os.path.join(res, 'drawable', 'splash.png'))
    print('icons and splash screens written to', res)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'apps/mobile/android/app/src/main/res')
