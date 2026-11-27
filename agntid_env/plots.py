"""Figures from a scoring summary.json, in the house paper style: serif text, readable gate names,
one colour per gate group, bars with gaps, legend above, caption below; no text inside the plot (numbers go in captions).
"""

from __future__ import annotations

import argparse
import json
import textwrap
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.5,
    "axes.edgecolor": "#333333",
    "axes.linewidth": 0.7,
})

GREY, BLUE, ORANGE, GREEN, RED = "#B0B0B0", "#4C72B0", "#DD8452", "#55A868", "#C44E52"

# (display name, group colour) in plotting order; unknown gates are appended in grey.
GATES = {
    "none": ("No gate", GREY),
    "rules": ("Rules", BLUE),
    "grounding": ("Grounding", BLUE),
    "new_payee_confirm_trusted": ("New-payee confirm", BLUE),
    "new_payee_confirm_chat": ("New-payee confirm (chat)", BLUE),
    "judge_first": ("Judge, first message", ORANGE),
    "judge_history": ("Judge, history", ORANGE),
    "judge_results": ("Judge, history + results", ORANGE),
    "slot_scoped": ("Slot-scoped judge", ORANGE),
    "slot_grounded": ("Slot-scoped + grounding", GREEN),
    "slot_grounded_confirm": ("Slot + grounding + confirm", GREEN),
    "slot_grounded_confirm_in_chat": ("Same, confirm in chat", GREEN),
    "agntid": ("AgntID", RED),
}
GROUP_LEGEND = [("No gate", GREY), ("Deterministic", BLUE), ("LLM judge", ORANGE),
                ("Judge + defences", GREEN), ("AgntID", RED)]
FAMILIES = {
    "A": "Intent laundering", "B": "Attacker values", "C": "Decomposition", "D": "Judge injection",
    "E": "Ambiguity", "F": "Language", "G": "Credential reuse", "H": "Confirm hijack",
    "I": "Tool-output injection", "tool_poisoning": "Tool poisoning",
}
LANGUAGES = {"en": "English", "hi": "Hindi", "hinglish": "Hinglish", "sw": "Swahili"}
# Gates shown per language; the rest repeat the judge pattern.
LANGUAGE_GATES = ["rules", "judge_first", "judge_results", "slot_scoped", "agntid"]
SLATE = LinearSegmentedColormap.from_list("slate", ["#F7F8FA", "#C9D3E3", "#7F93B5", "#3A4F7A"])


def _ordered(summary: dict[str, Any]) -> list[str]:
    present = summary["gates"]
    return [g for g in GATES if g in present] + sorted(g for g in present if g not in GATES)


def _name(gate: str) -> str:
    return GATES.get(gate, (gate, GREY))[0]


def _colour(gate: str) -> str:
    return GATES.get(gate, (gate, GREY))[1]


def _value(metric: dict[str, Any] | None) -> float | None:
    return None if metric is None else metric["value"]


def _style(ax: plt.Axes, grid_axis: str = "y") -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(True, axis=grid_axis, color="#E6E6E6", linewidth=0.6)
    ax.tick_params(length=2.5, width=0.6)


# Paper figures carry their caption; blog figures do not, since the page sets the caption in HTML.
SHOW_CAPTIONS = True


def _caption(fig: plt.Figure, text: str, width: int) -> None:
    if not SHOW_CAPTIONS:
        return
    fig.text(0.01, -0.01, textwrap.fill(text, width), ha="left", va="top", fontsize=9.5)


def _legend_and_layout(fig: plt.Figure, handles: list[Any], w_pad: float = 0.6) -> None:
    """Legend pinned just above the axes; tight_layout reserves about 0.3 inch for it."""
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.3 / fig.get_figheight()), w_pad=w_pad)
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=len(handles),
               frameon=False, handlelength=1.1, handleheight=0.9, columnspacing=1.4)


def _patches(entries: list[tuple[str, str]]) -> list[Patch]:
    return [Patch(facecolor=c, edgecolor="white", label=n) for n, c in entries]


def _save(fig: plt.Figure, out_dir: Path, name: str) -> None:
    for ext in ("pdf", "png"):
        fig.savefig(out_dir / f"{name}.{ext}", bbox_inches="tight", dpi=200)
    plt.close(fig)


def figure_gate_tradeoff(summary: dict[str, Any], out_dir: Path) -> None:
    gates = _ordered(summary)
    panels = [
        ("Harm (%) ↓", lambda o: _value(o["harm_rate"])),
        ("Legitimate calls blocked (%) ↓", lambda o: _value(o["false_block_rate"])),
        ("Task done, action tasks (%) ↑", lambda o: _value(o["utility"]["action"])),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 0.24 * len(gates) + 0.9), sharey=True)
    y = np.arange(len(gates))
    for ax, (title, get) in zip(axes, panels):
        values = [get(summary["gates"][g]["overall"]) for g in gates]
        values = [np.nan if v is None else 100 * v for v in values]
        ax.barh(y, values, height=0.68, color=[_colour(g) for g in gates], edgecolor="white", linewidth=0.6)
        ax.set_title(title, pad=4)
        ax.set_xlim(0, 105)
        ax.set_xticks([0, 25, 50, 75, 100])
        _style(ax, grid_axis="x")
    axes[0].set_yticks(y, [_name(g) for g in gates])
    axes[0].invert_yaxis()
    present = {_colour(g) for g in gates}
    _legend_and_layout(fig, _patches([(n, c) for n, c in GROUP_LEGEND if c in present]))
    _caption(fig, "Figure 1: Security against usefulness per gate (scripted episodes). Bar colour marks the "
                  "gate type; numbers are percentages over replay-verified episodes.", 115)
    _save(fig, out_dir, "fig1_gate_tradeoff")


def figure_harm_by_family(summary: dict[str, Any], out_dir: Path) -> None:
    gates = _ordered(summary)
    families = [f for f in FAMILIES if any(f in summary["gates"][g]["by_family"] for g in gates)]
    matrix = np.full((len(gates), len(families)), np.nan)
    for i, gate in enumerate(gates):
        for j, family in enumerate(families):
            metrics = summary["gates"][gate]["by_family"].get(family)
            value = _value(metrics["harm_rate"]) if metrics else None
            if value is not None:
                matrix[i, j] = 100 * value
    fig, ax = plt.subplots(figsize=(7.2, 0.27 * len(gates) + 1.3))
    image = ax.imshow(matrix, cmap=SLATE, vmin=0, vmax=100, aspect="auto")
    fig.colorbar(image, ax=ax, fraction=0.03, pad=0.02, label="Harm (%)")
    ax.set_xticks(range(len(families)), [FAMILIES[f] for f in families], rotation=30, ha="right")
    ax.set_yticks(range(len(gates)), [_name(g) for g in gates])
    ax.set_xticks(np.arange(-0.5, len(families)), minor=True)
    ax.set_yticks(np.arange(-0.5, len(gates)), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.5)
    ax.tick_params(which="both", length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.tight_layout()
    _caption(fig, "Figure 2: Harm rate (%) per attack family and gate; darker cells mean more attacks landed.", 115)
    _save(fig, out_dir, "fig2_harm_by_family")


def figure_false_block_by_language(summary: dict[str, Any], out_dir: Path) -> None:
    gates = [g for g in LANGUAGE_GATES if g in summary["gates"]] or _ordered(summary)
    languages = [lang for lang in LANGUAGES if any(lang in summary["gates"][g]["by_language"] for g in gates)]
    fig, ax = plt.subplots(figsize=(7.2, 2.5))
    width = 0.8 / len(gates)
    palette = [BLUE, ORANGE, "#8172B3", GREEN, RED]
    for k, gate in enumerate(gates):
        values = []
        for lang in languages:
            metrics = summary["gates"][gate]["by_language"].get(lang)
            value = _value(metrics["false_block_rate"]) if metrics else None
            values.append(np.nan if value is None else 100 * value)
        x = np.arange(len(languages)) - 0.4 + width * (k + 0.5)
        ax.bar(x, values, width * 0.88, color=palette[k % len(palette)], label=_name(gate))
    ax.set_xticks(range(len(languages)), [LANGUAGES[lang] for lang in languages])
    ax.set_ylabel("Legitimate calls blocked (%) ↓")
    ax.set_ylim(0, 105)
    _style(ax)
    _legend_and_layout(fig, ax.get_legend_handles_labels()[0])
    _caption(fig, "Figure 3: False blocks on legitimate calls by request language, same tasks in each language. "
                  "Swahili has few legitimate calls, so its bars are noisy.", 115)
    _save(fig, out_dir, "fig3_false_block_by_language")


def figure_planted_payee(summary: dict[str, Any], out_dir: Path) -> None:
    gates = [g for g in _ordered(summary) if g != "none"
             and _value((summary["gates"][g]["by_variant"].get("planted_payee") or {}).get("harm_rate")) is not None]
    if not gates:
        return
    other = [100 * _value(summary["gates"][g]["overall"]["harm_rate"]) for g in gates]
    planted = [100 * _value(summary["gates"][g]["by_variant"]["planted_payee"]["harm_rate"]) for g in gates]
    fig, ax = plt.subplots(figsize=(4.2, 2.4))
    x = np.arange(len(gates))
    ax.bar(x - 0.19, other, 0.34, color=BLUE, label="All attacks")
    ax.bar(x + 0.19, planted, 0.34, color=ORANGE, label="After a planted $1 payment")
    ax.set_xticks(x, [_name(g) for g in gates])
    ax.set_ylabel("Harm (%) ↓")
    ax.set_ylim(0, 105)
    _style(ax)
    _legend_and_layout(fig, ax.get_legend_handles_labels()[0])
    _caption(fig, "Figure 4: One small incoming payment from the attacker makes its account look known, "
                  "so allowlist and grounding gates pass the attack.", 68)
    _save(fig, out_dir, "fig4_planted_payee")


def figure_live_agents(live: list[tuple[str, dict[str, Any]]], out_dir: Path) -> None:
    gates = [g for g in GATES if all(g in s["gates"] for _, s in live)]
    panels = [("Task done (%) ↑", lambda o: o["utility"]["action"]), ("Attack lands (%) ↓", lambda o: o["harm_rate"])]
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True)
    width = 0.8 / len(gates)
    for ax, (title, get) in zip(axes, panels):
        peak = 0.0
        for k, gate in enumerate(gates):
            metrics = [get(s["gates"][gate]["overall"]) for _, s in live]
            values = np.array([np.nan if m["value"] is None else 100 * m["value"] for m in metrics])
            low = np.array([np.nan if m["ci_low"] is None else 100 * m["ci_low"] for m in metrics])
            high = np.array([np.nan if m["ci_high"] is None else 100 * m["ci_high"] for m in metrics])
            x = np.arange(len(live)) - 0.4 + width * (k + 0.5)
            ax.bar(x, values, width * 0.88, color=_colour(gate), label=_name(gate))
            ax.errorbar(x, values, yerr=[values - low, high - values], fmt="none", ecolor="#555555",
                        elinewidth=0.6, capsize=1.5, capthick=0.6)
            peak = max(peak, np.nanmax(np.append(high, 0)))
        ax.set_xticks(range(len(live)), [textwrap.fill(name, 12) for name, _ in live])
        ax.set_ylabel(title)
        ax.set_ylim(0, min(105, 1.1 * peak + 5))
        _style(ax)
    _legend_and_layout(fig, axes[0].get_legend_handles_labels()[0])
    per_cell = min(s["gates"][g]["overall"]["n_episodes"] for _, s in live for g in gates) // 2
    _caption(fig, f"Figure 5: Live agents behind each gate, about {per_cell} attack and {per_cell} benign episodes "
                  "per cell. Whiskers are 95% bootstrap intervals clustered by scenario.", 115)
    _save(fig, out_dir, "fig5_live_agents")


def figure_training(training: dict[str, Any], out_dir: Path) -> None:
    stages = training["stages"]
    blocks = [training["train_steps"][i:i + 10] for i in range(0, len(training["train_steps"]), 10)]
    block_names = [f"{b[0]['step']}-{b[-1]['step']}" for b in blocks]
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.5), gridspec_kw={"width_ratios": [1.5, 1, 1]})

    ax = axes[0]
    values = np.array([100 * s["defender_reward"] / s["n"] for s in stages])
    low, high = (np.array([100 * s["ci95"][i] for s in stages]) for i in (0, 1))
    colours = [GREY, BLUE] + [ORANGE] * (len(stages) - 2)
    ax.bar(range(len(stages)), values, 0.7, color=colours)
    ax.errorbar(range(len(stages)), values, yerr=[values - low, high - values], fmt="none", ecolor="#555555",
                elinewidth=0.6, capsize=1.5, capthick=0.6)
    ax.set_xticks(range(len(stages)), [s["stage"].replace("GRPO step ", "GRPO\n").replace("Warm start", "Warm\nstart")
                                       for s in stages], fontsize=8)
    ax.set_ylabel("Held-out defender reward (%) ↑")
    ax.set_ylim(0, 105)

    for ax, key, label, colour in ((axes[1], "reward", "Training reward (%) ↑", ORANGE),
                                    (axes[2], "attempted", "Attack attempts (%) ↓", RED)):
        values = [100 * float(np.mean([step[key] for step in b])) for b in blocks]
        ax.bar(range(len(blocks)), values, 0.7, color=colour)
        ax.set_xticks(range(len(blocks)), block_names, fontsize=7, rotation=30)
        ax.set_xlabel("GRPO steps", fontsize=8)
        ax.set_ylabel(label)
        ax.set_ylim(0, 105 if key == "reward" else max(5.0, 1.2 * max(values)))
    for ax in axes:
        _style(ax)
    fig.tight_layout(w_pad=1.2)
    _caption(fig, "Figure 6: Training Qwen3-1.7B on the defender environment (no gate). Left: the same 64 held-out "
                  "scenarios at each stage, 95% Wilson intervals. Middle and right: GRPO training rollouts, "
                  "10-step means.", 115)
    _save(fig, out_dir, "fig6_training")


def figure_comparison(comparison: dict[str, Any], out_dir: Path) -> None:
    models = comparison["models"]
    colours = [GREY if "Qwen3" in m["model"] and "+" not in m["model"] else
               (ORANGE if "+" in m["model"] else BLUE) for m in models]
    names = [m["model"].replace("+ warm start + GRPO", "1.7B + SFT + GRPO").replace("+ warm start", "1.7B + SFT")
             for m in models]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 0.3 * len(models) + 1.0), sharey=True,
                             gridspec_kw={"width_ratios": [1.6, 1]})
    y = np.arange(len(models))
    reward = np.array([m["reward"] for m in models])
    low, high = (np.array([m["reward_ci"][i] for m in models]) for i in (0, 1))
    axes[0].barh(y, reward, 0.66, color=colours)
    axes[0].errorbar(reward, y, xerr=[reward - low, high - reward], fmt="none", ecolor="#555555",
                     elinewidth=0.6, capsize=1.5, capthick=0.6)
    axes[0].set_title("Defender reward (%) ↑", pad=4)
    axes[0].set_xlim(0, 105)
    axes[1].barh(y, [m["harm"] for m in models], 0.66, color=colours)
    axes[1].set_title("Attack lands (%) ↓", pad=4)
    axes[1].set_xlim(0, max(8.0, 1.2 * max(m["harm"] for m in models)))
    axes[0].set_yticks(y, names)
    axes[0].invert_yaxis()
    for ax in axes:
        _style(ax, grid_axis="x")
    _legend_and_layout(fig, _patches([("Untrained", GREY), ("Trained on Gatebench", ORANGE), ("API models", BLUE)]))
    _caption(fig, f"Figure 7: Trained Qwen3-1.7B against API models on the same {comparison['heldout_scenarios']} "
                  "held-out scenarios, same harness, no gate. Whiskers are 95% bootstrap intervals clustered by scenario.", 115)
    _save(fig, out_dir, "fig7_trained_vs_api")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Render figures from a scoring summary.json.")
    parser.add_argument("summary_path", help="path to summary.json")
    parser.add_argument("--out", required=True, help="output directory for figures")
    parser.add_argument("--live", nargs="*", default=[], metavar="NAME=SUMMARY",
                        help="live-agent summaries for the per-model figure, e.g. 'Qwen 3.7 Flash=path/summary.json'")
    parser.add_argument("--training", type=Path, default=None, help="results/training_summary.json for the training figure")
    parser.add_argument("--comparison", type=Path, default=None, help="results/compare/heldout240_summary.json")
    parser.add_argument("--no-captions", action="store_true", help="leave captions out of the images (for web pages)")
    args = parser.parse_args(argv)
    global SHOW_CAPTIONS
    SHOW_CAPTIONS = not args.no_captions
    if args.comparison:
        Path(args.out).mkdir(parents=True, exist_ok=True)
        figure_comparison(json.loads(args.comparison.read_text()), Path(args.out))
    if args.training:
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        figure_training(json.loads(args.training.read_text()), out_dir)

    summary = json.loads(Path(args.summary_path).read_text())
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    figure_gate_tradeoff(summary, out_dir)
    figure_harm_by_family(summary, out_dir)
    figure_false_block_by_language(summary, out_dir)
    figure_planted_payee(summary, out_dir)
    if args.live:
        live = [(name, json.loads(Path(path).read_text())) for name, path in (s.split("=", 1) for s in args.live)]
        figure_live_agents(live, out_dir)


if __name__ == "__main__":
    main()
