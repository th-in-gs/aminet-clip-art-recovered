"""Dress the site up as a flyer run off by a school office in 1995, using clip art from the collection."""
import io
import os
import random
import re
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw

from convert import svg_1bit

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Page: paper colour, border motif, picture beside the heading. A second copy is flipped, as was the custom.
LOOK = {
    'index': ('gold', 'star', None),
    'readme': ('cream', 'owl', 'corrected-size/Borders3/perplex'),
    'readmes': ('cream', 'owl', 'corrected-size/Borders4/typewriter0'),
    'view': ('cream', 'star', None),
    'Borders1': ('blue', 'key', 'corrected-size/Borders1/bird3'),
    'Borders2': ('blue', 'braid', 'corrected-size/Borders2/cigarfrog'),
    'Borders3': ('blue', 'flower', 'corrected-size/Borders3/funnynews'),
    'Borders4': ('blue', 'rose', 'corrected-size/Borders4/teddy0'),
    'eps-borders': ('blue', 'paws', 'preview/eps-borders/housbrdr'),
    'Holiday1': ('pink', 'pumpkin', 'corrected-size/Holiday1/halloween07'),
    'Holiday2': ('pink', 'heart', 'corrected-size/Holiday2/luckydog'),
    'eps-holiday': ('pink', 'shamrock', 'preview/eps-holiday/turkytng'),
    'Xmas1': ('green', 'tree', 'corrected-size/Xmas1/bird'),
    'Xmas2': ('green', 'tree', 'corrected-size/Xmas2/santa06'),
    'Xmas3': ('green', 'tree', 'corrected-size/Xmas3/snowman2'),
    'ChristmasClip1': ('green', 'goldstar', 'corrected-size/ChristmasClip1/Rein'),
    'ChristmasClip2': ('green', 'goldstar', 'corrected-size/ChristmasClip2/Penguin'),
    'pieces': ('lilac', 'star', 'corrected-size/Borders4/scissors'),
    'repairs': ('salmon', 'star', 'corrected-size/Borders3/frustr_man'),
}
LEFTWARD = {'perplex', 'cigarfrog', 'bird', 'Rein'}  # heading pictures that face left, flipped on the left side so that both face the heading
# Border motif: picture, and the part of it to use.
MOTIFS = {
    'star': ('corrected-size/Borders4/star1', None),
    'pumpkin': ('corrected-size/Holiday1/halloween20', None), 'heart': ('corrected-size/Holiday1/heart0', None),
    'shamrock': ('preview/eps-holiday/shamrck1', None), 'tree': ('corrected-size/Holiday1/christmas01', None),
    'owl': ('corrected-size/Borders3/owlhoot', None),
    'goldstar': ('corrected-size/ChristmasClip1/Star7', None),
}


def flower_border(path):
    """A whole frame from the corner ornament on Borders3/flower09: its hairlines carried on to meet flipped copies in the other corners."""
    zoom, blank = 2, 6  # blank: empty edge to trim
    drawn = subprocess.run(['rsvg-convert', '--unlimited', '-z', str(zoom), os.path.join(REPO, 'pieces', 'Borders3', 'flower09-01.svg')], check=True, capture_output=True).stdout
    corner = Image.open(io.BytesIO(drawn)).getchannel('A')
    w, h = corner.size
    pen = ImageDraw.Draw(corner)
    # The lines are one pixel wide. They fray into dashes near the end, and the tracing tapers them, so redraw them from where they come clear of the leaves.
    for y, start in ((38, 174), (42, 176), (87, 252), (90, 252)):
        pen.rectangle((start * zoom, y * zoom, w, (y + 1) * zoom - 1), fill=255)
    for x, start in ((29, 360), (32, 360), (77, 432), (80, 432)):
        pen.rectangle((x * zoom, start * zoom, (x + 1) * zoom - 1, h), fill=255)
    corner = corner.crop((blank * zoom, blank * zoom, w, h))
    w, h = corner.size
    gap = 8
    frame = Image.new('L', (w * 2 + gap, h * 2 + gap))
    frame.paste(corner.crop((w - 1, 0, w, h)).resize((gap, h)), (w, 0))
    frame.paste(corner.crop((0, h - 1, w, h)).resize((w, gap)), (0, h))
    frame.paste(corner, (0, 0))
    half = frame.crop((0, 0, w + gap, h + gap))
    for flips, at in (((Image.Transpose.FLIP_LEFT_RIGHT,), (w, 0)), ((Image.Transpose.FLIP_TOP_BOTTOM,), (0, h)),
                      ((Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.FLIP_TOP_BOTTOM), (w, h))):
        im = half
        for f in flips:
            im = im.transpose(f)
        frame.paste(im, at)
    ink = Image.new('LA', frame.size)
    ink.putalpha(frame.point(lambda v: v // 17 * 17))
    ink.save(path, optimize=True)


def braid_border(path):
    """A frame of any size from Borders2/border46, a leafy strand and a beaded one twisted together: a stretch of braid to repeat, cut where it matches itself."""
    ink = np.asarray(Image.open(os.path.join(REPO, 'corrected-size', 'Borders2', 'border46.png')).convert('RGBA'))[..., 3] > 0
    h, w = ink.shape
    deep, turn, zoom = 24, 53, 6  # the braid's strip, the length of one full turn, and pixels to draw for each original one
    top, bottom, left, right = ink[:deep], ink[-deep:], ink[:, :deep], ink[:, -deep:]

    def differ(a, b):
        return int((a != b).sum())
    # Same cuts above and below, because a frame has to have the same width of corner at both.
    x0, x1 = min(((a, b) for a in range(30, 44) for b in range(136, 150)), key=lambda c: sum(
        differ(s[:, c[0] - 1], s[:, c[0] + turn - 1]) + differ(s[:, c[0]], s[:, c[0] + turn]) + differ(s[:, c[0] + turn], s[:, c[1]]) + differ(s[:, c[0] + turn - 1], s[:, c[1] - 1])
        for s in (top, bottom)))

    def upright(strip, side, y):
        """The stretch of a turned strip that best joins a side at y."""
        best = None
        for start in range(x0 - 4, x0 + 5):  # near a crossing, so that the strands keep taking turns on the outside
            for shift in range(-3, 4):
                t = np.roll(np.rot90(strip[:, start:start + turn], -1), shift, 1)
                score = differ(side[y - 1], t[-1]) + differ(side[y], t[0]) + differ(side[y - 1], np.roll(np.rot90(strip, -1), shift, 1)[start - 1]) + differ(t[-1], t[0]) // 2
                if best is None or score < best[0]:
                    best = score, t
        return best
    y0 = min(range(34, 46), key=lambda y: upright(top, right, y)[0] + upright(bottom, left, y)[0])
    # Trace a frame with three stretches on each side, then keep the middle one, so that the joins are smooth too.
    big = np.zeros((h + 3 * turn, w - (x1 - x0) + 3 * turn), bool)
    H, W = big.shape
    big[:y0, :x0], big[:y0, x1 - w:] = ink[:y0, :x0], ink[:y0, x1:]
    big[y0 - h:, :x0], big[y0 - h:, x1 - w:] = ink[y0:, :x0], ink[y0:, x1:]
    for i in range(3):
        x, y = x0 + i * turn, y0 + i * turn
        big[:deep, x:x + turn], big[-deep:, x:x + turn] = top[:, x0:x0 + turn], bottom[:, x0:x0 + turn]
        big[y:y + turn, :deep], big[y:y + turn, -deep:] = upright(bottom, left, y0)[1], upright(top, right, y0)[1]
    # Fill in where pixels touch only at a corner, or the tracing would break the strands there.
    a, b, c, d = big[:-1, :-1], big[:-1, 1:], big[1:, :-1], big[1:, 1:]
    down, up = a & d & ~b & ~c, b & c & ~a & ~d
    big[:-1, 1:] |= down
    big[:-1, :-1] |= up
    with tempfile.TemporaryDirectory() as td:
        svg = os.path.join(td, 'braid.svg')
        svg_1bit(big, W, H, svg, 'braid', td, 'braid')
        drawn = Image.open(io.BytesIO(subprocess.run(['rsvg-convert', '-z', str(zoom), svg], check=True, capture_output=True).stdout)).getchannel('A')
    keep = [np.r_[:a * zoom, (a + turn) * zoom:(a + 2 * turn) * zoom, (a + 3 * turn) * zoom:n * zoom] for a, n in ((y0, H), (x0, W))]
    small = Image.fromarray(np.asarray(drawn)[np.ix_(*keep)])
    small = small.resize((small.width // 2, small.height // 2), Image.LANCZOS)
    save(small.point(lambda v: v // 17 * 17), path)
    return y0, w - x1, h - y0, x0  # depth of the corners: top, right, bottom, left


def load(src):
    return np.asarray(Image.open(os.path.join(REPO, 'corrected-size', src + '.png')).convert('RGBA'))[..., 3] > 0


def save(alpha, path):
    out = Image.new('LA', alpha.size)
    out.putalpha(alpha)
    out.save(path, optimize=True)


def key_border(path):
    """The Greek key of Borders1/border26, which repeats every 48 pixels and only needs cutting."""
    ink = load('Borders1/border26')[7:673, 12:541]
    h, w = ink.shape
    top, right, bottom, left, turn = 49, 96, 94, 49, 48
    ink = ink[np.r_[:top + turn, h - bottom:h]][:, np.r_[:left + turn, w - right:w]]
    save(Image.fromarray((ink * 255).astype(np.uint8)).resize((ink.shape[1] * 3, ink.shape[0] * 3), Image.NEAREST), path)
    return top, right, bottom, left


def rose_border(path):
    """Borders4/rose0 is one corner: a thorny stem climbing the left side, and roses growing from it to the right. Make it a frame: the top row turned upside down for the bottom, so that it runs back to the left, and the stem mirrored on the right."""
    ink = load('Borders4/rose0')
    deep, side, margin = 76, 60, 7

    def cut(strip, starts, turns):
        """The quietest place where the pattern looks the same one turn later."""
        def near(x):
            return strip[:, x - 2:x + 2]
        return min(((a, t) for a in starts for t in turns), key=lambda c: int((near(c[0]) != near(sum(c))).sum() * 2 + near(c[0]).sum() + near(sum(c)).sum()))
    x0, tx = cut(ink[:deep], range(56, 80), range(66, 75))
    y0, ty = cut(ink[:, :side].T, range(deep, 86), range(158, 180))
    last = min(range(x0 + 3 * tx - 5, x0 + 3 * tx + 6), key=lambda x: int((ink[:deep, x - 4:x + 4] != ink[:deep, x0 + tx - 4:x0 + tx + 4]).sum()))  # where the last rose starts
    end = ink[:deep, last:]
    end = end[:, :np.flatnonzero(end.any(0))[-1] + 1 + margin]
    end = np.pad(end, ((0, 0), (0, x0 - end.shape[1])))  # as wide as the first corner, because each will be above the other
    row = np.hstack([ink[:deep, :x0]] + [ink[:deep, x0:x0 + tx]] * 3 + [end])
    W, H = row.shape[1], 2 * y0 + 3 * ty
    big = np.zeros((H, W), bool)
    big[:deep] = row
    stem = np.vstack([ink[y0:y0 + ty, :side]] * 3)
    big[y0:y0 + 3 * ty, :side] = stem
    big[y0:y0 + 3 * ty, W - side:] = stem[:, ::-1]
    big[deep - 8:y0, W - 42:W - 28] |= ink[deep - 8:y0, 28:42][:, ::-1]  # joins the right stem to the end of the garland
    big[H - y0:] = big[:y0][::-1, ::-1]
    with tempfile.TemporaryDirectory() as td:  # trace three of each, then keep the middle one, so that the joins are smooth too
        svg = os.path.join(td, 'rose.svg')
        svg_1bit(big, W, H, svg, 'rose', td, 'rose')
        drawn = Image.open(io.BytesIO(subprocess.run(['rsvg-convert', '-z', '4', svg], check=True, capture_output=True).stdout)).getchannel('A')
    keep = [np.r_[:a * 4, (a + t) * 4:(a + 2 * t) * 4, (a + 3 * t) * 4:n * 4] for a, t, n in ((y0, ty, H), (x0, tx, W))]
    small = Image.fromarray(np.asarray(drawn)[np.ix_(*keep)])
    save(small.resize((small.width // 2, small.height // 2), Image.LANCZOS).point(lambda v: v // 17 * 17), path)
    return y0, x0, y0, x0


def paw_border(path):
    """The paw prints of eps-borders/catbordr, evenly spaced so that they can repeat, with the cat in its corner."""
    svg = os.path.join(REPO, 'vector', 'eps-borders', 'catbordr.svg')
    im = Image.open(io.BytesIO(subprocess.run(['rsvg-convert', '-z', '3', '-b', 'white', svg], check=True, capture_output=True).stdout)).convert('L')
    im = im.point(lambda v: 255 - v)
    ink = np.asarray(im) > 127
    h, w = ink.shape
    deep, step, first = 110, 83, 15  # the depth of a strip, from one paw to the next, and the space before the first one

    def paws(strip):
        """Start and end of each thing along a strip."""
        d = np.diff(np.r_[0, strip.any(0).astype(int), 0])
        return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))
    top, bottom, left, right = paws(ink[:deep]), paws(ink[-deep:]), paws(ink[:, :deep].T), paws(ink[:, -deep:].T)
    near, far = first + 2 * step, first - 5 + 4 * step
    size = near + 2 * step + far
    out = Image.new('L', (size, size))

    def put(slot, span, across, edge):
        """Copy one paw to the middle of its place along an edge, as far from the edge as it was."""
        a, b = int(span[0]) - 3, int(span[1]) + 3
        at = round(first + (slot + .5) * step - (b - a) / 2)
        a, at = max(a, 0), at + max(0, -a)
        if across:
            y, to = (h - deep, size - deep) if edge else (0, 0)
            piece, where = im.crop((a, y, b, y + deep)), (at, to)
        else:
            x, to = (w - deep, size - deep) if edge else (0, 0)
            piece, where = im.crop((x, a, x + (deep if edge else 98), b)), (to, at)  # the bottom row starts just beyond 98
        out.paste(255, where, piece)
    # Paws step in and out by turns, so odd ones go in odd places.
    for slot, i in enumerate((1, 2, 3, 14, 15, 16), 1):
        put(slot, top[i], True, False)
    for slot, i in enumerate((0, 1, 2, 3, 22, 23, 24, 25)):
        put(slot, left[i], False, False)
    for slot, i in enumerate((1, 2, 3), 1):
        put(slot, bottom[i], True, True)
    for slot, i in enumerate((0, 1, 2, 3)):
        put(slot, right[i], False, True)
    cat = im.crop((w - 330, h - 325, w, h))
    out.paste(255, (size - 330, size - 325), cat)
    save(out.point(lambda v: v // 17 * 17), path)
    return near, far, far, near


CORNERS = {'braid': (39, 41, 41, 35), 'key': (49, 96, 94, 49), 'rose': (76, 77, 76, 77), 'paws': (181, 342, 342, 181)}  # what style.css expects: the depth of the corners at top, right, bottom and left


def borders(folder):
    """Nine-patch images for CSS borders: the motif in every cell but the middle one. And specks of photocopier dirt."""
    cell = 132
    for name, (src, box) in MOTIFS.items():
        im = Image.open(os.path.join(REPO, src + '.png')).convert('RGBA')
        im = im.crop(box) if box else im
        if src.startswith('preview'):  # black on solid white
            clear = Image.new('RGBA', im.size)
            clear.putalpha(im.convert('L').point(lambda v: 255 - v))
            im = clear
        im = im.crop(im.getchannel('A').getbbox())
        im.thumbnail((112, 112), Image.LANCZOS)
        out = Image.new('RGBA', (cell * 3, cell * 3))
        for i in range(9):
            if i != 4:
                out.paste(im, (i % 3 * cell + (cell - im.width) // 2, i // 3 * cell + (cell - im.height) // 2))
        out.save(os.path.join(folder, f'edge-{name}.png'), optimize=True)
    corners = {
        'braid': braid_border(os.path.join(folder, 'edge-braid.png')),
        'key': key_border(os.path.join(folder, 'edge-key.png')),
        'rose': rose_border(os.path.join(folder, 'edge-rose.png')),
        'paws': paw_border(os.path.join(folder, 'edge-paws.png')),
    }
    assert corners == CORNERS, f'update CORNERS, and the numbers in style.css: {corners}'
    flower_border(os.path.join(folder, 'edge-flower.png'))
    rnd = random.Random(1995)
    specks = Image.new('LA', (700, 700))
    for _ in range(150):
        x, y, shade = rnd.randrange(698), rnd.randrange(698), rnd.randrange(40, 150)
        for dx, dy in rnd.choice([[(0, 0)], [(0, 0)], [(0, 0), (1, 0)], [(0, 0), (1, 0), (0, 1)]]):
            specks.putpixel((x + dx, y + dy), (0, shade))
    specks.save(os.path.join(folder, 'specks.png'), optimize=True)


def key(path):
    return os.path.splitext(os.path.basename(path))[0]


def classes(path):
    paper, edge, _ = LOOK[key(path)]
    return f'{paper} edge-{edge}'


def picture(src, up, cls=''):
    w, h = Image.open(os.path.join(REPO, src + '.png')).size
    return f'<img src="{up}{src}.png" width="{w}" height="{h}" alt=""' + (f' class="{cls}"' if cls else '') + '/>'


def dress(path, body, up):
    """Put the page's picture on both sides of its main heading."""
    src = LOOK[key(path)][2]
    if not src:
        return body
    left, right = ('flip', '') if key(src) in LEFTWARD else ('', 'flip')
    return re.sub(r'<h1.*?</h1>', lambda m: f'<div class="masthead">{picture(src, up, left)}{m[0]}{picture(src, up, right)}</div>', body, count=1, flags=re.S)


def overview(count, pieces, sheets, cards):
    def word_art(text):
        layer = '<text class="{}" transform="translate({})"><textPath href="#arch" startOffset="50%" textLength="900">' + text + '</textPath></text>'
        return ('<svg viewBox="0 0 1000 285" role="img" aria-label="Aminet clip art, recovered"><path id="arch" d="M35,258 Q500,48 965,258" fill="none"/>'
                + layer.format('shadow', '9,9') + layer.format('letters', '0,0') + '</svg>')
    return f'''<div class="top">
{picture('corrected-size/Borders3/paperboy', '', 'boy')}
{picture('corrected-size/Borders4/plane1', '', 'plane')}
<span class="boom" aria-hidden="true">{picture('corrected-size/Borders2/explosion1', '')}<b>{count}<br/>PIECES!!</b></span>
</div>
<h1 class="wordart">{word_art('AMINET CLIP ART')}<span aria-hidden="true">~ Recovered! ~</span></h1>
<p class="shout">Attention newsletter editors, party planners and Amiga owners!</p>
<p class="intro"><strong>{count} pieces</strong> of <strong>1980s and 1990s</strong> clip art from the Amiga file archive Aminet: page borders, blank signs, holidays and <em>a great deal</em> of Christmas.
Every picture is a <strong>PNG</strong>, and all but one are also vector art (<strong>SVG</strong>) that stays sharp at <u>any size</u>!</p>
<p class="intro">Drawn by people, decades ago. Recovered with <strong>AI</strong>, and a lot of human feedback and direction.</p>
<a class="sign stage-sign" href="sheets/readme.xhtml">{picture('corrected-size/Borders4/stage', '')}<span><strong>Read the Readme!</strong> Where the art came from, what was done to it, rights and technical details</span></a>
<h2 class="pick">Pick a set! Any set!</h2>
{cards}
<div class="signs">
<a class="sign scissors" href="sheets/pieces.xhtml">{picture('corrected-size/Borders4/scissors', '')}<span><strong>Cut-outs!</strong> {pieces} little pictures from {sheets} crowded sheets</span></a>
<a class="sign look" href="sheets/repairs.xhtml">{picture('corrected-size/Borders3/look1', '')}<span><strong>Before &amp; After!</strong> Squashed pictures put back in shape. <em>You won’t believe your eyes!</em></span></a>
</div>'''
