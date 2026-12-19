#!/usr/bin/env python3
"""mathlex-index.html and the pages index/<letter>-<k>.html that it links to:
all entries of from-mathlib/mathlib.jsonl in alphabetical order, as static
pages without JavaScript. The id and the wordings are shown; the other
information and the links are in a <details> element.

    python3 scripts/index_html.py

The markup is kept small, as there are about 28,000 entries: the labels of the
fields are made in CSS from the class names, and optional end tags are left out.
"""
import glob, html, itertools, json, os, re, urllib.parse

PER_PAGE = 400          # at most
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = [('Eng', 'en', 'English'), ('Fre', 'fr', 'French'), ('Ger', 'de', 'German'), ('Swe', 'sv', 'Swedish'), ('Cze', 'cs', 'Czech')]
DATABASES = [('lean', 'Mathlib'), ('mathlib-informath', 'mathlib-informath'), ('informath', 'Informath'),
             ('wikidata', 'Wikidata'), ('stex', 'sTeX'), ('stacks', 'Stacks project'), ('oeis', 'OEIS'),
             ('kerodon', 'Kerodon'), ('dlmf', 'DLMF'), ('pibase-topology', 'π-Base')]
FIELDS = [('st', 'Status'), ('la', 'LaTeX'), ('ln', 'Lean name'), ('lt', 'Lean type'), ('dn', 'Dedukti name'),
          ('dt', 'Dedukti type'), ('dd', 'Dedukti definition'), ('gc', 'GF category'), ('gf', 'GF function'),
          ('gp', 'Arguments used'), ('gt', 'GF tree of example'), ('sm', 'sTeX macro'), ('ss', 'sTeX signature'),
          ('dv', 'Derived'), ('li', 'Links'), ('va', 'Variant')]
esc = lambda s: html.escape(str(s), quote=False)
attr = lambda s: html.escape(str(s))

CSS = """
:root{color-scheme:light dark;--soft:light-dark(#59616e,#9ba5b3);--line:light-dark(#d9dee5,#2b323c);--link:light-dark(#0b4f8a,#7fbcf0)}
body{margin:0 auto;padding:16px max(16px,4vw);max-width:1200px;background:light-dark(#fff,#11151b);color:light-dark(#14181f,#e6e9ee);font:16px/1.5 system-ui,sans-serif}
a,summary{color:var(--link)}h1{margin:0;font-size:30px}h2{font-size:24px;margin:28px 0 8px}
nav{margin:12px 0}nav a{display:inline-block;padding:4px 7px}ul{list-style:none;padding:0;margin:0}li{padding:3px 0;overflow-wrap:anywhere}
article{border-top:1px solid var(--line);padding:10px 0}
h3{font:600 1em ui-monospace,Menlo,Consolas,"DejaVu Sans Mono",monospace;margin:0 0 4px;overflow-wrap:anywhere}
p{margin:0}header p{margin:8px 0;max-width:75ch}
article p{padding-left:6em;text-indent:-6em;overflow-wrap:anywhere}
article p::before{display:inline-block;width:6em;text-indent:0;color:var(--soft)}
summary{cursor:pointer;width:fit-content;padding:4px 0}
details>p{padding-left:11em;text-indent:-11em}details>p::before{width:11em}
p.c{font-family:ui-monospace,Menlo,Consolas,"DejaVu Sans Mono",monospace;font-size:.9em}
p.c::before{font:1rem system-ui,sans-serif;width:11rem}p.c{padding-left:11rem!important;text-indent:-11rem!important}
p.li a{margin-right:.3em}small{color:var(--soft)}
""" + ''.join('p[lang=%s]::before{content:"%s"}' % (c, n) for _, c, n in LANGS) + '\n' + \
    ''.join('.%s::before{content:"%s"}' % f for f in FIELDS) + '\n' + \
    'details>p[lang]{padding-left:11em;text-indent:-11em}\n'


def wordings(x):
    ex = x['gf_examples']
    if not any(l in ex for l, _, _ in LANGS):
        return '<p><small>no wording, only a symbolic form</small>'
    return ''.join('<p lang=%s>%s' % (c, esc(ex.get(l, '–'))) for l, c, _ in LANGS)


def field(cls, value, code=True):
    return '<p class="%s%s">%s' % (cls, ' c' if code else '', esc(value)) if value not in (None, '') else ''


def gf(x):
    profile = x['gf_profile']
    return field('gc', x['gf_cat']) + field('gf', x['gf_fun']) + \
        field('gp', None if profile is None else ', '.join('#%d' % i for i in profile) or 'none', False) + \
        field('gt', x['gf_examples'].get('abstract'))


def links(e):
    names, out = dict(DATABASES), []
    for db in sorted(e['alignments'], key=lambda d: list(names).index(d) if d in names else len(names)):
        url = e['alignments'][db]
        if not re.match('https?://', url):
            continue
        label = names.get(db, db)
        if db == 'wikidata':
            label += ' ' + url.split('/')[-1]
        elif db == 'stex':
            label += ' ' + urllib.parse.unquote(re.sub(r'.*[?&]a=([^&]*)&.*m=([^&]*)&s=(.*)', r'\1/\2?\3', url))
        why = e['alignment_confidence'].get(db)
        out.append('<a href="%s">%s</a>%s' % (attr(url), esc(label), ' <small>%s</small>' % esc(why) if why else ''))
    return '<p class=li>' + '<br>'.join(out)


def article(e):
    latex = [l for l in [e['latex']] + e.get('latex_variants', []) if l]
    return '<article id="%s"><h3>%s</h3>%s<details><summary>Details and links</summary>%s</details></article>\n' % (
        attr(e['id']), esc(e['id']), wordings(e),
        links(e) + field('st', e['status'], False) + ''.join(field('la', l) for l in latex) +
        field('dv', e.get('derived') and '%s of %s' % (e['derived'], e['name']), False) +
        field('ln', e['name']) + field('lt', e['lean_type']) +
        field('dn', e['dk_name']) + field('dt', e['dk_type']) + field('dd', e['dk_def']) + gf(e) +
        ''.join('<p class=va>' + wordings(v) + gf(v) for v in e.get('gf_variants', [])) +
        field('sm', e.get('stex_macro')) + field('ss', e.get('stex_sig')))


def page(title, body):
    return ('<!DOCTYPE html>\n<html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">\n'
            '<!-- made by scripts/index_html.py: do not edit -->\n<title>%s</title>\n<style>%s</style>\n%s</html>\n' % (esc(title), CSS, body))


def main():
    with open(os.path.join(HERE, 'from-mathlib/mathlib.jsonl'), encoding='utf-8') as f:
        entries = [json.loads(l) for l in f]
    key = lambda e: (e['dk_name'].lstrip('_').lower(), e['dk_name'])
    initial = lambda e: key(e)[0][:1].upper() if re.match('[a-z]', key(e)[0]) else 'other'
    entries.sort(key=lambda e: (initial(e) == 'other', key(e)))
    groups = [(i, list(es)) for i, es in itertools.groupby(entries, initial)]
    pages = []                  # letter, file, entries; the pages of a letter about equally long
    for i, es in groups:
        n = -(-len(es) // PER_PAGE)
        for k in range(n):
            pages.append((i, '%s-%d.html' % (i, k + 1), es[k * len(es) // n:(k + 1) * len(es) // n]))

    out = os.path.join(HERE, 'index')
    os.makedirs(out, exist_ok=True)
    for old in glob.glob(os.path.join(out, '*-*.html')):
        os.remove(old)
    for k, (i, name, es) in enumerate(pages):
        nav = '<nav>%s<a href="../mathlex-index.html#%s">Index</a>%s</nav>\n' % (
            '<a href="%s">← Previous</a>' % pages[k - 1][1] if k else '', i,
            '<a href="%s">Next →</a>' % pages[k + 1][1] if k + 1 < len(pages) else '')
        title = 'Mathlex index: ' + name[:-5].replace('-', ' ')
        with open(os.path.join(out, name), 'w', encoding='utf-8') as f:
            f.write(page(title, '<header><h1>%s</h1>\n<p>%s – %s</header>\n%s<main>\n%s</main>\n%s' % (
                title, esc(es[0]['id']), esc(es[-1]['id']), nav, ''.join(map(article, es)), nav)))

    body = ('<header><h1>Mathlex index</h1>\n<p>%s mathematical concepts from Lean\'s Mathlib, with their wordings in five languages. '
            '#1, #2 are the arguments. Most wordings are made by rule and not reviewed: the status under the details tells the confidence.\n'
            '<p><a href="https://github.com/OpenMath/mathlex#data-from-mathlib">About the data</a> · <a href="mathlex-browser.html">Browser with search</a></header>\n'
            '<nav>%s</nav>\n<main>\n' % (format(len(entries), ','), ''.join('<a href="#%s">%s</a>' % (i, i) for i, _ in groups)))
    for i, _ in groups:
        body += '<h2 id="%s">%s</h2>\n<ul>\n%s</ul>\n' % (i, i, ''.join(
            '<li><a href="index/%s">%s – %s</a> <small>%d entries</small>\n' % (name, esc(es[0]['dk_name']), esc(es[-1]['dk_name']), len(es))
            for j, name, es in pages if j == i))
    with open(os.path.join(HERE, 'mathlex-index.html'), 'w', encoding='utf-8') as f:
        f.write(page('Mathlex index', body + '</main>\n'))
    print('%d entries on %d pages' % (len(entries), len(pages)))


if __name__ == '__main__':
    main()
