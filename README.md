# mathlex
Towards a lexical resource for mathematical languages


## Index and browser

[mathlex-index.html](https://openmath.github.io/mathlex/mathlex-index.html) lists all entries in alphabetical order, on static pages in `index/`.
Each entry shows its id and its wordings in all languages; the other information and the links open under "Details and links".
After a change of the data, make the pages again:

    python3 scripts/index_html.py

[mathlex-browser.html](https://openmath.github.io/mathlex/mathlex-browser.html) shows the entries with their wordings in all languages,
the other information and the links on demand, and a search. An entry has its own address, such as `mathlex-browser.html#mathlib:Group`.
The page reads `from-mathlib/mathlib.jsonl.gz`, which `scripts/from_mathlib.py` writes together with the `.jsonl` file.
To try it locally: `python3 -m http.server`, then `http://localhost:8000/mathlex-browser.html`.


## Data from Mathlib

`from-mathlib/mathlib.jsonl` has one entry per line for each concept of Lean's
[Mathlib](https://github.com/leanprover-community/mathlib4) with an entry in the symbol tables (`.dkgf`) of
[mathlib-informath](https://github.com/GrammaticalFramework/mathlib-informath).
The fields are those of `scripts/dataformat.py`, with these conventions and additions:

- `id`: `mathlib:` and the Dedukti name (`dk_name`); `name` is the Lean name
- `status`: that the data comes from Claude, with a confidence (high, medium, low) for the wording, and where the wording comes from.
  Low means made by rule from the Lean name: often clumsy, sometimes wrong
- `latex`: the symbolic form in the symbol table, `null` if it has none
- `#1`, `#2`, ...: the explicit arguments of the Lean constant. In the LaTeX of binders (`Finset.sum`), the bound variable counts as an argument: `\sum_{#2 \in #1} #3`
- `gf_fun`: the GF tree to which Informath parses the entry, and `gf_profile` the arguments of the constant that it takes, in this order
- `gf_examples`: `abstract` is the tree of the whole example; `Eng`, `Fre`, `Ger`, `Swe`, `Cze` are linearized from it. A language is missing if it lacks a word of the tree
- `gf_variants`, `latex_variants`: the other forms of the entry, if any
- `dk_type`, `dk_def`, `lean_type`: Dedukti (without implicit and instance arguments) and Lean (with all of them)
- `derived`: for a constant that mathlib-informath derives from the Lean constant `name`, such as `Monoid__structure`, the noun "monoid"
- `alignments`: Lean documentation, the definition in mathlib-informath (or its line in the symbol table), Wikidata, sTeX ([SMGloM](https://gl.mathhub.info/smglom)), and the other databases that Mathlib's attributes refer to (Stacks, OEIS, ...);
  `alignment_confidence` tells where each comes from: high is Mathlib's own attribute, medium the same concept as judged by Claude, low a related or a more general concept
- `stex_sig`, `stex_macro`: those of the sTeX symbol, only where there is an alignment

Corrections to the alignments go to `from-mathlib/alignments.tsv`, and corrections to the wordings to mathlib-informath. To rebuild
(with `mathlib-informath` and `informath` beside this directory):

    python3 scripts/from_mathlib.py
    python3 scripts/index_html.py

After changes in mathlib-informath, `python3 scripts/update.py` there does all of this, the Lean types and
the renamings of Mathlib included. By hand, the two commands are enough when only wordings or alignments have changed. The Lean types are in `from-mathlib/lean-types.jsonl.gz`.
When mathlib-informath has new constants (the script warns about them) or a new Mathlib, make that file again first,
with `mathlib4` beside this directory and `W` a working directory:

    python3 scripts/symbol_table.py ../mathlib-informath > $W/names.txt
    (cd ../mathlib-informath; lake env lean --run ../mathlex/scripts/LeanTypes.lean < $W/names.txt | gzip -9 > $W/types.gz) && mv $W/types.gz from-mathlib/lean-types.jsonl.gz

The script also warns about alignments whose constant no longer has an entry, as after a renaming.
It needs the files that mathlib-informath generates in `out/` (`definitions.jsonl`, `definition-table.tsv`, `signatures.tsv`), which are not in its repository.
Push mathlib-informath and informath first, as the data links to their pages and to the lines of their symbol tables.

Candidates for more alignments, to be reviewed (most are wrong, as the words are ambiguous):

    python3 -I scripts/stex_symbols.py <clones of the SMGloM repositories> > $W/stex.jsonl
    python3 scripts/align.py from-mathlib/mathlib.jsonl $W/stex.jsonl > $W/candidates.tsv
