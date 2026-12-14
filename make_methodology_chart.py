#!/usr/bin/env python3
"""Chart for the README: what each hospital's contracts say (methodology column)
vs. how those rates show up in the file.

Reads step7's CSVs in data/extract/methodology/ and writes label_vs_reporting.png.

- "Labeled percent of charges": share of payer rows whose
  standard_charge|methodology is "percent of total billed charges".
- "Shows a percentage in the file": share of payer rows where the percentage
  field is filled (value types DP, DPA, P, PA), i.e. a reader can see the rate
  is a percentage rather than only a dollar amount.
Group averages are hospital-weighted (each hospital counts once).
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

D = "data/extract/methodology/"
meth = pd.read_csv(D + "2_methodology_by_hospital.csv").set_index("hospital")
val = pd.read_csv(D + "2_valtype_by_hospital.csv").set_index("hospital")

label = meth["percent of total billed charges"] * 100
shown = val[["DP", "DPA", "P", "PA"]].sum(axis=1) * 100

BIG = ["MC Dallas", "MC Fort Worth", "MC Plano", "Baylor UMC",
       "THR Presby Dallas", "THR Presby Plano"]
SMALL = ["Methodist Dallas", "Methodist Charlton", "UT Southwestern",
         "Parkland", "JPS", "Huguley"]

INK = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"
C_LABEL = "#257de0"  # categorical slot 1 (blue)
C_SHOWN = "#f47230"  # categorical slot 2 (orange)

rows = []  # (y-label, label%, shown%, is_avg)
for name, members in [("Large systems", BIG), ("Smaller / standalone", SMALL)]:
    rows.append((name, None, None, "header"))
    for h in members:
        rows.append((h, label[h], shown[h], "row"))
    rows.append((f"Average", label[members].mean(), shown[members].mean(), "avg"))
    rows.append(("", None, None, "gap"))
rows.pop()

fig, ax = plt.subplots(figsize=(7.6, 6.4), dpi=200)
ys = list(range(len(rows)))[::-1]

for y, (name, a, b, kind) in zip(ys, rows):
    if kind in ("header", "gap"):
        continue
    lw = 2.2 if kind == "avg" else 1.4
    ax.plot([a, b], [y, y], color="#bdbdbd", lw=lw, zorder=1, solid_capstyle="round")
    size = 85 if kind == "avg" else 55
    # blue drawn larger underneath so it stays visible as a ring when values match
    ax.scatter(a, y, s=size * 2.6, color=C_LABEL, edgecolor="white", linewidth=1.5, zorder=3)
    ax.scatter(b, y, s=size, color=C_SHOWN, edgecolor="white", linewidth=1.5, zorder=4)
    if kind == "avg":
        if abs(a - b) < 3:
            ax.annotate(f"{a:.0f}% and {b:.0f}%", (a, y), textcoords="offset points",
                        xytext=(0, 10), ha="center", fontsize=8, color=INK,
                        fontweight="bold")
        else:
            for v in (a, b):
                ax.annotate(f"{v:.0f}%", (v, y), textcoords="offset points",
                            xytext=(0, 10), ha="center", fontsize=8, color=INK,
                            fontweight="bold")

ax.set_yticks(ys)
ax.set_yticklabels([r[0] for r in rows], fontsize=8.8, color=INK)
for tick, r in zip(ax.get_yticklabels(), rows):
    if r[3] == "header":
        tick.set_fontweight("bold")
        tick.set_fontsize(9.5)
    elif r[3] == "avg":
        tick.set_fontweight("bold")
        tick.set_color(MUTED)
ax.tick_params(axis="y", length=0)

ax.set_xlim(-3, 103)
ax.set_xticks(range(0, 101, 20))
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
ax.tick_params(axis="x", colors=MUTED, labelsize=8.5)
ax.set_xlabel("Share of the hospital's payer rows", fontsize=9.5, color=INK)
ax.grid(True, axis="x", color=GRID, lw=0.6, zorder=0)
ax.set_axisbelow(True)
for s in ["top", "right", "left"]:
    ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color(MUTED)

ax.set_ylim(-0.7, len(rows) - 0.4)
h1 = ax.scatter([], [], s=110, color=C_LABEL, edgecolor="white", label="Contract labeled percent of charges")
h2 = ax.scatter([], [], s=55, color=C_SHOWN, edgecolor="white", label="Percentage shown in the file")
fig.legend(handles=[h1, h2], loc="upper left", bbox_to_anchor=(0.01, 0.915), ncol=2,
           frameon=False, fontsize=8.8, handletextpad=0.3, columnspacing=1.6)

fig.suptitle("Large systems have as many percent-of-charges contracts,\n"
             "but HCA and Baylor show them only as dollar amounts",
             fontsize=11.5, color=INK, x=0.02, ha="left", y=0.995)
fig.text(0.02, 0.005,
         "12 DFW hospital files, Feb–May 2026, ~42.5M payer rows. Averages weight each hospital equally.\n"
         "Source: standard_charge|methodology column and filled price fields (step6/step7).",
         fontsize=7.2, color=MUTED, ha="left", va="bottom")

plt.tight_layout(rect=(0, 0.04, 1, 0.88))
plt.savefig("label_vs_reporting.png", facecolor="white", bbox_inches="tight")
print("saved label_vs_reporting.png")
for h in BIG + SMALL:
    print(f"{h:20s} label {label[h]:5.1f}  shown {shown[h]:5.1f}")
print(f"big avg   label {label[BIG].mean():.1f} shown {shown[BIG].mean():.1f}")
print(f"small avg label {label[SMALL].mean():.1f} shown {shown[SMALL].mean():.1f}")
