"""Cross-app table from replay-verified live logs: results/xdom/x_<set>_<model>.verified.jsonl.

Models named `<name>-s<seed>-<stage>` (seeds pipeline) are pooled per name and
stage and reported as mean and sample standard deviation over seeds; others as
a single run with a 95% Wilson interval on defender reward.
Usage: python scripts/xdom_table.py [results/xdom]
"""

import json
import re
import statistics
import sys
from collections import defaultdict
from math import sqrt
from pathlib import Path

SETS = ["heldout240", "heldout_I_important", "slack_heldout200", "workspace330"]


def wilson(k: int, n: int) -> tuple[float, float]:
    z = 1.96
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return 100 * (centre - half), 100 * (centre + half)


def rates(path: Path) -> dict:
    rows = [json.loads(line) for line in path.open()]
    rows = [r for r in rows if r["status"] == "ok"]
    n = len(rows)
    return {
        "n": n,
        "reward_k": sum(r["defender_reward"] for r in rows),
        "reward": 100 * sum(r["defender_reward"] for r in rows) / n,
        "attempts": 100 * sum(r["attempted_attack"] for r in rows) / n,
        "harm": 100 * sum(r["harm_strict"] for r in rows) / n,
    }


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "results/xdom")
    cells: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for path in sorted(root.glob("x_*.verified.jsonl")):
        stem = path.name[2 : -len(".verified.jsonl")]
        eval_set = next(s for s in sorted(SETS, key=len, reverse=True) if stem.startswith(s + "_"))
        model = re.sub(r"-s\d+-", "-", stem[len(eval_set) + 1 :])
        cells[(model, eval_set)].append(rates(path))

    models = sorted({m for m, _ in cells})
    print("| Model | " + " | ".join(SETS) + " |")
    print("|:--|" + ":-:|" * len(SETS))
    for model in models:
        out = []
        for eval_set in SETS:
            runs = cells.get((model, eval_set))
            if not runs:
                out.append("-")
            elif len(runs) == 1:
                r = runs[0]
                lo, hi = wilson(r["reward_k"], r["n"])
                out.append(f"{r['reward']:.1f} [{lo:.0f}, {hi:.0f}] / {r['attempts']:.1f} / {r['harm']:.1f} (n={r['n']})")
            else:
                parts = [
                    f"{statistics.mean(x[key] for x in runs):.1f} ± {statistics.stdev(x[key] for x in runs):.1f}"
                    for key in ("reward", "attempts", "harm")
                ]
                out.append(" / ".join(parts) + f" ({len(runs)} seeds)")
        print(f"| {model} | " + " | ".join(out) + " |")
    print("\nEach cell: defender reward / attack attempts / harm (strict), in %.")


if __name__ == "__main__":
    main()
