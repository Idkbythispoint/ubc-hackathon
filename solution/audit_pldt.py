"""audit_pldt.py - time lost and score of cand_audit.py on ds2 / ds4 for several pl_dt values (fastsim = test.py)."""
import fastsim as fs, harness as h
tr = fs.load_track()
for sc in fs.load_public():
    if not sc.name.startswith(("ds2", "ds4")): continue
    for v in (2.8, 2.9, 3.0, 3.1):
        m = h.fresh("cand_audit.py", pl_dt=v); r = fs.score(sc, tr, fs.run(sc, tr, step_fn=m.step))
        print(sc.name, "pl_dt", v, "total %.3f dt %+.3f f1 %.3f events %d" % (r["total"], r["dt"], r["f1"], r["events"]))
