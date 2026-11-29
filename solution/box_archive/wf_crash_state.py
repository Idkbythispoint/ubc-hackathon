"""wf_crash_state: (1) per-step time over public files, (2) state carried over when ONE module
object is reused for two scenarios back to back, vs each scenario on a fresh module (what test.py does).
usage: wf_crash_state.py [nameA nameB ...]"""
import sys, time
import numpy as np
from wf_crash_common import T, TRACK, load, fresh_module, evaluate

names = sys.argv[1:] or ["ds1_unmanaged", "ds3_hard_push"]

def timed(step):
    ts = []
    def f(a, b):
        t0 = time.perf_counter(); o = step(a, b); ts.append((time.perf_counter() - t0) * 1000.0); return o
    return f, ts

alone = {}
for nm in names:
    df, ir = load(nm)
    m = fresh_module()
    f, ts = timed(m.step)
    r, tr, orig = evaluate(df, ir, f)
    ts = np.array(ts)
    alone[nm] = (r, tr["lift_cue"].values.copy(), orig)
    print(f"ALONE {nm}: {r}")
    print(f"   step ms mean {ts.mean():.4f} p99 {np.percentile(ts, 99):.4f} max {ts.max():.3f} (argmax row {ts.argmax()})")

# back to back on one module object, both orders
for a, b in [(names[0], names[1]), (names[1], names[0])]:
    m = fresh_module()
    for k, nm in enumerate((a, b)):
        df, ir = load(nm)
        r, tr, _ = evaluate(df, ir, m.step, orig=alone[nm][2])
        cue = tr["lift_cue"].values
        diff = int((cue != alone[nm][1]).sum())
        print(f"B2B {a}->{b} pos{k} {nm}: {r}  | rows differing from alone: {diff}")
    P = m._POLICY
    print(f"   after: soc0={P.soc0} first_lap={P.first_lap} total_laps={P.total_laps} lap_idx={P.lap_idx} len(lap_hist)={len(P.lap_hist)} row_mode={P.row_mode}")
