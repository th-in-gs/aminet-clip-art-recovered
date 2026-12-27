"""Convert the Aminet EPS border/holiday clip art to SVG (pstoedit) and PNG previews (rsvg-convert)."""
import csv
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

from cutout import cut_out_white

ROOT = os.environ.get('CLIPART_WORK') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build')
SETS = [('borders', 'extracted/borders/EPS_Images/borders', 'pix/eps/borders'),
        ('holiday', 'extracted/holiday/EPS_Images/holiday', 'pix/eps/holiday')]


def eps_box(src):
    """The frame the EPS file declares for itself, in points (last usable value wins: '(atend)')."""
    head = open(src, 'rb').read()
    boxes = re.findall(rb'%%BoundingBox:[ \t]*(-?[\d.]+)[ \t]+(-?[\d.]+)[ \t]+(-?[\d.]+)[ \t]+(-?[\d.]+)', head)
    return [float(v) for v in boxes[0]]


def fix_frame(src, out_svg):
    """pstoedit sizes the SVG from path points only, which trims thick strokes and misplaces art that
    lies outside the page. Use the EPS file's own bounding box. pstoedit maps y to 792 - y."""
    x0, y0, x1, y1 = eps_box(src)
    w, h = x1 - x0, y1 - y0
    with open(out_svg, encoding='utf-8', errors='surrogateescape') as fh:
        svg = fh.read()
    svg, n = re.subn(r'<svg width="[^"]*" height="[^"]*" viewBox="[^"]*"',
                     f'<svg width="{w:g}" height="{h:g}" viewBox="{x0:g} {792 - y1:g} {w:g} {h:g}"', svg, count=1)
    if n != 1:
        raise RuntimeError('unexpected pstoedit SVG header')
    with open(out_svg, 'w', encoding='utf-8', errors='surrogateescape') as fh:
        fh.write(svg)


def convert_one(task):
    setname, src, rel = task
    stem = os.path.splitext(os.path.basename(src))[0]
    out_svg = os.path.join(ROOT, 'eps', 'svg', setname, stem + '.svg')
    out_png = os.path.join(ROOT, 'eps', 'png', setname, stem + '.png')
    os.makedirs(os.path.dirname(out_svg), exist_ok=True)
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    row = dict(set=setname, source=rel, source_archive='borders.lha' if setname == 'borders' else 'holiday.lha',
               target_svg=os.path.relpath(out_svg, ROOT), target_png=os.path.relpath(out_png, ROOT))
    try:
        # -dt draws text as polygons so the SVG does not depend on installed fonts
        p = subprocess.run(['pstoedit', '-q', '-dt', '-f', 'svg', src, out_svg], capture_output=True, text=True, timeout=120)
        log = (p.stdout + p.stderr).strip()
        if p.returncode != 0 or not os.path.exists(out_svg) or os.path.getsize(out_svg) < 200:
            raise RuntimeError(f'pstoedit rc={p.returncode}: {log[:200]}')
        fix_frame(src, out_svg)
        tree = ET.parse(out_svg)
        root = tree.getroot()
        vb = root.attrib.get('viewBox', '')
        wpx, hpx = root.attrib.get('width', ''), root.attrib.get('height', '')
        npaths = sum(1 for el in root.iter() if el.tag.endswith('path'))
        if npaths == 0:
            # A few EPS files are embedded raster photographs rather than vector drawings.
            # pstoedit wraps those as a base64 PNG inside an <image> element; emit a real
            # raster PNG with Ghostscript instead and do not pretend it is a vector SVG.
            os.remove(out_svg)
            subprocess.run(['gs', '-q', '-dSAFER', '-dBATCH', '-dNOPAUSE', '-sDEVICE=png16m', '-r150',
                            '-dEPSCrop', '-dTextAlphaBits=4', '-dGraphicsAlphaBits=4',
                            '-sOutputFile=' + out_png, src], check=True, capture_output=True, text=True, timeout=120)
            row.update(status='raster-only', svg_bytes=0, png_bytes=os.path.getsize(out_png), paths=0,
                       notes='EPS contains an embedded raster image, not vector paths; PNG rendered with Ghostscript at 150 dpi; no SVG produced')
        else:
            with open(out_svg, encoding='utf-8', errors='surrogateescape') as fh:
                cut = cut_out_white(fh.read())
            if cut:
                with open(out_svg, 'w', encoding='utf-8', errors='surrogateescape') as fh:
                    fh.write(cut)
            subprocess.run(['rsvg-convert', '-w', '900', '-o', out_png, out_svg], check=True,  # transparent, but for white in drawings with greys or colours
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=120)
            row.update(status='ok', svg_bytes=os.path.getsize(out_svg), png_bytes=os.path.getsize(out_png),
                       svg_width=wpx, svg_height=hpx, viewBox=vb.strip(), paths=npaths, notes=log.replace('\n', ' | ')[:300])
    except Exception as exc:
        row.update(status='error', notes=f'{type(exc).__name__}: {exc}')
    return row


def main():
    tasks = []
    for setname, dirrel, _ in SETS:
        d = os.path.join(ROOT, dirrel)
        for f in sorted(os.listdir(d)):
            if f.lower().endswith('.eps'):
                tasks.append((setname, os.path.join(d, f), os.path.join(dirrel, f)))
    rows = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        for n, fut in enumerate(as_completed([ex.submit(convert_one, t) for t in tasks]), 1):
            r = fut.result()
            rows.append(r)
            if r['status'] != 'ok' or n % 25 == 0 or n == len(tasks):
                print(f"[{n}/{len(tasks)}] {r['status']} {r['set']}/{os.path.basename(r['source'])} "
                      f"svg={r.get('svg_bytes',0)/1024:.0f}KB paths={r.get('paths','?')} {r.get('notes','')[:100]}", flush=True)
    rows.sort(key=lambda r: (r['set'], r['source']))
    fields = ['set', 'source', 'source_archive', 'status', 'svg_width', 'svg_height', 'viewBox', 'paths', 'svg_bytes', 'png_bytes', 'target_svg', 'target_png', 'notes']
    os.makedirs(os.path.join(ROOT, 'manifests'), exist_ok=True)
    with open(os.path.join(ROOT, 'manifests', 'eps_conversion.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, '') for k in fields})
    json.dump(rows, open(os.path.join(ROOT, 'manifests', 'eps_conversion.json'), 'w'), indent=1)
    print('EPS done:', sum(1 for r in rows if r['status'] == 'ok'), '/', len(rows), 'vector ok;',
          'raster-only:', [os.path.basename(r['source']) for r in rows if r['status'] == 'raster-only'],
          'errors:', [r['source'] for r in rows if r['status'] not in ('ok', 'raster-only')])


if __name__ == '__main__':
    main()
