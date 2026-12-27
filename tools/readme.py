"""Turn README.md into XHTML for the site. Handles only the Markdown that README uses."""
import os
import re
from html import escape, unescape

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = '**[Browse the contact sheets]'  # advice for people reading on GitHub


def target(url):
    """Where a README link leads from a page in sheets/. None if a website has nothing to show there."""
    if '://' in url or url.startswith('#'):
        return url
    m = re.fullmatch(r'docs/readmes(?:/(\w+)\.readme)?', url)
    if m:
        return 'readmes.xhtml' + (f'#{m[1]}' if m[1] else '')
    if url.startswith('sheets/'):
        return url[7:]
    return None if os.path.isdir(os.path.join(REPO, url)) else '../' + url


def inline(text):
    kept = []

    def keep(s):
        kept.append(s)
        return f'\0{len(kept) - 1}\0'

    def link(m):
        url = target(m[2])
        return keep(f'<a href="{escape(url)}">') + m[1] + keep('</a>') if url else m[1]

    def image(m):
        tag = re.sub(r'src="([^"]+)"', lambda s: f'src="../{s[1]}"', m[1].rstrip(' /'))
        return keep(f'<{tag}/>')
    text = re.sub(r'`([^`]+)`', lambda m: keep(f'<code>{escape(m[1])}</code>'), text)
    text = re.sub(r'<(img [^>]*)>', image, text)
    text = re.sub(r'<br ?/?>', lambda m: keep('<br/>'), text)
    text = re.sub(r'<(https?://[^>]+)>', lambda m: keep(f'<a href="{escape(m[1])}">{escape(m[1])}</a>'), text)
    text = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', link, text)
    text = escape(unescape(text), quote=False)
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])', r'<em>\1</em>', text)
    while '\0' in text:
        text = re.sub(r'\0(\d+)\0', lambda m: kept[int(m[1])], text)
    return text


def slug(heading):
    """The anchor GitHub gives a heading."""
    return re.sub(r'[^\w\- ]', '', heading.lower()).replace(' ', '-')


def cells(row):
    return [c.strip() for c in row.strip().strip('|').split('|')]


def convert(text):
    out = []
    for block in re.findall(r'```.*?```|(?:(?!```)[^\n]+(?:\n|$))+', text, re.S):
        lines = block.strip('\n').split('\n')
        first = lines[0]
        if first.startswith('```'):
            out.append(f'<pre>{escape(chr(10).join(lines[1:-1]))}</pre>')
        elif first.startswith('#'):
            assert len(lines) == 1, first
            marks, heading = first.split(' ', 1)
            out.append(f'<h{len(marks)} id="{slug(heading)}">{inline(heading)}</h{len(marks)}>')
        elif first.startswith('|'):
            row = lambda r, tag: '<tr>' + ''.join(f'<{tag}>{inline(c)}</{tag}>' for c in cells(r)) + '</tr>'  # noqa: E731
            out.append('<div class="wide"><table>\n<thead>' + row(first, 'th') + '</thead>\n<tbody>\n' + '\n'.join(row(r, 'td') for r in lines[2:]) + '\n</tbody>\n</table></div>')
        elif first.startswith('>'):
            out.append('<blockquote>' + convert('\n'.join(re.sub(r'^> ?', '', x) for x in lines)) + '</blockquote>')
        elif re.match(r'- |\d+\. ', first):
            assert all(re.match(r'- |\d+\. ', x) for x in lines), block
            tag = 'ul' if first.startswith('-') else 'ol'
            out.append(f'<{tag}>\n' + '\n'.join('<li>' + inline(re.sub(r'^(?:-|\d+\.) ', '', x)) + '</li>' for x in lines) + f'\n</{tag}>')
        elif not first.startswith(SKIP):
            out.append('<p>' + '<br/>\n'.join(inline(p) for p in re.split(r'  \n|\\\n', '\n'.join(lines))) + '</p>')
    return '\n'.join(out)
