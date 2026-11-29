"""pres_fill.py - copy the final results into the presentation page's data file (mechanical; no numbers typed by hand).

Reads   solution/runs_local/final/results.json
          {"models": {id: {"file", "official": {"ds1".."ds5", "weighted", "gates_pass"},
                           "human_pub": {level: {"weighted", "per_stint": {...}, "fails", "n_seeds"}},
                           "gen": {level: {"mean", "se", "n", "fails", "min_v"}}}},
           "meta": {...}}
Writes  D:/GPTcode/hackathon/BCHacks2027/web/presentation/presentation_data.js, ONLY the block between the lines
        "// BEGIN RESULTS" and "// END RESULTS" (plus the `updated:` line). Field-by-field mapping: FILL_SPEC.md there.

Rules
  * every model id the page knows (IDS below) gets an entry:
      in results.json                      -> copied (file, official, human_pub, gen; a missing part -> null = pending)
      not in results.json, file missing    -> {"notBuilt": true}   (page shows "not built", not pending)
      not in results.json, file exists     -> null                  (page shows "pending")
  * values are copied as they are; null stays null (pending). A per-stint value may be {"fail": "reason"} for a stint
    the gates zeroed. NaN / inf are refused.
  * ids in results.json that the page does not know are reported and skipped.

Usage (from solution/):
  ../.venv/Scripts/python.exe pres_fill.py [--results=runs_local/final/results.json] [--out=PATH] [--check]
  --check   validate and print what would be written, change nothing.
  Test of the filled state without touching presentation_data.js:
  ../.venv/Scripts/python.exe pres_fill.py --results=FAKE.json --test-out=D:/.../web/presentation/_test_data.js
  then open presentation.html?data=_test_data.js, and DELETE _test_data.js afterwards.
"""
import os
import sys
import json
import math
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DEFAULT = r"D:\GPTcode\hackathon\BCHacks2027\web\presentation\presentation_data.js"
RES_DEFAULT = os.path.join(HERE, "runs_local", "final", "results.json")
# page model id -> strategy file in solution/ (same list as presentation_data.js models[] and pres_timeline.py)
IDS = {
    "m1s": "team_submission.py", "m1n_bc": "nn_perfect_bc.py", "m1n": "nn_perfect.py",
    "m2s": "model2_human.py", "m2s_p": "model2_human_pedal.py", "m2n": "nn_m2.py", "m2n_p": "nn_m2_pedal_bc.py",
    "m3s": "driver_mode_v2.py", "m3n": "nn_m3.py", "m3n_bc": "nn_m3_bc.py",
    "m4s": "model4_human.py", "m4s_p": "model4_human_pedal.py", "m4n": "nn_m4.py", "m4n_p": "nn_m4_pedal_bc.py",
}
# m2n_p / m4n_p: only the BC pedal networks were shipped (nn_m2_pedal.py / nn_m4_pedal.py were never made).
# m3n_bc: the M3 BC network before ES (distinct from nn_m3.py). nn_m2_bc.py / nn_m4_bc.py are NOT page models: they are
# the same networks as nn_m2.py / nn_m4.py (identical scores), so results.json's m2n_bc / m4n_bc are reported and skipped.
PARTS = ("official", "human_pub", "gen")
STINTS = ("ds1", "ds2", "ds3", "ds4", "ds5")
WEIGHTS = {"ds1": 1.0, "ds2": 1.0, "ds3": 1.2, "ds4": 1.2, "ds5": 1.1}
BEGIN, END = "// BEGIN RESULTS", "// END RESULTS"


def bad_numbers(o, path=""):
    if isinstance(o, float) and not math.isfinite(o):
        return [path]
    if isinstance(o, dict):
        return [p for k, v in o.items() for p in bad_numbers(v, path + "." + str(k))]
    if isinstance(o, list):
        return [p for i, v in enumerate(o) for p in bad_numbers(v, "%s[%d]" % (path, i))]
    return []


def weighted_check(mid, off):
    if not isinstance(off, dict) or not isinstance(off.get("weighted"), (int, float)):
        return None
    tot = 0.0
    for s in STINTS:
        v = off.get(s)
        if isinstance(v, dict) and "fail" in v:
            v = 0.0
        if not isinstance(v, (int, float)):
            return None
        tot += WEIGHTS[s] * v
    calc = tot / sum(WEIGHTS.values())
    if abs(calc - off["weighted"]) > 0.006:
        return "%s: official.weighted %.4f but the per-stint values give %.4f" % (mid, off["weighted"], calc)
    return None


def build(res):
    models_in = res.get("models") or {}
    out, notes = {}, []
    for k in models_in:
        if k not in IDS:
            notes.append("unknown model id in results.json, skipped: %s" % k)
    for mid, fname in IDS.items():
        r = models_in.get(mid)
        if r is None:
            exists = os.path.exists(os.path.join(HERE, fname))
            out[mid] = None if exists else {"notBuilt": True}
            notes.append("%-7s not in results.json -> %s" % (mid, "pending (file exists)" if exists else "not built"))
            continue
        e = {"file": r.get("file", fname)}
        for p in PARTS:
            e[p] = r.get(p)
        w = weighted_check(mid, e["official"])
        if w:
            notes.append("WARNING " + w)
        out[mid] = e
        got = [p for p in PARTS if e[p] is not None]
        notes.append("%-7s %-24s parts: %s" % (mid, e["file"], ", ".join(got) or "none (all pending)"))
    blk = {"meta": res.get("meta"), "models": out}
    bad = bad_numbers(blk)
    if bad:
        raise SystemExit("NaN/inf in results.json at: " + ", ".join(bad))
    return blk, notes


def main():
    flags = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "1") for a in sys.argv[1:] if a.startswith("--"))
    rpath = flags.get("results", RES_DEFAULT)
    res = json.load(open(rpath, encoding="utf-8"))
    blk, notes = build(res)
    print("\n".join(notes))
    body = "  results: " + json.dumps(blk, indent=2, ensure_ascii=False).replace("\n", "\n  ") + ",\n"
    stamp = time.strftime("%Y-%m-%d %H:%M")
    if "test-out" in flags:      # filled-state test: a separate file that only overrides results (never left in place)
        with open(flags["test-out"], "w", encoding="utf-8") as f:
            f.write("// TEMPORARY filled-state test written by solution/pres_fill.py --test-out. DELETE after the check.\n")
            f.write("window.PRESENTATION.results = " + json.dumps(blk, ensure_ascii=False) + ";\n")
            f.write("window.PRESENTATION.updated = %s;\n" % json.dumps("TEST DATA " + stamp))
        print("wrote test file %s" % flags["test-out"])
        return
    out = flags.get("out", OUT_DEFAULT)
    txt = open(out, encoding="utf-8").read()
    a, b = txt.index(BEGIN), txt.index(END)
    a = txt.index("\n", a) + 1
    b = txt.rindex("\n", 0, b) + 1
    new = txt[:a] + body + txt[b:]
    try:
        rshow = os.path.relpath(rpath, os.path.dirname(HERE)).replace("\\", "/")
    except ValueError:          # another drive
        rshow = rpath.replace("\\", "/")
    lines = new.split("\n")
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith("updated:"):
            lines[i] = "  updated: %s," % json.dumps("%s (results from %s)" % (stamp, rshow))
            break
    new = "\n".join(lines)
    if "check" in flags:
        print("--check: %s not changed (%d -> %d bytes)" % (out, len(txt), len(new)))
        return
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(new)
    os.replace(tmp, out)
    print("wrote %s" % out)


if __name__ == "__main__":
    main()
