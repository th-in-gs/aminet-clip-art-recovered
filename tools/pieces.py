"""Split sheets that hold several unrelated pictures into individual pieces.

Ink separated by small gaps is grouped automatically. That cannot know which marks belong together,
so each sheet also has groupings checked by eye. Rectangles are (left, top, right, bottom) in
corrected-size pixels, before cropping:
  join  each entry (a list of rectangles) makes one piece from all groups centred inside it
  cut   ink inside the rectangle is a piece of its own, even if it nearly touches something else
  drop  file-name labels and dust, left out of the pieces (they remain on the sheet)
"""
import numpy as np


def _m(*boxes):
    """Rectangles measured on a proof sheet drawn at 1.649 times actual size."""
    return [tuple(round(v / 1.649) for v in b) for b in boxes]


def _each(*boxes):
    return [[b] for b in _m(*boxes)]


SHEETS = {
    'Borders1/antique': dict(reach=6),
    'Borders1/border04': dict(reach=6, drop=[(300, 0, 336, 30)]),
    'Borders1/border11': dict(reach=5),
    'Borders2/curve': dict(reach=3),
    'Borders2/fable': dict(reach=5),
    'Borders2/fairy_tale': dict(reach=2),
    'Borders2/flower01': dict(reach=6),
    'Borders2/flower05': dict(reach=4),
    'Borders3/flower09': dict(reach=6),
    'Borders3/misc0': dict(reach=2, drop=[(215, 40, 335, 70)]),
    'Borders3/misc1': dict(reach=4, drop=[(365, 5, 465, 36)]),
    'Borders3/misc2': dict(reach=1, drop=[(215, 59, 305, 77)], join=[
        [(78, 74, 282, 105), (78, 105, 108, 278)], [(320, 71, 506, 89), (489, 71, 506, 260)]]),
    'Borders3/misc3': dict(reach=3, drop=_m((640, 20, 790, 44))),
    'Borders3/misc5': dict(reach=2),
    'Borders3/misc6': dict(reach=3),
    'Borders3/misc7': dict(reach=2, cut=[(149, 18, 167, 51)]),
    'Holiday1/children': dict(reach=6, drop=_m((570, 0, 705, 26)), join=_each((60, 26, 940, 606))),
    'Holiday1/easter12': dict(reach=2, drop=_m((755, 0, 890, 30)), join=_each(
        (76, 122, 297, 211), (163, 238, 411, 546), (432, 279, 728, 474), (328, 520, 652, 853), (612, 486, 922, 853),
        (326, 855, 527, 968), (550, 855, 782, 961), (310, 986, 492, 1085), (513, 1006, 690, 1106), (674, 949, 910, 1058),
        (840, 1050, 908, 1106), (54, 766, 270, 1077), (156, 674, 341, 779))),
    'Holiday1/halloween03': dict(reach=2, drop=_m((690, 0, 822, 30)), join=_each(
        (28, 461, 430, 832), (80, 115, 296, 291), (262, 115, 924, 246), (319, 237, 461, 344), (492, 268, 867, 516), (8, 656, 920, 1057))),
    'Holiday1/halloween04': dict(reach=6, drop=[(477, 0, 553, 14)]),
    'Holiday1/halloween11': dict(reach=2, join=_each(
        (24, 38, 867, 275), (444, 277, 676, 509), (172, 276, 463, 797), (718, 269, 925, 420), (72, 467, 188, 606), (60, 629, 235, 793),
        (476, 418, 898, 791), (63, 812, 276, 1119), (301, 862, 601, 1124), (621, 835, 857, 1107))),
    'Holiday2/holiday0': dict(reach=3, join=_each((574, 16, 940, 86), (14, 384, 453, 600), (20, 894, 484, 1192), (545, 960, 870, 1132), (628, 528, 933, 889))
                              + [_m((211, 0, 487, 89), (249, 99, 443, 239))]),
    'Holiday2/holiday1': dict(reach=2, join=_each(
        (424, 70, 702, 279), (702, 134, 810, 260), (168, 106, 457, 492), (453, 283, 595, 428), (134, 496, 467, 732), (591, 264, 803, 528), (468, 429, 810, 988))),
    'Holiday2/liberty0': dict(reach=2, join=_each(
        (186, 0, 792, 558), (189, 564, 348, 742), (369, 571, 525, 742), (541, 566, 700, 742), (190, 770, 362, 962), (371, 774, 532, 944),
        (534, 774, 699, 944), (189, 974, 349, 1144), (527, 971, 692, 1147))),
    'Holiday2/mothers_day1': dict(reach=5),
    'Holiday2/valentines0': dict(reach=6, drop=_m((745, 0, 880, 40))),
    'Xmas1/decor': dict(reach=3),
}
# Tiny geometric tiles and houses, chosen by eye: every pixel is part of the design, so their SVGs reproduce each one.
PIXEL_ART = {f'Borders3/misc6-{n:02d}' for n in (3, 4, 5, 6, *range(8, 21), 24, 26, 27, 30, 35, 36, 42)} | {f'Borders3/misc7-{n:02d}' for n in (*range(2, 17), *range(27, 34))}
# Files holding exactly the same picture as a sheet above.
SAME = {'Borders1/border34': 'Borders1/border04', 'Borders2/box1': 'Borders1/border11', 'Borders3/misc4': 'Borders3/misc2'}


def label(mask, corners=True):
    """Connected groups; pixels touching only at a corner are joined unless corners is False. Returns (label image, count); 0 is background."""
    parent = [0]
    gap = 0 if corners else 1

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    out = np.zeros(mask.shape, np.int32)
    prev = []
    for y, line in enumerate(mask):
        d = np.diff(np.r_[0, line.astype(np.int8), 0])
        cur, j = [], 0
        for a, b in zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()):
            while j < len(prev) and prev[j][1] < a + gap:
                j += 1
            k, lab = j, 0
            while k < len(prev) and prev[k][0] <= b - gap:
                r = find(prev[k][2])
                if lab and lab != r:
                    lab, r = min(lab, r), max(lab, r)
                    parent[r] = lab
                lab = lab or r
                k += 1
            if not lab:
                lab = len(parent)
                parent.append(lab)
            out[y, a:b] = lab
            cur.append((a, b, lab))
        prev = cur
    _, compact = np.unique([find(i) for i in range(len(parent))], return_inverse=True)
    return compact.reshape(-1)[out], int(compact.max())


def grow(mask, r):
    """Spread ink r pixels in every direction."""
    for _ in range(r):
        p = np.pad(mask, 1)
        mask = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1]
        p = np.pad(mask, 1)
        mask = p[1:-1, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return mask


def boxes(lab, n):
    ys, xs = np.nonzero(lab)
    t = lab[ys, xs]
    box = np.full((n + 1, 4), 10 ** 6)
    for k, v in enumerate((xs, ys, -xs - 1, -ys - 1)):
        np.minimum.at(box[:, k], t, v)
    box[:, 2:] *= -1
    return box, np.bincount(t, minlength=n + 1)


def split(ink, reach, join=(), cut=(), drop=(), min_ink=12):
    """Return (list of ink masks cropped to size, list of boxes, count of ink pixels left out)."""
    ink = ink.copy()
    total = int(ink.sum())
    for x0, y0, x1, y1 in drop:
        ink[y0:y1, x0:x1] = False
    own = np.zeros(ink.shape, bool)
    parts = []
    for x0, y0, x1, y1 in cut:
        m = np.zeros(ink.shape, bool)
        m[y0:y1, x0:x1] = ink[y0:y1, x0:x1]
        parts.append(m)
        own |= m
    rest = ink & ~own
    lab, n = label(grow(rest, reach))
    lab = np.where(rest, lab, 0)
    box, _ = boxes(lab, n)
    group = np.arange(n + 1)
    for g, rects in enumerate(join):
        for i in range(1, n + 1):
            cx, cy = (box[i, 0] + box[i, 2]) / 2, (box[i, 1] + box[i, 3]) / 2
            if group[i] <= n and any(a <= cx <= c and b <= cy <= d for a, b, c, d in rects):
                group[i] = n + 1 + g
    lab = group[lab]
    n += len(join)
    for m in parts:
        n += 1
        lab[m] = n
    box, size = boxes(lab, n)
    keep = sorted((i for i in range(1, n + 1) if size[i] >= min_ink), key=lambda i: box[i, 1])
    order = []  # reading order: rows of pieces, then left to right
    while keep:
        row = [i for i in keep if (box[i, 1] + box[i, 3]) / 2 <= box[keep[0], 3]]
        row = row or keep[:1]
        order += sorted(row, key=lambda i: box[i, 0])
        keep = [i for i in keep if i not in row]
    found = [tuple(int(v) for v in box[i]) for i in order]
    masks = [lab[b[1]:b[3], b[0]:b[2]] == i for i, b in zip(order, found)]
    return masks, found, total - sum(int(m.sum()) for m in masks)


def dot_share(ink):
    """Share of the drawing made of single-pixel dots or checkerboard shading, which outline tracing destroys."""
    p = np.pad(ink, 1)
    c = p[1:-1, 1:-1]
    beside = [p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]]
    corners = sum((d == c).astype(int) for d in (p[:-2, :-2], p[:-2, 2:], p[2:, :-2], p[2:, 2:]))
    alone = np.logical_and.reduce([n != c for n in beside])
    # a one-pixel diagonal line also has pixels with no neighbour beside them, but exactly two (or one) at the corners
    dots = alone & ((corners >= 3) | (corners == 0))
    return float(dots.sum() / max(1, ink.sum()))


def svg_exact(ink, path, title):
    """SVG that reproduces every pixel, with equal runs on successive rows merged into one rectangle."""
    h, w = ink.shape
    done, active = [], {}
    for y in range(h + 1):
        d = np.diff(np.r_[0, ink[y].astype(np.int8), 0]) if y < h else np.zeros(1)
        runs = set(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))
        done += [(a, top, b - a, y - top) for (a, b), top in active.items() if (a, b) not in runs]
        active = {r: active.get(r, y) for r in runs}
    d = ''.join(f'M{x} {y}h{rw}v{rh}h-{rw}z' for x, y, rw, rh in sorted(done, key=lambda r: (r[1], r[0])))
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" shape-rendering="crispEdges">\n'
                 f'<title>{title}</title>\n<path fill="#000000" d="{d}"/>\n</svg>\n')
