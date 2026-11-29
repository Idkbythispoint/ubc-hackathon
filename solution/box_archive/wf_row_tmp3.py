import numpy as np, sys
for tag in sys.argv[1:]:
    A = np.load("wf_row_truth_%s.npz" % tag)["A"]; A = A[A[:,21]>0.5]
    kp=A[:,7]; vv=A[:,8]; ref=A[:,9]; kt=A[:,6]-1
    kr = kp*vv/np.maximum(1,ref)
    for lab,k in (("vv",kp),("ref",kr)):
        e=k-kt
        print(tag, lab, "median %.2f mean %.2f  |e|<=1 %.2f  e>3 %.2f e<-3 %.2f" % (np.median(e), e.mean(), (abs(e)<=1).mean(), (e>3).mean(), (e<-3).mean()))
    e = kr-kt
    for lo,hi in ((0,5),(5,10),(10,20),(20,40),(40,999)):
        m=(kt>=lo)&(kt<hi)
        print("   ktrue %d-%d n %d  e(ref) median %.2f  p10 %.1f p90 %.1f" % (lo,hi,m.sum(), np.median(e[m]), np.percentile(e[m],10), np.percentile(e[m],90)))
