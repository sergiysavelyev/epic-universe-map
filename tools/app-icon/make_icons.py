"""Write the Android launcher icons and splash screens from the SVG layers in src/.

The artwork (src/*.svg, drawn by make_svgs.py) is an original, generic design:
a glossy map pin circled by an orbit ring with one rider. No park branding.

Usage, from the repo root:
    python3 tools/app-icon/make_icons.py apps/mobile/android/app/src/main/res
Needs Pillow and cairosvg (pip install pillow cairosvg).

The iOS, Google Play and web icon sets live in apps/mobile/icons/ (see its README).
"""
import io, os, sys
import cairosvg
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'src')
SPLASH_BG = (10, 15, 36)   # #0a0f24, the app shell's night blue (matches the home screen)
DENS = {'mdpi': 1, 'hdpi': 1.5, 'xhdpi': 2, 'xxhdpi': 3, 'xxxhdpi': 4}
FG_SCALE = 2 / 3           # 1024 artwork fills the 72dp visible part of the 108dp adaptive layer


def svg(name, px):
    png = cairosvg.svg2png(url=os.path.join(SRC, name), output_width=px, output_height=px)
    return Image.open(io.BytesIO(png)).convert('RGBA')


def centred(img, canvas):
    out = Image.new('RGBA', (canvas, canvas), (0, 0, 0, 0))
    o = (canvas - img.width) // 2
    out.paste(img, (o, o), img)
    return out


def mask(img, shape):
    ss = 4
    w = img.width * ss
    m = Image.new('L', (w, w), 0)
    d = ImageDraw.Draw(m)
    if shape == 'circle':
        d.ellipse([0, 0, w - 1, w - 1], fill=255)
    else:
        d.rounded_rectangle([0, 0, w - 1, w - 1], radius=int(w * 0.18), fill=255)
    out = img.copy()
    out.putalpha(m.resize(img.size, Image.LANCZOS))
    return out


def round_icon(px):
    """Full icon (sky, sun, track) cut to a circle, as Android 12+ shows it on the splash."""
    return mask(svg('full.svg', px), 'circle')


def splash(w, h):
    img = Image.new('RGBA', (w, h), SPLASH_BG + (255,))
    s = int(min(w, h) * 0.42)
    ic = round_icon(s)
    img.paste(ic, ((w - s) // 2, (h - s) // 2), ic)
    return img.convert('RGB')


def status_icon(img, px):
    """Status-bar / notification icon: the monochrome silhouette, cropped tight, white on clear, 24dp."""
    a = img.split()[-1]
    box = a.getbbox()
    a = a.crop(box)
    side = max(a.size)
    sq = Image.new('L', (side, side), 0)
    sq.paste(a, ((side - a.width) // 2, (side - a.height) // 2))
    inner = round(px * 20 / 24)          # 2dp of air on each side, as Android's icon grid asks
    al = Image.new('L', (px, px), 0)
    al.paste(sq.resize((inner, inner), Image.LANCZOS), ((px - inner) // 2, (px - inner) // 2))
    out = Image.new('RGBA', (px, px), (255, 255, 255, 255))
    out.putalpha(al)
    return out


def write_status_icons(res, src):
    for name, f in DENS.items():
        d = os.path.join(res, f'drawable-{name}')
        os.makedirs(d, exist_ok=True)
        status_icon(src, round(24 * f)).save(os.path.join(d, 'ic_stat_parkloop.png'))


def main(res):
    for name, f in DENS.items():
        d = os.path.join(res, f'mipmap-{name}')
        os.makedirs(d, exist_ok=True)
        layer, legacy = round(108 * f), round(48 * f)
        inner = round(layer * FG_SCALE)
        svg('background-android.svg', layer).convert('RGB').save(os.path.join(d, 'ic_launcher_background.png'))
        centred(svg('foreground.svg', inner), layer).save(os.path.join(d, 'ic_launcher_foreground.png'))
        centred(svg('monochrome.svg', inner), layer).save(os.path.join(d, 'ic_launcher_monochrome.png'))
        full = svg('full.svg', legacy)
        mask(full, 'rounded').save(os.path.join(d, 'ic_launcher.png'))
        mask(full, 'circle').save(os.path.join(d, 'ic_launcher_round.png'))
    anydpi = os.path.join(res, 'mipmap-anydpi-v26')
    os.makedirs(anydpi, exist_ok=True)
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
           '    <background android:drawable="@mipmap/ic_launcher_background"/>\n'
           '    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n'
           '    <monochrome android:drawable="@mipmap/ic_launcher_monochrome"/>\n'
           '</adaptive-icon>\n')
    for n in ('ic_launcher.xml', 'ic_launcher_round.xml'):
        open(os.path.join(anydpi, n), 'w').write(xml)
    # Android 12+ splash: the system shows this drawable masked to a circle 2/3 of its size.
    nodpi = os.path.join(res, 'drawable-nodpi')
    os.makedirs(nodpi, exist_ok=True)
    centred(svg('full.svg', 768), 1152).save(os.path.join(nodpi, 'splash_icon.png'))
    # Older Android versions and the Capacitor splash: full-screen images.
    sizes = {'mdpi': (320, 480), 'hdpi': (480, 800), 'xhdpi': (720, 1280), 'xxhdpi': (960, 1600), 'xxxhdpi': (1280, 1920)}
    for name, (w, h) in sizes.items():
        for orient, (W, H) in (('port', (w, h)), ('land', (h, w))):
            d = os.path.join(res, f'drawable-{orient}-{name}')
            os.makedirs(d, exist_ok=True)
            splash(W, H).save(os.path.join(d, 'splash.png'))
    splash(480, 320).save(os.path.join(res, 'drawable', 'splash.png'))
    write_status_icons(res, svg('monochrome.svg', 1024))
    print('icons and splash screens written to', res)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'apps/mobile/android/app/src/main/res')
