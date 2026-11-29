"""wf2_vcrash_ident: row-for-row identity of the round-1 hardening variants against team_submission.py.
For every scenario: run team_submission.py and each variant through fastsim (fresh module each), compare
the lift_cue sequence and the emitted price sequence row by row; the instrumented copy
(wf2_vcrash_instr.py = wf_crash_variant_all.py + counters) reports whether the new branches ever ran.
usage:
  wf2_vcrash_ident.py gen <n> <seed0> [kind]      generated stints (kind: single|composite|endgame|mix)
  wf2_vcrash_ident.py fixed                       public, stitched (stitch_test), scaled (scaled_ds1), mid-lap starts
"""
import sys, os, traceback
import numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness

HERE = os.path.dirname(os.path.abspath(__file__))
VARS = ["wf_crash_variant.py", "wf_crash_variant2.py", "wf_crash_variant4.py", "wf_crash_variant_all.py",
        "wf2_vcrash_instr.py"]
_track = None
_pub = None


def T():
    global _track
    if _track is None:
        _track = fs.load_track()
    return _track


def P():
    global _pub
    if _pub is None:
        _pub = fs.load_public()
    return _pub


def run_one(sc, path):
    m = harness.fresh(path=path)
    prices = []

    def step(tel, trk):
        o = m.step(tel, trk)
        prices.append(o.get("price"))
        return o
    try:
        st = fs.run(sc, T(), step_fn=step, record=True)
    except Exception as e:
        tb = traceback.extract_tb(e.__traceback__)[-1]
        return None, None, f"{type(e).__name__}@{tb.name}:{tb.lineno}", m
    return st["rec"]["cue"].astype(int), np.array(prices, dtype=float), None, m


def compare(sc):
    c0, p0, e0, m0 = run_one(sc, None)
    out = {"name": sc.name, "n": sc.n, "exc_orig": e0, "row_mode": bool(m0._POLICY.row_mode), "diff": {}}
    for v in VARS:
        c1, p1, e1, m1 = run_one(sc, os.path.join(HERE, v))
        if e0 or e1:
            out["diff"][v] = ("EXC", e0, e1)
            continue
        out["diff"][v] = (int((c0 != c1).sum()), int((~np.isclose(p0, p1, rtol=0, atol=0, equal_nan=True)).sum()))
        if v == "wf2_vcrash_instr.py":
            out["stats"] = dict(m1.WF2STATS)
    return out


def gen_job(a):
    seed, kind = a
    sc = gen.random_scenario(np.random.default_rng(seed), T(), kind=None if kind == "mix" else kind, idx=seed)
    r = compare(sc)
    r["seed"] = seed
    r["kind"] = sc.kind
    return r


def fixed_scenarios():
    pub = P()
    scs = list(pub)

    def stitch(a, b, lap_cut=11):
        A, B = pub[a], pub[b]
        ia = np.where(A.a["lap"] <= lap_cut)[0]; ib = np.where(B.a["lap"] > lap_cut)[0]
        cols = {c: np.concatenate([A.a[c][ia], B.a[c][ib]]) for c in fs.Scenario.COLS}
        cols["soc_pct"][:] = 100.0
        return fs.Scenario(cols=cols, name="stitch_ds%d+ds%d" % (a + 1, b + 1), ir_scale=max(A.ir_scale, B.ir_scale))
    for a, b in ((1, 0), (0, 4), (2, 4), (4, 0), (3, 0), (1, 4)):
        scs.append(stitch(a, b))
    for di in (0, 4):
        for k in (1.08, 1.12, 1.16, 1.22):
            src = pub[di]
            cols = {c: src.a[c].copy() for c in fs.Scenario.COLS}
            for c in ("bus_current_a", "dc_power_kw", "cum_energy_kwh"):
                cols[c] = cols[c] * k
            scs.append(fs.Scenario(cols=cols, name="scaled_ds%d_x%.2f" % (di + 1, k), ir_scale=src.ir_scale))
    # files that start mid-lap: drop rows so that the first fragment is k rows long before the lap-2 change
    for di in range(5):
        src = pub[di]
        lap = src.a["lap"]
        i2 = int(np.where(lap == 2)[0][0])
        for k in (1, 5, 30, 60, 99, 100, 101, 150, 300):
            s0 = max(0, i2 - k)
            cols = {c: src.a[c][s0:].copy() for c in fs.Scenario.COLS}
            scs.append(fs.Scenario(cols=cols, name="midstart_ds%d_k%d" % (di + 1, k), ir_scale=src.ir_scale))
    return scs


def fixed_job(i):
    sc = fixed_scenarios()[i]
    return compare(sc)


def summarize(res, label):
    bad = [r for r in res if any(d != (0, 0) for d in r["diff"].values())]
    exc = [r for r in res if r["exc_orig"]]
    print(f"\n== SUMMARY {label}: scenarios {len(res)}, rows {sum(r['n'] for r in res)}, row-mode {sum(r['row_mode'] for r in res)}, "
          f"orig exceptions {len(exc)}, scenarios with any cue/price difference in any variant {len(bad)}")
    for v in VARS:
        dc = sum(r["diff"][v][0] for r in res if isinstance(r["diff"][v][0], int))
        dp = sum(r["diff"][v][1] for r in res if isinstance(r["diff"][v][1], int))
        ne = sum(1 for r in res if r["diff"][v][0] == "EXC")
        print(f"   {v:26s} differing cue rows {dc}  differing price rows {dp}  exceptions {ne}")
    st = [r["stats"] for r in res if "stats" in r]
    if st:
        agg = {
            "a_branch_calls": sum(s["a_branch"] for s in st), "a_guard_needed": sum(s["a_guard_needed"] for s in st),
            "a_min_ratio_S0_over_need": min(s["a_min_ratio"] for s in st), "a_min_S0": min(s["a_min_S0"] for s in st),
            "a_min_need": min(s["a_min_need"] for s in st),
            "b_fire": sum(s["b_fire"] for s in st), "b_min_dt_s": min(s["b_min_dt"] for s in st),
            "b_time_missing": sum(s["b_t_none"] for s in st),
            "c_lap_changes": sum(s["c_changes"] for s in st), "c_fire": sum(s["c_fire"] for s in st),
            "c_min_ticks_at_change_lapidx>1": min(s["c_min_ticks"] for s in st),
            "c_min_ticks_at_first_change": min(s["c_min_ticks_first"] for s in st),
        }
        print("   instrumented branches:", agg)
    for r in bad[:20]:
        print("   DIFF:", r.get("seed", ""), r["name"], r["diff"])


if __name__ == "__main__":
    mode = sys.argv[1]
    with Pool(24) as pool:
        if mode == "gen":
            n, s0 = int(sys.argv[2]), int(sys.argv[3])
            kind = sys.argv[4] if len(sys.argv) > 4 else "mix"
            res = pool.map(gen_job, [(s, kind) for s in range(s0, s0 + n)], chunksize=2)
            for k in sorted(set(r["kind"] for r in res)):
                summarize([r for r in res if r["kind"] == k], f"gen {kind} seeds {s0}-{s0 + n - 1} kind={k}")
            summarize(res, f"gen {kind} seeds {s0}-{s0 + n - 1} ALL")
        else:
            nfix = len(fixed_scenarios())
            res = pool.map(fixed_job, range(nfix), chunksize=1)
            for r in res:
                print(r["name"], r["n"], "row_mode" if r["row_mode"] else "", r["diff"]["wf_crash_variant_all.py"],
                      {k: r.get("stats", {}).get(k) for k in ("a_branch", "a_guard_needed", "a_min_need", "b_fire", "c_changes", "c_fire", "c_min_ticks", "c_min_ticks_first")})
            for grp in ("ds", "stitch", "scaled", "midstart"):
                summarize([r for r in res if r["name"].startswith(grp) and (grp != "ds" or "_" in r["name"] and not r["name"].startswith(("stitch", "scaled", "midstart")))], grp)
            summarize(res, "fixed ALL")
