"""wf2_vcrash_adv: adversarial cases where the new branches CAN fire (positive controls and costs).
 shortlap : a real short lap mid-stint (rows from start of lap L + k to the end of lap L deleted)
 flicker  : lap counter reads the previous lap for 3 rows after each change (round-1 case)
 lapclock : the harness feeds time_s = time since lap start (a false trigger of the clock reset)
 curnan   : bus_current_a NaN on laps 8-9 (the crash of _row_price)
Scores through fastsim for team_submission.py and every variant; counters from wf2_vcrash_instr.py.
usage: wf2_vcrash_adv.py"""
import os, traceback
import numpy as np
from multiprocessing import Pool
import fastsim as fs, harness

HERE = os.path.dirname(os.path.abspath(__file__))
VARS = [None, "wf_crash_variant.py", "wf_crash_variant2.py", "wf_crash_variant4.py", "wf_crash_variant_all.py",
        "wf2_vcrash_instr.py"]
SHORT = {"orig": "team_submission", "wf_crash_variant.py": "v1(a)", "wf_crash_variant2.py": "v2(a'+b)",
         "wf_crash_variant4.py": "v4(a'+c)", "wf_crash_variant_all.py": "all", "wf2_vcrash_instr.py": "instr"}


def mk(src, cols, name):
    return fs.Scenario(cols=cols, name=name, ir_scale=src.ir_scale)


def cases():
    pub = fs.load_public()
    out = []
    for di in (0, 1, 4):
        src = pub[di]
        lap = src.a["lap"]
        for L in (6, 12, 20):
            idx = np.where(lap == L)[0]
            for k in (30, 60, 99, 100, 150):
                keep = np.ones(src.n, bool)
                keep[idx[0] + k: idx[-1] + 1] = False
                cols = {c: src.a[c][keep].copy() for c in fs.Scenario.COLS}
                out.append(("shortlap", mk(src, cols, f"ds{di + 1}_L{L}_k{k}"), False))
    for di in (0, 1, 2, 4):
        src = pub[di]
        cols = {c: src.a[c].copy() for c in fs.Scenario.COLS}
        lap = cols["lap"]
        ch = np.where(np.diff(lap) != 0)[0] + 1
        for c0 in ch:
            lap[c0:c0 + 3] = lap[c0 - 1]
        out.append(("flicker", mk(src, cols, f"ds{di + 1}_flicker"), False))
    for di in range(5):
        out.append(("lapclock", pub[di], True))
    for di in (0, 2, 4):
        src = pub[di]
        cols = {c: src.a[c].copy() for c in fs.Scenario.COLS}
        m = (cols["lap"] >= 8) & (cols["lap"] <= 9)
        cols["bus_current_a"][m] = np.nan
        out.append(("curnan", mk(src, cols, f"ds{di + 1}_cur_nan_l8_9"), False))
    return out


def job(i):
    kind, sc, lapclock = cases()[i]
    track = fs.load_track()
    res = {"kind": kind, "name": sc.name + ("_lapclock" if lapclock else ""), "n": sc.n}
    for v in VARS:
        m = harness.fresh(path=os.path.join(HERE, v) if v else None)
        if lapclock:
            st0 = {"t0": None, "lap": None}

            def step(tel, trk, m=m, st0=st0):
                tel = dict(tel)
                if tel["lap"] != st0["lap"]:
                    st0["lap"] = tel["lap"]; st0["t0"] = tel["time_s"]
                tel["time_s"] = round(tel["time_s"] - st0["t0"], 2)
                return m.step(tel, trk)
        else:
            step = m.step
        try:
            st = fs.run(sc, track, step_fn=step)
            r = fs.score(sc, track, st)
            res[SHORT.get(v, "orig") if v else "orig"] = "%s %.2f soc %.2f minV %.1f" % (
                "FAIL" + str(r["fails"]) if r["fails"] else "ok", r["total"], r["soc"], r["min_v"])
        except Exception as e:
            tb = traceback.extract_tb(e.__traceback__)[-1]
            res[SHORT.get(v, "orig") if v else "orig"] = f"EXC {type(e).__name__}@{tb.name}:{tb.lineno}"
        if v == "wf2_vcrash_instr.py":
            s = m.WF2STATS
            res["ctr"] = {k: s[k] for k in ("a_guard_needed", "a_min_need", "b_fire", "c_fire", "c_changes", "c_min_ticks")}
    return res


if __name__ == "__main__":
    n = len(cases())
    with Pool(24) as pool:
        for r in pool.imap(job, range(n)):
            print(r, flush=True)
