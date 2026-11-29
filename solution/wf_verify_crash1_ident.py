"""wf_verify_crash1_ident: row-by-row cue identity of policy variants vs team_submission.py on generated stints.
usage: wf_verify_crash1_ident.py <n> <seed0> <variant files comma>"""
import sys, os, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness
HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = [None, "single", "composite", "endgame"]
def job(a):
    seed, vars_ = a
    tr = fs.load_track()
    kind = KINDS[seed % 4]
    sc = gen.random_scenario(np.random.default_rng(seed), tr, kind=kind, idx=seed)
    lap = np.asarray(sc.a["lap"]).astype(int)
    ch = np.where(np.diff(lap) != 0)[0]
    mingap = int(np.diff(ch).min()) if len(ch) > 1 else -1
    m0 = harness.fresh(); s0 = fs.run(sc, tr, step_fn=m0.step, record=True)
    out = [seed, sc.kind, mingap, round(fs.score(sc, tr, s0)["total"], 2), bool(m0._POLICY.row_mode)]
    for v in vars_:
        m = harness.fresh(path=os.path.join(HERE, v)); s = fs.run(sc, tr, step_fn=m.step, record=True)
        out.append(int((np.asarray(s0["rec"]["cue"]) != np.asarray(s["rec"]["cue"])).sum()))
    return out
if __name__ == "__main__":
    n, s0, vs = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3].split(",")
    with Pool(8) as p:
        res = p.map(job, [(s, vs) for s in range(s0, s0 + n)], chunksize=1)
    for r in res: print(*r, flush=True)
    print("stints", len(res), "row-mode", sum(r[4] for r in res), "min lap gap rows", min(r[2] for r in res),
          "kinds", {k: sum(1 for r in res if r[1] == k) for k in set(r[1] for r in res)})
    for j, v in enumerate(vs):
        d = [r[5 + j] for r in res]
        print(v, "stints with any differing row:", sum(1 for x in d if x), "total differing rows:", sum(d))
