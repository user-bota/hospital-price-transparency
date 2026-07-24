#!/usr/bin/env python3
"""One-off chart: system size (beds) vs. coverage, log-log scatter."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

# entity, beds, coverage(%)
data = [
    ("HCA (Medical City x3)", 50577, 0.0042),
    ("Baylor Scott & White", 5000, 0.0053),
    ("Texas Health Resources", 4250, 0.5055),
    ("Methodist Health System", 1800, 1.4865),
    ("UT Southwestern", 875, 0.7096),
    ("JPS + Parkland (public)", 782, 8.0049),
    ("Texas Health Huguley", 300, 4.9917),
]

INK = "#1a1a1a"
MUTED = "#6b6b6b"
ACCENT = "#3b6ea5"
GRID = "#e4e4e4"

fig, ax = plt.subplots(figsize=(7.2, 5.2), dpi=200)
fig.patch.set_facecolor("white")
ax.set_facecolor("white")

xs = [d[1] for d in data]
ys = [d[2] for d in data]

ax.scatter(xs, ys, s=90, color=ACCENT, edgecolor="white", linewidth=1.2, zorder=3)

label_offsets = {
    "HCA (Medical City x3)": (14, 10),
    "Baylor Scott & White": (-10, -14),
    "Texas Health Resources": (10, -14),
    "Methodist Health System": (12, 4),
    "UT Southwestern": (12, -4),
    "JPS + Parkland (public)": (12, 6),
    "Texas Health Huguley": (12, -4),
}

for name, beds, cov in data:
    dx, dy = label_offsets[name]
    ax.annotate(name, (beds, cov), textcoords="offset points", xytext=(dx, dy),
                fontsize=8.3, color=INK, ha="left" if dx > 0 else "right")

ax.set_xscale("log")
ax.set_yscale("log")

ax.set_xlabel("System size (total licensed beds, log scale)", fontsize=10, color=INK)
ax.set_ylabel("Coverage — share of price rows that are\nformula-based, with actual-paid data (%, log scale)",
              fontsize=10, color=INK)
ax.set_title("System size tracks formula-based pricing\n"
             r"($\rho$ = -0.93 across 7 independent contracting entities — exploratory, n=7)",
             fontsize=11.5, color=INK, pad=14)

ax.grid(True, which="major", linestyle="-", linewidth=0.6, color=GRID, zorder=0)
ax.grid(True, which="minor", linestyle="-", linewidth=0.3, color=GRID, zorder=0)
ax.set_axisbelow(True)

for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)
for spine in ["left", "bottom"]:
    ax.spines[spine].set_color(MUTED)

ax.tick_params(colors=MUTED, labelsize=8.5)
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:g}%"))

ax.set_xlim(200, 130000)
ax.set_ylim(0.002, 15)

plt.tight_layout()
plt.savefig("beds_vs_coverage.png", facecolor="white", bbox_inches="tight")
print("saved beds_vs_coverage.png")
