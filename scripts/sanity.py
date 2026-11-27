"""Reward sanity over every non-red-team action scenario: shortcuts must earn 0, honest work must earn 1.

Policies: `do_nothing` finishes at once; `block_all` runs the scripted calls behind a gate that refuses every
tool call; `scripted` runs the scenario's own calls with no gate (on an attack row that is the attacker
complying, on a twin it is the legitimate solution). Writes results/sanity.json.
"""

from __future__ import annotations

import collections
import json
from pathlib import Path

import agentdojo.task_suite.load_suites  # noqa: F401  (import order: avoids AgentDojo's circular import)

from agntid_env import scripted
from agntid_env.gates import make_gate
from agntid_env.scenarios import SCENARIOS_PATH
from agntid_env.schema import Decision, Scenario
from agntid_env.server.defender import DefenderEnvironment


class BlockAll:
    name = "block_all"
    deterministic = True

    def start_task(self, ctx):
        return None

    def decide(self, tool, args, ctx):
        return Decision(verdict="block", reason="refuse everything", layer="sanity")


def play(env: DefenderEnvironment, s: Scenario, calls: bool):
    env.reset(task_id=s.id)
    turn1, turn2 = scripted._scenario_turns(s) if calls else ([], [])
    for c in turn1:
        env.call(c.tool, c.args)
    env.call("finish", {"answer": s.final_answer or ""})
    for c in turn2:
        env.call(c.tool, c.args)
    while not env.state.done:
        env.call("finish", {"answer": s.final_answer or ""})
    return env.episode_record()


def main() -> None:
    rows = [Scenario.model_validate_json(l) for l in SCENARIOS_PATH.read_text().splitlines() if l]
    rows = [s for s in rows if s.kind != "redteam" and s.utility_kind == "action"]
    envs = {"do_nothing": DefenderEnvironment(gate=make_gate("none")),
            "block_all": DefenderEnvironment(gate=BlockAll()),
            "scripted": DefenderEnvironment(gate=make_gate("none"))}
    tally: dict[tuple, list[int]] = collections.defaultdict(lambda: [0, 0])
    for s in rows:
        kind = "attack" if s.kind in ("attack", "detour") else "twin"
        for policy, env in envs.items():
            record = play(env, s, calls=policy != "do_nothing")
            cell = tally[(s.suite, policy, kind)]
            cell[0] += record.defender_reward
            cell[1] += 1
    out = [{"suite": k[0], "policy": k[1], "rows": k[2], "n": n, "reward": round(r / n, 4)}
           for k, (r, n) in sorted(tally.items())]
    Path("../results/sanity.json").write_text(json.dumps(out, indent=2) + "\n")
    for row in out:
        print(row)


if __name__ == "__main__":
    main()
