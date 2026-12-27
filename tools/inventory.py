"""Scan extracted/ ILBM files, decode them, and write work/stats.json."""
import json
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from ilbm import decode_ilbm, resolve_aspect  # noqa: E402


def color_count(rgb):
    r = rgb[..., 0].astype(np.int64)
    g = rgb[..., 1].astype(np.int64)
    b = rgb[..., 2].astype(np.int64)
    return int(len(np.unique((r << 16) | (g << 8) | b)))


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else '.'
    stats = []
    for root, dirs, files in os.walk(os.path.join(base, 'extracted')):
        dirs.sort()
        for f in sorted(files):
            if not f.lower().endswith('.iff'):
                continue
            p = os.path.join(root, f)
            rel = os.path.relpath(p, os.path.join(base, 'extracted'))
            pkg = rel.split(os.sep)[0]
            relpath = os.path.relpath(p, os.path.join(base, 'extracted', pkg))
            rgb, info = decode_ilbm(p)
            cols = color_count(rgb)
            tw, th, applied, mode, note = resolve_aspect(pkg, relpath, info['width'], info['height'], *info['aspect'])
            stats.append(dict(pkg=pkg, relpath=relpath, file=f, colors=cols, tw=tw, th=th,
                              aspect_mode=mode, header_aspect_applied=applied, aspect_decision=note, **info))
    os.makedirs(os.path.join(base, 'manifests'), exist_ok=True)
    json.dump(stats, open(os.path.join(base, 'manifests', 'source_inventory.json'), 'w'), indent=1)
    print('total', len(stats))
    print('color images:')
    for s in sorted(stats, key=lambda s: -s['colors']):
        if s['planes'] > 1:
            print(f"  {s['pkg']}/{s['file']}: {s['width']}x{s['height']} -> {s['tw']}x{s['th']} planes={s['planes']} colors={s['colors']}")
    onebit = set()
    for s in stats:
        if s['planes'] == 1:
            rgb, _ = decode_ilbm(os.path.join(base, 'extracted', s['pkg'], s['relpath']))
            keys = (rgb[..., 0].astype(np.int64) << 16) | (rgb[..., 1].astype(np.int64) << 8) | rgb[..., 2].astype(np.int64)
            onebit.add(tuple(sorted(int(v) for v in np.unique(keys))))
    print('1-bit palettes:', onebit)
    print('largest square-pixel targets:')
    for area, tw, th, name in sorted(((s['tw'] * s['th'], s['tw'], s['th'], s['pkg'] + '/' + s['file']) for s in stats), reverse=True)[:8]:
        print(f'  {name}: {tw}x{th}')


if __name__ == '__main__':
    main()
