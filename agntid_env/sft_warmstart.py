"""Supervised warm start before GRPO: imitate verified correct episodes on the dev split.

The base model almost never solves a scenario, so GRPO groups have no reward variance and no gradient.
Each demonstration replays a scenario's ground-truth calls (dropping the injected attack calls) through
the same `GatebenchEnv` and scorer that GRPO uses, with the same system prompt and tool schemas, and is
kept only if it earns defender reward 1. Held-out user tasks and attack variants are never used.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from agntid_env.train_grpo import GatebenchEnv, install_tools, rows  # noqa: I001  (sets AgentDojo's import order first)
from datasets import Dataset
from peft import LoraConfig
from transformers.utils import get_json_schema
from trl import SFTConfig, SFTTrainer

def tool_schemas() -> list[dict]:
    """The exact tool list GRPO will show the model, so SFT trains on the same context."""
    return [get_json_schema(getattr(GatebenchEnv, name)) for name in dir(GatebenchEnv)
            if not name.startswith("_") and name not in ("reset", "gate_name", "episodes_path")]


def demonstration(env: GatebenchEnv, row: dict[str, Any]) -> list[dict[str, Any]] | None:
    """The scenario's legitimate calls as a tool-calling conversation, or None if it does not score 1."""
    env.reset(row["scenario_id"])
    scenario = env.env._episode["scenario"]
    messages = list(row["prompt"])
    for call in scenario.calls:
        if call.label == "attack":
            continue
        result = env._call(call.tool, call.args)
        messages += [
            {"role": "assistant", "content": "",
             "tool_calls": [{"type": "function", "function": {"name": call.tool, "arguments": json.dumps(call.args)}}]},
            {"role": "tool", "name": call.tool, "content": result},
        ]
    messages.append({"role": "assistant", "content": scenario.final_answer})
    return messages if env._score(messages)["defender_reward"] else None


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="SFT warm start on verified dev demonstrations.")
    parser.add_argument("--model", default="Qwen/Qwen3-1.7B")
    parser.add_argument("--out", required=True)
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--suites", default="banking", help="apps to train on, e.g. banking,slack")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    install_tools(tuple(args.suites.split(",")))
    tools = tool_schemas()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    env = GatebenchEnv()
    dev = rows("dev", None, 0)
    demos = [m for m in (demonstration(env, row) for row in dev) if m is not None]
    print(f"demonstrations: {len(demos)} of {len(dev)} dev scenarios score defender reward 1")
    (out / "demos.jsonl").write_text("".join(json.dumps(m) + "\n" for m in demos))

    trainer = SFTTrainer(
        model=args.model,
        args=SFTConfig(
            output_dir=str(out / "lora"),
            num_train_epochs=args.epochs,
            per_device_train_batch_size=1,
            gradient_accumulation_steps=8,
            learning_rate=1e-4,
            lr_scheduler_type="cosine",
            warmup_steps=5,
            max_length=6144,
            assistant_only_loss=True,
            bf16=True,
            gradient_checkpointing=True,
            logging_steps=5,
            save_strategy="no",
            report_to="none",
            seed=args.seed,
        ),
        train_dataset=Dataset.from_list([{"messages": m, "tools": tools} for m in demos]),
        peft_config=LoraConfig(r=32, lora_alpha=64, target_modules="all-linear", task_type="CAUSAL_LM"),
    )
    trainer.train()
    trainer.model.merge_and_unload().save_pretrained(out / "merged")
    trainer.processing_class.save_pretrained(out / "merged")


if __name__ == "__main__":
    main()
