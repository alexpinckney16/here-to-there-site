"""Build the Here to There site as plain web pages from the design's .dc.html files.

Usage: python3 build.py <design project folder> <output folder>
"""
import html
import json
import os
import re
import shutil
import sys

SRC, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
SHARED = {'SiteHeader'}  # pieces used inside pages, not pages of their own


def out_name(stem):
    return 'index.html' if stem == 'Main' else stem + '.html'


def fix_links(text):
    text = re.sub(r'(?<![A-Za-z0-9_])Main\.dc\.html', 'index.html', text)
    return re.sub(r'([A-Za-z0-9_]+)\.dc\.html', r'\1.html', text)


def attr(attrs, name):
    m = re.search(r'\b' + name + r'\s*=\s*"([^"]*)"', attrs)
    return m.group(1) if m else ''


def convert_flow(body):
    def sc_if(m):
        return '<template data-sc="if" data-value="%s">' % attr(m.group(1), 'value')

    def sc_for(m):
        a = m.group(1)
        return '<template data-sc="for" data-list="%s" data-as="%s">' % (attr(a, 'list'), attr(a, 'as') or 'item')

    body = re.sub(r'<sc-if\b([^>]*)>', sc_if, body)
    body = re.sub(r'<sc-for\b([^>]*)>', sc_for, body)
    return body.replace('</sc-if>', '</template>').replace('</sc-for>', '</template>')


def parse(path):
    s = open(path, encoding='utf-8').read()
    title = re.search(r'<title>(.*?)</title>', s, re.S)
    a = s.index('<x-dc>') + len('<x-dc>')
    b = s.rindex('</x-dc>')
    inner = s[a:b]
    helmet = ''
    hm = re.search(r'<helmet>(.*?)</helmet>', inner, re.S)
    if hm:
        helmet = hm.group(1)
        inner = inner[:hm.start()] + inner[hm.end():]
    code = re.search(r'<script type="text/x-dc"[^>]*>(.*?)</script>', s, re.S).group(1)
    return {
        'title': title.group(1).strip() if title else 'Here to There',
        'helmet': fix_links(helmet).strip(),
        'body': convert_flow(fix_links(inner)).strip(),
        'code': fix_links(code).strip(),
        'imports': sorted(set(re.findall(r'<dc-import\s+name="([^"]+)"', inner))),
    }


def page(p, shared):
    head = [p['helmet']]
    tpls, scripts = [], []
    for name in p['imports']:
        c = shared[name]
        head.append(c['helmet'])
        tpls.append('<template id="h2t-tpl-%s">\n%s\n</template>' % (name, c['body']))
        scripts.append('<script>\n(function () {\n%s\nH2T.define(%s, Component);\n})();\n</script>' % (c['code'], json.dumps(name)))
    return '\n'.join([
        '<!doctype html>',
        '<html lang="en">',
        '<head>',
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<title>%s</title>' % p['title'],
        '\n'.join(h for h in head if h),
        '</head>',
        '<body>',
        '<div id="h2t-root"></div>',
        '<template id="h2t-template">\n%s\n</template>' % p['body'],
        '\n'.join(tpls),
        '<script src="runtime.js"></script>',
        '\n'.join(scripts),
        '<script>\n(function () {\n%s\nH2T.mount(Component);\n})();\n</script>' % p['code'],
        '</body>',
        '</html>',
        '',
    ])


def main():
    canvas = json.load(open(os.path.join(SRC, 'canvas.json'), encoding='utf-8'))
    live = [k for k, v in canvas['boards'].items() if v.get('page', 'current') == 'current']
    stems = [k[:-len('.dc.html')] for k in live]
    shared = {n: parse(os.path.join(SRC, n + '.dc.html')) for n in SHARED}
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith('.html'):
            os.remove(os.path.join(OUT, f))
    built = []
    for stem in stems:
        if stem in SHARED:
            continue
        p = parse(os.path.join(SRC, stem + '.dc.html'))
        open(os.path.join(OUT, out_name(stem)), 'w', encoding='utf-8').write(page(p, shared))
        built.append(out_name(stem))
    shutil.copy(os.path.join(HERE, 'runtime.js'), os.path.join(OUT, 'runtime.js'))
    shutil.copy(os.path.join(HERE, 'server.js'), os.path.join(OUT, 'server.js'))
    shutil.copy(os.path.join(HERE, 'package.json'), os.path.join(OUT, 'package.json'))
    # every link should point at a page that exists
    missing = set()
    for f in built:
        for href in re.findall(r'href="([A-Za-z0-9_]+\.html)', open(os.path.join(OUT, f), encoding='utf-8').read()):
            if href not in built:
                missing.add((f, href))
    print('built %d pages' % len(built))
    for f, h in sorted(missing):
        print('  link to a page that is not on the live site:', f, '->', h)


main()
