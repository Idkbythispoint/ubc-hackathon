"""wf2_vmode_stress.py [variants json]: false-entry stress test for the wf_fast_x row-mode entry rule.

Part A (hot laps in healthy stints): base style liftco 1.0 / liftco 1.25 / noisy 1.25 (ds2/ds4 laps; liftco x22 at
power 1.0 is public ds2 rebuilt lap by lap), power scale 0.96 / 1.00 / 1.04, one hot style (attack, topt, push),
pattern single (lap L), double (L, L+1) or split (L, L+4), L = 2..16.
Part B (push then recover, like ds3): push k laps then recover (k 2..10), power 0.93..1.07, ir 1.0 / 1.25, two lap draws;
plus topt-then-liftco and attack-then-liftco k 2..10.
For each case every variant is run; prints per-variant counts of changed entry, worse cases, and the cases where a
variant enters row mode (or enters earlier) on a stint whose never-cue finish is >= 25 % (false entry).
Seeds 425000+ (wf2_vmode block)."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
VAR = {"base": {}, "f10": {"path": "wf_mode_variant.py", "wf_fast_x": 10},
       "f15": {"path": "wf_mode_variant.py", "wf_fast_x": 15}, "f20": {"path": "wf_mode_variant.py", "wf_fast_x": 20}}

def cases():
    C = []
    for st, irm in (("liftco", 1.0), ("liftco", 1.25), ("noisy", 1.25)):
        for ps in (0.96, 1.0, 1.04):
            for hot in ("attack", "topt", "push"):
                for pat in ("single", "double", "split"):
                    for L in range(2, 17):
                        plan = [(st, irm)] * 22
                        plan[L - 1] = (hot, irm)
                        if pat == "double":
                            plan[L] = (hot, irm)
                        elif pat == "split":
                            plan[L + 3] = (hot, irm)
                        C.append(("A", "%s%.2f ps%.2f %s %s L%d" % (st, irm, ps, hot, pat, L), plan, ps))
    for k in range(2, 11):
        for ps in (0.93, 0.96, 1.0, 1.04, 1.07):
            for irm in (1.0, 1.25):
                for rep in (0, 1):
                    plan = [("push", irm)] * k + [("recover", irm)] * (22 - k)
                    C.append(("B", "push%d ps%.2f ir%.2f r%d" % (k, ps, irm, rep), plan, ps))
        for hot in ("topt", "attack"):
            for ps in (0.96, 1.0, 1.04):
                plan = [(hot, 1.0)] * k + [("liftco", 1.0)] * (22 - k)
                C.append(("B", "%s%d-liftco ps%.2f" % (hot, k, ps), plan, ps))
    return C

def work(a):
    global _track
    i, (part, label, plan, ps) = a
    if _track is None:
        _track = fs.load_track()
    out = {}
    for name, cfg in VAR.items():
        gen.build.rng = np.random.default_rng(425000 + i)
        sc = gen.build(plan, name="stress", power_scale=ps)
        m = h.fresh(**cfg)
        st = {"entry": None, "prev": False, "n": 0}
        def sf(tel, trk):
            o = m.step(tel, trk)
            rm = bool(m._POLICY.row_mode)
            if rm and not st["prev"]:
                st["n"] += 1
                if st["entry"] is None:
                    st["entry"] = int(tel["lap"])
            st["prev"] = rm
            return o
        r = fs.score(sc, _track, fs.run(sc, _track, step_fn=sf))
        out[name] = dict(tot=float(r["total"]), base=float(r["base_soc"]), fails=list(r["fails"]),
                         minv=float(r["min_v"]), soc=float(r["soc"]), entry=st["entry"], n_ent=st["n"])
    return i, part, label, out

if __name__ == "__main__":
    if len(sys.argv) > 1:
        VAR = json.loads(sys.argv[1])
    C = cases()
    with Pool(24) as p:
        res = p.map(work, list(enumerate(C)), chunksize=4)
    json.dump(res, open("wf2_vmode_stress.json", "w"))
    names = list(VAR)
    for part in ("A", "B"):
        rr = [r for r in res if r[1] == part]
        b25 = sum(1 for r in rr if r[3]["base"]["base"] >= 25.0)
        print("PART %s: %d cases, %d with never-cue finish >= 25 %%, base row-entered %d" % (
            part, len(rr), b25, sum(1 for r in rr if r[3]["base"]["entry"] is not None)))
        for name in names:
            d = np.array([r[3][name]["tot"] - r[3]["base"]["tot"] for r in rr])
            fails = sum(1 for r in rr if r[3][name]["fails"])
            print("  %-6s mean %.3f diff %+.4f | worse %d better %d | worst %+.2f best %+.2f | fails %d | minV %.1f minSoC %.2f" % (
                name, np.mean([r[3][name]["tot"] for r in rr]), d.mean(), int((d < -0.01).sum()), int((d > 0.01).sum()),
                d.min(), d.max(), fails, min(r[3][name]["minv"] for r in rr), min(r[3][name]["soc"] for r in rr)))
            if name == "base":
                continue
            fe = []
            for r in rr:
                e0, e1 = r[3]["base"]["entry"], r[3][name]["entry"]
                if e0 != e1:
                    earlier = e1 is not None and (e0 is None or e1 < e0)
                    fe.append((r[2], r[3]["base"]["base"], e0, e1, r[3][name]["tot"] - r[3]["base"]["tot"], earlier))
            print("         entry changed %d (earlier/new %d); among never-cue >= 25 %%: %d earlier/new (false entries), sum %+.2f" % (
                len(fe), sum(1 for x in fe if x[5]), sum(1 for x in fe if x[5] and x[1] >= 25.0),
                sum(x[4] for x in fe if x[5] and x[1] >= 25.0)))
            for x in sorted(fe, key=lambda x: x[4])[:12]:
                print("           %-40s base %.1f entry %s -> %s d %+.2f" % (x[0], x[1], x[2], x[3], x[4]))
    print("DONE")
