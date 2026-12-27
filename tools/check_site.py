"""Check the published files: pages are well-formed XML, every local link resolves, images match data/images.csv."""
import csv
import glob
import json
import os
import sys
import xml.etree.ElementTree as ET

from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bad, links, anchors = [], 0, {}
for p in [os.path.join(REPO, 'index.html'), *glob.glob(os.path.join(REPO, 'sheets', '*.xhtml'))]:
    ids = set()
    for el in ET.parse(p).iter():
        if el.get('id') in ids and el.get('id'):
            bad.append((p, 'duplicate id', el.get('id')))
        ids.add(el.get('id'))
        for a in ('href', 'src'):
            t = el.get(a)
            if t and t.startswith('view.xhtml?'):
                t = '../' + t.split('?', 1)[1]
            if t and '://' not in t:
                links += 1
                t, _, anchor = t.partition('#')
                dest = os.path.normpath(os.path.join(os.path.dirname(p), t)) if t else p
                if not os.path.exists(dest):
                    bad.append((p, 'missing', t))
                elif anchor:
                    if dest not in anchors:
                        anchors[dest] = {e.get('id') for e in ET.parse(dest).iter()}
                    if anchor not in anchors[dest]:
                        bad.append((p, 'missing section', t + '#' + anchor))
rows = list(csv.DictReader(open(os.path.join(REPO, 'data', 'images.csv'), encoding='utf-8')))
for r in rows:
    f = f"{r['set']}/{r['name']}"
    for d, k in (('original-size', 'original'), ('corrected-size', 'corrected')):
        if Image.open(os.path.join(REPO, d, f + '.png')).size != (int(r[k + '_width']), int(r[k + '_height'])):
            bad.append((f, d, 'size'))
    s = ET.parse(os.path.join(REPO, 'vector', f + '.svg')).getroot()
    if (s.get('width'), s.get('height')) != (r['corrected_width'], r['corrected_height']):
        bad.append((f, 'vector', 'size'))
for p in csv.DictReader(open(os.path.join(REPO, 'data', 'pieces.csv'), encoding='utf-8')):
    f = os.path.join(REPO, 'pieces', p['set'], p['piece'])
    s = ET.parse(f + '.svg').getroot()
    if Image.open(f + '.png').size != (int(p['width']), int(p['height'])) or (s.get('width'), s.get('height')) != (p['width'], p['height']):
        bad.append((f, 'piece', 'size'))
text = open(os.path.join(REPO, 'sheets', 'details.js'), encoding='utf-8').read()
for f, d in json.loads(text[text.index('{'):text.rindex(';')]).items():
    for _, folder, ext in d['versions']:
        if not os.path.exists(os.path.join(REPO, folder, f'{f}.{ext}')):
            bad.append((f, 'missing version', folder, ext))
print('images', len(rows), 'links', links, 'problems', len(bad), bad[:10])
sys.exit(bool(bad))
