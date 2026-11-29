"""verify_rowval.py <name> - claim 4: are the save / loss numbers that record() hands the planners right in sign and units?
Single-row experiments: the never-cue run plus a cue on ONE acting row j; the scorer's change in normalised time and final
SoC is compared with (save, loss) that cand_v10's _rowval gave for that row (recorded with the never-cue played)."""
import sys, json
import numpy as np
from multiprocessing import Pool
import hind_blocks2 as hb

NAME = sys.argv[1] if len(sys.argv) > 1 else "ds1_unmanaged"


def sim(cue):
    off, row, df, tdf, f1v, laps, lap, dist = hb.load(NAME)
    tr, st = off.simulate_trace(df, tdf, lambda a, b, c=cue, i=[0]: ({"lift_cue": int(c[i[0]])}, i.__setitem__(0, i[0] + 1))[0], ir_scale=row[2])
    return st["norm_time_s"], st["norm_final_soc"], tr["speed_kmh"].values


def one(j):
    n = len(hb.load(NAME)[2]); c = np.zeros(n, np.int8); c[j] = 1
    t, s, _ = sim(c)
    return j, t, s


if __name__ == "__main__":
    off, row, df, tdf, f1v, laps, lap, dist = hb.load(NAME)
    n = len(df); zero = np.zeros(n, np.int8)
    rec = hb.record(NAME, forced=zero)                         # (acts, save, loss) at the never-cue speeds
    t0, s0, v0 = sim(zero)
    ref = df["speed_kmh"].values / 3.6
    vrow = np.r_[v0[0], v0[:-1]] / 3.6                         # speed the step function saw on row j (speed after row j-1)
    acts = rec[:, 0] > 0
    rng = np.random.default_rng(11)
    neg = np.flatnonzero(acts & (rec[:, 2] < 0)); pos = np.flatnonzero(acts & (rec[:, 2] > 0))
    J = sorted(rng.choice(neg, 12, replace=False).tolist() + rng.choice(pos, 12, replace=False).tolist())
    with Pool(2) as pool:
        res = pool.map(one, J, chunksize=1)
    out = []
    for j, t, s in res:
        out.append(dict(row=j, lap=int(lap[j]), dist=float(dist[j]), v_over_ref=float(vrow[j] / ref[j]), pred_save=float(rec[j, 1]), act_save=float(s - s0),
                        pred_loss=float(rec[j, 2]), act_loss=float(t - t0)))
        print(json.dumps(out[-1]), flush=True)
    ps = np.array([o["pred_save"] for o in out]); as_ = np.array([o["act_save"] for o in out])
    pl = np.array([o["pred_loss"] for o in out]); al = np.array([o["act_loss"] for o in out])
    summ = dict(rows=len(out), save_ratio_median=float(np.median(as_ / ps)), loss_sign_agree=int((np.sign(pl) == np.sign(al)).sum()),
                neg_pred_rows=int((pl < 0).sum()), neg_pred_but_actual_loss_ge0=int(((pl < 0) & (al >= 0)).sum()),
                pos_loss_ratio_median=float(np.median(al[pl > 0] / pl[pl > 0])),
                frac_acting_rows_neg_loss=float((acts & (rec[:, 2] < 0)).sum() / acts.sum()),
                sum_neg_loss_all_acting=float(rec[acts & (rec[:, 2] < 0), 2].sum()), sum_pos_loss_all_acting=float(rec[acts & (rec[:, 2] > 0), 2].sum()))
    print(json.dumps(summ), flush=True)
    json.dump(dict(rows=out, summary=summ), open(hb.os.path.join(hb.HERE, "runs_local", "verify_rowval_%s.json" % NAME), "w"), indent=1)
