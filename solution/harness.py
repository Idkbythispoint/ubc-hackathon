"""Load a fresh copy of team_submission.py with CONFIG overrides and score it."""
import importlib.util, os, time, json
import fastsim as fs
HERE = os.path.dirname(os.path.abspath(__file__))
_n = [0]
def fresh(path=None, **cfg):
    cfg = dict(cfg)
    _n[0] += 1
    spec = importlib.util.spec_from_file_location(f"ts_{_n[0]}", path or os.path.join(HERE, "team_submission.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    brain = cfg.pop("_brain", None)      # optional: JSON file with replacement network weights
    m.CONFIG.update(cfg)
    if brain:
        d = json.load(open(os.path.join(HERE, brain)))
        m.BRAIN = {"mu": d.get("mu", m.BRAIN["mu"]), "sd": d.get("sd", m.BRAIN["sd"]), "W": d["W"], "b": d["b"]}
    m._POLICY = m.Policy()
    return m
def run(sc, track, **cfg):
    m = fresh(**cfg)
    st = fs.run(sc, track, step_fn=m.step)
    r = fs.score(sc, track, st)
    r["policy"] = m._POLICY
    return r
def fmt(r):
    return (f"{'FAIL ' + ','.join(r['fails']) if r['fails'] else 'PASS':<10} dt {r['dt']:+6.2f} soc {r['base_soc']:5.1f}->{r['soc']:5.1f} "
            f"minV {r['min_v']:4.0f} ev {r['events']:3d} pace {r['pace']:5.2f} en {r['energy']:5.2f} ch {r['chatter']:4.2f} f1 {r['f1']:4.2f} = {r['total']:6.2f}")
if __name__ == "__main__":
    track = fs.load_track(); scs = fs.load_public()
    for sc in scs:
        for price in (0.6, 0.9, 1.2, 1.5, 2.0, 3.0, 5.0):
            t0 = time.time(); r = run(sc, track, price_override=price); el = time.time() - t0
            p = r["policy"]
            print(f"{sc.name:18s} price {price:4.1f} {fmt(r)} | est saved {p.saved_kwh/5.04*100:5.2f}% est dt {p.dt_lost:5.2f} r {p.r_est:.3f} ({el*1000/sc.n*1000:.0f} us/step)")
