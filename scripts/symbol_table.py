"""Reading the symbol tables of mathlib-informath, for from_mathlib.py."""
import json, os, re

TABLES = ['definitions.dkgf', 'mathlib.dkgf', 'structures.dkgf']     # the later override the earlier
DERIVED = re.compile(r'__(structure|on|app\d*|in(?:_\d+)?)$')


def entries(path):
    out = {}
    for l in open(path, encoding='utf-8'):
        m = re.match(r'^([^#\s]\S*) : (.*)', l.rstrip('\n'))
        if m:
            out[m[1]] = m[2].strip()
    return out


def dkname(n):
    """Export.lean's Dedukti name of a Lean constant: Nat.Prime -> Nat__Prime"""
    n = n.replace('«', '').replace('»', '')
    enc = lambda p: ''.join(c if c.isascii() and (c.isalnum() or c in "_'?!") else '_u%x_' % ord(c) for c in p)
    return '__'.join(enc(p) for p in n.split('.'))


def leanname(dk):
    """The inverse, for constants that the export does not list"""
    return re.sub(r'_u([0-9a-f]+)_', lambda m: chr(int(m[1], 16)), dk.replace('__', '.'))


SPECIAL = {'Eqt': 'Eq', 'Lean_Set': 'Set', 'Lean_Num': 'Num', 'Lean_Circle': 'Circle', 'dist': 'Dist.dist',
           'EuclideanSpace__Fin': 'EuclideanSpace', 'MonoidWithInversion': None}


def load(mi):
    """-> table: dk -> (entry, file), lean: dk -> Lean name, exported: dk -> the
    exported definition, mapped: Informath base constant -> Lean name"""
    table = {}
    for f in TABLES:
        for c, e in entries(os.path.join(mi, f)).items():
            table[c] = (e, f)
    exported, lean = {}, {}
    for l in open(os.path.join(mi, 'out/definitions.jsonl'), encoding='utf-8'):
        d = json.loads(l)
        exported[d['dk']] = d
        lean[d['dk']] = d['lean']
    for l in open(os.path.join(mi, 'out/signatures.tsv'), encoding='utf-8'):
        n = l.split('\t')[0]
        lean.setdefault(dkname(n), n)
    mapped = {}
    for l in open(os.path.join(mi, 'mapping.tsv'), encoding='utf-8'):
        p = l.rstrip('\n').split('\t')
        if not l.startswith('#') and len(p) == 2:
            mapped[p[1]] = p[0]
    return table, lean, exported, mapped


def lean_of(dk, lean):
    """(Lean name, suffix of a derived constant or None)"""
    if dk in SPECIAL:
        return SPECIAL[dk], None
    if dk in lean:
        return lean[dk], None
    m = DERIVED.search(dk)
    if m:
        return lean_of(dk[:m.start()], lean)[0], m[1]
    return leanname(dk), None


if __name__ == '__main__':      # the Lean names, for LeanTypes.lean
    import sys
    table, lean, _, mapped = load(sys.argv[1])
    print('\n'.join(sorted({n for n in [lean_of(c, lean)[0] for c in table] + list(mapped.values()) if n})))
