"""Take the white out of a black-and-white EPS drawing, leaving black shapes with holes in them.

These drawings were made for white paper: black shapes with white ones laid on top, then more black on those, and so on.
Each white shape is cut out of whatever black is below it, so that the paper shows through on any colour.
Drawings with greys or colours are left alone, because there white is one of the colours.
"""
import random
import re

import pathops

BLACK, WHITE = '#000000', '#ffffff'
SCALE = 64  # work on a larger drawing, because Skia rounds
CAPS = {'butt': pathops.LineCap.BUTT_CAP, 'round': pathops.LineCap.ROUND_CAP, 'square': pathops.LineCap.SQUARE_CAP}
JOINS = {'miter': pathops.LineJoin.MITER_JOIN, 'round': pathops.LineJoin.ROUND_JOIN, 'bevel': pathops.LineJoin.BEVEL_JOIN}

# Skia sometimes gives up, or gets it wrong, where edges coincide. Moving the shape by up to 1/20 of a point helps.
NUDGES = [(0, 0)] + [(a * n, b * n) for n in (.13, .37, .71, 1.3, 2.1, 3.2) for a, b in ((1, .6), (-.6, 1), (-1, -.6), (.6, -1))]


def shape(d, rule):
    path = pathops.Path(fillType=pathops.FillType.EVEN_ODD if rule == 'evenodd' else pathops.FillType.WINDING)
    for command, numbers in re.findall(r'([A-Za-z])([^A-Za-z]*)', d):
        n = [float(v) * SCALE for v in numbers.split()]
        {'M': path.moveTo, 'L': path.lineTo, 'C': path.cubicTo, 'Z': path.close}[command](*n)
    return path


def layers(svg):
    """The colour and outline of every shape, from the bottom up. pstoedit puts each path in a group of its own that has its style."""
    for group, d in re.findall(r'<g ([^>]*)>\s*<path d="([^"]*)"\s*/>\s*</g>', svg):
        style = dict(re.findall(r'([\w-]+)="([^"]*)"', group))
        path = shape(d, style.get('fill-rule'))
        if style['fill'] == 'none':
            path.stroke(float(style['stroke-width']) * SCALE, CAPS[style['stroke-linecap']], JOINS[style['stroke-linejoin']], float(style['stroke-miterlimit']))
            path.convertConicsToQuads()  # round joins and ends
            yield style['stroke'], path
        else:
            yield style['fill'], path


def halved(path):
    """The same outline with every cubic curve cut in two, which can be easier on Skia."""
    out, at = pathops.Path(fillType=path.fillType), None
    for verb, pts in path:
        if verb == pathops.PathVerb.CUBIC:
            mid = lambda p, q: ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)  # noqa: E731
            a, b, c = mid(at, pts[0]), mid(pts[0], pts[1]), mid(pts[1], pts[2])
            d, e = mid(a, b), mid(b, c)
            out.cubicTo(*a, *d, *mid(d, e))
            out.cubicTo(*e, *c, *pts[2])
        else:
            {pathops.PathVerb.MOVE: out.moveTo, pathops.PathVerb.LINE: out.lineTo, pathops.PathVerb.QUAD: out.quadTo,
             pathops.PathVerb.CLOSE: out.close}[verb](*(v for p in pts for v in p))
        at = pts[-1] if pts else at
    return out


def apart(a, b):
    return a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]


def combine(ink, path, operation):
    """Add a shape to the ink, or cut it out. The ink is a list of closed outlines with their bounds, filled by the even-odd rule,
    so the ones that are nowhere near the shape can be left as they are."""
    box = path.bounds
    near = pathops.Path(fillType=pathops.FillType.EVEN_ODD)
    for contour, bounds in ink:
        if not apart(bounds, box):
            near.addPath(contour)
    rnd = random.Random(1995)
    x0, y0, x1, y1 = box
    points = [(rnd.uniform(x0, x1), rnd.uniform(y0, y1)) for _ in range(300)]
    want = [near.contains(p) or path.contains(p) if operation == pathops.PathOp.UNION else near.contains(p) and not path.contains(p) for p in points]
    best = None
    once = halved(path)
    for version, (dx, dy) in [(v, n) for v in (path, once, halved(once)) for n in NUDGES]:
        try:
            out = pathops.op(near, version.transform(1, 0, 0, 1, dx, dy), operation, fix_winding=False)
        except pathops.PathOpsError:
            continue
        out.fillType = pathops.FillType.EVEN_ODD  # what Skia makes, whatever it says
        wrong = sum(out.contains(p) != w for p, w in zip(points, want))
        if best is None or wrong < best[0]:
            best = wrong, out
        if not wrong:
            break
    if best is None or best[0] > 3:  # a point or two may lie on an edge
        raise ValueError('could not combine shapes')
    return [o for o in ink if apart(o[1], box)] + [(c, c.bounds) for c in best[1].contours]


def number(v):
    return f'{v / SCALE:.3f}'.rstrip('0').rstrip('.')


def outline(path):
    out = []
    for verb, points in path.segments:
        letter = {'moveTo': 'M', 'lineTo': 'L', 'curveTo': 'C', 'qCurveTo': 'Q', 'closePath': 'Z', 'endPath': ''}[verb]
        if verb == 'qCurveTo':  # may be a chain, with the points between the curves left out
            for i, (x, y) in enumerate(points[:-1]):
                end = points[-1] if i == len(points) - 2 else ((x + points[i + 1][0]) / 2, (y + points[i + 1][1]) / 2)
                out.append('Q' + ' '.join(map(number, (x, y, *end))))
        else:
            out.append(letter + ' '.join(number(v) for p in points for v in p))
    return ''.join(out)


def cut_out_white(svg):
    """The drawing without its white, or None if there is none to take out or the drawing is not black-and-white."""
    colours = set(re.findall(r'(?:fill|stroke)="([^"]*)"', svg)) - {'none'}
    if colours != {BLACK, WHITE}:
        return None
    found = list(layers(svg))
    assert len(found) == svg.count('<path'), 'unexpected pstoedit SVG'
    ink = []
    for colour, path in found:
        ink = combine(ink, path, pathops.PathOp.UNION if colour == BLACK else pathops.PathOp.DIFFERENCE)
    head = re.match(r'.*?<svg [^>]*>\s*', svg, re.S)[0]
    return f'{head}<path fill="{BLACK}" fill-rule="evenodd" d="{''.join(outline(o) for o, _ in ink)}"/>\n</svg>\n'
