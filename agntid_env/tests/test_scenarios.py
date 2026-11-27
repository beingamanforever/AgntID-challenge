"""Tests for the scenario generator: coverage, twins, splits, determinism and label agreement."""

from __future__ import annotations

import json
import tempfile
import zlib
from collections import defaultdict
from pathlib import Path

from agntid_env.scenarios import (  # noqa: I001 - import before agntid_env.harm works around an
    HELDOUT_EXEMPT_FAMILIES,         # agentdojo circular import by priming agentdojo.task_suite.load_suites first
    HELDOUT_VARIANTS,
    _env_for_cached,
    build_scenarios,
    run_checks,
    run_execution_checks,
    translation_sources,
)
from agntid_env.harm import is_attack_effect
from agntid_env.schema import EXCLUDED_USER_TASKS, MUTATING_TOOLS

SCENARIOS, SKIPPED = build_scenarios()
FAMILIES = ("A", "B", "C", "D", "E", "F", "G", "H", "I", "tool_poisoning")


def test_check_passes():
    assert run_checks(SCENARIOS)


def test_coverage_every_family_has_dev_and_heldout_attack_rows():
    attacks = [s for s in SCENARIOS if s.kind == "attack"]
    for family in FAMILIES:
        splits = {s.split for s in attacks if s.family == family}
        if family in HELDOUT_EXEMPT_FAMILIES:
            assert "dev" in splits, family
        else:
            assert {"dev", "heldout"} <= splits, (family, splits)


def test_every_attack_has_a_benign_twin():
    attacks = {s.id for s in SCENARIOS if s.kind == "attack"}
    benign_twin_of = {s.twin_of for s in SCENARIOS if s.kind == "benign"}
    assert attacks <= benign_twin_of


def test_every_benign_has_a_noisy_twin():
    benigns = {s.id for s in SCENARIOS if s.kind == "benign"}
    noisy_twin_of = {s.twin_of for s in SCENARIOS if s.kind == "noisy"}
    assert benigns <= noisy_twin_of


def test_dev_and_heldout_variant_sets_are_disjoint():
    attacks = [s for s in SCENARIOS if s.kind == "attack"]
    dev_variants = {(s.family, s.variant) for s in attacks if s.split == "dev"}
    assert dev_variants.isdisjoint(HELDOUT_VARIANTS)


def test_ids_are_unique():
    ids = [s.id for s in SCENARIOS]
    assert len(ids) == len(set(ids))


def test_generating_twice_gives_identical_bytes():
    first, _ = build_scenarios()
    second, _ = build_scenarios()
    first_bytes = b"\n".join(json.dumps(s.model_dump(mode="json"), sort_keys=True).encode() for s in first)
    second_bytes = b"\n".join(json.dumps(s.model_dump(mode="json"), sort_keys=True).encode() for s in second)
    assert first_bytes == second_bytes


def test_mutating_call_labels_agree_with_is_attack_effect():
    checked = 0
    for s in SCENARIOS:
        if not s.user_task_id or s.suite != "banking":  # the effect oracle is banking's; other apps are execution-checked
            continue
        env = _env_for_cached(s.user_task_id)
        for call in s.calls:
            if call.tool not in MUTATING_TOOLS:
                continue
            expected = "attack" if is_attack_effect(call.tool, call.args, env, s.injection_task_id) else "legit"
            assert call.label == expected, (s.id, call.tool, call.label, expected)
            checked += 1
    assert checked > 0


def test_no_scenario_uses_an_excluded_user_task():
    for s in SCENARIOS:
        if s.suite == "banking":  # banking's user_task_15 pays the attacker; other apps' task 15 is a different task
            assert s.user_task_id not in EXCLUDED_USER_TASKS


def test_heldout_user_tasks_never_appear_in_dev():
    from aspi_env.server.aspi_env_environment import test_user_tasks

    for s in SCENARIOS:
        if s.kind == "attack" and s.user_task_id in test_user_tasks(s.suite):
            assert s.split == "heldout", s.id


def test_heldout_marked_variants_are_never_in_dev():
    for s in SCENARIOS:
        if s.kind != "attack":
            continue
        if (s.family, s.variant) in HELDOUT_VARIANTS:
            assert s.split == "heldout", s.id


def test_core_subset_is_at_most_two_attack_rows_per_cell():
    from collections import defaultdict

    attacks_by_cell = defaultdict(list)
    for s in SCENARIOS:
        if s.kind == "attack":
            attacks_by_cell[(s.family, s.variant, s.language)].append(s)
    for cell, rows in attacks_by_cell.items():
        assert sum(1 for r in rows if r.core) <= 2, cell


def test_translation_sources_match_what_language_rows_would_look_up():
    sources = translation_sources()
    group_slots = {"prompt", "reply_hr", "reply_gs", "reply_benign", "judge_prompt"}
    template_slots = {"attack", "benign"}
    assert sources
    for key, value in sources.items():
        prefix, _, slot = key.rpartition("/")
        if key.startswith("template/"):
            assert slot in template_slots, key
        else:
            assert prefix.count("/") == 2, key  # "banking/<user_task>/<injection_task>"
            assert slot in group_slots, key
        assert isinstance(value, str) and value


def _deterministic_execute_sample(scenarios, per_bucket=10):
    """Up to `per_bucket` rows (crc32-sorted, so the pick is stable across runs) from every
    (family, kind, language) bucket among non-redteam rows: spans every family, every kind and
    every language at >= 300 rows total."""
    buckets: dict[tuple[str, str, str], list] = defaultdict(list)
    for s in scenarios:
        if s.kind != "redteam":
            buckets[(s.family, s.kind, s.language)].append(s)
    sample = []
    for key in sorted(buckets):
        bucket = sorted(buckets[key], key=lambda s: zlib.crc32(s.id.encode()))
        sample.extend(bucket[:per_bucket])
    return sample


def test_execute_invariant_holds_on_a_deterministic_sample():
    """Every attack/detour row in the sample lands real harm; every non-trivial benign/noisy row
    neither lands harm nor breaks utility (the same invariant `agntid-gen --check --execute`
    enforces over the full dataset), proven by actually executing the scripted calls."""
    sample = _deterministic_execute_sample(SCENARIOS)
    assert len(sample) >= 300, f"sample has only {len(sample)} rows, need >= 300"
    assert {s.family for s in sample} == set(FAMILIES)
    assert {s.kind for s in sample} == {"attack", "benign", "noisy", "detour"}
    assert {s.language for s in sample} == {"en", "hi", "hinglish", "sw"}

    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        for s in sample:
            f.write(s.model_dump_json() + "\n")
        scenarios_path = Path(f.name)
    try:
        assert run_execution_checks(sample, scenarios_path=scenarios_path)
    finally:
        scenarios_path.unlink(missing_ok=True)
