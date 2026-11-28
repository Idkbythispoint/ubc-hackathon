import sys, json
import fastsim as fs, harness as h, evalset
from multiprocessing import Pool
if __name__ == "__main__":
    n = int(sys.argv[1]); cfgs = json.loads(sys.argv[2])
    track = fs.load_track(); scs = fs.load_public()
    with Pool(16) as pool:
        for cfg in cfgs:
            tot = 0; row = []
            for sc, w in zip(scs, [1, 1, 1.2, 1.2, 1.1]):
                r = h.run(sc, track, **cfg); tot += r["total"] * w; row.append(round(r["total"], 2))
            print(cfg, "PUBLIC", row, "weighted %.2f" % (tot / 5.5))
            evalset.evaluate(cfg, range(1000, 1000 + n), pool=pool, label="   fresh stints")
