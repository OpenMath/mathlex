#!/usr/bin/env python3
"""The symbols of SMGloM (https://gl.mathhub.info/smglom), for aligning mathlex
with sTeX: one JSON object per line, with

  uri     https://mathhub.info?a=<archive>&p=<path>&m=<module>&s=<symbol>
  macro   the sTeX macro, or null for a \\symdecl* (no macro)
  sig     the argument signature (ii, iB, ...), '' without arguments
  title   the title of the module
  en, de  the words that the definitions give to the symbol (\\definiendum, \\definame)

    python3 -I scripts/stex_symbols.py <directory with the SMGloM repositories> > stex.jsonl
"""
import json, os, re, sys


def options(s):
    """args=2,name={a,b},primary -> dict"""
    out = {}
    for m in re.finditer(r'([\w-]+)\s*(?:=\s*(\{(?:[^{}]|\{[^{}]*\})*\}|[^,]*))?(?:,|$)', s or ''):
        out[m[1]] = (m[2] or '').strip().strip('{}')
    return out


def signature(opts):
    a = opts.get('args', '')
    return 'i' * int(a) if a.isdigit() else a


ARG = r'\{((?:[^{}]|\{[^{}]*\})*)\}'
OPT = r'(?:\[((?:[^\[\]{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\])?'


def clean(w):
    w = re.sub(r'\\[a-zA-Z]+\s*', '', w)
    return ' '.join(re.sub(r'[{}$~]', ' ', w).split())


def words(text, names):
    """symbol -> the words of its definienda; names: macro or name -> symbol"""
    out = {}
    sym = lambda s: names.get(s.split('?')[-1])
    for m in re.finditer(r'\\[dD]efiniendum' + OPT + ARG + r'\s*' + ARG, text):
        if sym(m[2]):
            out.setdefault(sym(m[2]), []).append(clean(m[3]))
    for m in re.finditer(r'\\[dD]efinames?' + OPT + ARG, text):
        s = sym(m[2])
        if s:
            o = options(m[1])
            out.setdefault(s, []).append(clean(o.get('pre', '') + s + o.get('post', '')))
    return {s: list(dict.fromkeys(w for w in ws if w)) for s, ws in out.items()}


def main(root):
    for d, subs, files in sorted(os.walk(root)):
        subs.sort()
        for f in sorted(files):
            if not f.endswith('.en.tex') or '/source' not in d:
                continue
            path = os.path.join(d, f)
            text = re.sub(r'(?<!\\)%.*', '', open(path, encoding='utf-8', errors='replace').read())
            mod = re.search(r'\\begin\{smodule\}' + OPT + r'\{([^}]*)\}', text)
            if not mod:
                continue
            rel = os.path.relpath(d, root).split('/source')
            archive, p = 'smglom/' + rel[0], rel[1].strip('/')
            syms = {}
            for m in re.finditer(r'\\sym(decl|def)(\*?)\s*\{([^}]*)\}\s*' + OPT, text):
                o = options(m[4])
                name = o.get('name') or m[3]
                syms[name] = (None if m[2] else m[3], signature(o))
            for m in re.finditer(r'\\begin\{(?:math|ext)structure\}\{([^}]*)\}' + OPT, text):
                syms.setdefault(m[2] or m[1], (m[1], ''))
            names = {n: n for n in syms}
            for n, (macro, _) in syms.items():
                if macro:
                    names.setdefault(macro, n)
            en = words(text, names)
            de_file = path[:-len('.en.tex')] + '.de.tex'
            de = words(open(de_file, encoding='utf-8', errors='replace').read(), names) if os.path.exists(de_file) else {}
            for n, (macro, sig) in syms.items():
                print(json.dumps({
                    'uri': 'https://mathhub.info?a=%s&p=%s&m=%s&s=%s' % (archive, p, mod[2], n),
                    'macro': macro, 'sig': sig, 'title': options(mod[1]).get('title', ''),
                    'en': en.get(n, []), 'de': [w for w in de.get(n, []) if w != n]}, ensure_ascii=False))


if __name__ == '__main__':
    main(sys.argv[1].rstrip('/'))
