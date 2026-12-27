"""Assemble the published files from build/: three forms of every image, data tables, contact sheets.

  original-size/   repaired bitmap, one pixel per true pixel (repeated columns removed)
  corrected-size/  the same picture with its proportions corrected and wide blank margins cropped
  vector/          SVG at the corrected size
  as-found/        the untouched bitmap, only for files that needed repair or had repeated pixels
  pieces/          individual pictures cut from sheets that held several (PNG and SVG)
  preview/         PNG previews of the EPS artwork (which was vector to begin with)
"""
import csv
import glob
import io
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from html import escape

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

import clear
import crop
import dots
from convert import PIXEL_EXACT_COLOR, packed, svg_1bit, svg_pixel_runs
from enlarged import redraw, undo
import flyer
import labels
import readme
from ilbm import decode_ilbm, resolve_aspect
from normalize_odd import CROP, repair
from pieces import PIXEL_ART, SAME, SHEETS, dot_share, split, svg_exact

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.environ.get('CLIPART_WORK') or os.path.join(REPO, 'build')
OUT = ['original-size', 'corrected-size', 'vector', 'as-found', 'pieces', 'preview', 'sheets']
SETS = {
    'Borders1': 'Page borders, part 1', 'Borders2': 'Page borders, part 2', 'Borders3': 'Page borders, part 3',
    'Borders4': 'Page borders, part 4', 'eps-borders': 'Borders (EPS vector art)',
    'Holiday1': 'Holidays, part 1', 'Holiday2': 'Holidays, part 2', 'eps-holiday': 'Holidays (EPS vector art)',
    'Xmas1': 'Christmas, part 1', 'Xmas2': 'Christmas, part 2', 'Xmas3': 'Christmas, part 3',
    'ChristmasClip1': 'Christmas in 256 colours, part 1', 'ChristmasClip2': 'Christmas in 256 colours, part 2',
}
SITE = 'https://github.com/th-in-gs/aminet-clip-art-recovered'
# The bar at the top of every page: groups of sets, with a short name for each.
NAV = {
    'Borders': {'Borders1': '1', 'Borders2': '2', 'Borders3': '3', 'Borders4': '4', 'eps-borders': 'EPS'},
    'Holidays': {'Holiday1': '1', 'Holiday2': '2', 'eps-holiday': 'EPS'},
    'Christmas': {'Xmas1': '1', 'Xmas2': '2', 'Xmas3': '3', 'ChristmasClip1': 'Colour 1', 'ChristmasClip2': 'Colour 2'},
}
# Left out of the repository: the picture itself carries a rights notice, advertising or private event details.
OMIT = {
    'autmnshd': 'advertisement for a commercial clip-art collection', 'hrvstcrv': 'advertisement for a commercial clip-art collection',
    'dwminorh': 'advertisement for a commercial clip-art collection', 'dwtnksgv': 'marked "THIS IS NOT Public Domain!"',
    'santsdnr': 'photograph with a printed copyright notice', 'twohands': 'signed copyright notice',
    'brdfprds': 'signed copyright notice', 'masks': "a real event's flyer, with a telephone number",
}
REPAIRS = {'strip': 'edge line removed', 'inverted': 'black and white swapped back', 'palette': 'wrong colours fixed', 'rle': 'scrambled data repaired'}
ENLARGED = {2: 'every column doubled', 1.5: 'widened 1.5 times'}
METHODS = {'measured': 'measured', 'header': 'from the file header', 'judged': 'by eye', 'pen-width': 'from line thickness', 'small-circles': 'from small round details'}


DOTTED = .003  # share of single-pixel dots above which a black-and-white picture is traced with its dots kept


def save_exact(rgb, path):
    """Lossless PNG with the fewest colours that hold the picture."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    keys = (rgb[..., 0].astype(np.uint32) << 16) | (rgb[..., 1].astype(np.uint32) << 8) | rgb[..., 2]
    cols, idx = np.unique(keys, return_inverse=True)
    if set(cols.tolist()) <= {0, 0xFFFFFF}:
        im = Image.fromarray(((keys != 0) * 255).astype(np.uint8)).convert('1', dither=Image.Dither.NONE)
    else:
        im = Image.fromarray(idx.reshape(keys.shape).astype(np.uint8), 'P')
        im.putpalette([int(c) >> s & 255 for c in cols for s in (16, 8, 0)])
    im.save(path, optimize=True)


EXAMPLES = {'Xmas1/decor', 'Xmas3/snowman6', 'Holiday1/elf0'}  # shown in the README


def cut_pieces(name, png):
    """Save each separate picture on a sheet as PNG and SVG. Returns their sizes and positions."""
    ink = np.asarray(Image.open(png).convert('RGB')).min(2) < 128
    out = []
    masks, found, _ = split(ink, **SHEETS[name])
    for i, (m, box) in enumerate(zip(masks, found), 1):
        edge = crop.margin(m.shape[1], m.shape[0])
        m = np.pad(m, edge)
        h, w = m.shape
        stem = os.path.join(REPO, 'pieces', f'{name}-{i:02d}')
        save_exact(np.repeat(np.where(m, 0, 255).astype(np.uint8)[..., None], 3, 2), stem + '.png')
        exact = f'{name}-{i:02d}' in PIXEL_ART
        dotted = dot_share(m) > DOTTED
        if not exact:
            title = f'{name}, piece {i} (traced from Aminet ILBM)'
            if dotted:
                dots.save(m, stem + '.svg', title, name)
            else:
                with tempfile.TemporaryDirectory() as td:
                    svg_1bit(m, w, h, stem + '.svg', title, td, 'img')
            drawn = subprocess.run(['rsvg-convert', '-b', 'white', stem + '.svg'], check=True, capture_output=True).stdout
            darkness = (255 - np.asarray(Image.open(io.BytesIO(drawn)).convert('L')).astype(float)).sum() / 255
            exact = not .8 < darkness / m.sum() < 1.25  # thin lines lost
        if exact:
            svg_exact(m, stem + '.svg', f'{name}, piece {i} (every pixel reproduced, from Aminet ILBM)')
        clear.black_only(stem + '.png')
        s, n = name.split('/')
        out.append(dict(set=s, sheet=n, piece=f'{n}-{i:02d}', width=w, height=h, left_on_sheet=box[0] - edge, top_on_sheet=box[1] - edge, svg='exact pixels' if exact else 'traced, dots kept' if dotted else 'traced'))
    return out


def bitmap(row):
    pkg, rel = row['package'], row['source']
    name = os.path.splitext(os.path.basename(rel))[0]
    stem = os.path.join(pkg, name)
    src = os.path.join(WORK, 'extracted', pkg, rel)
    rgb, info = decode_ilbm(src)
    fix = repair(src)
    where = ('png', 'svg', os.path.splitext(os.path.join(pkg, rel))[0])
    stored_h, stored_w = rgb.shape[:2]
    untouched = rgb
    if fix:
        rgb = np.repeat(np.where(fix[2], 0, 255).astype(np.uint8)[..., None], 3, 2)
        where = ('normalized', 'normalized', stem)
    big = undo(rgb, f'{pkg}/{name}')
    if fix or big:
        save_exact(untouched, os.path.join(REPO, 'as-found', stem + '.png'))
    save_exact(big['rgb'] if big else rgb, os.path.join(REPO, 'original-size', stem + '.png'))
    for kind, ext, folder in ((where[0], '.png', 'corrected-size'), (where[1], '.svg', 'vector')):
        dst = os.path.join(REPO, folder, stem + ext)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(WORK, kind, where[2] + ext), dst)
    check = ''
    if big:
        h, w = rgb.shape[:2]
        tw, th = Image.open(os.path.join(REPO, 'corrected-size', stem + '.png')).size
        svg = os.path.join(REPO, 'vector', stem + '.svg')
        drawn = redraw(big, w, h, tw, th, f'{pkg}/{name}', svg)
        old = np.asarray(Image.fromarray(rgb).resize((tw, th), Image.LANCZOS), int)
        save_exact(drawn, os.path.join(REPO, 'corrected-size', stem + '.png'))
        check = (round(big['mismatch'] * 100, 3), round(float(np.abs(drawn.astype(int) - old).mean()), 2))
        rgb = big['rgb']
    png = os.path.join(REPO, 'corrected-size', stem + '.png')
    im = Image.open(png)
    svg, title = os.path.join(REPO, 'vector', stem + '.svg'), f'{pkg}/{name} (traced from Aminet ILBM)'
    svg_kind = 'traced'
    if (pkg, rel) in PIXEL_EXACT_COLOR:
        svg_kind = 'exact pixels'
        svg_pixel_runs(np.asarray(im.convert('RGB')), *im.size, svg, f'{pkg}/{name} (every pixel reproduced, from Aminet ILBM)')
    elif im.mode != '1' and not big and row['colors'] <= 32:
        pixels = np.asarray(im.convert('RGB'))
        if dots.lone(packed(pixels))[0].mean() > .01:
            dots.save_colour(pixels, svg, title)
            svg_kind = 'traced, dots kept'
    label = labels.LABELS.get(f'{pkg}/{name}', ('',))[0]
    if label:
        assert im.mode == '1' and not big
        clean = labels.remove(~np.asarray(im), f'{pkg}/{name}')
        im = Image.fromarray(~clean)
        im.save(png, optimize=True)
        with tempfile.TemporaryDirectory() as td:
            svg_1bit(clean, *im.size, svg, title, td, 'img')
    if im.mode == '1' and not big:
        ink = ~np.asarray(im)
        if dot_share(ink) > DOTTED:
            dots.save(ink, svg, title, f'{pkg}/{name}')
            svg_kind = 'traced, dots kept'
    pieces = cut_pieces(f'{pkg}/{name}', png) if f'{pkg}/{name}' in SHEETS else []
    fw, fh = im.size
    box = crop.find(im, f'{pkg}/{name}') or (0, 0, fw, fh)
    if box != (0, 0, fw, fh):
        crop.apply(png, os.path.join(REPO, 'vector', stem + '.svg'), box)
    cw, ch = box[2] - box[0], box[3] - box[1]
    page = im.mode != '1' and row['colors'] > 2 and clear.apply(png, svg, f'{pkg}/{name}', svg_kind == 'exact pixels', *box[:2])
    if row['colors'] <= 2:
        if f'{pkg}/{name}' in EXAMPLES:  # black on transparent would vanish in GitHub's dark mode
            os.makedirs(os.path.join(REPO, 'docs', 'examples'), exist_ok=True)
            shutil.copyfile(png, os.path.join(REPO, 'docs', 'examples', name + '.png'))
        clear.black_only(png)
    raw = open(src, 'rb').read()
    i = raw.find(b'DPI ')
    return dict(set=pkg, name=name, stored_width=stored_w, stored_height=stored_h, original_width=rgb.shape[1], original_height=rgb.shape[0], corrected_width=cw, corrected_height=ch,
                margins_cropped='yes' if (cw, ch) != (fw, fh) else '', uncropped_width=fw, uncropped_height=fh, crop_left=box[0], crop_top=box[1], svg=svg_kind, label_removed=label, page_cleared='yes' if page else '', pieces=pieces,
                repeated_pixels=ENLARGED[big['factor']] if big else '', check=check,
                proportions='unchanged' if row['aspect_mode'] == 'native' else METHODS[row['aspect_mode']],
                proportions_note=row['aspect_decision'], repair='; '.join(REPAIRS[f] for f in fix[1]) if fix else '',
                colours=row['colors'], stored_dpi='%dx%d' % struct.unpack('>HH', raw[i + 8:i + 12]), stored_pixel_aspect=row['pixel_aspect'])


def descriptions():
    out = {}
    for path in glob.glob(os.path.join(REPO, 'docs', 'readmes', 'clip_*.readme')):
        for line in open(path, encoding='latin-1'):
            m = re.match(r'(\S+)\.iff\s+(\w+)\s+(.*?)\s*\d+x\s*\d+x\s*\d+\s*$', line)
            if m:
                out[m[2], m[1]] = m[3]
    return out


def eps_rows():
    rows = []
    for r in csv.DictReader(open(os.path.join(WORK, 'manifests', 'eps_conversion.csv'), encoding='utf-8')):
        name = os.path.splitext(os.path.basename(r['source']))[0]
        if name in OMIT:
            continue
        head = open(os.path.join(WORK, r['source']), 'rb').read(8000).decode('mac_roman').replace('\r', '\n')
        field = lambda k: (re.search(r'%%' + k + r':[ \t]*(.*)', head) or ['', ''])[1].strip()  # noqa: E731
        date = re.search(r'(\d+)/(\d+)/(\d\d)', field('CreationDate'))
        s = 'eps-' + r['set']
        for key, folder, ext in (('target_png', 'preview', '.png'), ('target_svg', 'vector', '.svg')):
            if ext == '.svg' and r['status'] != 'ok':
                continue
            dst = os.path.join(REPO, folder, s, name + ext)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(os.path.join(WORK, r[key]), dst)
        w, h = Image.open(os.path.join(REPO, 'preview', s, name + '.png')).size
        rows.append(dict(set=s, name=name, vector='yes' if r['status'] == 'ok' else 'no (photograph)', software=field('Creator'),
                         created='19%s-%02d-%02d' % (date[3], int(date[1]), int(date[2])) if date else '', preview_width=w, preview_height=h))
    return rows


VERSION_NAMES = {'original-size': 'Original', 'corrected-size': 'Corrected', 'as-found': 'As found'}
REPAIR_TEXT = {
    'edge line removed': 'A stray solid line along the edge of the picture was removed.',
    'black and white swapped back': 'Black and white were swapped in the file. They have been swapped back.',
    'wrong colours fixed': 'The file showed the drawing in magenta on blue. It is now black on white.',
    'scrambled data repaired': "The picture data was scrambled: repeated bytes had been overwritten, and parts of each row had slid sideways. It was rebuilt from the file's own data.",
}
REPEAT_TEXT = {
    'every column doubled': 'Every column of pixels had been doubled, which left stepped edges. The original version has the true pixels. The SVG is traced from those, and the corrected version is drawn from the SVG.',
    'widened 1.5 times': 'The picture had been widened 1.5 times by repeating every other column, which left stepped edges. The original version has the true pixels. The SVG is traced from those, and the corrected version is drawn from the SVG.',
}
SHAPE_TEXT = {
    'measured': 'Measured from the picture', 'from the file header': 'Based on the pixel shape stored in the file, which the picture supports',
    'by eye': 'Judged by eye', 'from line thickness': 'Estimated from the thickness of the pen lines, then checked by eye',
    'from small round details': 'Estimated from small round details, then checked by eye',
}


def plain(note):
    """Turn working shorthand such as '1.09 too narrow' or '0.86-0.88 wide' into percentages."""
    def percent(m):
        off = sorted({round(abs(float(v) - 1) * 100) for v in m[1].split('-')})
        side = m[2] or ('too wide' if float(m[1].split('-')[0]) > 1 else 'too narrow')
        return '–'.join(map(str, off)) + '% ' + side
    note = re.sub(r'(\d\.\d+(?:-\d\.\d+)?) (?:(too wide|too narrow)|wide)', percent, note)
    note = re.sub(r' \(([^()]*%[^()]*)\)', r', which showed it was \1', note)
    return re.sub(r'(\d)x(\d)', r'\1×\2', re.sub(r'(\d) x (\d)', r'\1×\2', note))


def changes(r):
    """Plain-language list of what was corrected in one bitmap, for the viewer."""
    out = [REPAIR_TEXT[x] for x in r['repair'].split('; ') if x]
    if f"{r['set']}/{r['name']}" in CROP:
        out.append('The large empty area around the drawing was cropped away.')
    if r['repeated_pixels']:
        out.append(REPEAT_TEXT[r['repeated_pixels']])
    if r['proportions'] != 'unchanged':
        # compare with the stored shape; a cropped picture has to be compared with its cropped size (only decopair is cropped before this)
        w, h = (r['stored_width'], r['stored_height']) if r['repeated_pixels'] else (r['original_width'], r['original_height'])
        k = r['uncropped_width'] * h / (r['uncropped_height'] * w)
        text = f"Proportions corrected: now {abs(k - 1) * 100:.0f}% {'wider' if k > 1 else 'narrower'} for its height. {SHAPE_TEXT[r['proportions']]}"
        note = r['proportions_note']
        if r['proportions'] == 'from the file header':
            note = note.split(': ', 1)[1]
        elif r['proportions'] in ('measured', 'by eye'):
            note = note.split(';')[0]
        else:
            note = ''
        out.append(text + (f': {plain(note)}.' if note else '.'))
    if r['page_cleared']:
        f = f"{r['set']}/{r['name']}"
        out.append(f"The {'plain coloured' if f in clear.PAGES else 'white'} page around the drawing was made transparent. White inside the drawing is still solid"
                   + (', except in gaps you would see through.' if f in clear.GAPS else '.'))
    if r['label_removed']:
        out.append(f"The label “{r['label_removed']}” beside the artwork was removed. The original version still has it.")
    if r['margins_cropped']:
        gone = 1 - r['corrected_width'] * r['corrected_height'] / (r['uncropped_width'] * r['uncropped_height'])
        out.append(f'Blank margins cropped, {gone * 100:.0f}% of the area.')
    return out


CLEAR = ' White is transparent in the PNG and SVG.'


def details(rows, eps, pieces):
    """Data for the viewer. A script rather than JSON, so that it also loads from disk."""
    data = {}
    for r in rows:
        d = dict(about=f"Stored in the Amiga file at {r['stored_width']}×{r['stored_height']} pixels." + (CLEAR if r['colours'] <= 2 else ''), changes=changes(r),
                 versions=[[VERSION_NAMES[v] if changes(r) else 'PNG', v, 'png'] for v in versions(r) + (['as-found'] if r['repair'] or r['repeated_pixels'] else [])] + [['SVG', 'vector', 'svg']])
        f = f"{r['set']}/{r['name']}"
        if r['margins_cropped']:
            d['crop'] = [r['crop_left'], r['crop_top'], r['uncropped_width'], r['uncropped_height']]
        if SAME.get(f, f) in pieces:
            n = len(pieces[SAME.get(f, f)])
            d['link'] = [f'See its {n} separate pieces', 'pieces.xhtml#' + SAME.get(f, f).replace('/', '-')]
        data[f] = d
    for f, items in pieces.items():
        for i, p in enumerate(items, 1):
            key = f"{p['set']}/{p['piece']}"
            assert key not in data
            data[key] = dict(about=f'Piece {i} of {len(items)} cut from the sheet {f}.' + CLEAR, changes=[], piece=f.replace('/', '-'), versions=[['PNG', 'pieces', 'png'], ['SVG', 'pieces', 'svg']],
                             link=['See the whole sheet', f'view.xhtml?corrected-size/{f}.png'])
    for r in eps:
        soft = r['software'].replace('(TM)', '').replace('®', '')
        about = ('Converted from EPS vector art' if r['vector'] == 'yes' else 'A photograph stored in an EPS file') + (f', made with {soft}' if soft else '')
        data[f"{r['set']}/{r['name']}"] = dict(about=about + (f" and dated {r['created']}." if r['created'] else '.'), changes=[], size=[r['preview_width'], r['preview_height']],
                                              versions=[['PNG', 'preview', 'png']] + ([['SVG', 'vector', 'svg']] if r['vector'] == 'yes' else []))
    with open(os.path.join(REPO, 'sheets', 'details.js'), 'w', encoding='utf-8') as fh:
        fh.write('var DETAILS = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('},"', '},\n"') + ';\n')


def page(path, title, body, current, depth, body_class='', script=''):
    up = '../' * depth
    assert [s for g in NAV.values() for s in g] == list(SETS)

    def link(h, t, label=''):
        return f'<a href="{up}{h}"' + (f' title="{label}" aria-label="{label}"' if label else '') + (' aria-current="page"' if h == current else '') + f'>{t}</a>'
    nav = '\n'.join([link('index.html', 'Overview'), link('sheets/readme.xhtml', 'Readme')]
                    + [f'<span class="set" role="group" aria-label="{g}"><span class="dim">{g}</span> ' + ' '.join(link(f'sheets/{s}.xhtml', t, SETS[s]) for s, t in sets.items()) + '</span>'
                       for g, sets in NAV.items()]
                    + [link('sheets/pieces.xhtml', 'Pieces'), link('sheets/repairs.xhtml', 'Before and after'), f'<a href="{SITE}">GitHub</a>'])
    text = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" lang="en" xml:lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{escape(title)}</title>
<link rel="stylesheet" href="{up}sheets/style.css"/>
{script}</head>
<body class="{flyer.classes(path)}{' ' + body_class if body_class else ''}">
<header>
<nav aria-label="Contact sheets">
{nav}
</nav>
</header>
<main>
{flyer.dress(path, body, up)}
</main>
<footer>
<p>Artwork from <a href="https://aminet.net/">Aminet</a>, by its original and mostly unknown artists. See the <a href="{up}sheets/readme.xhtml">readme</a> for history, methods and rights, or <a href="{SITE}">the project on GitHub</a> to download everything or report a problem.</p>
</footer>
</body>
</html>
'''
    if path.endswith('.html'):  # served as text/html, where an XML declaration is not allowed
        text = text.split('\n', 1)[1]
    with open(os.path.join(REPO, path), 'w', encoding='utf-8') as fh:
        fh.write(text)


def img(src, w, h, alt):
    return f'<a class="tile" href="view.xhtml?{src}"><img src="../{src}" width="{w}" height="{h}" loading="lazy" alt="{escape(alt)}"/></a>'


def versions(r):
    """Folders worth linking: only versions that differ from each other."""
    resized = (r['original_width'], r['original_height']) != (r['corrected_width'], r['corrected_height'])
    corrected = bool(changes(r))
    assert corrected or not resized
    return (['original-size'] if resized or r['label_removed'] or r['page_cleared'] else []) + ['corrected-size']


def bitmap_figure(r):
    f = f"{r['set']}/{r['name']}"
    size = f"{r['original_width']}×{r['original_height']}"
    if (r['original_width'], r['original_height']) != (r['corrected_width'], r['corrected_height']):
        size += f" → {r['corrected_width']}×{r['corrected_height']}"
    desc = f" · {escape(r['description'])}" if r['description'] else ''
    shown = versions(r)
    key = SAME.get(f, f)
    more = f'<a href="pieces.xhtml#{key.replace("/", "-")}">Pieces</a>' if key in SHEETS else ''
    links = ''.join(f'<a href="view.xhtml?{v}/{f}.png">{VERSION_NAMES[v] if changes(r) else "PNG"}</a>' for v in shown)
    return (f'<li id="{r["name"]}"><figure>{img(shown[-1] + "/" + f + ".png", r["corrected_width"], r["corrected_height"], r["description"] or r["name"])}'
            f'<figcaption><strong>{r["name"]}</strong>{desc}<br/><span class="dim">{size}</span>'
            f'<span class="links">{links}'
            f'<a href="view.xhtml?vector/{f}.svg">SVG</a>{more}</span></figcaption></figure></li>')


def eps_figure(r):
    f = f"{r['set']}/{r['name']}"
    svg = f'<a href="view.xhtml?vector/{f}.svg">SVG</a>' if r['vector'] == 'yes' else 'Photograph, no vector version '
    soft = r['software'].replace('(TM)', '').replace('®', '')
    return (f'<li id="{r["name"]}"><figure>{img("preview/" + f + ".png", r["preview_width"], r["preview_height"], r["name"])}'
            f'<figcaption><strong>{r["name"]}</strong><br/><span class="dim">{escape(soft)}, {r["created"]}</span>'
            f'<span class="links">{svg}<a href="view.xhtml?preview/{f}.png">PNG</a></span></figcaption></figure></li>')


def pair_figure(r):
    f = f"{r['set']}/{r['name']}"
    before = f'as-found/{f}.png' if r['repair'] or r['repeated_pixels'] else f'original-size/{f}.png'
    bw, bh = Image.open(os.path.join(REPO, before)).size
    what = [x for x in (r['repair'].capitalize(), r['repeated_pixels'].capitalize(), f"Proportions corrected ({r['proportions']})" if r['proportions'] != 'unchanged' else '') if x]
    return (f'<li><figure><span class="duo">{img(before, bw, bh, r["name"] + " before")}'
            f'{img("corrected-size/" + f + ".png", r["corrected_width"], r["corrected_height"], r["name"] + " after")}</span>'
            f'<figcaption><strong>{f}</strong><br/><span class="dim">{escape("; ".join(what))}</span></figcaption></figure></li>')


def pieces_page(pieces):
    total = sum(len(v) for v in pieces.values())
    body = [f'<h1>Pieces</h1>\n<p>{len(pieces)} of the bitmaps are sheets holding several unrelated pictures. Here are the {total} pictures on them, cut out one by one. '
            'Each has its own PNG and SVG. File-name labels are left out, and the whole sheets are still in their sets.</p>',
            '<ul class="jump">' + ''.join(f'<li><a href="#{f.replace("/", "-")}">{f}</a> ({len(v)})</li>' for f, v in pieces.items()) + '</ul>']
    def tile(p):
        t = img('pieces/' + p['set'] + '/' + p['piece'] + '.png', p['width'], p['height'], p['piece'])
        # show the tiniest at double size
        return t.replace('<img ', f'<img class="exact" style="width:{p["width"] * 2}px" ') if max(p['width'], p['height']) <= 58 else t

    for f, items in pieces.items():
        same = [k for k, v in SAME.items() if v == f]
        also = f' {same[0]} is an identical copy.' if same else ''
        body.append(f'<h2 id="{f.replace("/", "-")}">{f}</h2>\n<p><a href="view.xhtml?corrected-size/{f}.png">Whole sheet</a>, {len(items)} pieces.{also}</p>')
        body.append(grid([f'<li><figure>{tile(p)}'
                          f'<figcaption>{p["piece"]}<br/><span class="dim">{p["width"]}×{p["height"]}</span> <a href="view.xhtml?pieces/{p["set"]}/{p["piece"]}.svg">SVG</a></figcaption></figure></li>'
                          for p in items], 'grid small'))
    page('sheets/pieces.xhtml', 'Pieces', '\n'.join(body), 'sheets/pieces.xhtml', 1)


def readmes_page():
    """The original Aminet readmes on one page, because websites offer .readme files as downloads."""
    files = {s: ('eps_' + s[4:]) if s.startswith('eps-') else 'clip_' + s for s in SETS}
    body = ['<h1>Original readmes</h1>\n<p>The text files that came with the archives on Aminet, just as they are.</p>',
            '<ul class="jump">' + ''.join(f'<li><a href="#{f}">{s}</a></li>' for s, f in files.items()) + '</ul>']
    for s, f in files.items():
        text = open(os.path.join(REPO, 'docs', 'readmes', f + '.readme'), encoding='latin-1').read()
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', text)  # not allowed in XML
        body.append(f'<h2 id="{f}">{s}</h2>\n<p><a href="{s}.xhtml">{SETS[s]}</a></p>\n<pre>{escape(text.rstrip())}</pre>')
    page('sheets/readmes.xhtml', 'Original readmes', '\n'.join(body), 'sheets/readmes.xhtml', 1)


SHOWCASE = [['Borders2/circle_flowers', 'ChristmasClip2/Penguin', 'Borders3/owlhoot', 'Holiday1/halloween08'],
            ['ChristmasClip1/HotAirBalloon', 'Xmas2/santa06', 'Borders4/teddy4', 'Borders1/border21', 'ChristmasClip2/Cat'],
            ['Xmas1/bird', 'ChristmasClip1/Rein', 'ChristmasClip1/BearBaby', 'Borders3/liner']]


def braid_frame(w, h):
    """A frame at least this big, and the sheet of white it lies on, which follows its outline. The braid is the one around the Borders pages."""
    braid = Image.open(os.path.join(REPO, 'sheets', 'edge-braid.png')).getchannel('A')
    top, right, bottom, left = (3 * n for n in flyer.CORNERS['braid'])
    tw, th = braid.width - left - right, braid.height - top - bottom  # the stretch that repeats
    nx, ny = -((left + right - w) // tw), -((top + bottom - h) // th)
    xs = [(0, left)] + [(left, left + tw)] * nx + [(left + tw, braid.width)]
    ys = [(0, top)] + [(top, top + th)] * ny + [(top + th, braid.height)]
    margin = 14
    ink = Image.new('L', (left + right + nx * tw + 2 * margin, top + bottom + ny * th + 2 * margin))
    y = margin
    for j, (y0, y1) in enumerate(ys):
        x = margin
        for i, (x0, x1) in enumerate(xs):
            if i in (0, nx + 1) or j in (0, ny + 1):
                ink.paste(braid.crop((x0, y0, x1, y1)), (x, y))
            x += x1 - x0
        y += y1 - y0
    rim = ink.filter(ImageFilter.GaussianBlur(6)).point(lambda v: min(255, v * 6))
    outside = rim.point(lambda v: 255 if v >= 128 else 0)
    ImageDraw.floodfill(outside, (0, 0), 128)
    return ink, ImageChops.lighter(rim, outside.point(lambda v: 0 if v == 128 else 255))


def showcase():
    """The picture at the top of the README: on white, so that it also works in dark mode, in a frame with nothing around it."""
    w, gap, y, rows = 1640, 50, 0, []
    for names in SHOWCASE:
        ims = [Image.open(os.path.join(REPO, 'corrected-size', n + '.png')).convert('RGBA') for n in names]
        h = round((w - gap * (len(ims) - 1)) / sum(i.width / i.height for i in ims))
        rows.append((y, h, ims))
        y += h + gap
    around = 2 * 125  # the braid, and space inside it
    ink, paper = braid_frame(w + around, y - gap + around)
    out = Image.new('RGB', ink.size, 'white')
    out.paste('black', (0, 0), ink)
    left, top = (out.width - w) // 2, (out.height - (y - gap)) // 2
    for y, h, ims in rows:
        x = left
        for i in ims:
            i = i.resize((round(i.width * h / i.height), h), Image.LANCZOS)
            out.paste(i, (x, top + y), i)
            x += i.width + gap
    # 128 colours, then 16 strengths of white for the edge of the paper.
    small = out.quantize(128, dither=Image.Dither.NONE)
    colours = (small.getpalette() + [0] * 384)[:384]
    small.paste(paper.point(lambda v: 128 + v // 16), (0, 0), paper.point(lambda v: 255 if v < 255 else 0))
    small.putpalette(colours + [255] * 48)
    small.save(os.path.join(REPO, 'docs', 'examples', 'showcase.png'), optimize=True, transparency=bytes([255] * 128 + [17 * n for n in range(16)]))


def grid(items, cls='grid'):
    return f'<ul class="{cls}">\n' + '\n'.join(items) + '\n</ul>'


def main():
    for d in OUT:  # all generated by this script
        shutil.rmtree(os.path.join(REPO, d), ignore_errors=True)
    os.makedirs(os.path.join(REPO, 'sheets'))
    shutil.copyfile(os.path.join(REPO, 'tools', 'style.css'), os.path.join(REPO, 'sheets', 'style.css'))
    src = json.load(open(os.path.join(WORK, 'manifests', 'iff_conversion.json')))
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(bitmap, src, chunksize=16))
    checks = {f"{r['set']}/{r['name']}": r.pop('check') for r in rows}
    pieces = {f"{r['set']}/{r['name']}": p for r in rows if (p := r.pop('pieces'))}
    done = {k: v for k, v in checks.items() if v}
    print('repeated pixels undone:', len(done))
    print('  worst % of pixels changed by repeating them again:', sorted(((v[0], k) for k, v in done.items()), reverse=True)[:5])
    print('  worst difference of redrawn picture from stored one, of 255:', sorted(((v[1], k) for k, v in done.items()), reverse=True)[:5])
    desc = descriptions()
    for r in rows:
        r['description'] = desc.get((r['set'], r['name']), '')
    eps = eps_rows()
    for path, data in (('images.csv', rows), ('eps.csv', eps), ('pieces.csv', [p for v in pieces.values() for p in v])):
        with open(os.path.join(REPO, 'data', path), 'w', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)

    flyer.borders(os.path.join(REPO, 'sheets'))
    cards = []
    for s, label in SETS.items():
        mine = [r for r in rows + eps if r['set'] == s]
        fig = eps_figure if s.startswith('eps-') else bitmap_figure
        aminet = ('pix/eps/' + s[4:]) if s.startswith('eps-') else 'pix/clip/' + s
        text = ('eps_' + s[4:]) if s.startswith('eps-') else 'clip_' + s
        body = (f'<h1>{label}</h1>\n<p>{len(mine)} images from <a href="https://aminet.net/package/{aminet}">{aminet}</a> on Aminet. '
                f'<a href="readmes.xhtml#{text}">Original readme</a>.</p>\n' + grid([fig(r) for r in mine]))
        page(f'sheets/{s}.xhtml', f'{s}: {label}', body, f'sheets/{s}.xhtml', 1)
        pick = COVER[s]
        r = next(r for r in mine if r['name'] == pick)
        folder = 'preview' if s.startswith('eps-') else 'corrected-size'
        w, h = Image.open(os.path.join(REPO, folder, s, pick + '.png')).size
        cards.append(f'<li><figure><a href="sheets/{s}.xhtml"><span class="tile"><img src="{folder}/{s}/{pick}.png" width="{w}" height="{h}" alt=""/></span></a>'
                     f'<figcaption><a href="sheets/{s}.xhtml"><strong>{s}</strong></a><br/>{label}<br/><span class="dim">{len(mine)} images</span></figcaption></figure></li>')

    shape = [r for r in rows if r['proportions'] != 'unchanged']
    fixed = [r for r in rows if r['repair']]
    drama = [r for r in fixed if r['repair'] != REPAIRS['strip']]
    lines = [r for r in fixed if r['repair'] == REPAIRS['strip'] and not r['repeated_pixels']]
    only = [r for r in shape if r not in drama]
    wide = [r for r in rows if r['repeated_pixels'] and r not in drama + only]
    body = ('<h1>Before and after</h1>\n<p>Every picture that was changed. Left: as stored in the Amiga file. Right: the version published here.</p>\n'
            f'<h2>Corrected proportions ({len(only)})</h2>\n{grid([pair_figure(r) for r in only], "grid pairs")}\n'
            f'<h2 id="repeated">Repeated pixels ({len(wide)})</h2>\n<p>These look alike at this size. Open them, or zoom in, to see the stepped edges on the left become smooth on the right.</p>\n{grid([pair_figure(r) for r in wide], "grid pairs")}\n'
            f'<h2>Damaged pictures ({len(drama)})</h2>\n{grid([pair_figure(r) for r in drama], "grid pairs")}\n'
            f'<h2>Stray edge lines ({len(lines)})</h2>\n{grid([pair_figure(r) for r in lines], "grid pairs")}')
    page('sheets/repairs.xhtml', 'Before and after', body, 'sheets/repairs.xhtml', 1)
    body = flyer.overview(len(rows) + len(eps), sum(map(len, pieces.values())), len(pieces), grid(cards))
    page('index.html', 'Aminet clip art, recovered', body, 'index.html', 0, 'flyer')
    details(rows, eps, pieces)
    pieces_page(pieces)
    page('sheets/readme.xhtml', 'Readme: Aminet clip art, recovered', readme.convert(open(os.path.join(REPO, 'README.md'), encoding='utf-8').read()), 'sheets/readme.xhtml', 1, 'readme')
    readmes_page()
    showcase()
    page('sheets/view.xhtml', 'Picture', VIEWER, '', 1, 'viewer', '<script src="details.js"></script>\n<script src="view.js"></script>\n')
    shutil.copyfile(os.path.join(REPO, 'tools', 'view.js'), os.path.join(REPO, 'sheets', 'view.js'))
    print('svg', {k: sum(r['svg'] == k for r in rows) for k in ('traced', 'traced, dots kept', 'exact pixels')})
    print('cropped', sum(bool(r['margins_cropped']) for r in rows), 'sheets', len(pieces), 'pieces', sum(map(len, pieces.values())), 'corrected or cropped', sum(bool(changes(r)) for r in rows))
    print('bitmaps', len(rows), 'eps', len(eps), 'proportions corrected', len(shape), 'repaired', len(fixed), 'both', len([r for r in shape if r in fixed]))


VIEWER = '''<div class="toolbar">
<h1 id="name">Picture</h1>
<div role="group" aria-label="Zoom">
<button type="button" id="out" aria-label="Zoom out">−</button>
<span id="zoom">100%</span>
<button type="button" id="in" aria-label="Zoom in">+</button>
<button type="button" data-scale="fit" aria-pressed="false">Fit</button>
<button type="button" data-scale="1" aria-pressed="true">Actual size</button>
<button type="button" data-scale="2" aria-pressed="false">2×</button>
<button type="button" data-scale="4" aria-pressed="false">4×</button>
</div>
<div id="forms"></div>
<div><a id="back" href="../index.html">Back to contact sheet</a><a id="file" href="../index.html">Image file</a></div>
<span class="dim" id="info" role="status"></span>
</div>
<section id="details">
<p><span id="about"></span> <a id="related" hidden="hidden"></a></p>
<h2 id="changes-title">What was corrected</h2>
<ul id="changes"></ul>
</section>
<p class="dim" id="help">Pinch or hold ⌘ or Ctrl and scroll to zoom, or double-click. Drag to move around. Keys: + and −, 0 to fit, 1 for actual size.</p>
<div class="stage" tabindex="0" role="region" aria-label="Picture"><img id="picture" alt=""/></div>
<noscript><p>This viewer needs JavaScript. The image files are in the repository folders.</p></noscript>'''

COVER = {'Borders1': 'border21', 'Borders2': 'circle_flowers', 'Borders3': 'owlhoot', 'Borders4': 'teddy4', 'Holiday1': 'halloween08',
         'Holiday2': 'seasons2', 'Xmas1': 'bird', 'Xmas2': 'santa06', 'Xmas3': 'snowman6', 'ChristmasClip1': 'Rein', 'ChristmasClip2': 'Penguin',
         'eps-borders': 'chefbnnr', 'eps-holiday': 'chrstmsr'}

if __name__ == '__main__':
    main()
