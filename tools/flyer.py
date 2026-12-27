"""Dress the site up as a flyer run off by a school office in 1995, using clip art from the collection."""
import os
import random
import re

from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Page: paper colour, border motif, picture beside the heading. A second copy is flipped, as was the custom.
LOOK = {
    'index': ('gold', 'star', None),
    'readme': ('cream', 'owl', 'corrected-size/Borders3/perplex'),
    'readmes': ('cream', 'owl', 'corrected-size/Borders4/typewriter0'),
    'view': ('cream', 'star', None),
    'Borders1': ('blue', 'burst', 'corrected-size/Borders1/bird3'),
    'Borders2': ('blue', 'burst', 'corrected-size/Borders2/cigarfrog'),
    'Borders3': ('blue', 'burst', 'corrected-size/Borders3/funnynews'),
    'Borders4': ('blue', 'burst', 'corrected-size/Borders4/teddy0'),
    'eps-borders': ('blue', 'burst', 'preview/eps-borders/housbrdr'),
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
    'star': ('corrected-size/Borders4/star1', None), 'burst': ('corrected-size/Borders2/border55', (340, 0, 500, 165)),
    'pumpkin': ('corrected-size/Holiday1/halloween20', None), 'heart': ('corrected-size/Holiday1/heart0', None),
    'shamrock': ('preview/eps-holiday/shamrck1', None), 'tree': ('corrected-size/Holiday1/christmas01', None),
    'owl': ('corrected-size/Borders3/owlhoot', None),
    'goldstar': ('corrected-size/ChristmasClip1/Star7', None),
}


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
<p class="intro"><strong>{count} pieces</strong> of 1980s and 1990s clip art from the Amiga file archive Aminet: page borders, blank signs, holidays and <em>a great deal</em> of Christmas.
Every picture is a <strong>PNG</strong>, and all but one are also vector art (<strong>SVG</strong>) that stays sharp at <u>any size</u>!</p>
<h2 class="pick">Pick a set! Any set!</h2>
{cards}
<div class="signs">
<a class="sign teacher" href="sheets/readme.xhtml">{picture('corrected-size/Borders4/teacher', '')}<span><strong>Read the Readme!</strong> Where the art came from, what was done to it, rights and technical details</span></a>
<a class="sign look" href="sheets/repairs.xhtml">{picture('corrected-size/Borders3/look1', '')}<span><strong>Before &amp; After!</strong> Squashed pictures put back in shape. <em>You won’t believe your eyes!</em></span></a>
<a class="sign scissors" href="sheets/pieces.xhtml">{picture('corrected-size/Borders4/scissors', '')}<span><strong>Cut-outs!</strong> {pieces} little pictures from {sheets} crowded sheets</span></a>
</div>'''
