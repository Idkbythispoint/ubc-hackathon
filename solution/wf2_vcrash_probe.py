"""wf2_vcrash_probe: unit probe of line 686 of team_submission.py and of the two guard forms."""
ROW0 = 0.8   # ROW_PRICES[0]
def orig(S0, need): return max(0.3, ROW0 * (S0 / need) ** 0.8)
def form_v1(S0, need):
    ratio = S0 / need if need != 0.0 else 0.0
    return max(0.3, ROW0 * max(0.0, ratio) ** 0.8)
def form_v2(S0, need): return max(0.3, ROW0 * (max(0.0, S0) / need) ** 0.8) if need > 0.0 else 0.3
for S0, need in [(1.0, 2.0), (0.5, 3.0), (-1e-4, 2.0), (-1.0, 0.0), (0.0, 0.0), (-3.0, -2.0), (-3.0, -1.0), (-2.0, -2.0)]:
    row = []
    for f in (orig, form_v1, form_v2):
        try: row.append("%.4f" % f(S0, need))
        except Exception as e: row.append(type(e).__name__)
    print("S0 %6.4g need %6.4g | orig %-18s v1/all %-8s v2/v4 %s" % (S0, need, *row))
