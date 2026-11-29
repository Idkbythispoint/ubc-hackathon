"""dm_edges_sweep.py '<json {variant_name: settings}>' [tag] [ds1 price grid] [ds5 price grid] - runs every variant of
dm_edges.py on ds1 and ds5 over a small price grid (Pool(4)), official scorer; prints the best price per variant and stint
and appends every run to runs_local/dm_edges_runs.jsonl."""
import os, sys, json
from multiprocessing import Pool
import dm_edges as de

if __name__ == "__main__":
    V = json.loads(sys.argv[1]); tag = sys.argv[2] if len(sys.argv) > 2 else "sweep"
    G = {"ds1_unmanaged": json.loads(sys.argv[3]) if len(sys.argv) > 3 else [2.85, 2.9, 2.95, 3.0, 3.05, 3.1, 3.15],
         "ds5_time_optimal": json.loads(sys.argv[4]) if len(sys.argv) > 4 else [2.45, 2.5, 2.55, 2.6, 2.65, 2.7, 2.75]}
    jobs = []
    for vn, v in V.items():
        for n, ps in G.items():
            ps_v = v.get("p_" + n[:3], ps)
            for p in ps_v:
                cf = {k: x for k, x in v.items() if not k.startswith("p_") and "@" not in k}; cf["p"] = p; cf["_v"] = vn
                cf.update({k.split("@")[0]: x for k, x in v.items() if k.endswith("@" + n[:3])})   # per-stint setting, e.g. "drop@ds1"
                jobs.append((n, cf))
    with Pool(4) as pool:
        res = pool.map(de.run, jobs, chunksize=1)
    with open(os.path.join(de.HERE, "runs_local", "dm_edges_runs.jsonl"), "a") as fh:
        for r in res:
            fh.write(json.dumps(dict(tag=tag, **r)) + "\n")
    print("total | pace energy ergo | events | F1 | blocks/lap (max) | med block s | med gap s | blocks<0.5 | gaps<0.5 | rows | dt soc")
    for vn in V:
        print("%s  %s" % (vn, json.dumps(V[vn])))
        for n in G:
            rr = [r for r in res if r["cfg"]["_v"] == vn and r["name"] == n]
            if not rr:
                continue
            b = max(rr, key=lambda r: r["total"])
            print("  %s best p %.2f: %s" % (n[:3], b["cfg"]["p"], de.fmt(b)))
            print("        all p: " + "  ".join("%.2f:%.2f(dt %.1f)" % (r["cfg"]["p"], r["total"], r["dt"]) for r in sorted(rr, key=lambda r: r["cfg"]["p"])))
