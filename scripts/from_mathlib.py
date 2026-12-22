#!/usr/bin/env python3
"""from-mathlib/mathlib.jsonl: one entry, in the format of dataformat.py, for
each Mathlib concept with an entry in the symbol tables of mathlib-informath.

    python3 scripts/from_mathlib.py

The Lean types are read from from-mathlib/lean-types.jsonl.gz, to be made again
when there are new constants or a new Mathlib (see LeanTypes.lean and README.md);
the script tells which constants are not in that file.

The trees are Informath's own: RunInformath prints the symbol table as it
reads it, each entry a GF function with its argument profile.  The example of
an entry is the Example tree that the entry parses to (Examples.gf), and all
languages are linearized from that tree.  Needs Informath (-informath, default
../informath), RunInformath and the Python bindings of GF (pgf).
The alignments with Wikidata and sTeX are read from from-mathlib/alignments.tsv,
which is reviewed by hand (align.py proposes candidates).
"""
import argparse, collections, glob, gzip, html, json, os, re, subprocess, sys, tempfile
import pgf
import symbol_table

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ['Eng', 'Fre', 'Ger', 'Swe', 'Cze']
DOCS = 'https://leanprover-community.github.io/mathlib4_docs/'
MI_PAGES = 'https://grammaticalframework.github.io/mathlib-informath/'
GITHUB = 'https://github.com/GrammaticalFramework/%s/blob/%s/%s#L%d'
A, B = '(IdentProp (StrIdent "#1"))', '(IdentProp (StrIdent "#2"))'
# the connectives and quantifiers, hard-coded in MathCore: no Example trees
CORE = {'CoreAndProp': (2, 'CoreAndProp %s %s' % (A, B)), 'CoreOrProp': (2, 'CoreOrProp %s %s' % (A, B)),
        'CoreIffProp': (2, 'CoreIffProp %s %s' % (A, B)), 'CoreNotProp': (1, 'CoreNotProp %s' % A),
        'FalseProp': (0, 'FalseProp')}
SYMBOLIC = {'Compar': 'BinaryEquation %s (IdentTerm (StrIdent "#1")) (IdentTerm (StrIdent "#2"))',
            'Oper2': 'Oper2Term %s (IdentTerm (StrIdent "#1")) (IdentTerm (StrIdent "#2"))',
            'Oper': 'OperTerm %s (IdentTerm (StrIdent "#1"))',
            'Const': 'ConstTerm %s'}


def informath_links(mi, root):
    """a function from a Lean name, constant and file to the links to the page of the
    definition in mathlib-informath, or to the table entry if it has no page there"""
    pages, lines, commit = {}, {}, {}
    for f in sorted(glob.glob(os.path.join(mi, 'definitions/*.html'))):
        for i in re.findall(r'<div class=entry id="([^"]+)"', open(f, encoding='utf-8').read()):
            pages.setdefault(html.unescape(i), os.path.basename(f))
    files = {f: ('mathlib-informath', mi, f) for f in symbol_table.TABLES}
    files['baseconstants.dkgf'] = ('informath', root, 'share/baseconstants.dkgf')
    for repo, d, path in files.values():
        commit[repo] = subprocess.run(['git', '-C', d, 'rev-parse', 'origin/main'], check=True, capture_output=True, text=True).stdout.strip()
        text = subprocess.run(['git', '-C', d, 'show', commit[repo] + ':' + path], check=True, capture_output=True, text=True).stdout
        for k, l in enumerate(text.split('\n'), 1):
            lines[path, l.split(' :')[0]] = k

    def links(name, c, file):
        repo, _, path = files[file]
        out = {}
        if name in pages:
            out['mathlib-informath'] = MI_PAGES + 'definitions/%s#%s' % (pages[name], name)
        if (path, c) in lines and (repo == 'informath' or not out):
            out[repo] = GITHUB % (repo, commit[repo], path, lines[path, c])
        return out
    return links


class Grammar:
    def __init__(self, root):
        self.pgf = pgf.readPGF(os.path.join(root, 'share/InformathFull.pgf'))
        self.conc = {l: self.pgf.languages['Informath' + l] for l in LANGS}
        self.types, self.example = {}, {}
        for f in self.pgf.functions:
            ty = str(self.pgf.functionType(f)).split(' -> ')
            self.types[f] = ty
            if f.endswith('Example') and ty[-1] == 'Example' and 'BoundVariable' not in ty:
                self.example[ty[0]] = (f, ty[1:-1])

    def cat(self, tree):
        head = tree.lstrip('(').split()[0]
        return self.types[head][-1] if head in self.types else None

    def example_tree(self, tree, profile):
        """the Example tree of a symbol table entry: (cat, tree), tree None if it has none"""
        cat = self.cat(tree)
        if tree in CORE:
            return cat, CORE[tree][1]
        if cat not in self.example:
            return cat, None
        fun, args = self.example[cat]
        profile = profile or list(range(1, len(args) + 1))
        if len(args) != len(profile):
            return cat, None
        arg = lambda t, i: 'A_KindArgument' if t == 'KindArgument' else '(IntArgument %d)' % i
        t = '(%s)' % tree if ' ' in tree else tree
        return cat, ' '.join([fun, t] + [arg(t1, i) for t1, i in zip(args, profile)])

    def linearize(self, lang, tree):
        """the linearization, None where the language lacks a word of the tree"""
        try:
            toks = []
            def walk(b):
                for x in b:
                    if isinstance(x, str): toks.extend(x.split())
                    elif isinstance(x, pgf.Bracket): walk(x.children)
                    else: toks.append('&+')
            walk(self.conc[lang].bracketedLinearize(pgf.readExpr(tree)))
        except pgf.PGFError:
            return None
        s = ' '.join(toks)
        if not s or re.search(r'\[\w+\]', s):
            return None
        s = compound(re.sub(r'\s*&\+\s*', '', s))
        s = re.sub(r'\$ (#\d) \$', r'\1', re.sub(r'# (\d)', r'#\1', s).replace('"', ''))
        s = re.sub(r'\s+([,.;:)\]])', r'\1', s)
        return re.sub(r'([(\[])\s+', r'\1', s).strip()


# German compounds (Informath's UtilitiesGer.compoundCN), whose parts are joined by &@:
# the second part uncapitalized, and a linking s after -ung, -ion, -tät, -heit, -keit
# and -schaft (Stabilisator&@Äquivalenz, Funktion&@Raum: Stabilisatoräquivalenz,
# Funktionsraum); as Informath's Lexing.compoundTok
def compound(s):
    return re.sub(r'(ung|ion|tät|heit|keit|schaft)?&@(.)',
                  lambda m: (m.group(1) + 's' if m.group(1) else '') + m.group(2).lower(), s)


def informath_table(text, root):
    """RunInformath's reading of a symbol table: constant -> [(tree, profile)],
    the first one the primary; and its LaTeX macros"""
    with tempfile.NamedTemporaryFile('w', suffix='.dkgf', delete=False) as f:
        f.write(text)
    out = subprocess.run(['RunInformath', f.name], capture_output=True, text=True, check=True,
                         env=dict(os.environ, INFORMATH_ROOT=root)).stdout
    os.unlink(f.name)
    trees = {}
    for l in out.split('\n'):
        m = re.match(r'^([^#\s\\]\S*) : (.*)', l)
        if m:
            vs = []
            for v in m[2].split(' | '):
                p = re.match(r'(.*?)\s*(?:\[([\d,]*)\])?\s*$', v)
                vs.append((p[1].strip(), [int(i) for i in p[2].split(',')] if p[2] else [] if p[2] == '' else None))
            trees[m[1]] = list({json.dumps(v): v for v in vs}.values())
    return trees


def split_entry(e):
    """the variants of an entry, | inside $...$ and "..." not a separator"""
    out, cur, q = [], '', None
    for c in e:
        if q:
            q = None if c == q else q
        elif c in '$"':
            q = c
        elif c == '|':
            out.append(cur.strip()); cur = ''; continue
        cur += c
    return out + [cur.strip()]


def macros_of(text):
    out = {}
    for l in text.split('\n'):
        m = re.match(r'#MACRO \\newcommand\{(\\\w+)\}(?:\[(\d)\])?\{(.*)\}\s*$', l)
        if m:
            out[m[1]] = m[3]
    return out


def confidence(file, source):
    """how far the wording can be trusted, from where it comes"""
    if file == 'baseconstants.dkgf':
        return 'high', "Informath's base"
    if file in ('mathlib.dkgf', 'structures.dkgf'):
        return 'high', 'written one by one for the symbol table of mathlib-informath'
    if source == 'revised':
        return 'medium', 'written by Claude from the docstring and the type'
    if source == 'doc':
        return 'medium', 'extracted by rule from the docstring'
    if source == 'notation':
        return 'medium', "from Mathlib's notation"
    return 'low', 'made by rule from the Lean name'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-mi', default=os.path.join(HERE, '../mathlib-informath'))
    ap.add_argument('-informath', default=os.path.join(HERE, '../informath'))
    ap.add_argument('-types', nargs='+', default=[os.path.join(HERE, 'from-mathlib/lean-types.jsonl.gz')])
    ap.add_argument('-alignments', default=os.path.join(HERE, 'from-mathlib/alignments.tsv'))
    ap.add_argument('-o', default=os.path.join(HERE, 'from-mathlib/mathlib.jsonl'))
    opt = ap.parse_args()
    root = os.path.abspath(opt.informath)
    g = Grammar(root)

    table, lean, exported, mapped = symbol_table.load(opt.mi)
    types = {d['lean']: d for f in opt.types for d in map(json.loads, (gzip.open if f.endswith('.gz') else open)(f, 'rt', encoding='utf-8'))}
    base_path = os.path.join(root, 'share/baseconstants.dkgf')
    base = symbol_table.entries(base_path)
    base_types = {}
    for m in re.finditer(r'^(?:def )?(\S+) : (.*?)(?: := .*)?\.$', open(os.path.join(root, 'share/baseconstants.dk')).read(), re.M):
        base_types[m[1]] = m[2]
    text = open(base_path, encoding='utf-8').read() + '\n' + \
        '\n'.join(open(os.path.join(opt.mi, f), encoding='utf-8').read() for f in symbol_table.TABLES)
    trees, macros = informath_table(text, root), macros_of(text)

    revised = symbol_table.entries(os.path.join(opt.mi, 'layers/revised.dkgf'))
    sources = {}
    for l in open(os.path.join(opt.mi, 'out/definition-table.tsv'), encoding='utf-8'):
        p = l.rstrip('\n').split('\t')
        sources[p[0]] = p[5]
    aligned = collections.defaultdict(dict)
    if os.path.exists(opt.alignments):
        for l in open(opt.alignments, encoding='utf-8'):
            if not l.startswith('#'):
                c, db, uri, conf, how, label, macro = l.rstrip('\n').split('\t')
                aligned[c][db] = (uri, conf, '%s (%s)' % (how, label), macro)

    # the constants: those of the tables, and the Lean constants that
    # mapping.tsv translates to Informath's base, whose entries are used
    concepts = []       # dk, Lean name, suffix, entry, file
    mapped_lean = set(mapped.values())
    for b, n in mapped.items():
        if b in base:
            concepts.append((b, n, None, base[b], 'baseconstants.dkgf'))
    for c, (e, f) in table.items():
        n, suffix = symbol_table.lean_of(c, lean)
        if n in mapped_lean and not suffix:
            continue        # never used: the constant is translated to the base
        concepts.append((c, n, suffix, e, f))

    mi_links = informath_links(opt.mi, root)
    stats, out, skipped, untyped, mismatch = collections.Counter(), [], [], [], []
    for c, n, suffix, entry, file in concepts:
        t = types.get(n)
        if not t or not t['kind']:      # unknown to the file of types, or to Mathlib
            (skipped if t else untyped).append(c); continue
        variants, latex, examples = split_entry(entry), [], []
        verbal_src = [v for v in variants if v.startswith('"')]
        for v in variants:
            if v.startswith('$'):
                latex.append(v.strip('$'))
            elif v.startswith('\\'):
                latex.append(macros.get(v, v))
            elif SYMBOLIC.get(g.cat(v)):
                s = g.linearize('Eng', SYMBOLIC[g.cat(v)] % v)
                if s:
                    latex.append(s.strip('$ ').strip())
        for tree, profile in trees.get(c, []):
            if tree.startswith("'") or tree.startswith('\\') or g.cat(tree) in SYMBOLIC:
                continue
            cat, ex = g.example_tree(tree, profile)
            if profile is None:
                profile = [int(i) for i in re.findall(r'(?:IntArgument |"#)(\d+)', ex or '')]
            lins = {l: g.linearize(l, ex) for l in LANGS} if ex else {}
            examples.append({'gf_cat': cat, 'gf_fun': tree, 'gf_profile': profile,
                             'gf_examples': {'abstract': ex, **{l: s for l, s in lins.items() if s}}})
        # the English reading must be the entry itself
        if len(verbal_src) == len(examples):
            for src, x in zip(verbal_src, examples):
                if re.sub(r'\ba (?=[aeiou])', 'an ', re.sub(r'\W+', ' ', src).strip().lower()) != re.sub(r'\W+', ' ', x['gf_examples'].get('Eng', '')).strip().lower():
                    mismatch.append((c, src, x['gf_examples'].get('Eng')))
        conf, how = confidence(file, 'revised' if c in revised and file == 'definitions.dkgf' else sources.get(c, ''))
        if not examples:
            stats['no wording'] += 1
        d = exported.get(c, {}) if not suffix else {}
        dk_type = d.get('type') or (base_types.get(c) if file == 'baseconstants.dkgf' else None)
        dk_def = d.get('definiens') or None
        if not dk_def and ':=' in d.get('predicateDef', ''):
            dk_def = ' '.join(d['predicateDef'].split(':=', 1)[1].split()).rstrip('.')
        # the structure of a class (Monoid__structure: "monoid") is the concept of the class
        concept = c[:-len('__structure')] if suffix == 'structure' else c
        links = {'lean': DOCS + '%s.html#%s' % (t['module'].replace('.', '/'), n), **mi_links(n, c, file)}
        certainty = {}
        for tag in t['tags']:
            if tag['db'] not in links and suffix in (None, 'structure'):
                links[tag['db']] = tag['url']
                certainty[tag['db']] = "high: Mathlib's @[%s] attribute" % tag['db']
        for db, (uri, cf, h, _) in aligned.get(concept, {}).items():
            if db not in links:
                links[db] = uri
                certainty[db] = '%s: %s' % (cf, h)
        sx = aligned.get(concept, {}).get('stex')
        first = examples[0] if examples else {'gf_cat': None, 'gf_fun': None, 'gf_profile': None, 'gf_examples': {}}
        e = {'id': 'mathlib:' + c, 'name': n, 'status': 'Claude, confidence %s: %s' % (conf, how),
             'latex': latex[0] if latex else None}
        if sx:
            macro, sig = sx[3].split('|')
            e['stex_sig'], e['stex_macro'] = sig, macro or None
        e.update({'gf_cat': first['gf_cat'], 'dk_name': c, 'dk_type': dk_type, 'dk_def': dk_def,
                  'lean_type': t['type'] or None, 'gf_fun': first['gf_fun'], 'gf_profile': first['gf_profile'],
                  'gf_examples': first['gf_examples']})
        if suffix:
            e['derived'] = suffix
        if examples[1:]:
            e['gf_variants'] = examples[1:]
        if latex[1:]:
            e['latex_variants'] = latex[1:]
        e['alignments'], e['alignment_confidence'] = links, certainty
        out.append(e)
        stats['entries'] += 1; stats['confidence ' + conf] += 1
        stats['latex'] += bool(latex); stats['lean_type'] += bool(t['type']); stats['dk_type'] += bool(dk_type); stats['dk_def'] += bool(dk_def)
        stats['wording without example tree'] += bool(examples and not first['gf_examples']['abstract'])
        for l in LANGS: stats[l] += l in first['gf_examples']
        for db in ('wikidata', 'stex', 'mathlib-informath', 'informath'): stats[db] += db in links
    with open(opt.o, 'w', encoding='utf-8') as f:
        for e in out:
            f.write(json.dumps(e, ensure_ascii=False) + '\n')
    # the copy that mathlex-browser.html reads; mtime=0: the same data gives the same file
    with open(opt.o, 'rb') as f, open(opt.o + '.gz', 'wb') as z:
        z.write(gzip.compress(f.read(), 9, mtime=0))
    for k, v in stats.most_common():
        print('%6d %s' % (v, k), file=sys.stderr)
    print('not in this Mathlib (%d): %s' % (len(skipped), ' '.join(skipped)), file=sys.stderr)
    if untyped:
        print('WARNING: left out, as not in the file of Lean types, which needs an update (%d): %s' % (len(untyped), ' '.join(untyped)), file=sys.stderr)
    lost = sorted(set(aligned) - {e['dk_name'] for e in out})
    if lost:
        print('WARNING: alignments without an entry; renamed constants? (%d): %s' % (len(lost), ' '.join(lost)), file=sys.stderr)
    print('English differs from the entry: %d' % len(mismatch), *mismatch[:40], sep='\n  ', file=sys.stderr)


if __name__ == '__main__':
    main()
