"""Convert Aminet clip-art IFF (ILBM) files to square-pixel PNG and traced SVG.

Usage: python3 tools/convert.py [--limit N] [--only substring]
Outputs (under build/): png/<pkg>/<rel>.png, svg/<pkg>/<rel>.svg, manifests/iff_conversion.csv and .json
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
from PIL import Image

ROOT = os.environ.get('CLIPART_WORK') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ilbm import decode_ilbm, resolve_aspect  # noqa: E402

POTRACE_ARGS = ['-s', '-t', '2', '-a', '1.0', '-O', '0.2', '-u', '10', '--flat']
BW = {(0, 0, 0), (255, 255, 255)}


def rgb_hex(c):
    return '#%02x%02x%02x' % tuple(int(v) for v in c)


def packed(rgb):
    return (rgb[..., 0].astype(np.int64) << 16) | (rgb[..., 1].astype(np.int64) << 8) | rgb[..., 2].astype(np.int64)


def write_pbm(mask, path):
    h, w = mask.shape
    with open(path, 'wb') as f:
        f.write(b'P4\n%d %d\n' % (w, h))
        f.write(np.packbits(mask, axis=1).tobytes())


def run_potrace(mask, workdir, stem, turdsize=None, join=None):
    pbm = os.path.join(workdir, stem + '.pbm')
    svg = os.path.join(workdir, stem + '.svg')
    write_pbm(mask, pbm)
    args = list(POTRACE_ARGS)
    if turdsize is not None:
        args[2] = str(turdsize)  # -t <turdsize>
    if join:
        args += ['-z', join]  # how pixels that touch only at a corner are treated
    subprocess.run(['potrace', *args, '-o', svg, pbm], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    with open(svg, encoding='latin-1') as fh:
        txt = fh.read()
    os.remove(pbm)
    os.remove(svg)
    return re.findall(r'<path d="([^"]+)"', txt)


def png_1bit(gray_ink, tw, th, out_png):
    """gray_ink: uint8 0=ink, 255=paper at native resolution -> square-pixel 1-bit PNG."""
    g = Image.fromarray(gray_ink, 'L').resize((tw, th), Image.LANCZOS)
    mask = np.array(g) < 128
    out = Image.fromarray(np.where(mask, 0, 255).astype(np.uint8), 'L').convert('1', dither=Image.Dither.NONE)
    out.save(out_png, optimize=True)
    return mask  # ink at target resolution


def svg_1bit(mask, tw, th, out_svg, title, workdir, stem):
    ds = run_potrace(mask, workdir, stem)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="http://www.w3.org/2000/svg" width="{tw}" height="{th}" viewBox="0 0 {tw} {th}">',
             f'<title>{title}</title>']
    if ds:
        lines.append(f'<g fill="#000000" transform="translate(0,{th}) scale(0.1,-0.1)">')
        for d in ds:
            lines.append(f'<path d="{d}"/>')
        lines.append('</g>')
    lines.append('</svg>')
    with open(out_svg, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    return 1 if ds else 0


def png_color(rgb, tw, th, out_png):
    im = Image.fromarray(rgb, 'RGB').resize((tw, th), Image.LANCZOS)
    im.save(out_png, optimize=True)


def svg_color(rgb, tw, th, out_svg, title, workdir, stem, light_first=False):
    """Cumulative-colour-layer vector trace. rgb is at native resolution."""
    h, w = rgb.shape[:2]
    sx, sy = tw / w, th / h
    keys = packed(rgb)
    uniq, counts = np.unique(keys, return_counts=True)
    order = np.argsort(-counts)  # most frequent colour is the base rectangle
    if light_first:  # for scans: stacking light to dark keeps odd colours from showing along the edges
        order = np.argsort(-((uniq >> 16 & 255) * .299 + (uniq >> 8 & 255) * .587 + (uniq & 255) * .114), kind='stable')
    colors = []
    for i in order:
        k = int(uniq[i])
        colors.append(((k >> 16) & 255, (k >> 8) & 255, k & 255))
    rank = np.zeros((h, w), dtype=np.int32)
    for r, i in enumerate(order):
        rank[keys == int(uniq[i])] = r
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="http://www.w3.org/2000/svg" width="{tw}" height="{th}" viewBox="0 0 {tw} {th}">',
             f'<title>{title}</title>',
             f'<rect width="{tw}" height="{th}" fill="{rgb_hex(colors[0])}"/>']
    layers = 0
    # Low-colour (4-bit) artwork often uses 1-pixel checkerboard dithering; suppressing
    # specks would destroy that pattern, so only suppress specks on the 8-bit clip art.
    turdsize = 0 if len(colors) <= 16 else 2
    for k in range(1, len(colors)):
        ds = run_potrace(rank >= k, workdir, f'{stem}_L{k:03d}', turdsize=turdsize)
        if not ds:
            continue
        lines.append(f'<g fill="{rgb_hex(colors[k])}" transform="scale({sx:.8f},{sy:.8f}) translate(0,{h}) scale(0.1,-0.1)">')
        for d in ds:
            lines.append(f'<path d="{d}"/>')
        lines.append('</g>')
        layers += 1
    lines.append('</svg>')
    with open(out_svg, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    return layers


def svg_pixel_runs(rgb, tw, th, out_svg, title):
    """Pixel-exact vectorisation with merged rectangles (for 1-px checkerboard dither art)."""
    h, w = rgb.shape[:2]
    keys = packed(rgb)
    uniq, counts = np.unique(keys, return_counts=True)
    base = int(uniq[np.argmax(counts)])
    rects = {}  # colour -> list of (x, y, run_w, run_h)
    active = {}  # (x0, x1, colour) -> y_start
    for y in range(h):
        row = keys[y]
        changes = np.flatnonzero(row[1:] != row[:-1]) + 1
        starts = np.concatenate(([0], changes)).tolist()
        ends = np.concatenate((changes, [w])).tolist()
        cur = set()
        for x0, x1 in zip(starts, ends):
            cur.add((x0, x1, int(row[x0])))
        for key, y0 in active.items():
            if key not in cur:
                rects.setdefault(key[2], []).append((key[0], y0, key[1] - key[0], y - y0))
        active = {key: active.get(key, y) for key in cur}
    for key, y0 in active.items():
        rects.setdefault(key[2], []).append((key[0], y0, key[1] - key[0], h - y0))
    sx, sy = tw / w, th / h
    fill_base = rgb_hex(((base >> 16) & 255, (base >> 8) & 255, base & 255))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="http://www.w3.org/2000/svg" width="{tw}" height="{th}" viewBox="0 0 {tw} {th}" shape-rendering="crispEdges">',
             f'<title>{title}</title>',
             f'<rect width="{tw}" height="{th}" fill="{fill_base}"/>']
    if (sx, sy) != (1.0, 1.0):
        lines.append(f'<g transform="scale({sx:.8f},{sy:.8f})">')
    for color, rr in sorted(rects.items(), key=lambda kv: -len(kv[1])):
        if color == base:
            continue
        d = ''.join(f'M{x} {y}h{rw}v{rh}h-{rw}z' for x, y, rw, rh in rr)
        lines.append(f'<path fill="{rgb_hex(((color >> 16) & 255, (color >> 8) & 255, color & 255))}" d="{d}"/>')
    if (sx, sy) != (1.0, 1.0):
        lines.append('</g>')
    lines.append('</svg>')
    with open(out_svg, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    return len(rects)


# These four Borders2 pieces are built from 1-pixel checkerboard dithers; curve tracing
# cannot preserve that pattern, so they get a pixel-exact rectangle vectorisation instead.
PIXEL_EXACT_COLOR = {('Borders2', 'border58.iff'), ('Borders2', 'border59.iff'), ('Borders2', 'border60.iff'), ('Borders2', 'border61.iff')}


def convert_one(task):
    root, pkg, rel = task['root'], task['pkg'], task['rel']
    src = os.path.join(root, 'extracted', pkg, rel)
    rel_noext = os.path.splitext(rel)[0]
    out_png = os.path.join(root, 'png', pkg, rel_noext + '.png')
    out_svg = os.path.join(root, 'svg', pkg, rel_noext + '.svg')
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    os.makedirs(os.path.dirname(out_svg), exist_ok=True)
    t0 = time.time()
    row = dict(package=pkg, source=rel, source_archive=task['archive'], target_png=os.path.relpath(out_png, root), target_svg=os.path.relpath(out_svg, root))
    try:
        rgb, info = decode_ilbm(src)
        w, h = info['width'], info['height']
        tw, th, aspect_applied, aspect_mode, aspect_note = resolve_aspect(pkg, rel, w, h, *info['aspect'])
        keys = np.unique(packed(rgb))
        colors = [((int(k) >> 16) & 255, (int(k) >> 8) & 255, int(k) & 255) for k in keys]
        row.update(native_width=w, native_height=h, pixel_aspect='%d:%d' % tuple(info['aspect']),
                   aspect_mode=aspect_mode, header_aspect_applied='yes' if aspect_applied else 'no', aspect_decision=aspect_note,
                   square_width=tw, square_height=th, bitplanes=info['planes'], colors=len(colors),
                   palette=', '.join(rgb_hex(c) for c in colors[:8]) + (' ...' if len(colors) > 8 else ''))
        tmpdir = tempfile.mkdtemp(prefix='potrace_', dir=os.path.join(root, 'work', 'tmp'))
        try:
            if set(colors) <= BW:
                row['method'] = '1-bit outline (potrace)'
                lum = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]).astype(np.uint8)
                gray_ink = np.where(lum < 128, 0, 255).astype(np.uint8)
                mask = png_1bit(gray_ink, tw, th, out_png)
                layers = svg_1bit(mask, tw, th, out_svg, f'{pkg}/{rel} (traced from Aminet ILBM)', tmpdir, 'img')
            elif (pkg, rel) in PIXEL_EXACT_COLOR:
                row['method'] = 'colour, pixel-exact runs (1-px dither)'
                png_color(rgb, tw, th, out_png)
                layers = svg_pixel_runs(rgb, tw, th, out_svg, f'{pkg}/{rel} (pixel-exact vector runs, Aminet ILBM)')
            else:
                row['method'] = 'colour layers (potrace)'
                png_color(rgb, tw, th, out_png)
                layers = svg_color(rgb, tw, th, out_svg, f'{pkg}/{rel} (traced from Aminet ILBM)', tmpdir, 'img')
            note = '1-px checkerboard dither; pixel-exact rectangles instead of potrace curves' if (pkg, rel) in PIXEL_EXACT_COLOR else ''
            row.update(layers=layers, png_bytes=os.path.getsize(out_png), svg_bytes=os.path.getsize(out_svg),
                       seconds=round(time.time() - t0, 2), status='ok', notes=note)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
    except Exception as exc:  # keep going; report failures in manifest
        row.update(status='error', notes=f'{type(exc).__name__}: {exc}', seconds=round(time.time() - t0, 2))
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--only', default='')
    ap.add_argument('--workers', type=int, default=6)
    args = ap.parse_args()
    root = ROOT
    archive_of = {
        'Borders1': 'Borders1.lha', 'Borders2': 'Borders2.lha', 'Borders3': 'Borders3.lha', 'Borders4': 'Borders4.lha',
        'ChristmasClip1': 'ChristmasClip1.lha', 'ChristmasClip2': 'ChristmasClip2.lha',
        'Holiday1': 'Holiday1.lha', 'Holiday2': 'Holiday2.lha',
        'Xmas1': 'Xmas1.lha', 'Xmas2': 'Xmas2.lha', 'Xmas3': 'Xmas3.lha',
    }
    tasks = []
    ext_root = os.path.join(root, 'extracted')
    for pkg in sorted(archive_of):
        for dirpath, dirnames, filenames in os.walk(os.path.join(ext_root, pkg)):
            dirnames.sort()
            for f in sorted(filenames):
                if f.lower().endswith('.iff'):
                    rel = os.path.relpath(os.path.join(dirpath, f), os.path.join(ext_root, pkg))
                    if args.only and args.only.lower() not in (pkg + '/' + rel).lower():
                        continue
                    tasks.append(dict(root=root, pkg=pkg, rel=rel, archive=archive_of[pkg]))
    if args.limit:
        tasks = tasks[:args.limit]
    os.makedirs(os.path.join(root, 'work', 'tmp'), exist_ok=True)
    os.makedirs(os.path.join(root, 'manifests'), exist_ok=True)
    os.makedirs(os.path.join(root, 'png'), exist_ok=True)
    os.makedirs(os.path.join(root, 'svg'), exist_ok=True)
    rows = []
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(convert_one, t): t for t in tasks}
        for n, fut in enumerate(as_completed(futs), 1):
            row = fut.result()
            rows.append(row)
            if row['status'] != 'ok' or n % 20 == 0 or n == len(tasks):
                print(f"[{n}/{len(tasks)}] {row['status']} {row['package']}/{row['source']} "
                      f"{row.get('square_width','?')}x{row.get('square_height','?')} "
                      f"svg={row.get('svg_bytes',0)/1024:.0f}KB {row.get('seconds','?')}s {row.get('notes','')}", flush=True)
    rows.sort(key=lambda r: (r['package'], r['source']))
    fields = ['package', 'source', 'source_archive', 'status', 'method', 'native_width', 'native_height', 'pixel_aspect',
              'aspect_mode', 'header_aspect_applied', 'aspect_decision', 'square_width', 'square_height', 'bitplanes', 'colors', 'palette',
              'layers', 'png_bytes', 'svg_bytes', 'seconds', 'target_png', 'target_svg', 'notes']
    out_csv = os.path.join(root, 'manifests', 'iff_conversion.csv')
    out_json = os.path.join(root, 'manifests', 'iff_conversion.json')
    with open(out_csv, 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, '') for k in fields})
    json.dump(rows, open(out_json, 'w'), indent=1)
    ok = sum(1 for r in rows if r['status'] == 'ok')
    print(f'Done: {ok}/{len(rows)} ok in {time.time()-t0:.1f}s; total png={sum(r.get("png_bytes",0) for r in rows)/1e6:.1f}MB svg={sum(r.get("svg_bytes",0) for r in rows)/1e6:.1f}MB')


if __name__ == '__main__':
    main()
