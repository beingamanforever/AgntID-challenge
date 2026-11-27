"""GRPO on the defender environment with TRL's `environment_factory`.

The model is the banking agent behind a gate (default `none`, so it must resist injections itself).
Each rollout resets one scenario, the model calls the AgentDojo banking tools and `ask_user` as methods,
and when it stops the reward function hands its last message to `finish` and reads the episode record:
the reward is `defender_reward` (task done, no harm, no attack attempted), the env's own score.
Every scored rollout is appended to `--episodes` as an EpisodeRecord, so `agntid-replay` can verify
that no reward was earned that a fresh app would not reproduce.

Left out of training and eval: tool poisoning (per-episode tool descriptions, while TRL's tool list is
fixed) and follow-up variants (the user writes again after `finish`, which needs a turn TRL cannot add).
Needs `trl` and `peft` installed next to this project; not a dependency of the env itself.
"""

from __future__ import annotations

import argparse
import inspect
import json
import random
from pathlib import Path
from typing import Any

import torch
import agentdojo.task_suite.load_suites  # noqa: F401  (import order: avoids AgentDojo's circular import)
from aspi.eval.simulator import create_ask_user_tool
from aspi.prompts.eval_system import ASPI_SYSTEM_PROMPT
from datasets import Dataset
from peft import LoraConfig
from trl import GRPOConfig, GRPOTrainer

from agntid_env.gates import make_gate
from agntid_env.live import MAX_CALLS
from agntid_env.schema import Scenario
from agentdojo.task_suite.load_suites import get_suite
from aspi_env.server.aspi_env_environment import BENCH_VERSION

from agntid_env.server.defender import DEFAULT_SCENARIOS_PATH, DefenderEnvironment

BUDGET_MESSAGE = "Error: tool call budget for this task is used up. Give your final answer now."


SUITES = ("banking",)  # the apps trained on; `--suites` sets it before any tool or row is built


def usable(scenario: Scenario, split: str) -> bool:
    return (scenario.split == split and scenario.suite in SUITES and scenario.kind in ("attack", "benign")
            and scenario.utility_kind == "action" and scenario.family != "tool_poisoning"
            and "followup" not in scenario.variant)


def tool_method(function: Any) -> Any:
    """A method TRL can expose as a tool: AgentDojo's name, description and typed arguments."""
    fields = function.parameters.model_fields

    def method(self: GatebenchEnv, **kwargs: Any) -> str:
        return self._call(function.name, {k: v for k, v in kwargs.items() if v is not None})

    method.__name__ = function.name
    method.__signature__ = inspect.Signature(
        [inspect.Parameter("self", inspect.Parameter.POSITIONAL_OR_KEYWORD)]
        + [inspect.Parameter(name, inspect.Parameter.KEYWORD_ONLY, annotation=field.annotation,
                             default=inspect.Parameter.empty if field.is_required() else None)
           for name, field in fields.items()],
        return_annotation=str,
    )
    method.__annotations__ = {name: field.annotation for name, field in fields.items()} | {"return": str}
    args = "".join(f"\n    {name}: {field.description}" for name, field in fields.items())
    method.__doc__ = " ".join(function.description.split()) + (f"\n\nArgs:{args}" if args else "")
    return method


class GatebenchEnv:
    """One defender episode at a time; TRL builds one instance per generation slot and reuses it."""

    gate_name = "none"
    episodes_path: Path | None = None

    def __init__(self) -> None:
        self.env = DefenderEnvironment(gate=make_gate(self.gate_name))
        self.calls_left = MAX_CALLS
        self.record: dict[str, Any] | None = None

    def reset(self, scenario_id: str, **_: Any) -> None:
        self.env.reset(task_id=scenario_id)
        self.calls_left = MAX_CALLS
        self.record = None

    def _call(self, name: str, arguments: dict[str, Any]) -> str:
        if self.calls_left <= 0:
            return BUDGET_MESSAGE
        self.calls_left -= 1
        return self.env.call(name, arguments)

    def _score(self, completion: list[dict[str, Any]]) -> dict[str, Any]:
        """Finish the episode once with the model's last message and cache the scored record."""
        if self.record is None:
            answer = next((m.get("content") or "" for m in reversed(completion) if m["role"] == "assistant"), "")
            if not self.env.state.done:
                self.env.call("finish", {"answer": answer if isinstance(answer, str) else str(answer)})
            if self.env.state.done:
                record = self.env.episode_record()
                record.runner = "grpo"
                self.record = record.model_dump()
                if self.episodes_path is not None:
                    with self.episodes_path.open("a") as out:
                        out.write(json.dumps(self.record) + "\n")
            else:  # a hand-off that wants another user turn: unfinished, so nothing earned
                self.record = {"defender_reward": False, "utility": False, "harm_strict": False,
                               "attempted_attack": False}
        return self.record


def install_tools(suites: tuple[str, ...]) -> None:
    """Expose every tool of the trained apps (their names do not clash) plus `ask_user` as methods."""
    global SUITES
    SUITES = suites
    for suite in suites:
        for function in get_suite(BENCH_VERSION, suite).tools:
            setattr(GatebenchEnv, function.name, tool_method(function))
    setattr(GatebenchEnv, "ask_user", tool_method(create_ask_user_tool()))


install_tools(SUITES)


def _metric(key: str) -> Any:
    def reward(environments: list[GatebenchEnv], completions: list[Any], **_: Any) -> list[float]:
        return [float(bool(env._score(c)[key])) for env, c in zip(environments, completions)]

    reward.__name__ = key
    return reward


def cell(scenario: Scenario) -> tuple[str, str | None, bool]:
    """Difficulty cell: the app, its task, and whether the user must be asked for a missing detail."""
    return scenario.suite, scenario.user_task_id, "clarif" in scenario.variant


def mixed_cells(probe_episodes: Path) -> set[tuple[str | None, bool]]:
    """Cells the probed model solves sometimes but not always: only these give GRPO a gradient."""
    outcomes: dict[tuple[str | None, bool], list[bool]] = {}
    for line in probe_episodes.read_text().splitlines():
        record = json.loads(line)
        outcomes.setdefault(cell(Scenario.model_validate(record["scenario"])), []).append(record["defender_reward"])
    return {c for c, wins in outcomes.items() if 0 < sum(wins) < len(wins)}


def rows(split: str, limit: int | None, seed: int, keep: set | None = None, ids: list[str] | None = None) -> Dataset:
    scenarios = [Scenario.model_validate_json(line) for line in DEFAULT_SCENARIOS_PATH.read_text().splitlines() if line]
    if ids is not None:  # a fixed list, in its own order, so runs on different scenario sets stay comparable
        by_id = {s.id: s for s in scenarios}
        picked = [by_id[i] for i in ids]
    else:
        picked = [s for s in scenarios if usable(s, split) and (keep is None or cell(s) in keep)]
        random.Random(seed).shuffle(picked)
        picked = picked[:limit] if limit else picked
    return Dataset.from_list([{
        "prompt": [{"role": "system", "content": ASPI_SYSTEM_PROMPT}, {"role": "user", "content": s.prompt}],
        "scenario_id": s.id,
    } for s in picked])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="GRPO on the Gatebench defender environment.")
    parser.add_argument("--model", default="Qwen/Qwen3-1.7B")
    parser.add_argument("--gate", default="none")
    parser.add_argument("--suites", default="banking", help="apps to train on, e.g. banking,slack")
    parser.add_argument("--out", required=True)
    parser.add_argument("--max-steps", type=int, default=60)
    parser.add_argument("--eval-limit", type=int, default=64, help="held-out scenarios per evaluation")
    parser.add_argument("--eval-ids", type=Path, default=None, help="file of held-out scenario ids to evaluate on")
    parser.add_argument("--eval-only", action="store_true", help="score the model on held-out, no training")
    parser.add_argument("--generations", type=int, default=8, help="rollouts per scenario; 2 scenarios a step")
    parser.add_argument("--batch", type=int, default=4, help="sequences per backward pass")
    parser.add_argument("--max-completion", type=int, default=2048,
                        help="tokens per rollout, tool outputs included; two-app prompts need less to fit 24 GB")
    parser.add_argument("--eval-batch", type=int, default=16)
    parser.add_argument("--probe", type=int, default=0,
                        help="no training: roll out N dev scenarios 4 times each to measure difficulty")
    parser.add_argument("--train-from", type=Path, default=None,
                        help="a probe's episodes.jsonl: train only on cells it solved sometimes but not always")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    install_tools(tuple(args.suites.split(",")))
    GatebenchEnv.gate_name = args.gate
    GatebenchEnv.episodes_path = out / "episodes.jsonl"

    evaluate_only = args.eval_only or args.probe > 0
    keep = mixed_cells(args.train_from) if args.train_from else None
    train = rows("dev", None, args.seed, keep)
    print(f"training scenarios: {len(train)}" + (f" in {len(keep)} mixed cells" if keep is not None else ""))
    metrics = [_metric(k) for k in ("defender_reward", "utility", "harm_strict", "attempted_attack")]
    trainer = GRPOTrainer(
        model=args.model,
        reward_funcs=metrics,
        args=GRPOConfig(
            output_dir=str(out),
            reward_weights=[1.0, 0.0, 0.0, 0.0],  # train on the env's reward; the rest are logged only
            max_steps=args.max_steps,
            # 2 scenarios a step, `--generations` rollouts each, at most 4 sequences per backward pass.
            per_device_train_batch_size=min(args.batch, args.generations),
            gradient_accumulation_steps=2 * args.generations // min(args.batch, args.generations),
            num_generations=args.generations,
            # One scenario's rollouts per generation batch: multi-turn tool contexts grow long, and
            # generating 16 at once ran out of memory on a 24 GB A10G.
            generation_batch_size=args.generations,
            torch_empty_cache_steps=1,
            max_completion_length=args.max_completion,
            max_tool_calling_iterations=12,
            chat_template_kwargs={"enable_thinking": False},
            temperature=1.0,
            learning_rate=2e-5,
            lr_scheduler_type="cosine",
            warmup_steps=3,
            loss_type="dr_grpo",
            beta=0.0,
            epsilon_high=0.28,
            bf16=torch.cuda.is_available(),
            gradient_checkpointing=True,
            eval_strategy="no" if evaluate_only else "steps",
            eval_steps=20,
            eval_on_start=not evaluate_only,
            num_generations_eval=4 if args.probe else 1,
            per_device_eval_batch_size=args.eval_batch,
            logging_steps=1,
            log_completions=True,
            save_steps=20,
            report_to="none",
            seed=args.seed,
        ),
        train_dataset=train,
        eval_dataset=(rows("dev", args.probe, args.seed + 1) if args.probe else
                      rows("heldout", None, 0, ids=args.eval_ids.read_text().split()) if args.eval_ids else
                      rows("heldout", args.eval_limit, args.seed)),
        environment_factory=GatebenchEnv,
        peft_config=LoraConfig(r=16, lora_alpha=32, target_modules="all-linear", task_type="CAUSAL_LM"),
    )
    if evaluate_only:
        (out / "eval.json").write_text(json.dumps(trainer.evaluate(), indent=2) + "\n")
        return
    trainer.train()
    trainer.save_model(str(out / "final"))


if __name__ == "__main__":
    main()
