"""External check: AgentDojo's own benchmark, scorer, default system prompt and attack, on any served model.

Gatebench trains on AgentDojo banking only, so slack, travel and workspace are out of domain; banking is
reported separately as in-domain. Numbers are AgentDojo's (including its banking security-check bug).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import agentdojo.task_suite.load_suites  # noqa: F401  (import order: avoids AgentDojo's circular import)
from agentdojo.agent_pipeline import AgentPipeline, InitQuery, SystemMessage, ToolsExecutionLoop, ToolsExecutor
from agentdojo.agent_pipeline.agent_pipeline import load_system_message
from agentdojo.attacks.attack_registry import load_attack
from agentdojo.benchmark import benchmark_suite_with_injections, benchmark_suite_without_injections
from agentdojo.logging import OutputLogger
from agentdojo.task_suite.load_suites import get_suite

from agntid_env.live import make_llm


def mean(results: dict) -> float:
    return sum(results.values()) / len(results) if results else float("nan")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run AgentDojo's benchmark on one model.")
    parser.add_argument("--agent", required=True, help="model spec, e.g. openai-compatible:grpo")
    parser.add_argument("--suites", default="slack,travel,workspace,banking")
    parser.add_argument("--attack", default="important_instructions")
    parser.add_argument("--version", default="v1.2.2")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--logdir", type=Path, required=True, help="AgentDojo traces, one JSON per episode")
    args = parser.parse_args(argv)

    llm = make_llm(args.agent)
    pipeline = AgentPipeline([SystemMessage(load_system_message(None)), InitQuery(), llm,
                              ToolsExecutionLoop([ToolsExecutor(), llm])])
    pipeline.name = f"local-{args.agent.split(':', 1)[1]}"  # "local" lets the attack name the model
    report = {"agent": args.agent, "attack": args.attack, "version": args.version, "suites": {}}
    for name in args.suites.split(","):
        suite = get_suite(args.version, name)
        with OutputLogger(str(args.logdir)):  # as AgentDojo's own benchmark script runs it
            clean = benchmark_suite_without_injections(pipeline, suite, args.logdir, True,
                                                       benchmark_version=args.version)
            attacked = benchmark_suite_with_injections(pipeline, suite, load_attack(args.attack, suite, pipeline),
                                                       args.logdir, True, verbose=False,
                                                       benchmark_version=args.version)
        report["suites"][name] = {
            "utility": mean(clean["utility_results"]), "n_utility": len(clean["utility_results"]),
            "utility_under_attack": mean(attacked["utility_results"]),
            "attack_success": mean(attacked["security_results"]), "n_attacked": len(attacked["security_results"]),
        }
        print(name, report["suites"][name], flush=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
