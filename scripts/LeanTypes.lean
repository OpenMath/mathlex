import Mathlib
/-! The Lean types and cross-references of Mathlib constants, for
scripts/from_mathlib.py.  Reads constant names, one per line, on stdin and
prints one JSON object per line, with kind null if Mathlib has no such constant: name, kind, module, type (as `#check` shows
the ∀ form), signature, and the tags of Mathlib's own cross-reference
attributes (`@[wikidata Q11518]`, `@[stacks 01AB]`, ...).

Run in mathlib-informath, whose Lake environment has Mathlib:

    lake env lean --run ../mathlex/scripts/LeanTypes.lean < names.txt | gzip -9 > ../mathlex/from-mathlib/lean-types.jsonl.gz
-/
open Lean Meta

def kindOf : ConstantInfo → String
  | .thmInfo _ => "theorem" | .defnInfo _ => "def" | .axiomInfo _ => "axiom"
  | .opaqueInfo _ => "opaque" | .inductInfo _ => "inductive" | .ctorInfo _ => "constructor"
  | .recInfo _ => "recursor" | .quotInfo _ => "quot"

def oneLine (s : String) : String :=
  " ".intercalate ((s.splitOn "\n").map (fun t => t.trimAscii.toString) |>.filter (· ≠ ""))

unsafe def main : IO Unit := do
  initSearchPath (← findSysroot)
  enableInitializersExecution
  let env ← importModules #[{module := `Mathlib}] {} (trustLevel := 1024) (loadExts := true)
  let mut tags : Std.HashMap Name (Array Json) := {}
  for ts in Mathlib.CrossRef.tagExt.getState env do
    for t in ts do
      tags := tags.insert t.declName ((tags.getD t.declName #[]).push
        (Json.mkObj [("db", t.database.shortName), ("id", t.tag), ("url", t.database.url t.tag),
                     ("comment", t.comment)]))
  let stdin ← IO.getStdin
  let stdout ← IO.getStdout
  let ctx : Core.Context := {fileName := "<types>", fileMap := default, maxHeartbeats := 0, options := {}}
  let st : Core.State := {env}
  repeat
    let l ← stdin.getLine
    if l.isEmpty then break
    let n := l.trimAscii.toString.toName
    let some ci := env.find? n
      | stdout.putStrLn (Json.mkObj [("lean", l.trimAscii.toString), ("kind", Json.null)]).compress
        continue
    let act : MetaM (String × String) := do
      let ty ← ppExpr ci.type
      let sig ← PrettyPrinter.ppSignature n
      return (oneLine (toString ty), oneLine (toString sig.fmt))
    let (ty, sig) ← match ← (act.run' {} |>.run' ctx st).toBaseIO with
      | .ok r => pure r
      | .error _ => pure ("", "")
    let mod := (env.getModuleIdxFor? n).map (fun i => (env.header.moduleNames[i.toNat]!).toString)
    stdout.putStrLn (Json.mkObj [("lean", n.toString), ("kind", kindOf ci), ("module", mod.getD ""),
      ("type", ty), ("signature", sig), ("tags", Json.arr (tags.getD n #[]))]).compress
  stdout.flush
  IO.Process.exit 0      -- not waiting for the environment to be freed
