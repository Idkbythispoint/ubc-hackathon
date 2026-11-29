"""nn_es_probe.py <net.json> <P> <M> <sigma> <layers> [workers]
Is there an ES gradient signal?  P random directions; F(theta+s*eps) - F(theta-s*eps) is measured
on two disjoint batches of M generated stints (A: 7900000+, B: 7950000+).  If the per-direction
differences of A and B correlate, the batch carries signal beyond the stint noise."""
import sys, time
import numpy as np
from multiprocessing import Pool
import nn_lib as L

net_path = sys.argv[1]; P = int(sys.argv[2]); M = int(sys.argv[3]); SIG = float(sys.argv[4]); layers = sys.argv[5]
NW = int(sys.argv[6]) if len(sys.argv) > 6 else 6
BASE = L.load_net(net_path)


def work(job):
    th, seed = job
    r, _ = L.run(L.scenario(seed), net=L.unflat(th, BASE))
    return r["total"]


if __name__ == "__main__":
    t0 = time.time()
    theta = L.flat(BASE)
    mask = L.layer_mask(BASE, layers).astype(float)
    rng = np.random.default_rng(5)
    eps = rng.standard_normal((P, len(theta))) * mask
    A = list(range(7900000, 7900000 + M)); B = list(range(7950000, 7950000 + M))
    jobs = []
    for i in range(P):
        for sg in (1.0, -1.0):
            for s in A + B:
                jobs.append((theta + sg * SIG * eps[i], s))
    with Pool(NW, initializer=L.low_priority) as pool:
        res = np.array(pool.map(work, jobs, chunksize=1)).reshape(P, 2, 2 * M)
    dA = (res[:, 0, :M] - res[:, 1, :M]).mean(1)
    dB = (res[:, 0, M:] - res[:, 1, M:]).mean(1)
    print("layers %s sigma %g P %d M %d: dA %s" % (layers, SIG, P, M, np.round(dA, 3)))
    print("   dB %s" % np.round(dB, 3))
    print("   corr(dA, dB) %.3f   mean |d| %.3f   per-stint |d| %.3f  fails %d  %.0fs" % (
        np.corrcoef(dA, dB)[0, 1], np.abs(np.r_[dA, dB]).mean(),
        np.abs(res[:, 0] - res[:, 1]).mean(), int((res == 0).sum()), time.time() - t0))
