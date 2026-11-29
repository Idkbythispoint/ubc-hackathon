"""verify_blockloss.py <name> [K] - are the per-row (save, loss) values additive over a block of K consecutive acting rows?
For blocks starting at random acting rows: actual change of normalised time / final SoC (scorer physics, block cue vs never-cue)
against the sum of loss / save over the block, recorded (a) with the never-cue played, (b) with the block cue played
(record(forced=block), what hind_blocks2/3 pass 2-3 and driver_mode use)."""
import sys, json
import numpy as np
from multiprocessing import Pool
import hind_blocks2 as hb

NAME = sys.argv[1] if len(sys.argv) > 1 else "ds1_unmanaged"
K = int(sys.argv[2]) if len(sys.argv) > 2 else 15


def sim(cue):
    off, row, df, tdf, f1v, laps, lap, dist = hb.load(NAME)
    i = [0]

    def st(a, b):
        o = {"lift_cue": int(cue[i[0]])}; i[0] += 1; return o
    tr, s = off.simulate_trace(df, tdf, st, ir_scale=row[2])
    return s["norm_time_s"], s["norm_final_soc"]


def one(j):
    n = len(hb.load(NAME)[2]); c = np.zeros(n, np.int8); c[j:j + K] = 1
    t, s = sim(c)
    rf = hb.record(NAME, forced=c)
    return j, t, s, float(rf[j:j + K, 2].sum()), float(rf[j:j + K, 1].sum())


if __name__ == "__main__":
    off, row, df, tdf, f1v, laps, lap, dist = hb.load(NAME)
    n = len(df); zero = np.zeros(n, np.int8)
    rec0 = hb.record(NAME, forced=zero); t0, s0 = sim(zero)
    acts = rec0[:, 0] > 0
    ok = np.array([acts[j:j + K].all() for j in range(n - K)])
    rng = np.random.default_rng(5)
    J = sorted(rng.choice(np.flatnonzero(ok), 10, replace=False).tolist())
    with Pool(2) as pool:
        res = pool.map(one, J, chunksize=1)
    out = []
    for j, t, s, lf, sf in res:
        out.append(dict(row=j, lap=int(lap[j]), dist=float(dist[j]), act_loss=t - t0, pred_loss_nocue=float(rec0[j:j + K, 2].sum()), pred_loss_forced=lf,
                        act_save=s - s0, pred_save_nocue=float(rec0[j:j + K, 1].sum()), pred_save_forced=sf))
        print(json.dumps(out[-1]), flush=True)
    a = np.array([[o["act_loss"], o["pred_loss_nocue"], o["pred_loss_forced"], o["act_save"], o["pred_save_nocue"], o["pred_save_forced"]] for o in out])
    summ = dict(K=K, blocks=len(out), sum_act_loss=float(a[:, 0].sum()), sum_pred_loss_nocue=float(a[:, 1].sum()), sum_pred_loss_forced=float(a[:, 2].sum()),
                sum_act_save=float(a[:, 3].sum()), sum_pred_save_nocue=float(a[:, 4].sum()), sum_pred_save_forced=float(a[:, 5].sum()))
    print(json.dumps(summ), flush=True)
    json.dump(dict(rows=out, summary=summ), open(hb.os.path.join(hb.HERE, "runs_local", "verify_blockloss_%s_K%d.json" % (NAME, K)), "w"), indent=1)
