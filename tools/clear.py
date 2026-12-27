"""Make the white page around a colour picture transparent, without leaving a pale halo, and all white in a black-and-white one.

White that touches the edge of the page is cleared; white enclosed by the drawing (snow, faces, blank panels) stays solid.
In the scanned pictures the outline fades into the page over a few pixels. Each of those is taken to be outline colour mixed
with white paper: it gets the colour of the nearby outline, and is made as transparent as it was white.
"""
import re
import tempfile

import numpy as np
from PIL import Image, ImageDraw

from convert import packed, run_potrace, svg_color
from dots import save_colour
from pieces import label

SCANNED = 30  # pictures with at least this many colours are scans with soft edges
NEAR = 24     # how far from white the page of a scan may stray
WHITE = 0xFFFFFF
# Pictures on a coloured page. A single flat colour is cleared wherever it appears; the plane's sky is a mixture of two.
PAGES = {
    'Borders1/boom0': [0x0000AB], 'Borders1/boom1': [0x0000AB], 'Borders2/explosion1': [0x0000AB], 'Borders2/explosion2': [0x0000AB],
    'Borders3/jet': [0x0000FF], 'Borders3/liner': [0x0087FF], 'Borders4/plane0': [0x32FFFF, 0xC8FFFF],
}
# Checked by eye, in pixels of the corrected picture. A point in each enclosed white patch that is really a gap:
GAPS = {
    'Borders1/beer': [(58, 290), (190, 293), (125, 318), (223, 164), (213, 243), (68, 343), (111, 279)],
    'Borders2/candles': [(159, 235)],
    'Borders2/dragons': [(395, 112), (132, 429), (206, 126), (321, 443), (271, 131), (256, 448), (241, 94), (286, 411)],
    'Borders3/oz': [(808, 126), (817, 175), (261, 239), (810, 241)],
    'ChristmasClip1/Angel2': [(190, 188)],
    'ChristmasClip1/Candles': [(267, 308), (33, 316), (99, 257), (315, 367), (300, 367)],
    'ChristmasClip1/FChristmas': [(190, 251), (338, 62), (349, 90), (297, 44), (322, 87)],
    'ChristmasClip1/FirTree': [(257, 262)],
    'ChristmasClip1/HotAirBalloon': [(165, 492), (384, 478)],
    'ChristmasClip1/Rein': [(100, 272), (128, 287), (159, 273)],
    'ChristmasClip1/Squirrel': [(222, 183)],
    'ChristmasClip1/WoodHorse': [(155, 190), (237, 165), (119, 224), (203, 223), (108, 206), (49, 199)],
    'ChristmasClip2/Angel3': [(176, 180)],
    'ChristmasClip2/Bells': [(295, 174)],
    'ChristmasClip2/Bowls2': [(171, 119), (97, 108), (100, 201), (162, 211)],
    'ChristmasClip2/Cat': [(186, 109)],
    'ChristmasClip2/Heart1': [(87, 96)],
    'ChristmasClip2/Heart5': [(83, 79)],
    'ChristmasClip2/Heart8': [(138, 65)],
    'ChristmasClip2/LetterBox': [(140, 411), (244, 372)],
    'ChristmasClip2/Present': [(203, 79), (160, 133), (314, 124), (254, 66)],
    'ChristmasClip2/Skater': [(38, 380), (32, 408), (89, 508), (112, 505), (134, 495), (150, 482)],
    'ChristmasClip2/Sledge': [(302, 334), (100, 388), (46, 340), (49, 383), (154, 364), (196, 350), (143, 389)],
    'ChristmasClip2/Snowman1': [(102, 137)],
    'ChristmasClip2/Snowman2': [(76, 186)],
}
# Lines that close breaks in an outline, where the page would leak into the drawing:
BARRIERS = {
    'ChristmasClip1/Angel2': [[(112, 286), (117, 296), (123, 304)], [(179, 337), (197, 336), (213, 329)], [(255, 280), (257, 265), (256, 252), (251, 238)],
                              [(166, 193), (177, 194)], [(139, 189), (158, 188), (174, 184)]],
    'ChristmasClip2/Skater': [[(181, 90), (172, 87)]],
}


def page(rgb, name):
    """The cleared area: white joined to the edge of the page, plus the listed gaps."""
    white = (255 - rgb.astype(int)).max(2) <= (NEAR if scanned(rgb) else 0)
    if name in PAGES:
        white = np.isin(packed(rgb), PAGES[name])
        if len(PAGES[name]) == 1:
            return white
    if name in BARRIERS:
        lines = Image.fromarray(np.zeros(white.shape, np.uint8))
        for points in BARRIERS[name]:
            ImageDraw.Draw(lines).line(points, fill=1)
        white &= np.asarray(lines) == 0
    lab, _ = label(np.pad(white, 1, constant_values=True), corners=False)
    edge, lab = lab[0, 0], lab[1:-1, 1:-1]
    out = lab == edge
    for x, y in GAPS.get(name, ()):
        assert lab[y, x] and lab[y, x] != edge, (name, x, y)
        out |= lab == lab[y, x]
    if scanned(rgb):  # specks of dirt on the page
        lab, n = label(~out)
        out |= np.bincount(lab.ravel(), minlength=n + 1)[lab] <= 12
    return out


def black_only(png):
    """Make every white pixel of a black-and-white PNG transparent, as in its SVG."""
    im = Image.open(png)
    assert im.mode == '1', png
    im = Image.fromarray(np.asarray(im).astype(np.uint8), 'P')
    im.putpalette([0, 0, 0, 255, 255, 255])
    im.save(png, optimize=True, bits=1, transparency=1)


def scanned(rgb):
    return len(np.unique(packed(rgb))) >= SCANNED


def soft_edge(rgb, out, steps=5, reach=3):
    """Return colours without the white mixed into them, and opacity from 0 to 1."""
    d = 255 - rgb.astype(float)
    dark = d.max(2)
    h, w = dark.shape
    # walk inwards from the page for as long as the picture keeps getting darker
    seen, new = out.copy(), out
    for _ in range(steps):
        p = np.pad(np.where(new, dark, 999), 1, constant_values=999)
        near = np.min([p[1 + y:h + 1 + y, 1 + x:w + 1 + x] for y in (-1, 0, 1) for x in (-1, 0, 1) if x or y], axis=0)
        new = ~seen & (near < 225) & (dark >= near - 4) & (dark > NEAR)
        seen |= new
    colour, alpha = rgb.copy(), np.where(out, 0., 1.)
    ink = np.pad(np.where(out, -1, d.sum(2)), reach, constant_values=-1)
    n = 2 * reach + 1
    for y, x in np.argwhere(seen & ~out):
        i = int(ink[y:y + n, x:x + n].argmax())
        yy, xx = y + i // n - reach, x + i % n - reach
        share = d[y, x] @ d[yy, xx] / (d[yy, xx] @ d[yy, xx])
        if share < 1:
            colour[y, x], alpha[y, x] = rgb[yy, xx], share
    return colour, alpha


def runs(mask):
    """Path data covering a mask pixel by pixel, one rectangle to a run."""
    out = []
    for y, row in enumerate(mask):
        d = np.diff(np.r_[0, row.astype(np.int8), 0])
        out += [f'M{a} {y}h{b - a}v1h{a - b}z' for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1))]
    return ''.join(out)


def apply(png, svg, name, exact, left, top):
    """Clear the finished PNG and SVG. left and top say how much the picture has been cropped. Returns False if there is no white page."""
    rgb = np.asarray(Image.open(png).convert('RGB'))
    out = page(rgb, name)
    if not out.any():
        return False
    colour, alpha = soft_edge(rgb, out) if scanned(rgb) else (rgb.copy(), np.where(out, 0., 1.))
    colour[out] = 0
    Image.fromarray(np.dstack([colour, (alpha * 255).round().astype(np.uint8)])).save(png, optimize=True)
    h, w = out.shape
    with tempfile.TemporaryDirectory() as td:
        if scanned(rgb):  # vector edges are sharp, so keep the outline up to where it is half transparent
            out = alpha < .5
            colour[out] = 255
            svg_color(colour, w, h, svg, f'{name} (traced from Aminet ILBM)', td, 'img', light_first=True)
            left = top = 0
        elif len(PAGES.get(name, '1')) > 1:
            save_colour(np.where(out[..., None], 255, rgb).astype(np.uint8), svg, f'{name} (traced from Aminet ILBM)')
            left = top = 0
        # white shapes for the enclosed white only, reaching one pixel under the ink so that no white shows at the edge
        white = (colour == 255).all(2) & ~out
        if exact:
            under = f'<path fill="#ffffff" transform="translate({left},{top})" d="{runs(white)}"/>\n'
        else:
            p = np.pad(white, 1)
            white = (p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]) & ~out
            under = f'<g fill="#ffffff" transform="translate({left},{top + h}) scale(0.1,-0.1)">\n' + '\n'.join(f'<path d="{d}"/>' for d in run_potrace(white, td, 'white', turdsize=0)) + '\n</g>\n'
    base = PAGES[name][0] if len(PAGES.get(name, '')) == 1 else WHITE
    if base != WHITE:
        under = ''
    s, n = re.subn(rf'<rect [^>]*fill="#{base:06x}"/>\n?', lambda m: under, open(svg, encoding='utf-8').read(), count=1)
    assert n == 1, svg
    with open(svg, 'w', encoding='utf-8') as fh:
        fh.write(s)
    return True
