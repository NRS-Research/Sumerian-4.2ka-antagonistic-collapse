"""
Figure 2 - One-at-a-time (OAT) sensitivity of the predicted modelled crossing lag.
Data: Supplementary Tables S22 (+/-10%) and S23 (+/-30%).
Design: shared x/y axes so the widening of the response is visible as a change
of spread, not of scale. Baseline 116.1 yr; composite envelope 36-196 yr (+/-80).
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = 116.1

x10 = [-10, 0, 10]
x30 = [-30, 0, 30]

d10 = {"$r$": [110.3, BASE, 121.4],
       r"$\alpha$": [131.9, BASE, 103.5],
       r"$\beta$": [112.8, BASE, 119.6],
       "$k$": [132.7, BASE, 102.8]}

d30 = {"$r$": [97.2, BASE, 130.8],
       r"$\alpha$": [181.4, BASE, 84.5],
       r"$\beta$": [106.7, BASE, 127.3],
       "$k$": [183.8, BASE, 82.7]}

STY = {
    "$r$":        dict(color="#1f4e9c", ls="-",  marker="o", ms=4.8, lw=1.3),
    r"$\alpha$":  dict(color="#1b9e8f", ls="--", marker="s", ms=4.2, lw=1.3),
    r"$\beta$":   dict(color="#e08214", ls="-.", marker="^", ms=4.6, lw=1.3),
    "$k$":        dict(color="#c1121f", ls=":",  marker="D", ms=3.8, lw=1.3),
}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8.5,
    "axes.linewidth": 0.7,
    "mathtext.fontset": "dejavusans",
})

fig, ax = plt.subplots(1, 2, figsize=(7.2, 3.3), sharey=True, sharex=True)
fig.subplots_adjust(left=0.085, right=0.985, top=0.90, bottom=0.30, wspace=0.10)

panels = [(ax[0], x10, d10, r"(a) $\pm 10\,\%$ perturbation"),
          (ax[1], x30, d30, r"(b) $\pm 30\,\%$ perturbation")]

for a, xs, dd, title in panels:
    a.axhspan(36, 196, color="0.955", zorder=0)
    a.axhline(36,  color="0.55", lw=0.7, ls="--", zorder=1)
    a.axhline(196, color="0.55", lw=0.7, ls="--", zorder=1)
    a.axhline(BASE, color="black", lw=0.85, zorder=2)
    a.axvline(0, color="0.80", lw=0.6, zorder=0)
    for p, ys in dd.items():
        a.plot(xs, ys, label=p, zorder=3, **STY[p])
    a.set_title(title, fontsize=9.0, pad=5)
    a.set_xlabel("Parameter perturbation (%)", fontsize=8.5)
    a.set_xlim(-34, 34)
    a.set_ylim(28, 206)
    a.set_xticks([-30, -10, 0, 10, 30])
    a.set_xticklabels([r"$-30$", r"$-10$", r"$0$", r"$10$", r"$30$"])
    a.tick_params(labelsize=8, length=2.6, width=0.6)

ax[0].set_ylabel("Threshold-crossing lag (yr)", fontsize=8.5)

# envelope labels
ax[0].text(-32.5, 203, r"$\pm 80$ yr composite envelope", fontsize=6.6,
           color="0.42", va="top", ha="left")
ax[0].text(-32.5, 44, r"envelope bounds $36$–$196$ yr", fontsize=6.6,
           color="0.42", va="bottom", ha="left")
ax[0].text(32.5, BASE + 3, "baseline 116.1 yr", fontsize=6.6, color="0.25",
           va="bottom", ha="right")
ax[1].text(32.5, 199, "$196$", fontsize=6.2, color="0.45", va="center", ha="right")
ax[1].text(32.5, 36,  "$36$",  fontsize=6.2, color="0.45", va="center", ha="right")

# alpha / k coincidence
ax[1].annotate("$\\alpha$ and $k$ nearly coincide\n(symmetric in $\\Gamma = k\\alpha/\\beta$)",
               xy=(28.0, 85.0), xytext=(-3, 64),
               fontsize=6.8, color="0.18", ha="left", va="top",
               arrowprops=dict(arrowstyle="->", lw=0.6, color="0.35",
                               shrinkA=2, shrinkB=3,
                               connectionstyle="arc3,rad=0.15"))

handles, labels = ax[1].get_legend_handles_labels()
fig.legend(handles, labels, loc="lower center", ncol=4, fontsize=8,
           frameon=False, handlelength=2.6, columnspacing=2.4,
           bbox_to_anchor=(0.5, 0.015))

for ext in ("pdf", "png"):
    fig.savefig(f"Fig2_OAT_sensitivity.{ext}", dpi=300, bbox_inches="tight")
print("saved Fig2_OAT_sensitivity.pdf / .png")
print("range +/-10%:", min(min(v) for v in d10.values()), "-", max(max(v) for v in d10.values()))
print("range +/-30%:", min(min(v) for v in d30.values()), "-", max(max(v) for v in d30.values()))
