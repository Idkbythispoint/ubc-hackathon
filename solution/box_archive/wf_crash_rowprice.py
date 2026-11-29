"""wf_crash_rowprice: unit probe of Policy._row_price when the last lap's response table has only
negative savings (S[0] < 0): (S[0]/need) ** 0.8 is a complex number in Python 3."""
import harness
m = harness.fresh()
P = m._POLICY
n = len(m.ROW_PRICES)
for s0 in (-1e-4, 0.0, 1e-4):
    P.sh_last = ([s0] * n, [0.01] * n)
    P.saved_kwh = 0.0; P.row_lap_full = False; P.row_price_used = None; P.dt_lost = 0.0
    try:
        p = P._row_price(10, 5.04, [], 20.0, 0.2)
        print(f"S={s0:+.0e}: price {p!r}")
    except Exception as e:
        print(f"S={s0:+.0e}: {type(e).__name__}: {e}")
