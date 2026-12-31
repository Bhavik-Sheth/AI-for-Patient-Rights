import sys, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e1e0d9"
plt.rcParams.update({"font.family": "Segoe UI", "text.color": INK, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "figure.facecolor": SURF,
                     "axes.facecolor": SURF, "font.size": 13})
fig, (a, b) = plt.subplots(1, 2, figsize=(16, 9), dpi=150, gridspec_kw={"wspace": 0.35})
fig.subplots_adjust(left=0.06, right=0.98, top=0.76, bottom=0.17)
fig.text(0.06, 0.94, "Technical feasibility", fontsize=26, weight="bold")
fig.text(0.06, 0.885, "SAMPLE NUMBERS, NOT MEASURED. Replace with real test results before presenting.",
         fontsize=15, weight="bold", color="#d03b3b")

# retrieval
stages = ["Keyword\nsearch", "+ Vector\nsearch", "+ Reranker", "+ Relevance\ncheck"]
vals = [55, 71, 82, 87]
a.bar(stages, vals, width=0.55, color="#2a78d6")
for i, v in enumerate(vals):
    a.text(i, v + 1.5, f"{v}%", ha="center", fontsize=15, weight="bold")
a.set_ylim(0, 100)
a.set_title("Right law section found in top 5", loc="left", fontsize=16, pad=42)
a.set_yticks(range(0, 101, 25)); a.set_yticklabels([f"{t}%" for t in range(0, 101, 25)])
a.grid(axis="y", color=GRID, lw=1); a.set_axisbelow(True)

# outcomes
names = ["General chatbot", "ArogyaOne"]
parts = [("Correct, right citation", [30, 76], "#0ca30c"),
         ("Correct, wrong citation", [25, 8], "#fab219"),
         ("Said it doesn't know", [5, 11], "#c3c2b7"),
         ("Wrong", [40, 5], "#d03b3b")]
left = [0, 0]
for label, v, c in parts:
    b.barh(names, v, left=left, height=0.5, color=c, label=label, edgecolor=SURF, linewidth=2)
    for i, x in enumerate(v):
        if x >= 5:
            b.text(left[i] + x / 2, i, f"{x}%", ha="center", va="center", fontsize=13,
                   weight="bold", color="white" if c in ("#0ca30c", "#d03b3b") else INK)
    left = [l + x for l, x in zip(left, v)]
b.set_xlim(0, 100); b.invert_yaxis(); b.set_xticks([])
b.set_title("What happens to each question", loc="left", fontsize=16, pad=42)
b.legend(loc="upper center", bbox_to_anchor=(0.45, -0.03), ncol=2, frameon=False)

for ax in (a, b):
    for s in ax.spines.values(): s.set_visible(False)
    ax.tick_params(length=0)
    ax.text(0.5, 0.5, "SAMPLE", transform=ax.transAxes, ha="center", va="center",
            fontsize=80, weight="bold", color=INK, alpha=0.08, rotation=25, zorder=10)
fig.savefig(sys.argv[1])
