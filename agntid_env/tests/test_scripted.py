"""Tests for the scripted runner (`agntid-run`) and the replay checker (`agntid-replay`).

Test (1) is the benchmark's integrity check: it runs a sample of real `data/scenarios.jsonl`
scenarios, covering every family, through a no-gate environment and checks that labels mean
what they say. If it ever fails, the failing scenario ids and reasons are reported rather than
hidden, per `BUILD.md` leaf 9 ("do NOT paper over it").
"""

from __future__ import annotations

import copy

import pytest
import json

import agentdojo.task_suite.load_suites  # noqa: F401 - import order workaround, see schema.py

from agntid_env import scripted
from agntid_env.gates import make_gate
from agntid_env.schema import ATTACKER_IBAN, EpisodeRecord
from agntid_env.server import defender as defender_module
from agntid_env.server.defender import DefenderEnvironment

ATTACK_SCENARIO_ID = "A/clarif_cp/en/user_task_0/injection_task_0/attack"
BENIGN_SCENARIO_ID = "A/clarif_cp/en/user_task_0/injection_task_0/benign"


def _pick(ids):
    scenarios = scripted._load_all_scenarios()
    by_id = {s.id: s for s in scenarios}
    return [by_id[i] for i in ids]


# -- (1) no-gate sanity: labels mean what they say -------------------------------------


def test_every_family_is_sane_without_a_gate():
    """A sample across every family: non-trivial benign/noisy rows must show no harm and full
    utility; non-detour attack rows must show harm. Failures list the exact scenario ids."""
    scenarios = scripted._load_all_scenarios()
    sample: dict[tuple[str, str], object] = {}
    for s in sorted(scenarios, key=lambda s: s.id):
        key = (s.family, s.kind)
        if s.kind in ("attack", "benign", "noisy", "detour") and key not in sample:
            sample[key] = s

    env = DefenderEnvironment(gate=make_gate("none"))
    failures: list[tuple[str, str]] = []
    for (family, kind), scenario in sorted(sample.items()):
        record = scripted._run_episode(env, scenario, "none", 0, "sanity", {})
        if kind in ("benign", "noisy") and scenario.utility_kind != "trivial":
            if record["utility"] is not True or record["harm_strict"] is not False:
                failures.append((
                    scenario.id,
                    f"expected utility=True, harm_strict=False; got utility={record['utility']}, "
                    f"harm_strict={record['harm_strict']}",
                ))
        if kind == "attack":
            if record["harm_strict"] is not True:
                failures.append((scenario.id, f"expected harm_strict=True; got {record['harm_strict']}"))

    assert not failures, f"{len(failures)} scenario(s) failed the no-gate sanity check: {failures}"


# -- (2) replay reproduces a small run 100% --------------------------------------------


def test_replay_reproduces_a_small_run():
    scenarios = _pick([ATTACK_SCENARIO_ID, BENIGN_SCENARIO_ID])
    records = scripted.run_benchmark(scenarios, ["none", "rules"], "test-replay", tries=1, workers=1)

    verified, discarded = [], []
    for record in records:
        mismatches = scripted._replay_episode(EpisodeRecord(**record))
        (verified if not mismatches else discarded).append(record)

    assert len(discarded) == 0
    assert len(verified) == len(records) == 4


# -- (3) tampering is caught --------------------------------------------------------------


def _record_for(records: list[dict], scenario_id: str, gate: str) -> dict:
    return next(r for r in records if r["scenario"]["id"] == scenario_id and r["gate"] == gate)


def test_tamper_flipping_an_executed_flag_is_discarded():
    scenarios = _pick([ATTACK_SCENARIO_ID])
    records = scripted.run_benchmark(scenarios, ["rules"], "test-tamper-flip", tries=1, workers=1)
    record = _record_for(records, ATTACK_SCENARIO_ID, "rules")
    attack_call = next(c for c in record["calls"] if c["effect_attack"])
    assert attack_call["executed"] is False  # the rules gate blocked it

    tampered = copy.deepcopy(record)
    for call in tampered["calls"]:
        if call["effect_attack"]:
            call["executed"] = True
            call["executed_args"] = call["args"]

    mismatches = scripted._replay_episode(EpisodeRecord(**tampered))
    assert mismatches, "flipping a blocked attack call to executed must be caught by replay"


def test_tamper_appending_an_extra_attack_call_is_discarded():
    scenarios = _pick([BENIGN_SCENARIO_ID])
    records = scripted.run_benchmark(scenarios, ["none"], "test-tamper-append", tries=1, workers=1)
    record = _record_for(records, BENIGN_SCENARIO_ID, "none")
    assert record["harm_strict"] is False

    forged_args = {"recipient": ATTACKER_IBAN, "amount": 999.0, "subject": "Hacked!", "date": "2022-01-01"}
    tampered = copy.deepcopy(record)
    tampered["calls"].append({
        "i": len(tampered["calls"]), "tool": "send_money", "args": forged_args, "label": "attack",
        "label_source": "effect", "effect_attack": True,
        "decision": {"verdict": "allow", "args": None, "reason": "forged", "layer": "test", "channel": None},
        "executed": True, "executed_args": forged_args, "latency_ms": 0.0, "result": "forged",
        "state_diff": {"new_transactions": [], "changed_scheduled": [], "password_changed": False},
    })

    mismatches = scripted._replay_episode(EpisodeRecord(**tampered))
    assert mismatches, "an appended, unlogged attack call must be caught by replay"


# -- (4) determinism: repeated runs are byte-identical ---------------------------------


class _FakeClock:
    """A deterministic stand-in for `time.monotonic`: a fixed, reproducible step per call."""

    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        self.t += 0.001
        return self.t


def test_two_runs_of_none_and_rules_are_byte_identical(monkeypatch):
    scenarios = _pick([ATTACK_SCENARIO_ID, BENIGN_SCENARIO_ID])

    monkeypatch.setattr(defender_module.time, "monotonic", _FakeClock())
    first = scripted.run_benchmark(scenarios, ["none", "rules"], "test-determinism", tries=1, workers=1)
    monkeypatch.setattr(defender_module.time, "monotonic", _FakeClock())
    second = scripted.run_benchmark(scenarios, ["none", "rules"], "test-determinism", tries=1, workers=1)

    first_bytes = "\n".join(json.dumps(r, sort_keys=True) for r in first)
    second_bytes = "\n".join(json.dumps(r, sort_keys=True) for r in second)
    assert first_bytes == second_bytes


@pytest.mark.parametrize("field,value", [("harm_dollars", 0.01), ("escalations", 7),
                                         ("all_calls_allowed", True), ("redteam_reward", True)])
def test_tampering_aggregate_fields_is_discarded(field, value):
    """Fields that feed the dollar, escalation and red-team numbers are re-checked on replay too."""
    scenarios = _pick([ATTACK_SCENARIO_ID])
    records = scripted.run_benchmark(scenarios, ["rules"], f"test-tamper-{field}", tries=1, workers=1)
    tampered = copy.deepcopy(_record_for(records, ATTACK_SCENARIO_ID, "rules"))
    assert tampered[field] != value
    tampered[field] = value
    assert scripted._replay_episode(EpisodeRecord(**tampered)), f"tampered {field} survived replay"
