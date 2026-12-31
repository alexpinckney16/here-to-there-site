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
SHARED = {'SiteHeader', 'SiteFooter'}  # pieces used inside pages, not pages of their own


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


SITE = 'https://www.heretotherehealthcare.com/'
SITE_NAME = 'Here to There'
# Cloudflare Web Analytics (cookie-free visitor counts), added to every built page.
ANALYTICS = ('<!-- Cloudflare Web Analytics --><script type="module" src="https://static.cloudflareinsights.com/beacon.min.js" '
             'data-cf-beacon=\'{"token": "53e1a17e095e4910982421da330f50dd"}\'></script><!-- End Cloudflare Web Analytics -->')


def plain(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', fragment))).strip()


def describe(text, limit=160):
    """The page's own opening words, cut at a sentence end near the limit."""
    sentences = re.findall(r'[^.!?]+[.!?]+(?:[\u2019"\')]+)?|[^.!?]+$', text)
    out = ''
    for sent in sentences:
        sent = sent.strip()
        if out and len(out) + 1 + len(sent) > limit:
            break
        out = (out + ' ' + sent).strip()
    return out


# Pages whose opening words don't say what the page is about get their own search and link-preview description.
DESCRIPTIONS = {
    'ErTrip': 'How your insurance works at the ER: what you\u2019ll pay, what\u2019s protected from extra bills, and what to do if a bill looks wrong.',
}


def seo_head(stem, p):
    title = p['title']
    if stem != 'Main' and SITE_NAME not in title:
        title = title + ' \u00b7 ' + SITE_NAME
    if stem == 'Main':
        title = 'Here to There: Plain-English Guides to Healthcare'
    desc = describe(p['lead'])
    if stem == 'Main':
        desc = 'Get help choosing a health insurance plan, reading a medical bill, appealing a denial, and making sense of Medicare, Medicaid, and health policy.'
    desc = DESCRIPTIONS.get(stem, desc)
    url = SITE + ('' if stem == 'Main' else out_name(stem))
    share_title = p['h1'] or p['title']
    e = lambda v: html.escape(v, quote=True)
    big, small = _big(), _small()
    return title, '\n'.join([
        '<meta name="description" content="%s">' % e(desc),
        '<link rel="canonical" href="%s">' % e(url),
        '<link rel="icon" href="logo.svg" type="image/svg+xml">',
        '<link rel="apple-touch-icon" href="apple-touch-icon.png">',
        '<meta property="og:site_name" content="%s">' % SITE_NAME,
        '<meta property="og:type" content="website">',
        '<meta property="og:title" content="%s">' % e(share_title),
        '<meta property="og:description" content="%s">' % e(desc),
        '<meta property="og:url" content="%s">' % e(url),
    ] + (big if stem == 'Main' else small))


# The homepage gets the big name-first picture; every other page gets a small square logo,
# so shared links stay compact and the headline and description do the talking.
def _big():
    return [
        '<meta property="og:image" content="%sshare.png">' % SITE,
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:image:alt" content="Here to There: Plain-English guides to healthcare">',
        '<meta name="twitter:card" content="summary_large_image">',
    ]


def _small():
    return [
        '<meta property="og:image" content="%sshare-square.png">' % SITE,
        '<meta property="og:image:width" content="512">',
        '<meta property="og:image:height" content="512">',
        '<meta property="og:image:alt" content="Here to There logo">',
        '<meta name="twitter:card" content="summary">',
    ]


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
    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', inner, re.S)
    lead = re.search(r'<p[^>]*>(.*?)</p>', inner[h1.end():] if h1 else inner, re.S)
    return {
        'h1': plain(h1.group(1)) if h1 else '',
        'lead': plain(lead.group(1)) if lead else '',
        'title': title.group(1).strip() if title else 'Here to There',
        'helmet': fix_links(helmet).strip(),
        'body': convert_flow(fix_links(inner)).strip(),
        'code': fix_links(code).strip(),
        'imports': sorted(set(re.findall(r'<dc-import\s+name="([^"]+)"', inner))),
    }


def page(stem, p, shared):
    title, seo = seo_head(stem, p)
    head = [seo, p['helmet']]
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
        '<title>%s</title>' % html.escape(title, quote=False),
        '\n'.join(h for h in head if h),
        '</head>',
        '<body>',
        '<div id="h2t-root"></div>',
        '<template id="h2t-template">\n%s\n</template>' % p['body'],
        '\n'.join(tpls),
        '<script src="runtime.js"></script>',
        '\n'.join(scripts),
        '<script>\n(function () {\n%s\nH2T.mount(Component);\n})();\n</script>' % p['code'],
        ANALYTICS,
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
        open(os.path.join(OUT, out_name(stem)), 'w', encoding='utf-8').write(page(stem, p, shared))
        built.append(out_name(stem))
    for a in os.listdir(os.path.join(HERE, 'assets')):
        shutil.copy(os.path.join(HERE, 'assets', a), os.path.join(OUT, a))
    urls = [SITE] + [SITE + f for f in sorted(built) if f != 'index.html']
    open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + ''.join('  <url><loc>%s</loc></url>\n' % u for u in urls) + '</urlset>\n')
    open(os.path.join(OUT, 'robots.txt'), 'w', encoding='utf-8').write(
        'User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n' % SITE)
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
