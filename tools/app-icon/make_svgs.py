"""Draw the ChronoPark app icon ("Orbit pin") as SVG layers in tools/app-icon/src/.

Original, generic artwork: a glossy map pin circled by an orbit ring with one rider on it.
No park logos, rides, characters or trademarks. Red is not used (it is the user's route in the app).

Usage: python3 tools/app-icon/make_svgs.py   (needs pillow and cairosvg)
Then:  python3 tools/app-icon/make_icons.py  to write the Android icons and splash screens.
"""
import base64, io, math, os
import cairosvg
from PIL import Image, ImageChops, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src')
H = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">'


def W(name, svg):
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, name), 'w').write(svg)


def stops(st):
    return ''.join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in st)


def pin_path(cx, cy, R, d):
    """Teardrop pin: circle of radius R at (cx, cy), tip d below the centre."""
    a = math.asin(R / d)
    tx, ty = R * math.cos(a), R * math.sin(a)
    return f'M{cx},{cy + d} L{cx - tx:.1f},{cy + ty:.1f} A{R},{R} 0 1 1 {cx + tx:.1f},{cy + ty:.1f} Z'


CX, CY = 512, 410               # pin head centre
HOLE = 84                       # pin hole radius (filled with the deep night blue)
RX, RY, RCY, TILT = 360, 104, 470, -16   # orbit ellipse
BG_STOPS = [(0, '#3a40b8'), (0.6, '#1e2470'), (1, '#0a0f2e')]


def background(r=720):
    return (H + f'<defs><radialGradient id="bg" cx="512" cy="470" r="{r}" gradientUnits="userSpaceOnUse">'
            f'{stops(BG_STOPS)}</radialGradient></defs><rect width="1024" height="1024" fill="url(#bg)"/>')


def parts(ring=('#ff9f43', '#ffd04a'), pin=('#ffffff', '#b9bfff'), back_opacity=0.7, hole='#1e2470'):
    """The mark's pieces, back to front: defs, back of the ring, pin, highlight, front of the ring with its rider."""
    pin_d = pin_path(CX, CY, 200, 400)
    t = math.radians(60)
    px, py = CX + RX * math.cos(t), RCY + RY * math.sin(t)
    c, s = math.cos(math.radians(TILT)), math.sin(math.radians(TILT))
    qx, qy = CX + (px - CX) * c - (py - RCY) * s, RCY + (px - CX) * s + (py - RCY) * c
    rot = f'rotate({TILT} {CX} {RCY})'
    return {
        'defs': ('<defs>'
                 f'<radialGradient id="pinG" cx="{CX}" cy="{CY}" r="330" fx="440" fy="310" gradientUnits="userSpaceOnUse">{stops([(0, pin[0]), (1, pin[1])])}</radialGradient>'
                 f'<linearGradient id="ring" x1="180" y1="0" x2="860" y2="0" gradientUnits="userSpaceOnUse">{stops([(0, ring[0]), (0.5, ring[1]), (1, ring[0])])}</linearGradient>'
                 '</defs>'),
        'back': f'<path d="M{CX - RX} {RCY} A{RX} {RY} 0 0 1 {CX + RX} {RCY}" transform="{rot}" stroke="url(#ring)" stroke-width="40" fill="none" opacity="{back_opacity}"/>',
        'pin': f'<path d="{pin_d}" fill="url(#pinG)"/>',
        'hole': f'<circle cx="{CX}" cy="{CY}" r="{HOLE}" fill="{hole}"/>',
        'shine': f'<path d="M{CX - 120} {CY - 130} A170 170 0 0 1 {CX + 40} {CY - 180}" stroke="#ffffff" stroke-width="22" stroke-linecap="round" fill="none" opacity="0.9"/>',
        'front': (f'<path d="M{CX + RX} {RCY} A{RX} {RY} 0 0 1 {CX - RX} {RCY}" transform="{rot}" stroke="url(#ring)" stroke-width="44" fill="none"/>'
                  f'<circle cx="{qx:.1f}" cy="{qy:.1f}" r="46" fill="#ffffff"/><circle cx="{qx:.1f}" cy="{qy:.1f}" r="22" fill="{ring[0]}"/>'),
    }


def mark(**kw):
    p = parts(**kw)
    return p['defs'] + p['back'] + p['pin'] + p['hole'] + p['shine'] + p['front']


def alpha(svg_body):
    png = cairosvg.svg2png(bytestring=(H + svg_body + '</svg>').encode(), output_width=1024, output_height=1024)
    return Image.open(io.BytesIO(png)).convert('RGBA').split()[-1]


def monochrome():
    """Themed-icon silhouette: pin and ring in one colour, with gaps where they cross."""
    p = parts(back_opacity=1)
    pin, back, front = alpha(p['defs'] + p['pin']), alpha(p['defs'] + p['back']), alpha(p['defs'] + p['front'])
    hole = alpha(p['hole'])
    grow = lambda a: a.filter(ImageFilter.MaxFilter(41))
    a = ImageChops.lighter(ImageChops.subtract(ImageChops.subtract(pin, hole), grow(front)), ImageChops.subtract(back, grow(pin)))
    a = ImageChops.lighter(a, front)
    im = Image.new('RGBA', (1024, 1024), (255, 255, 255, 0))
    im.putalpha(a)
    b = io.BytesIO()
    im.save(b, 'PNG')
    d = base64.b64encode(b.getvalue()).decode()
    return ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1024 1024" width="1024" height="1024">'
            f'<image width="1024" height="1024" xlink:href="data:image/png;base64,{d}"/></svg>')


def main():
    W('background.svg', background() + '</svg>')
    # Android shows only the middle 2/3 of the 108dp background layer: shrink the glow to match.
    W('background-android.svg', background(480) + '</svg>')
    W('foreground.svg', H + mark() + '</svg>')
    W('full.svg', background() + mark() + '</svg>')
    # iOS dark: same mark; the back of the ring a little brighter so it shows on near-black.
    W('dark.svg', H + mark(back_opacity=0.85, hole='#0a0f2e') + '</svg>')
    W('monochrome.svg', monochrome())


if __name__ == '__main__':
    main()
