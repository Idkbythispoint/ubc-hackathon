"""chat_grid.py <strategy.py> '<json list of cfg dicts>' [names] [workers] - official score, its four parts,
chatter events and lift-window F1 per config on public files (what holding the cue on buys in chatter)."""
import os, sys, json
from multiprocessing import Pool
import pub_grid
if __name__ == "__main__":
    strat = os.path.abspath(sys.argv[1]); cfgs = json.loads(sys.argv[2])
    names = sys.argv[3].split(",") if len(sys.argv) > 3 else ["ds1_unmanaged", "ds5_time_optimal"]
    nw = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    jobs = [(strat, c, n) for c in cfgs for n in names]
    with Pool(nw) as p: res = p.map(pub_grid.run, jobs)
    for r in res:
        b = r[4]
        print("%-52s %-16s total %6.2f | %s | events %5d | f1 %.3f" % (r[0], r[1], r[3], " ".join("%s %.2f" % (k[:5], v) for k, v in b.items()), r[5], r[6]))
