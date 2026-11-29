"""make_standin.py - stand-ins for the private judging lap (lap 22, 6.5 % -> 2.02 % charge, noisy, sag to 392.8 V).

Built from hid_test_2_low_soc_sag.csv (same driving, lap 21, 8.1 % -> 4.6 %): charge and energy counter shifted to the
judging lap's range, voltage rebuilt from the scorer's open-circuit curve with the sag scaled so the lowest reading is
392.8 V, and sensor noise of the size seen in hid_test_3_noisy_chatter.csv added to voltage and current.
Three variants (noise seed / noise size) are written to standins/. They are guesses at a file nobody outside the
judges has seen; they exist to check that the display does not strobe, nothing more."""
import csv, os, random
import hmi_core as hc

SRC = os.path.join(hc.ROOT, "Data for HID opperation", "hid_test_2_low_soc_sag.csv")
OUT = os.path.join(hc.HERE, "standins")
PACK = 5.04


def ocv(soc):
    xs = [0.00, 0.05, 0.15, 0.50, 0.85, 1.00]; fs = [392.0, 448.0, 476.0, 508.0, 556.0, 588.0]
    s = min(max(soc / 100.0, 0.0), 1.0)
    for k in range(1, len(xs)):
        if s <= xs[k]:
            return fs[k - 1] + (fs[k] - fs[k - 1]) * (s - xs[k - 1]) / (xs[k] - xs[k - 1])
    return fs[-1]


def build(name, seed, v_sd, i_sd, soc_a=6.5, soc_b=2.02, v_floor=392.8):
    rnd = random.Random(seed)
    with open(SRC, newline="") as f:
        rd = csv.DictReader(f); cols = rd.fieldnames; rows = list(rd)
    s0, s1 = float(rows[0]["soc_pct"]), float(rows[-1]["soc_pct"])
    new_soc = [soc_a + (float(r["soc_pct"]) - s0) * (soc_a - soc_b) / (s0 - s1) for r in rows]
    sag = [max(0.0, ocv(float(r["soc_pct"])) - float(r["bus_voltage_v"])) for r in rows]
    # scale the sag so the lowest noise-free reading sits on the judging lap's 392.8 V
    k = min((ocv(ns) - v_floor) / sg for ns, sg in zip(new_soc, sag) if sg > 1.0)
    out = []
    for r, ns, sg in zip(rows, new_soc, sag):
        r = dict(r)
        r["lap"] = "22"; r["stint_phase"] = "HID_JUDGING_STANDIN"
        r["total_distance_m"] = "%.2f" % (float(r["total_distance_m"]) + 993.85)
        r["soc_pct"] = "%.3f" % ns
        r["cum_energy_kwh"] = "%.4f" % ((100.0 - ns) / 100.0 * PACK)
        v = ocv(ns) - sg * min(k, 1.0) + rnd.gauss(0.0, v_sd)
        r["bus_voltage_v"] = "%.2f" % max(v, 380.0)
        r["bus_current_a"] = "%.2f" % (float(r["bus_current_a"]) * min(k, 1.0) + rnd.gauss(0.0, i_sd))
        out.append(r)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(out)
    vs = [float(r["bus_voltage_v"]) for r in out]
    print(f"{name}: charge {out[0]['soc_pct']} -> {out[-1]['soc_pct']} %, voltage {min(vs):.1f}-{max(vs):.1f} V, "
          f"frames under 394.5 V: {sum(1 for v in vs if v < 394.5)}, sag scale {min(k, 1.0):.2f}")
    return path


if __name__ == "__main__":
    build("judging_standin_a_clean.csv", 1, 0.0, 0.0)
    build("judging_standin_b_noisy.csv", 2, 1.5, 2.0)
    build("judging_standin_c_very_noisy.csv", 3, 4.3, 5.0)
