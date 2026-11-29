"""pub_grid2.py <strategy.py> <json list of cfg dicts> [workers] - official scores on the five public files for each config."""
import os, sys, json
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pub_grid
if __name__ == "__main__":
    strat = os.path.abspath(sys.argv[1]); cfgs = json.loads(sys.argv[2]); workers = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    names = ["ds1_unmanaged", "ds2_lift_coast", "ds3_hard_push", "ds4_noisy_ir", "ds5_time_optimal"]
    row_only = [n for n in names if n in ("ds1_unmanaged", "ds3_hard_push", "ds5_time_optimal")]
    use = names if "--all" in sys.argv else row_only
    with Pool(workers) as p: res = p.map(pub_grid.run, [(strat, c, n) for c in cfgs for n in use])
    for c in cfgs:
        rr = {r[1]: r for r in res if r[0] == json.dumps(c)}
        print(json.dumps(c), "|", " ".join("%s %.2f (pace %.2f en %.2f f1 %.3f)" % (n[:3], rr[n][3], rr[n][4]["pace_45"], rr[n][4]["energy_25"], rr[n][6]) for n in use),
              "| sum-3 %.2f" % sum(rr[n][3] * rr[n][2] for n in use))
