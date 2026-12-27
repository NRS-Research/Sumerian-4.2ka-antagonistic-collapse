# -*- coding: utf-8 -*-
"""
controls_suite.py  —  merged from (12/22/2026-12-22 originals):
    controls_run.py  ->  STAGE 1  main run matrix + removal scan + fine dose scan
    rescue_fine.py   ->  STAGE 2  1-yr-resolution localisation of the rescue boundary
    make_table.py    ->  STAGE 3  Table S31 (md + csv)
    plot_controls.py ->  STAGE 4  Figure 3 (two panels)

Model (copied verbatim from antagonistic_dynamics_simulation_updated.py):
    dW/dt     = r - k*gamma                  (no W on the RHS)
    dgamma/dt = alpha*s(t)*W - beta*gamma
    => W declines iff gamma > r/k = 0.3863

All numerical logic is kept literally identical to the four source scripts so that
the outputs can be diffed against the 12/22/2026 results.  Nothing is recomputed
with a different scheme, step size, window or criterion.

Outputs go to --out (default: merged_out/), never over the 12/22 originals.

Usage:  python controls_suite.py [--out DIR] [--skip-fig]
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ===================================================================== config
r, alpha, beta, k = 0.009, 0.0075, 0.003, 0.0233
W0, gamma0, W_C = 0.8, 0.1, 0.20
PEAK_BCE = 2190
GAMMA_CRIT = r / k                 # 0.3863
GAMMA_EFF = k * alpha / beta       # 0.05825
DT = 0.05
T_END = 350.0
S0_STAR = 0.482                    # plotting annotation only


# ===================================================================== model
def s_stress(t, s0=1.0, t_off=None, shift=0.0):
    """Scalar version of climate_stress_sumer(): amplitude s0, optional removal
    after t_off (model time), optional time shift."""
    tt = t - shift
    if t_off is not None and t > t_off:
        return 0.0
    rise = 0.5 * (1.0 + np.tanh((tt + 53.0) / 15.0))
    if tt > 0.0:
        rise *= np.exp(-tt / 290.0)
    return s0 * rise


def rhs(t, y, s0=1.0, t_off=None, shift=0.0):
    W, g = y
    s = s_stress(t, s0, t_off, shift)
    dW = r - k * g
    dg = alpha * s * W - beta * g
    if W <= 0.0 and dW < 0.0:      # non-negativity constraint, as in main script
        dW = 0.0
    return np.array([dW, dg])


def integrate(t0, t1, y0=(W0, gamma0), s0=1.0, t_off=None, shift=0.0):
    """Fixed-step RK4."""
    n = int(round((t1 - t0) / DT)) + 1
    T = np.linspace(t0, t1, n)
    Y = np.empty((n, 2))
    Y[0] = y0
    h = DT
    y = np.array(y0, dtype=float)
    for i in range(n - 1):
        ti = T[i]
        k1 = rhs(ti, y, s0, t_off, shift)
        k2 = rhs(ti + 0.5 * h, y + 0.5 * h * k1, s0, t_off, shift)
        k3 = rhs(ti + 0.5 * h, y + 0.5 * h * k2, s0, t_off, shift)
        k4 = rhs(ti + h, y + h * k3, s0, t_off, shift)
        y = y + (h / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)
        Y[i + 1] = y
    return T, Y


def metrics(T, Y, t_start_cross=0.0):
    W, g = Y[:, 0], Y[:, 1]
    idx = np.where(T >= t_start_cross)[0]
    below = idx[W[idx] <= W_C]
    if len(below):
        i = below[0]
        crossed = True
        t_cross = T[i]
        bce = PEAK_BCE - t_cross
    else:
        crossed = False
        t_cross = np.nan
        bce = np.nan
    W_end = W[-1]
    return dict(
        crossed=crossed,
        t_cross_years=t_cross,
        t_cross_BCE=bce,
        W_min=float(W.min()),
        W_end=float(W_end),
        W_end_ratio=float(W_end / W0),
        above_020_end=bool(W_end > W_C),
        gamma_max=float(g.max()),
        gamma_end=float(g[-1]),
    )


def run_case(label, s0=1.0, t_off=None, shift=0.0, t0=-100.0,
             t_start_cross=0.0, note=""):
    T, Y = integrate(t0, T_END, s0=s0, t_off=t_off, shift=shift)
    m = metrics(T, Y, t_start_cross=t_start_cross)
    if t_off is not None:
        i = int(np.argmin(np.abs(T - t_off)))
        m["gamma_at_removal"] = float(Y[i, 1])
        m["W_at_removal"] = float(Y[i, 0])
        m["removal_BCE"] = PEAK_BCE - t_off
    else:
        m["gamma_at_removal"] = np.nan
        m["W_at_removal"] = np.nan
        m["removal_BCE"] = np.nan
    m.update(label=label, s0=s0, t_off=t_off, shift=shift, note=note)
    return m, T, Y


# ============================================================ STAGE 1: run matrix
def stage1(out_dir):
    print("=" * 108)
    print("STAGE 1  main run matrix  (from controls_run.py)")
    print("=" * 108)

    CASES = []
    CASES.append(dict(label="A0", s0=1.0, note="baseline, s0=1.0"))
    CASES.append(dict(label="D00", s0=0.0, note="no forcing at all (s0=0)"))
    CASES.append(dict(label="D20", s0=0.2, note="dose scan"))
    for s0 in (0.40, 0.42, 0.44, 0.46, 0.48, 0.50, 0.60, 0.70, 0.80, 0.90):
        CASES.append(dict(label=f"D{int(round(s0 * 100)):02d}", s0=s0, note="dose scan"))
    CASES.append(dict(label="S1", s0=1.0, shift=-410.0, t0=-510.0, t_start_cross=-410.0,
                      note="temporal placebo: peak at 2600 BCE"))
    CASES.append(dict(label="R70", s0=1.0, t_off=70.0, note="forcing removed 2120 BCE"))
    CASES.append(dict(label="R90", s0=1.0, t_off=90.0, note="forcing removed 2100 BCE"))
    CASES.append(dict(label="P116", s0=1.0, t_off=116.0, note="forcing removed 2074 BCE"))
    CASES.append(dict(label="P186", s0=1.0, t_off=186.0, note="forcing removed 2004 BCE"))

    results, curves = [], {}
    for c in CASES:
        m, T, Y = run_case(c["label"], s0=c.get("s0", 1.0), t_off=c.get("t_off"),
                           shift=c.get("shift", 0.0), t0=c.get("t0", -100.0),
                           t_start_cross=c.get("t_start_cross", 0.0),
                           note=c.get("note", ""))
        results.append(m)
        curves[c["label"]] = (T, Y)

    print(f"  gamma_crit = r/k = {GAMMA_CRIT:.4f}   Gamma_eff = k*alpha/beta = {GAMMA_EFF:.5f}")
    print(f"  W0 = {W0}, gamma0 = {gamma0}, threshold W_C = {W_C}, dt = {DT}")
    print("-" * 108)
    print(f"{'run':6s} {'s0':>5s} {'t_off':>6s} {'crossed':>8s} {'t_cross':>8s} "
          f"{'BCE':>6s} {'W_min':>8s} {'W_end':>8s} {'ratio':>6s} {'>0.20':>6s} "
          f"{'g_peak':>7s} {'g@rem':>7s}")
    print("-" * 108)
    for m in results:
        print(f"{m['label']:6s} {m['s0']:5.2f} "
              f"{(m['t_off'] if m['t_off'] is not None else float('nan')):6.1f} "
              f"{str(m['crossed']):>8s} {m['t_cross_years']:8.1f} {m['t_cross_BCE']:6.1f} "
              f"{m['W_min']:8.4f} {m['W_end']:8.4f} {m['W_end_ratio']:6.3f} "
              f"{str(m['above_020_end']):>6s} {m['gamma_max']:7.3f} "
              f"{m['gamma_at_removal']:7.3f}")

    scan = []
    for off_bce in range(2170, 2059, -10):
        off = PEAK_BCE - off_bce
        m, T, Y = run_case(f"S{off_bce}", t_off=float(off), note=f"removal {off_bce} BCE")
        m["removal_BCE_scan"] = off_bce
        scan.append(m)
        curves[f"scan_{off_bce}"] = (T, Y)

    print("\n" + "=" * 108)
    print("REMOVAL-YEAR SCAN (t_rescue localisation)")
    print("=" * 108)
    print(f"{'removal_BCE':>12s} {'crossed':>8s} {'t_cross_BCE':>12s} {'lag':>6s} "
          f"{'g@g_removal':>12s} {'W_end':>8s}")
    for m in scan:
        lag = (PEAK_BCE - m["t_cross_BCE"]) if m["crossed"] else float("nan")
        print(f"{m['removal_BCE_scan']:12d} {str(m['crossed']):>8s} "
              f"{m['t_cross_BCE']:12.1f} {lag:6.1f} {m['gamma_at_removal']:12.3f} "
              f"{m['W_end']:8.4f}")

    print("\n" + "=" * 108)
    print("FINE DOSE SCAN around s0*  (0.470 -> 0.505, step 0.005)")
    print("=" * 108)
    print(f"{'s0':>8s} {'crossed':>8s} {'t_cross_BCE':>12s} {'lag':>7s} "
          f"{'W_min':>9s} {'margin':>9s}")
    fine = []
    for s0 in np.arange(0.470, 0.5051, 0.005):
        m, T, Y = run_case(f"F{int(round(s0 * 1000)):03d}", s0=float(s0))
        m["s0_exact"] = float(s0)
        fine.append(m)
        lag = (PEAK_BCE - m["t_cross_BCE"]) if m["crossed"] else float("nan")
        print(f"{s0:8.3f} {str(m['crossed']):>8s} {m['t_cross_BCE']:12.1f} {lag:7.1f} "
              f"{m['W_min']:9.4f} {m['W_min'] - W_C:9.4f}")

    rescued = [m["removal_BCE_scan"] for m in scan if not m["crossed"]]
    failed = [m["removal_BCE_scan"] for m in scan if m["crossed"]]
    print("\n  removal years that PREVENT the crossing :", rescued if rescued else "none")
    print("  removal years that STILL cross         :", failed if failed else "none")
    if rescued and failed:
        print(f"  => t_rescue lies between {max(rescued)} and {min(failed)} BCE")

    # ---- CSV (byte-for-byte same layout as controls_run.py)
    out_csv = os.path.join(out_dir, "controls_results.csv")
    cols = ["label", "s0", "t_off", "removal_BCE", "crossed", "t_cross_years",
            "t_cross_BCE", "W_min", "W_end", "W_end_ratio", "above_020_end",
            "gamma_max", "gamma_at_removal", "W_at_removal", "note"]
    with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for m in results + scan + fine:
            row = []
            for c in cols:
                v = m.get(c, m.get("removal_BCE_scan", ""))
                if isinstance(v, float):
                    v = f"{v:.6g}"
                row.append(v)
            w.writerow(row)
    print(f"\n  -> {out_csv}")

    npz = os.path.join(out_dir, "controls_curves.npz")
    np.savez(npz,
             **{f"{key}_T": v[0] for key, v in curves.items()},
             **{f"{key}_W": v[1][:, 0] for key, v in curves.items()},
             **{f"{key}_G": v[1][:, 1] for key, v in curves.items()})
    print(f"  -> {npz}  ({os.path.getsize(npz) / 1e6:.2f} MB)")

    return results, scan, fine, curves


# ==================================================== STAGE 2: 1-yr rescue scan
def stage2(out_dir):
    print("\n" + "=" * 108)
    print("STAGE 2  1-yr-resolution rescue boundary  (from rescue_fine.py)")
    print("=" * 108)
    print(f"{'removal_BCE':>12s} {'crossed':>8s} {'t_cross_BCE':>12s} {'lag':>6s} "
          f"{'gamma@removal':>14s} {'W_end':>8s}")
    rows, rec = [], []
    for bce in range(2172, 2143, -1):
        off = PEAK_BCE - bce
        T, Y = integrate(-100.0, T_END, t_off=float(off))
        idx = np.where(T >= 0)[0]
        below = idx[Y[idx, 0] <= W_C]
        if len(below):
            crossed, bce_c = True, PEAK_BCE - T[below[0]]
        else:
            crossed, bce_c = False, float("nan")
        i = int(np.argmin(np.abs(T - off)))
        lag = PEAK_BCE - bce_c if crossed else float("nan")
        print(f"{bce:12d} {str(crossed):>8s} {bce_c:12.1f} {lag:6.1f} "
              f"{Y[i, 1]:14.4f} {Y[-1, 0]:8.4f}")
        rows.append((bce, crossed))
        rec.append(dict(removal_BCE=bce, crossed=crossed,
                        t_cross_BCE=bce_c, lag=lag,
                        gamma_at_removal=float(Y[i, 1]), W_end=float(Y[-1, 0])))

    ok = [b for b, c in rows if not c]
    bad = [b for b, c in rows if c]
    print("\n-- summary --")
    print("  rescued (W stays > 0.20):", f"{min(ok)}..{max(ok)} BCE" if ok else "-")
    print("  still crosses           :", f"{max(bad)}..{min(bad)} BCE" if bad else "-")
    if ok and bad:
        print(f"  => last removable year = {min(ok)} BCE ; "
              f"first non-removable = {max(bad)} BCE ; "
              f"t_rescue ~ {(min(ok) + max(bad)) / 2:.0f} BCE")

    p = os.path.join(out_dir, "rescue_fine.csv")
    with open(p, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["removal_BCE", "crossed", "t_cross_BCE",
                                          "lag", "gamma_at_removal", "W_end"])
        w.writeheader()
        for d in rec:
            w.writerow(d)
    print(f"  -> {p}")
    return rec


# ==================================================== STAGE 3: Table S31
def stage3(out_dir):
    print("\n" + "=" * 108)
    print("STAGE 3  Table S31  (from make_table.py)")
    print("=" * 108)

    RUNS = [
        ("A0", "baseline: s0 = 1.00, no removal", dict(s0=1.00)),
        ("D48", "s0 = 0.48 (below s0*)", dict(s0=0.48)),
        ("D50", "s0 = 0.50 (just above s0*)", dict(s0=0.50)),
        ("D70", "s0 = 0.70", dict(s0=0.70)),
        ("S1", "temporal placebo: forcing shifted to 2600 BCE peak",
         dict(shift=-410.0, t0=-510.0, ts=-410.0, peak=2600.0)),
        ("R2153", "forcing removed 2153 BCE (last rescued year)", dict(t_off=37.0)),
        ("R2152", "forcing removed 2152 BCE (first failing year)", dict(t_off=38.0)),
        ("R2120", "forcing removed 2120 BCE", dict(t_off=70.0)),
        ("R2074", "forcing removed 2074 BCE", dict(t_off=116.0)),
    ]

    rows = []
    for label, desc, kw in RUNS:
        kw = dict(kw)                      # do not mutate the table
        t0 = kw.pop("t0", -100.0)
        ts = kw.pop("ts", 0.0)
        peak = kw.pop("peak", 2190.0)
        T, Y = integrate(t0, T_END, s0=kw.get("s0", 1.0), t_off=kw.get("t_off"),
                         shift=kw.get("shift", 0.0))
        W, G = Y[:, 0], Y[:, 1]
        idx = np.where(T >= ts)[0]
        below = idx[W[idx] <= W_C]
        if len(below):
            crossed, bce = True, PEAK_BCE - T[below[0]]
            lag = peak - bce
        else:
            crossed, bce, lag = False, float("nan"), float("nan")
        rows.append(dict(
            run=label, setting=desc, crossed=crossed,
            t_cross=bce, lag=lag, W_min=float(W.min()),
            ratio=float(W[-1] / W0), above=bool(W[-1] > W_C),
            gmax=float(G.max()),
        ))

    hdr = ["Run", "Setting", "Crossed", "t_cross (BCE)", "Lag (yr)",
           "W_min", "W_end/W0", "W_end > 0.20", "gamma_max", "Verdict"]
    judge = {
        "A0": "reference", "D48": "control passes", "D50": "control crosses",
        "D70": "control crosses", "S1": "placebo: lag unchanged",
        "R2153": "control passes", "R2152": "control fails",
        "R2120": "control fails", "R2074": "positive control",
    }

    md = ["| " + " | ".join(hdr) + " |",
          "|" + "|".join(["---"] * len(hdr)) + "|"]
    csvo = [hdr + ["verdict"]]
    for d in rows:
        md.append("| " + " | ".join([
            d["run"], d["setting"], "yes" if d["crossed"] else "no",
            f"{d['t_cross']:.0f}" if d["crossed"] else "--",
            f"{d['lag']:.0f}" if d["crossed"] else "--",
            f"{d['W_min']:.3f}", f"{d['ratio']:.2f}",
            "yes" if d["above"] else "no",
            f"{d['gmax']:.3f}", judge.get(d["run"], ""),
        ]) + " |")
        csvo.append([d["run"], d["setting"], d["crossed"],
                     f"{d['t_cross']:.1f}" if d["crossed"] else "",
                     f"{d['lag']:.1f}" if d["crossed"] else "",
                     f"{d['W_min']:.4f}", f"{d['ratio']:.4f}",
                     d["above"], f"{d['gmax']:.4f}", judge.get(d["run"], "")])

    open(os.path.join(out_dir, "TableS31.md"), "w", encoding="utf-8").write(
        "\n".join(md) + "\n")
    with open(os.path.join(out_dir, "TableS31.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.writer(f)
        for row in csvo:
            w.writerow(row)

    print("\n".join(md))
    print(f"\n  -> {os.path.join(out_dir, 'TableS31.md')} / TableS31.csv")
    return rows


# ==================================================== STAGE 4: Figure 3
def stage4(out_dir):
    print("\n" + "=" * 108)
    print("STAGE 4  Figure 3  (from plot_controls.py)")
    print("=" * 108)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "font.size": 8.5,
        "axes.labelsize": 9,
        "axes.titlesize": 9.5,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 7.0,
        "axes.linewidth": 0.8,
        "xtick.direction": "out",
        "ytick.direction": "out",
    })

    csv_path = os.path.join(out_dir, "controls_results.csv")
    npz_path = os.path.join(out_dir, "controls_curves.npz")

    rows = list(csv.DictReader(open(csv_path, encoding="utf-8-sig")))

    dose = []
    for rr in rows:
        if rr["note"] in ("dose scan", "baseline, s0=1.0") and \
                rr["label"].startswith(("D", "A0")):
            dose.append(dict(s0=float(rr["s0"]),
                             crossed=(rr["crossed"] == "True"),
                             wmin=max(float(rr["W_min"]), 0.0),
                             bce=float(rr["t_cross_BCE"])
                             if rr["t_cross_BCE"] not in ("", "nan") else np.nan))
    dose.sort(key=lambda d: d["s0"])

    d = np.load(npz_path)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.7, 2.75))
    fig.subplots_adjust(left=0.087, right=0.985, top=0.885, bottom=0.165, wspace=0.285)

    # ---------------------------------------------------------------- panel (a)
    s = np.array([x["s0"] for x in dose])
    w = np.array([x["wmin"] for x in dose])

    ax1.axvspan(0, S0_STAR, color="0.91", lw=0, zorder=0)
    ax1.plot(s, w, "-", color="#1a1a1a", lw=1.2, zorder=3)
    ax1.plot(s, w, "o", ms=3.6, mfc="white", mec="#1a1a1a", mew=0.9, zorder=4)
    ax1.axhline(W_C, color="#b02020", lw=1.0, ls="--", zorder=2)
    ax1.axvline(S0_STAR, color="0.25", lw=1.0, ls=(0, (4, 2.5)), zorder=3)

    ax1.text(0.03, W_C + 0.035, r"$W_c=0.20$", fontsize=7.4, color="#b02020")
    ax1.text(S0_STAR + 0.022, 0.60, r"$s_0^{\ast}\approx0.48$", fontsize=7.6,
             color="0.15", ha="left")

    ax1.plot([1.0], [0.0], marker="o", ms=5.4, mfc="white", mec="#1a1a1a", mew=1.2,
             zorder=6, clip_on=False)
    ax1.annotate("baseline\n$s_0=1.0$", xy=(0.985, 0.025), xytext=(0.86, 0.20),
                 fontsize=7.0, ha="center", va="bottom", color="0.2",
                 arrowprops=dict(arrowstyle="-", lw=0.6, color="0.35",
                                 shrinkA=1, shrinkB=4))

    ax1.text(0.235, 0.10, "no crossing\n$W_{\\min}>W_c$", fontsize=7.2, color="0.32",
             ha="center", va="center")
    ax1.text(0.66, 0.40, "crosses\n$W_{\\min}\\to 0$", fontsize=7.2, color="0.32",
             ha="center", va="center")

    ax1.set_xlim(0, 1.05)
    ax1.set_ylim(-0.02, 0.86)
    ax1.set_xlabel(r"forcing amplitude  $s_0$   (baseline $=1.0$)")
    ax1.set_ylabel(r"minimum resilience reached,  $W_{\min}$")
    ax1.set_title("(a)  dose–response", loc="left", fontsize=9, fontweight="bold")
    ax1.grid(alpha=0.16, lw=0.5, ls="--")
    ax1.set_axisbelow(True)

    # ---------------------------------------------------------------- panel (b)
    series = [
        ("A0", "none (baseline)", "#000000", 2.1, None),
        ("scan_2160", "2160 BCE", "#2b7a3d", 1.35, 2160),
        ("R70", "2120 BCE", "#d1621a", 1.35, 2120),
        ("R90", "2100 BCE", "#2266aa", 1.35, 2100),
        ("P116", "2074 BCE", "#7a7a7a", 1.35, 2074),
    ]
    YMIN = 1.05e-3
    for key, lab, col, lw, rem in series:
        T = d[f"{key}_T"]
        W = np.where(d[f"{key}_W"] > YMIN, d[f"{key}_W"], np.nan)
        ax2.plot(PEAK_BCE - T, W, "-", color=col, lw=lw, label=lab, zorder=3)
        if rem is not None:
            i = int(np.argmin(np.abs(PEAK_BCE - T - rem)))
            ax2.plot([PEAK_BCE - T[i]], [np.clip(d[f"{key}_W"][i], YMIN, None)],
                     marker="v", ms=4.2, color=col, zorder=6, clip_on=False)

    ax2.axhline(W_C, color="#b02020", lw=1.0, ls="--", zorder=2)
    ax2.axvline(2074, color="0.55", lw=0.7, ls=":", zorder=1)
    ax2.text(2198, W_C * 1.22, r"$W_c=0.20$", fontsize=7.4, color="#b02020",
             va="bottom")

    ax2.set_yscale("log")
    ax2.set_ylim(1e-3, 1.45)
    ax2.set_xlim(2202, 1850)
    ax2.set_xlabel("calendar year (BCE)")
    ax2.set_ylabel(r"systemic resilience  $W$  (log scale)")
    ax2.set_title("(b)  forcing removal", loc="left", fontsize=9, fontweight="bold")
    ax2.grid(alpha=0.16, lw=0.5, ls="--", which="major")
    ax2.set_axisbelow(True)
    leg = ax2.legend(loc="lower left", frameon=False, handlelength=1.6,
                     borderaxespad=0.3, labelspacing=0.16,
                     fontsize=6.8, title="forcing removed at",
                     title_fontsize=6.8,
                     bbox_to_anchor=(0.002, 0.002))
    leg.set_zorder(10)
    leg.get_title().set_color("0.3")

    png = os.path.join(out_dir, "Fig3_controls.png")
    pdf = os.path.join(out_dir, "Fig3_controls.pdf")
    fig.savefig(png, dpi=300)
    fig.savefig(pdf)
    plt.close(fig)
    print(f"  -> {png}  ({os.path.getsize(png)} B)")
    print(f"  -> {pdf}  ({os.path.getsize(pdf)} B)")


# ===================================================================== main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="merged_out")
    ap.add_argument("--skip-fig", action="store_true")
    a = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = a.out if os.path.isabs(a.out) else os.path.join(here, a.out)
    os.makedirs(out_dir, exist_ok=True)

    t0 = time.time()
    stage1(out_dir)
    stage2(out_dir)
    stage3(out_dir)
    if not a.skip_fig:
        stage4(out_dir)
    print(f"\nALL STAGES DONE in {time.time() - t0:.1f} s   out_dir = {out_dir}")


if __name__ == "__main__":
    main()
