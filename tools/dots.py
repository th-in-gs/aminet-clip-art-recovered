"""Trace pictures shaded with single dots: smooth outlines, with the dots kept as dots.

An outline tracer has nothing to follow in a patch of separate pixels, so it drops them or fuses them into worms.
Here the picture is taken apart first. Isolated dots become small circles, areas of dense dots are traced without
joining neighbours, and only what is left is traced as ordinary outlines.
"""
import os
import re
import subprocess
import tempfile

import numpy as np

from convert import packed, rgb_hex, run_potrace, svg_color, write_pbm
from pieces import label

# A picture whose shading only holds together when dotted areas are recognised more readily.
EAGER = {'Xmas3/sleigh_d'}
# Pictures shaded like photographs, chosen by eye. Their irregular dots would be traced as swirls, so busy areas count as
# dotted too. Fine line art must stay out of this list: the same rule breaks lace, pine needles and engraving into bits.
SHADED = {
    'Borders3/flower09', 'Borders4/sandwichman0', 'Holiday1/birthday0', 'Holiday1/children', 'Holiday1/christmas12',
    'Holiday1/easter12', 'Holiday1/hallelujah', 'Holiday1/halloween03', 'Holiday1/halloween04', 'Holiday1/halloween11',
    'Holiday2/holy_spirit', 'Holiday2/house', 'Holiday2/july4th', 'Holiday2/liberty0', 'Holiday2/mothers_day1',
    'Holiday2/snowman', 'Holiday2/valentines0', 'Xmas1/doll1', 'Xmas2/santa12', 'Xmas2/santa13', 'Xmas2/santa14',
    'Xmas3/santa_pipe1', 'Xmas3/snowman4',
}
R = .564  # a circle of this radius covers as much as one pixel


def around(m):
    p = np.pad(m, 1, mode='edge')
    return p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]


def box(a, r=2):
    """Mean over a square of side 2r + 1."""
    n = 2 * r + 1
    c = np.pad(np.pad(a.astype(np.float64), r, mode='reflect').cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    return (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / n ** 2


def spread(m, r=1):
    return box(m, r) > 1e-9


def close(m):
    return ~spread(~spread(m))


def big_enough(m, least, corners=True):
    lab, n = label(m, corners)
    return m & (np.bincount(lab.ravel(), minlength=n + 1)[lab] >= least)


def solid(m, least=14):
    """Strokes at least two pixels thick, and of some size."""
    p = np.pad(m, 1)
    squares = p[:-1, :-1] & p[:-1, 1:] & p[1:, :-1] & p[1:, 1:]
    return big_enough(squares[:-1, :-1] | squares[:-1, 1:] | squares[1:, :-1] | squares[1:, 1:], least)


def busy_area(ink):
    """Irregular shading: ink and paper change places often both across and down, apart from solid strokes."""
    up, down, left, right = around(ink)
    across = box(((ink != left).astype(float) + (ink != right)) / 2)
    along = box(((ink != up).astype(float) + (ink != down)) / 2)
    busy = (np.minimum(across, along) > .3) & (across + along > .8)
    busy = spread(big_enough(~spread(~busy), 40))
    return busy & ~solid(ink) & ~solid(~ink)


def dotted_area(ink, alone, eager):
    if not eager:
        return big_enough(close(box(alone) > .36), 14)
    up, down, left, right = around(ink)
    across = ((ink != left).astype(float) + (ink != right)) / 2
    along = ((ink != up).astype(float) + (ink != down)) / 2
    core = (np.minimum(box(across), box(along)) > .4) & (box(across) + box(along) > .98)
    return big_enough(close(spread(core, 2) & ((across + along >= 1) | alone)), 30)


def circles(where, h):
    """Circle outlines in potrace's coordinates: ten units to a pixel, measured upwards."""
    r = R * 10
    return ' '.join(f'M{x * 10 + 5 - r:.1f} {(h - y) * 10 - 5}a{r:.2f} {r:.2f} 0 1 0 {2 * r:.2f} 0a{r:.2f} {r:.2f} 0 1 0 {-2 * r:.2f} 0z' for y, x in np.argwhere(where))


def trace(ink, name=''):
    """Return SVG path data for the picture, in potrace's coordinates."""
    h = ink.shape[0]
    n4 = around(ink)
    p = np.pad(ink, 1, mode='edge')
    corners = sum((d == ink).astype(int) for d in (p[:-2, :-2], p[:-2, 2:], p[2:, :-2], p[2:, 2:]))
    alone = np.logical_and.reduce([v != ink for v in n4])
    area = dotted_area(ink, alone, name in EAGER)
    if name in SHADED:
        area |= busy_area(ink)
    single = alone & (corners == 0) & ~area
    black = ink & single
    rest = ink & ~area & ~black
    # a white dot is filled in for tracing and then cut back out, if solid ink surrounds it
    white = ~ink & single & np.logical_and.reduce(around(rest))
    rest |= white
    out = []
    with tempfile.TemporaryDirectory() as td:
        if rest.any():
            out += run_potrace(rest, td, 'rest', turdsize=0)
        if area.any() and (ink & area).any():
            pbm, svg = os.path.join(td, 'a.pbm'), os.path.join(td, 'a.svg')
            write_pbm(ink & area, pbm)
            subprocess.run(['potrace', '-s', '-t', '0', '-a', '1.0', '-O', '0.2', '-u', '10', '--flat', '-z', 'majority' if name in SHADED else 'white', '-o', svg, pbm], check=True)
            out += re.findall(r'<path d="([^"]+)"', open(svg, encoding='latin-1').read())
    if white.any():
        assert out
        out[0] += ' ' + circles(white, h)
    if black.any():
        out.append(circles(black, h))
    return out


def save(ink, path, title, name=''):
    h, w = ink.shape
    body = '\n'.join(f'<path d="{d}"/>' for d in trace(ink, name))
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n<title>{title}</title>\n'
                 f'<g fill="#000000" fill-rule="evenodd" transform="translate(0,{h}) scale(0.1,-0.1)">\n{body}\n</g>\n</svg>\n')


def lone(keys):
    """Pixels unlike all four neighbours, and how many of their corners match them."""
    p = np.pad(keys, 1, mode='edge')
    alone = np.logical_and.reduce([v != keys for v in around(keys)])
    corners = sum((d == keys).astype(int) for d in (p[:-2, :-2], p[:-2, 2:], p[2:, :-2], p[2:, 2:]))
    return alone, corners


def commonest(keys, colours, r=3, among=None):
    """The commonest colour around each pixel. On a tie, the lighter one."""
    best, out = np.full(keys.shape, -1.), np.zeros_like(keys)
    for c in sorted(colours, key=lambda c: -sum(rgb_of(c))):
        share = box((keys == c) if among is None else (keys == c) & among, r)
        better = share > best + .06
        best[better], out[better] = share[better], c
    return out


def rgb_of(c):
    return int(c) >> 16 & 255, int(c) >> 8 & 255, int(c) & 255


def save_colour(rgb, path, title):
    """The same idea in colour: smooth shapes underneath, and the dots put back on top."""
    keys = packed(rgb)
    h, w = keys.shape
    alone, corners = lone(keys)
    area = big_enough(close(box(alone) > .36), 14)
    single = alone & (corners == 0) & ~area
    colours = np.unique(keys)
    base = commonest(keys, colours, 3, area)
    # outlines and flat patches that a dotted area has run into are not dots
    for c in colours:
        area &= ~big_enough(keys == c, 8, corners=False)
    under = np.where(area, base, keys)
    under = np.where(single, commonest(keys, colours, 1), under)
    with tempfile.TemporaryDirectory() as td:
        svg_color(np.stack([under >> 16 & 255, under >> 8 & 255, under & 255], -1).astype(np.uint8), w, h, path, title, td, 'img')
        top = []
        for c in colours:
            ds = []
            here = area & (keys == c) & (under != c)
            if (here & ~alone).any():
                ds += run_potrace(here & ~alone, td, 'dots', turdsize=0, join='white')
            here = here & alone | single & (keys == c)
            if here.any():
                ds.append(circles(here, h))
            if ds:
                top.append(f'<g fill="{rgb_hex(rgb_of(c))}" transform="translate(0,{h}) scale(0.1,-0.1)">\n' + '\n'.join(f'<path d="{d}"/>' for d in ds) + '\n</g>\n')
    text = open(path, encoding='utf-8').read()
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text.replace('</svg>', ''.join(top) + '</svg>'))
