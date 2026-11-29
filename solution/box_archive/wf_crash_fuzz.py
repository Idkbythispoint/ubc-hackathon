"""wf_crash_fuzz: closed-loop packet fuzzing of step().
Every mutated packet is a COPY; exceptions are caught and recorded (row, type, line), output validated,
and policy internals checked for NaN/inf at the end.
usage: wf_crash_fuzz.py [seed0]"""
import sys, math, random, traceback, json
from multiprocessing import Pool
import fastsim as fs
import harness

TEL_KEYS = ["time_s", "lap", "lap_distance_m", "total_distance_m", "speed_kmh", "throttle_pct", "brake_pct",
            "bus_voltage_v", "bus_current_a", "soc_pct", "cum_energy_kwh", "g_lat", "g_long", "total_laps"]
TRK_KEYS = ["sector", "grade_pct", "curvature_inv_m", "corner_radius_m", "ref_speed_kmh", "braking_zone",
            "dist_to_next_brake_m"]
BADS = ["missing", "nan", "none", "inf", "str", "huge", "neg", "zero"]


def bad_value(kind, x):
    return {"nan": float("nan"), "none": None, "inf": float("inf"), "-inf": float("-inf"), "str": "abc",
            "list": [1, 2], "huge": 1e300, "neg": -1e6, "zero": 0, "numstr": "12.5", "bool": True}[kind]


def mutate(d, key, kind):
    d = dict(d)
    if kind == "missing":
        d.pop(key, None)
    else:
        d[key] = bad_value(kind, d.get(key))
    return d


def internals_ok(P):
    bad = []
    for k, v in vars(P).items():
        if isinstance(v, float) and (v != v or abs(v) == float("inf")):
            bad.append(k)
    return bad


def job(case):
    name, where, key, kind, p, seed = case
    rng = random.Random(seed)
    track = fs.load_track()
    sc = {s.name: s for s in fs.load_public()}[name]
    m = harness.fresh()
    errs = []
    badout = [0]
    i = [0]

    def f(tel, trk):
        i[0] += 1
        if rng.random() < p:
            if where == "tel":
                tel = mutate(tel, key, kind)
            else:
                trk = mutate(trk, key, kind)
        try:
            o = m.step(tel, trk)
        except Exception as e:
            tb = traceback.extract_tb(e.__traceback__)[-1]
            errs.append((i[0], type(e).__name__, str(e)[:80], tb.lineno))
            return {"lift_cue": 0}
        if not isinstance(o, dict) or o.get("lift_cue") not in (0, 1) or type(o.get("lift_cue")) is not int:
            badout[0] += 1
        return o

    st = fs.run(sc, track, step_fn=f)
    r = fs.score(sc, track, st)
    return dict(case=case, n_err=len(errs), first_err=errs[:3], badout=badout[0], nan_state=internals_ok(m._POLICY),
                total=round(r["total"], 2), fails=r["fails"], min_v=round(r["min_v"], 1), soc=round(r["soc"], 2))


if __name__ == "__main__":
    seed0 = int(sys.argv[1]) if len(sys.argv) > 1 else 310000
    cases = []
    s = seed0
    for name in ("ds1_unmanaged", "ds2_lift_coast"):
        for key in TEL_KEYS:
            for kind in BADS:
                for p in (0.05, 1.0):
                    cases.append((name, "tel", key, kind, p, s)); s += 1
        for key in TRK_KEYS:
            for kind in BADS:
                for p in (0.05, 1.0):
                    cases.append((name, "trk", key, kind, p, s)); s += 1
    res = []
    with Pool(4) as pool:
        for r in pool.imap_unordered(job, cases, chunksize=2):
            res.append(r)
            if r["n_err"] or r["badout"] or r["nan_state"] or r["fails"]:
                print(json.dumps(r), flush=True)
    n_err = sum(1 for r in res if r["n_err"])
    print(f"cases {len(res)}  with exceptions {n_err}  bad outputs {sum(1 for r in res if r['badout'])}  nan-state {sum(1 for r in res if r['nan_state'])}  gate failures {sum(1 for r in res if r['fails'])}")
    json.dump(res, open("wf_crash_fuzz_out.json", "w"))
