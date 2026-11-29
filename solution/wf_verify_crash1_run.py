"""wf_verify_crash1_run: test.py simulate_trace on lap-counter mutations, for several policy files.
usage: wf_verify_crash1_run.py <out.json> <policy files comma> <cases comma> [ds comma]"""
import sys, os, json, numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

def mutate(case, df):
    from wf_crash_data import mutate as m0
    d = df.copy(); L = df["lap"]
    idx = np.where(np.diff(L.values) != 0)[0] + 1
    if case == "my_flick_now":        # rows k..k+2 after the change read the old lap again? (k itself new, k+1..k+3 old)
        for k in idx: d.loc[k + 1:k + 3, "lap"] = L.iloc[k - 1]
        return d
    if case == "my_flick_long":       # 30 rows (3 s) of old lap after the change
        for k in idx: d.loc[k + 2:k + 31, "lap"] = L.iloc[k - 1]
        return d
    if case == "my_early":            # counter turns 2 rows early, then old for 1 row, then new
        for k in idx: d.loc[k - 3, "lap"] = L.iloc[k]; d.loc[k - 2, "lap"] = L.iloc[k - 1]
        return d
    return m0(case, df)

def job(a):
    case, name, path = a
    from wf_crash_common import load, fresh_module, evaluate
    df, ir = load(name)
    d = mutate(case, df)
    m = fresh_module(path)
    r, tr, orig = evaluate(d, ir, m.step)
    P = m._POLICY
    return dict(case=case, ds=name, pol=os.path.basename(path), laps=int(d["lap"].max()), r=r,
                lap_idx=P.lap_idx, n_hist=len(P.lap_hist), row_mode=P.row_mode)

if __name__ == "__main__":
    out = sys.argv[1]; pols = sys.argv[2].split(","); cases = sys.argv[3].split(",")
    ds = (sys.argv[4] if len(sys.argv) > 4 else "ds1_unmanaged,ds2_lift_coast,ds3_hard_push,ds4_noisy_ir,ds5_time_optimal").split(",")
    jobs = [(c, n, os.path.join(HERE, p)) for c in cases for n in ds for p in pols]
    res = []
    with Pool(8) as pool:
        for x in pool.imap_unordered(job, jobs, chunksize=1):
            res.append(x); r = x["r"]
            print(f"{x['case']:<15} {x['ds']:<17} {x['pol']:<30} laps {x['laps']} lap_idx {x['lap_idx']:3d} hist {x['n_hist']:3d} row {x['row_mode']!s:5} "
                  f"score {r['total']:6.2f} {'FAIL '+','.join(r['fails']) if r['fails'] else 'pass'} soc {r['soc']:6.2f} minV {r['min_v']:5.1f} dt {r['dt']:+5.2f} ev {r['ev']:4d} f1 {r['f1']:.3f}", flush=True)
    json.dump(res, open(out, "w"), default=str)
