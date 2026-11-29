import numpy as np, sys
def exact(ref, vc, vd, k, K=60):
    kk = int(min(K, max(1, round(k)))) if k >= 0 else 16
    s = 0.0; dc = ref - vc; dd = ref - vd; r1 = max(1.0, ref)
    for j in range(kk):
        a = min(1.10, max(0.75, (ref - dc) / r1)); b = min(1.10, max(0.75, (ref - dd) / r1))
        s += 0.1 / a - 0.1 / b; dc *= 0.75; dd *= 0.75
    return s
for tag in sys.argv[1:]:
    A = np.load("wf_row_truth_%s.npz" % tag)["A"]; A = A[A[:,21]>0.5]
    cue=A[:,1]>0.5; loss=A[:,3]; dt=A[:,5]; kp=A[:,7]; vv=A[:,8]; ref=A[:,9]; ktrue=A[:,6]-1
    vd = 0.75*vv+0.25*ref
    geo = np.where((kp>=0)&(kp<40), (1-0.75**np.maximum(1,kp))/0.25, 4.0)
    vc = vd - loss/(0.1/np.maximum(1,ref)*geo)
    ex = np.array([exact(ref[i], vc[i], vd[i], kp[i]) for i in range(len(A))])
    ext = np.array([exact(ref[i], vc[i], vd[i], ktrue[i]) for i in range(len(A))])
    geot = (1-0.75**np.maximum(1,ktrue))/0.25
    lint = loss/geo*geot
    for lab, m in (("on", cue), ("off", ~cue)):
        print(tag, "%-3s sum: lin(kpred) %+.3f lin(ktrue) %+.3f exact(kpred) %+.3f exact(ktrue) %+.3f truth %+.3f" % (lab, loss[m].sum(), lint[m].sum(), ex[m].sum(), ext[m].sum(), dt[m].sum()))
    r = vv/np.maximum(1,ref)
    for lo,hi in ((0,0.75),(0.75,0.9),(0.9,0.97),(0.97,1.0),(1.0,1.05),(1.05,1.1),(1.1,9)):
        mm=(r>=lo)&(r<hi)
        if mm.sum()<5: continue
        print("   v/ref %.2f-%.2f n %5d lin %.4f exact %.4f exact(kt) %.4f truth %.4f" % (lo,hi,mm.sum(), loss[mm].mean(), ex[mm].mean(), ext[mm].mean(), dt[mm].mean()))
    e = kp - ktrue
    print("   k error (pred - true): median %.1f, mean %.1f, |e|>3: %.2f, pred>true+3 %.2f pred<true-3 %.2f" % (np.median(e), e.mean(), (abs(e)>3).mean(), (e>3).mean(), (e<-3).mean()))
