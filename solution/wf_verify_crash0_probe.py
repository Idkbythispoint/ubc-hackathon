"""wf_verify_crash0_probe.py: independent check of the _row_price complex-power crash.
Part 1 (testpy): public files through test.py's own load_clean_csv + simulate_trace, current corrupted.
Part 2 (gen <n> <seed0> <mode>): generated stints through fastsim; mode clean -> cue identity orig vs variant;
mode zero89 / zero1415 -> current set to 0 on those laps, crash counts and gates.
"""
import sys, os, math, traceback, importlib.util
import numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fastsim as fs, gen, harness as h
VAR = os.path.join(HERE, "wf_crash_variant.py")

def _tp():
    spec = importlib.util.spec_from_file_location("tpy", os.path.join(ROOT, "test.py"))
    t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t); return t

def where(e):
    tb = traceback.extract_tb(e.__traceback__)
    return " <- ".join(f"{f.name}:{f.lineno}" for f in tb[-3:][::-1])

def testpy(cases):
    t = _tp()
    track = t.load_clean_csv(os.path.join(ROOT, "Data for Algorithm", "track.csv"))
    files = {"ds1": "BC_Hacks_unmanaged_energy.csv", "ds5": "BC_Hacks_time_optimized.csv", "ds3": "BC_Hacks_hard_push_and_recover_drive.csv"}
    for ds, case in cases:
        df = t.load_clean_csv(os.path.join(ROOT, "Data for Algorithm", files[ds]))
        if case != "clean":
            kind, l0, l1 = case.split("_"); l0, l1 = int(l0), int(l1)
            m = (df["lap"] >= l0) & (df["lap"] <= l1)
            df.loc[m, "bus_current_a"] = float("nan") if kind == "nan" else (0.0 if kind == "zero" else -df.loc[m, "bus_current_a"])
        for label, path in (("orig", None), ("var", VAR)):
            mod = h.fresh(path=path)
            try:
                tr, st = t.simulate_trace(df, track, mod.step, ir_scale=1.0)
                print(f"{ds} {case:12s} {label:4s} OK   minV {tr['bus_voltage_v'].min():6.1f} finalSoC(trace) {tr['soc_pct'].iloc[-1]:6.2f} chatter {st.get('chatter_events')} f1 {st.get('spatial_f1', 0):.3f}", flush=True)
            except Exception as e:
                print(f"{ds} {case:12s} {label:4s} RAISE {type(e).__name__}: {str(e)[:70]} at {where(e)}", flush=True)

_track = None
def work(args):
    global _track
    seed, mode = args
    if _track is None: _track = fs.load_track()
    if seed < 0:
        sc = fs.load_public()[-seed - 1]
    else:
        sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    if mode != "clean":
        l0, l1 = (8, 9) if mode == "zero89" else (14, 15)
        cur = list(sc.cur)
        for i in range(sc.n):
            if l0 <= sc.lap[i] <= l1: cur[i] = 0.0
        sc.cur = cur
    out = {"seed": seed, "kind": getattr(sc, "kind", sc.name)}
    for label, path in (("orig", None), ("var", VAR)):
        m = h.fresh(path=path)
        try:
            st = fs.run(sc, _track, step_fn=m.step, record=True)
            r = fs.score(sc, _track, st)
            out[label] = ("ok", r["total"], bool(r["fails"]), r["min_v"], r["soc"], st["rec"]["cue"].astype(int))
        except Exception as e:
            out[label] = ("raise", type(e).__name__ + " " + where(e))
    return out

def genrun(n, s0, mode, pub):
    seeds = ([-1, -2, -3, -4, -5] if pub else []) + list(range(s0, s0 + n))
    with Pool(8) as pool:
        res = pool.map(work, [(s, mode) for s in seeds], chunksize=1)
    crash = {"orig": 0, "var": 0}; diffrows = 0; fails = {"orig": 0, "var": 0}; mv = {"orig": 1e9, "var": 1e9}; ms = {"orig": 1e9, "var": 1e9}
    dsc = []; kinds_crash = []
    for o in res:
        for lab in ("orig", "var"):
            r = o[lab]
            if r[0] == "raise":
                crash[lab] += 1
                if lab == "orig": kinds_crash.append((o["seed"], o["kind"], r[1]))
            else:
                fails[lab] += r[2]; mv[lab] = min(mv[lab], r[3]); ms[lab] = min(ms[lab], r[4])
        if o["orig"][0] == "ok" and o["var"][0] == "ok":
            diffrows += int((o["orig"][5] != o["var"][5]).sum()); dsc.append(o["var"][1] - o["orig"][1])
    print(f"mode {mode} stints {len(res)} (pub {pub}) seeds {s0}..{s0+n-1}")
    print(f"  crashes orig {crash['orig']} var {crash['var']}")
    print(f"  among both-ok stints ({len(dsc)}): differing cue rows {diffrows}, mean score diff {np.mean(dsc) if dsc else 0:+.4f}")
    for lab in ("orig", "var"):
        print(f"  {lab}: gate fails {fails[lab]}, lowest minV {mv[lab]:.1f}, lowest final SoC {ms[lab]:.2f} (over its non-crashing stints)")
    for k in kinds_crash[:6]: print("  orig crash", k)

if __name__ == "__main__":
    if sys.argv[1] == "testpy":
        cases = [(c.split(":")[0], c.split(":")[1]) for c in sys.argv[2:]]
        testpy(cases)
    else:
        genrun(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], len(sys.argv) > 5 and sys.argv[5] == "pub")
