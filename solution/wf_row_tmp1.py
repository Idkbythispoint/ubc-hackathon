import numpy as np, sys
for tag in sys.argv[1:]:
    A = np.load("wf_row_truth_%s.npz" % tag)["A"]
    cue=A[:,1]>0.5; save=A[:,2]; loss=A[:,3]; de=A[:,4]; dt=A[:,5]; price=A[:,15]; ren=A[:,16]>0.5; der=A[:,18]>0.5
    vp = np.where(ren, save, 0) - price*loss; vt = np.where(ren, de, 0) - price*dt
    print(tag, "price median %.2f, mean %.2f; energy-mode rows %.2f; derate rows %d" % (np.median(price), price.mean(), ren.mean(), der.sum()))
    for lab,m in (("on & true<0", cue & (vt<0) & ~der), ("off & true>0", ~cue & (vt>0)), ("on derate", cue&der)):
        print("  %-14s n %5d  sum true val %+.3f  sum pred val %+.3f  sum dt true %+.3f pred %+.3f sum de %+.3f" % (lab, m.sum(), vt[m].sum(), vp[m].sum(), dt[m].sum(), loss[m].sum(), de[m].sum()))
    rat = A[:,10]/np.maximum(1,A[:,11])
    # ratio of true/pred loss vs (ref/v)^2 for off rows with positive loss
    m = (~cue) & (loss>0.002)
    print("  off rows, loss>0.002: true/pred median %.3f ; mean (ref/v0)^2 %.3f" % (np.median(dt[m]/loss[m]), np.mean((1/rat[m])**2)))
