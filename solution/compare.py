"""Compare the brain against fixed prices on the public datasets and on fresh generated stints."""
import sys
import fastsim as fs, harness as h, evalset
from multiprocessing import Pool
if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 400
    track = fs.load_track(); scs = fs.load_public()
    for label, cfg in (("brain", {}), ("fixed 0.5", dict(price_override=0.5))):
        tot = 0; row = []
        for sc, w in zip(scs, [1, 1, 1.2, 1.2, 1.1]):
            r = h.run(sc, track, **cfg); tot += r["total"] * w; row.append(round(r["total"], 2))
            if label == "brain": print("   ", sc.name, "prices by lap:", [p for _, p, _ in r["policy"].log])
        print("PUBLIC", label, row, "weighted %.2f" % (tot / 5.5))
    with Pool(16) as pool:
        evalset.evaluate({}, range(1000, 1000 + n), pool=pool, label=f"brain ({n} fresh stints)")
        evalset.evaluate(dict(price_override=0.5), range(1000, 1000 + n), pool=pool, label="fixed price 0.5")
        evalset.evaluate(dict(price_override=1.5), range(1000, 1000 + n), pool=pool, label="fixed price 1.5")
