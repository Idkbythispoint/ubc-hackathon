"""pub_detail.py [strategy.py] - official result fields per public file: time lost, SoC gain, lift-window counts."""
import os, sys, json, importlib.util, dataclasses
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, "Data for Algorithm")
def run(job):
    strat, name = job
    import warnings; warnings.filterwarnings("ignore")
    spec = importlib.util.spec_from_file_location("official_test_pd", os.path.join(ROOT, "test.py")); off = importlib.util.module_from_spec(spec)
    sys.modules["official_test_pd"] = off; spec.loader.exec_module(off); off.plot_scenario_comparison = lambda *a, **k: ""
    row = [s for s in off.PUBLIC_DATASETS if s[0] == name][0]
    df = off.load_clean_csv(os.path.join(DATA, row[1])); tdf = off.load_clean_csv(os.path.join(DATA, "track.csv"))
    sp = importlib.util.spec_from_file_location("strat_pd", strat); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return name, dataclasses.asdict(off.evaluate_scenario(name, df, tdf, m.step, ir_scale=row[2], plots_dir=os.environ.get("TEMP", "."))[0])
if __name__ == "__main__":
    strat = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "team_submission.py"))
    names = ["ds1_unmanaged", "ds2_lift_coast", "ds3_hard_push", "ds4_noisy_ir", "ds5_time_optimal"]
    with Pool(5) as p: res = p.map(run, [(strat, n) for n in names])
    for n, r in res:
        if n == names[0]: print("fields:", list(r.keys()))
        print(n, json.dumps({k: v for k, v in r.items() if k not in ("scenario",)}))
