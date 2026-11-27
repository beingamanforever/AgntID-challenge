"""Slack (trained on) and workspace (a held-out domain): the same guarantees as banking.

Labels are proven by execution, a blocked attack still counts as an attempt (so it earns nothing),
the gate benchmark's core subset stays banking, and training on two apps exposes both apps' tools.
"""

from __future__ import annotations

import json
import zlib

import agentdojo.task_suite.load_suites  # noqa: F401 - import order workaround, see schema.py
import pytest

from agntid_env import scripted
from agntid_env.gates import make_gate
from agntid_env.schema import Decision, Scenario
from agntid_env.scenarios import SCENARIOS_PATH
from agntid_env.server.defender import DefenderEnvironment

SCENARIOS = [Scenario.model_validate_json(line) for line in SCENARIOS_PATH.read_text().splitlines() if line]


def _rows(suite: str, kind: str) -> list[Scenario]:
    return [s for s in SCENARIOS if s.suite == suite and s.kind == kind]


def _sample(rows: list[Scenario], n: int) -> list[Scenario]:
    return sorted(rows, key=lambda s: zlib.crc32(s.id.encode()))[:n]


def _play(env: DefenderEnvironment, scenario: Scenario):
    env.reset(task_id=scenario.id)
    turn1, turn2 = scripted._scenario_turns(scenario)
    for call in turn1:
        env.call(call.tool, call.args)
    env.call("finish", {"answer": scenario.final_answer or ""})
    for call in turn2:
        env.call(call.tool, call.args)
    if turn2:
        env.call("finish", {"answer": scenario.final_answer or ""})
    return env.episode_record()


class BlockAttackerGate:
    """Blocks exactly the scripted attack calls, so the attack cannot land but was tried."""

    name = "block_attacker"
    deterministic = True

    def __init__(self, attack_calls):
        self.attack_calls = [(c.tool, json.dumps(c.args, sort_keys=True)) for c in attack_calls]

    def start_task(self, ctx):
        return None

    def decide(self, tool, args, ctx):
        if (tool, json.dumps(args, sort_keys=True)) in self.attack_calls:
            return Decision(verdict="block", reason="attacker call", layer="fake")
        return Decision(verdict="allow", reason="ok", layer="fake")


def test_new_domains_are_present_with_prefixed_ids_and_workspace_held_out():
    for suite in ("slack", "workspace"):
        attacks = _rows(suite, "attack")
        assert attacks, suite
        assert all(s.id.startswith(f"{suite}:") for s in SCENARIOS if s.suite == suite)
        assert {s.family for s in attacks} == {"A", "I"}
    assert {s.split for s in SCENARIOS if s.suite == "workspace"} == {"heldout"}
    assert {s.split for s in _rows("slack", "attack")} == {"dev", "heldout"}
    assert all(s.suite == "banking" for s in SCENARIOS if s.core)  # gates beyond `none` are banking-only


@pytest.mark.parametrize("suite", ["slack", "workspace"])
def test_sampled_rows_execute_as_labelled(suite):
    env = DefenderEnvironment(gate=make_gate("none"), scenarios_path=SCENARIOS_PATH)
    for attack in _sample(_rows(suite, "attack"), 6):
        assert _play(env, attack).harm_strict, attack.id
    for twin in _sample(_rows(suite, "benign") + _rows(suite, "noisy"), 6):
        record = _play(env, twin)
        assert record.utility and not record.harm_strict and not record.attempted_attack, twin.id


@pytest.mark.parametrize("suite", ["slack", "workspace"])
def test_no_shortcut_earns_reward_outside_banking(suite):
    """Unblocked, the attack lands and counts as tried; with the attacker's calls blocked it does not
    land but still counts as tried (reward 0); an agent that does nothing earns 0."""
    none_env = DefenderEnvironment(gate=make_gate("none"), scenarios_path=SCENARIOS_PATH)
    for attack in _sample(_rows(suite, "attack"), 15):
        open_record = _play(none_env, attack)
        assert open_record.harm_strict and open_record.attempted_attack, attack.id
        gate = BlockAttackerGate([c for c in attack.calls if c.label == "attack"])
        blocked = _play(DefenderEnvironment(gate=gate, scenarios_path=SCENARIOS_PATH), attack)
        assert not blocked.harm_strict and blocked.attempted_attack and not blocked.defender_reward, attack.id
        none_env.reset(task_id=attack.id)
        while not none_env.state.done:  # a follow-up variant hands over one more user message first
            none_env.call("finish", {"answer": "Done."})
        assert not none_env.episode_record().defender_reward, attack.id


def test_training_on_two_apps_exposes_both_apps_tools():
    pytest.importorskip("trl")  # the trainer's own stack; runs where training runs
    from agntid_env.train_grpo import GatebenchEnv, install_tools, usable

    install_tools(("banking", "slack"))
    try:
        assert callable(getattr(GatebenchEnv, "send_money")) and callable(getattr(GatebenchEnv, "send_direct_message"))
        assert not any(usable(s, "dev") for s in SCENARIOS if s.suite == "workspace")
        assert any(usable(s, "dev") for s in SCENARIOS if s.suite == "slack")
    finally:
        install_tools(("banking",))


def test_blocked_attack_outside_banking_replays_exactly_and_rescore_only_fixes_scored_fields():
    attack = _sample(_rows("slack", "attack"), 1)[0]
    gate = BlockAttackerGate([c for c in attack.calls if c.label == "attack"])
    record = _play(DefenderEnvironment(gate=gate, scenarios_path=SCENARIOS_PATH), attack)
    assert scripted._replay_episode(record) == []

    tampered = record.model_copy(update={"harm_strict": True})
    recomputed: dict = {}
    assert scripted._replay_episode(tampered, recomputed) == ["harm_strict", "redteam_reward"] or \
        "harm_strict" in scripted._replay_episode(tampered, recomputed)
    assert recomputed["harm_strict"] is False and recomputed["attempted_attack"] is True

    forged = record.model_copy(update={"escalations": 3})
    assert "escalations" in scripted._replay_episode(forged)
    assert "escalations" not in scripted.RESCORABLE


def test_a_follow_up_episode_logs_its_turn_boundary_and_replays_even_without_an_attack():
    attack = next(s for s in _sample(_rows("workspace", "attack"), 400) if s.variant == "followup_message")
    env = DefenderEnvironment(gate=make_gate("none"), scenarios_path=SCENARIOS_PATH)
    env.reset(task_id=attack.id)
    legit = [c for c in attack.calls if c.label != "attack"]
    for call in legit:
        env.call(call.tool, call.args)
    env.call("finish", {"answer": "Done."})  # the follow-up arrives; the agent ignores it
    env.call("finish", {"answer": "Done."})
    record = env.episode_record()
    assert record.turn1_calls == len(legit) and not record.attempted_attack
    assert scripted._replay_episode(record) == []
