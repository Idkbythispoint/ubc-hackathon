"""wf_crash_identity: original team_submission.py vs wf_crash_variant.py (guarded _row_price line 686).
(a) clean stints: cue sequences must be identical row for row;
(b) the same stints with bus_current_a NaN on laps <l0>..<l1> (sensor drop-out): crash count of the
    original, gates / score of the variant.
usage: wf_crash_identity.py <n_generated> <seed0> [l0 l1]"""
import sys, os, traceback
import numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness

HERE = os.path.dirname(os.path.abspath(__file__))
VAR = os.path.join(HERE, os.environ.get("WF_VAR", "wf_crash_variant.py"))


def scen(seed, track):
    if seed < 0:
        return fs.load_public()[-seed - 1]
    return gen.random_scenario(np.random.default_rng(seed), track, idx=seed)


def bad_current(sc, l0, l1):
    cols = {c: sc.a[c].copy() for c in sc.a}
    lap = cols["lap"]
    cols["bus_current_a"][(lap >= l0) & (lap <= l1)] = np.nan
    phase = sc.phase_ir
    return fs.Scenario(cols=cols, name=sc.name + "_curnan", ir_scale=sc.ir_scale, phase_ir=phase)


def one(sc, track, path):
    m = harness.fresh(path=path)
    try:
        st = fs.run(sc, track, step_fn=m.step, record=True)
    except Exception as e:
        tb = traceback.extract_tb(e.__traceback__)[-1]
        return None, f"{type(e).__name__}@{tb.name}:{tb.lineno}", m._POLICY
    return st, None, m._POLICY


def job(a):
    seed, l0, l1 = a
    track = fs.load_track()
    sc = scen(seed, track)
    out = {"seed": seed, "name": sc.name}
    st0, e0, P0 = one(sc, track, None)
    st1, e1, P1 = one(sc, track, VAR)
    out["clean_exc"] = (e0, e1)
    if st0 is not None and st1 is not None:
        out["clean_diff_rows"] = int((st0["rec"]["cue"] != st1["rec"]["cue"]).sum())
        out["clean_score"] = round(fs.score(sc, track, st0)["total"], 2)
        out["row_mode"] = bool(P0.row_mode)
    if l0 > 0:
        sb = bad_current(sc, l0, l1)
        sb0, f0, _ = one(sb, track, None)
        sb1, f1, Pb = one(sb, track, VAR)
        out["bad_exc"] = (f0, f1)
        if sb1 is not None:
            r = fs.score(sb, track, sb1)
            out["bad_var"] = dict(total=round(r["total"], 2), fails=r["fails"], min_v=round(r["min_v"], 1),
                                  soc=round(r["soc"], 2), base=round(r["base_soc"], 2))
            if sb0 is not None:
                out["bad_diff_rows"] = int((sb0["rec"]["cue"] != sb1["rec"]["cue"]).sum())
    return out


if __name__ == "__main__":
    n, s0 = int(sys.argv[1]), int(sys.argv[2])
    l0, l1 = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 0)
    seeds = [-1, -2, -3, -4, -5] + list(range(s0, s0 + n))
    res = []
    with Pool(4) as pool:
        for r in pool.imap_unordered(job, [(s, l0, l1) for s in seeds], chunksize=1):
            res.append(r)
            print(r, flush=True)
    cl = [r for r in res if "clean_diff_rows" in r]
    print(f"\nSUMMARY clean: stints {len(res)} compared {len(cl)} with any differing row {sum(1 for r in cl if r['clean_diff_rows'])} "
          f"clean exceptions orig {sum(1 for r in res if r['clean_exc'][0])} var {sum(1 for r in res if r['clean_exc'][1])} "
          f"row-mode stints {sum(1 for r in cl if r.get('row_mode'))}")
    if l0 > 0:
        bv = [r["bad_var"] for r in res if "bad_var" in r]
        print(f"SUMMARY bad current laps {l0}-{l1}: orig crashes {sum(1 for r in res if r['bad_exc'][0])} / {len(res)}, "
              f"variant crashes {sum(1 for r in res if r['bad_exc'][1])}, variant gate failures {sum(1 for b in bv if b['fails'])}, "
              f"variant lowest V {min(b['min_v'] for b in bv) if bv else None}, lowest SoC {min(b['soc'] for b in bv) if bv else None}")
