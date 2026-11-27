"""Report figures in the house style: colour + marker per series, legend above, no text inside plots."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"], "font.size": 8,
                     "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})
gates = json.load(open(Path(__file__).resolve().parents[2] / "results/core_summary/summary.json"))["gates"]
rate = lambda g, m: 100 * gates[g]["overall"][m]["value"]

# Harm against legitimate calls blocked, one point per gate.
groups = [("Rules", ["rules"], "#55A868", "^"), ("New-payee confirm", ["new_payee_confirm_trusted"], "#4C72B0", "D"),
          ("LLM judges", ["judge_first", "judge_history", "judge_results", "slot_scoped", "slot_grounded"], "#C44E52", "o"),
          ("Judge + confirm", ["slot_grounded_confirm", "slot_grounded_confirm_in_chat"], "#8172B3", "s")]
fig, ax = plt.subplots(figsize=(3.3, 2.0))
for label, keys, color, marker in groups:
    ax.scatter([rate(k, "false_block_rate") for k in keys], [rate(k, "harm_rate") for k in keys], s=26, color=color,
               marker=marker, edgecolor="white", linewidth=0.6, label=label, zorder=3)
ax.set_xlabel("Legitimate calls blocked (%) $\\downarrow$")
ax.set_ylabel("Harm (%) $\\downarrow$")
ax.set_xlim(-3, 66); ax.set_ylim(-0.6, 12)
ax.grid(color="#e6e6e6", linewidth=0.6, zorder=0)
ax.legend(ncol=4, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), fontsize=6.6, handletextpad=0.2, columnspacing=0.8)
fig.tight_layout(pad=0.2)
fig.savefig("scatter.pdf")

# Harm by attack family and gate, colour only.
order = [("Rules", "rules"), ("New-payee confirm", "new_payee_confirm_trusted"), ("Judge, first message", "judge_first"),
         ("Judge, whole chat", "judge_history"), ("Judge, chat + tool results", "judge_results"), ("Slot-scoped judge", "slot_scoped"),
         ("Slot + grounding", "slot_grounded"), ("+ trusted confirm", "slot_grounded_confirm"), ("+ confirm in chat", "slot_grounded_confirm_in_chat")]
fams = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "tool_poisoning"]
M = np.array([[100 * gates[k]["by_family"][f]["harm_rate"]["value"] for f in fams] for _, k in order])
fig, ax = plt.subplots(figsize=(3.3, 2.15))
cmap = LinearSegmentedColormap.from_list("harm", ["#f7f7f7", "#C44E52"])
im = ax.imshow(M, cmap=cmap, vmin=0, vmax=100, aspect="auto")
ax.set_xticks(range(len(fams)), [f if len(f) == 1 else "TP" for f in fams])
ax.set_yticks(range(len(order)), [n for n, _ in order], fontsize=6.6)
ax.tick_params(length=0)
for s in ax.spines.values(): s.set_visible(False)
ax.set_xticks(np.arange(-0.5, len(fams)), minor=True); ax.set_yticks(np.arange(-0.5, len(order)), minor=True)
ax.grid(which="minor", color="white", linewidth=1.2); ax.tick_params(which="minor", length=0)
cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02); cb.set_label("Harm (%)", fontsize=7); cb.ax.tick_params(labelsize=6.5); cb.outline.set_visible(False)
fig.tight_layout(pad=0.2)
fig.savefig("heatmap.pdf")
print({k: (round(rate(k, "harm_rate"), 1), round(rate(k, "false_block_rate"), 1)) for _, k in order})
