"""pub_grid.py <strategy.py> <knob> <v1,v2,...> [workers] - official scores on the five public files for several values of one CONFIG knob."""
import os, sys, json, importlib.util, dataclasses
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, "Data for Algorithm")
def run(job):
    strat, cfg, name = job
    import warnings; warnings.filterwarnings("ignore")
    spec = importlib.util.spec_from_file_location("official_test_pg", os.path.join(ROOT, "test.py")); off = importlib.util.module_from_spec(spec)
    sys.modules["official_test_pg"] = off; spec.loader.exec_module(off); off.plot_scenario_comparison = lambda *a, **k: ""
    row = [s for s in off.PUBLIC_DATASETS if s[0] == name][0]
    df = off.load_clean_csv(os.path.join(DATA, row[1])); tdf = off.load_clean_csv(os.path.join(DATA, "track.csv"))
    sp = importlib.util.spec_from_file_location("strat_pg", strat); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    m.CONFIG.update(cfg)
    r = dataclasses.asdict(off.evaluate_scenario(name, df, tdf, m.step, ir_scale=row[2], plots_dir=os.environ.get("TEMP", "."))[0])
    return (json.dumps(cfg), name, row[3], r["score_total"], r["score_breakdown"], r["chatter_events"], round(r["spatial_f1"], 3), r.get("min_voltage_v"))
if __name__ == "__main__":
    strat, knob, vals = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 5
    names = ["ds1_unmanaged", "ds2_lift_coast", "ds3_hard_push", "ds4_noisy_ir", "ds5_time_optimal"]
    cfgs = [{knob: json.loads(v)} for v in vals]
    jobs = [(os.path.abspath(strat), c, n) for c in cfgs for n in names]
    with Pool(workers) as p: res = p.map(run, jobs)
    for c in cfgs:
        rr = [r for r in res if r[0] == json.dumps(c)]
        tot = sum(r[3] * r[2] for r in rr) / sum(r[2] for r in rr)
        print(json.dumps(c), "weighted %.2f |" % tot, " ".join("%s %.2f" % (r[1][:3], r[3]) for r in rr), "| ds3", rr[2][4], "chat", rr[2][5], "f1", rr[2][6], "| ds1", rr[0][4])
