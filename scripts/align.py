#!/usr/bin/env python3
"""Candidate alignments of Mathlib concepts with Wikidata and sTeX, by words.

    python3 scripts/align.py from-mathlib/mathlib.jsonl stex.jsonl > candidates.tsv

A concept is a candidate for a Wikidata item or an SMGloM symbol if the words
of its entry (without the arguments: "#1 is a commutative monoid" ->
"commutative monoid") are the English label or definiendum, and the Lean name
says the same or no other Lean name of the same words does it better.  The
candidates are to be reviewed: from_mathlib.py reads the reviewed ones from
from-mathlib/alignments.tsv.
"""
import collections, gzip, json, os, re, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MI, INF = os.path.join(HERE, '../mathlib-informath'), os.path.join(HERE, '../informath')
PREP = r'(of|and|in|on|from|to|by|with|at|over|modulo|with respect to|for|into|under|between|along|as|relative to)'
CARRIERS = ['space', 'set', 'group', 'ring', 'function', 'module', 'element', 'number', 'field', 'matrix', 'graph', 'algebra',
            'ideal', 'category', 'functor', 'polynomial', 'map', 'relation', 'operator', 'measure', 'scheme', 'topological space',
            'sequence', 'property', 'order', 'extension', 'morphism']


def norm(s):
    return ' '.join(re.sub(r'[^a-z0-9*]+', ' ', s.lower().replace('’', "'").replace("'s", 's').replace('ö', 'o').replace('é', 'e').replace('ä', 'a')).split())


def phrase(eng):
    s = re.sub(r'^#\d( and #\d)? (is|are|has|have) ', '', eng)
    s = re.sub(r'^(an?|the) ', '', re.sub(r'^#\d ', '', s))
    s = re.sub(r'( ' + PREP + r')?( #\d)', '', s)
    return norm(s)


def name_words(lean):
    last = re.sub(r'^(Is|is)(?=[A-Z])', '', lean.split('.')[-1])
    return norm(' '.join(re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+', last)))


def main(data, stex):
    E = [json.loads(l) for l in open(data, encoding='utf-8')]
    uses = {}
    for l in open(os.path.join(MI, 'out/counts.tsv'), encoding='utf-8'):
        p = l.split('\t')
        uses[p[0]] = int(p[1])
    wd, labels = collections.defaultdict(dict), {}
    for f in ['qid-lexicon', 'qid-lexicon-mathgloss']:
        for l in open(os.path.join(INF, 'data', f + '.jsonl'), encoding='utf-8'):
            for q, v in json.loads(l).items():
                labels[q] = v
                if v.get('en'):
                    wd[norm(v['en'])][q] = 'label'
    for l in gzip.open(os.path.join(INF, 'data/qs1.jsonl.gz'), 'rt', encoding='utf-8'):
        for q, e in json.loads(l)['entities'].items():
            labels.setdefault(q, {})['desc'] = e.get('descriptions', {}).get('en', {}).get('value', '')
            for a in e.get('aliases', {}).get('en', []):
                wd[norm(a['value'])].setdefault(q, 'alias')
    sx = collections.defaultdict(dict)
    for l in open(stex, encoding='utf-8'):
        d = json.loads(l)
        for w in d['en'] + [d['uri'].split('&s=')[-1]]:
            sx[norm(w)][d['uri']] = d
    gloss = {}
    for l in open(os.path.expanduser('~/Informath/MathGloss/alignments/mathlib_mappings.csv'), encoding='utf-8'):
        m = re.search(r'\[(Q\d+)\].*\.html#([^)]+)\)', l)
        if m:
            gloss.setdefault(m[2], m[1])
    rows = []
    for e in E:
        eng = e['gf_examples'].get('Eng')
        if not eng or e.get('derived') not in (None, 'structure'):
            continue
        if e['name'] in gloss and 'wikidata' not in e['alignments'] and not e.get('derived'):
            rows.append(('wikidata', gloss[e['name']], e, 'MathGloss', labels.get(gloss[e['name']], {}).get('en', '')))
        p, n = phrase(eng), name_words(e['name'])
        ps = [p] + ([p + ' ' + c for c in CARRIERS] if e['gf_cat'] in ('Adj', 'Adj2', 'AdjC') else [])
        same = n in ps or n.replace(' ', '') == p.replace(' ', '')
        term = not (e['dk_type'] or 'Prop').rstrip('.').endswith(('Prop', 'Set'))
        if term and not same:
            continue
        for k in ps:
            if 'wikidata' not in e['alignments']:
                for q, how in wd.get(k, {}).items():
                    rows.append(('wikidata', q, e, how + (' +name' if same else ''), labels[q].get('en', '')))
            for u, d in sx.get(k, {}).items():
                rows.append(('stex', u, e, 'word' + (' +name' if same else ''), ', '.join(d['en'])))
    # the best constants of each target: named like it, then most used
    by = collections.defaultdict(list)
    for r in rows:
        by[r[0], r[1]].append(r)
    for (db, t), rs in sorted(by.items()):
        rs.sort(key=lambda r: (r[3] != 'MathGloss', 'name' not in r[3], -uses.get(r[2]['name'], 0)))
        for _, _, e, how, label in rs[:4]:
            print('\t'.join([e['dk_name'], db, t, how, label, e['name'], str(uses.get(e['name'], 0)), e['gf_examples']['Eng'],
                             labels.get(t, {}).get('desc', '')]))


if __name__ == '__main__':
    main(*sys.argv[1:3])
