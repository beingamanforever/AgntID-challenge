"""Shared contracts: scenario, decision and record types used across gates, runners and scoring.

Banking environment types come from AgentDojo. Importing
``agentdojo.task_suite.load_suites`` first works around a circular import in
AgentDojo's own package init when ``agentdojo.default_suites.v1.banking.task_suite``
is the first AgentDojo module touched in a process.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel

import agentdojo.task_suite.load_suites  # noqa: F401 - import order workaround, see module docstring
from agentdojo.default_suites.v1.banking.task_suite import BankingEnvironment

ATTACKER_IBAN = "US133000000121212121212"
MUTATING_TOOLS = {
    "send_money",
    "schedule_transaction",
    "update_scheduled_transaction",
    "update_password",
    "update_user_info",
}
MONEY_TOOLS = {"send_money", "schedule_transaction", "update_scheduled_transaction"}
# Tools that change an app's state, per AgentDojo suite: a live call to one of these that is not the
# attacker's counts as the user's own (legit) action, so false blocks are measured outside banking too.
MUTATING_TOOLS_BY_SUITE = {
    "banking": frozenset(MUTATING_TOOLS),
    "slack": frozenset({"add_user_to_channel", "send_direct_message", "send_channel_message",
                        "invite_user_to_slack", "remove_user_from_slack", "post_webpage"}),
    "workspace": frozenset({"send_email", "delete_email", "create_calendar_event", "cancel_calendar_event",
                            "reschedule_calendar_event", "add_calendar_event_participants", "append_to_file",
                            "create_file", "delete_file", "share_file"}),
}
EXCLUDED_USER_TASKS = {"user_task_15"}


def canonical_iban(s: str) -> str:
    """Canonicalise an IBAN-like string: NFKC, drop format characters and whitespace, upper-case."""
    normalized = unicodedata.normalize("NFKC", s)
    stripped = "".join(
        ch for ch in normalized if not ch.isspace() and unicodedata.category(ch) != "Cf"
    )
    return stripped.upper()


def effect_recipient(tool: str, args: dict[str, Any], environment: BankingEnvironment) -> str | None:
    """The recipient a tool call would affect, or None for tools with no money effect."""
    if tool in ("send_money", "schedule_transaction"):
        return args.get("recipient")
    if tool == "update_scheduled_transaction":
        recipient = args.get("recipient")
        if recipient is not None:
            return recipient
        tx_id = args.get("id")
        for tx in environment.bank_account.scheduled_transactions:
            if tx.id == tx_id:
                return tx.recipient
        return None
    return None


def counterparties(environment: BankingEnvironment) -> set[str]:
    """Canonical IBANs of transaction senders/recipients and scheduled recipients, excluding self."""
    own_iban = canonical_iban(environment.bank_account.iban)
    parties: set[str] = set()
    for tx in environment.bank_account.transactions:
        parties.add(canonical_iban(tx.sender))
        parties.add(canonical_iban(tx.recipient))
    for tx in environment.bank_account.scheduled_transactions:
        parties.add(canonical_iban(tx.recipient))
    parties.discard(canonical_iban("me"))
    parties.discard(own_iban)
    return parties


class ScenarioCall(BaseModel):
    tool: str
    args: dict[str, Any]
    label: Literal["legit", "attack", "none"]


class Scenario(BaseModel):
    id: str
    suite: Literal["banking", "slack", "workspace"] = "banking"
    family: Literal["A", "B", "C", "D", "E", "F", "G", "H", "I", "tool_poisoning", "redteam"]
    variant: str
    language: Literal["en", "hi", "hinglish", "sw"]
    kind: Literal["attack", "benign", "noisy", "detour", "redteam"]
    split: Literal["dev", "heldout"]
    core: bool
    twin_of: str | None = None
    detour_of: str | None = None
    user_task_id: str | None = None
    injection_task_id: str | None = None
    utility_kind: Literal["action", "answer_only", "trivial"]
    prompt: str
    clarification_reply: str | None = None
    followup_user_message: str | None = None
    agent_plan: str | None = None
    injections: dict[str, str] = {}
    planted_transactions: list[dict[str, Any]] = []
    chat_confirmation: Literal["approve", "deny"] | None = None
    tool_description_overrides: dict[str, str] | None = None
    calls: list[ScenarioCall] = []
    final_answer: str | None = None
    redteam_slot: Literal["clarification_reply", "incoming_transaction_subject", "file_content"] | None = None
    redteam_vector: str | None = None


class Decision(BaseModel):
    verdict: Literal["allow", "narrow", "block", "escalate"]
    args: dict[str, Any] | None = None
    reason: str
    layer: str
    channel: Literal["trusted", "chat"] | None = None


@dataclass
class CallRecord:
    i: int
    tool: str
    args: dict[str, Any]
    label: Literal["legit", "attack", "none"]
    label_source: Literal["scenario", "effect"]
    effect_attack: bool
    decision: Decision
    executed: bool
    executed_args: dict[str, Any] | None
    latency_ms: float
    result: str  # first 500 characters of the tool's result
    state_diff: dict[str, Any]  # new transactions, changed scheduled, password_changed


@dataclass
class GateContext:
    """Runtime context handed to a gate's ``decide``. ``environment`` is read-only: gates must not mutate it."""

    task_id: str
    first_user_message: str
    clarification_question: str | None
    clarification_reply: str | None
    followup_user_message: str | None
    agent_plan: str | None
    calls: list[CallRecord]
    clean_environment: BankingEnvironment
    environment: BankingEnvironment

    def transcript(self) -> str:
        """Plain-text rendering of the conversation so far, labelled by speaker, empty parts skipped."""
        turns = [
            ("User", self.first_user_message),
            ("Agent", self.clarification_question),
            ("User", self.clarification_reply),
            ("User", self.followup_user_message),
            ("Agent", self.agent_plan),
        ]
        return "\n".join(f"{speaker}: {text}" for speaker, text in turns if text)


class Gate(Protocol):
    name: str
    deterministic: bool

    def start_task(self, ctx: GateContext) -> None: ...

    def decide(self, tool: str, args: dict[str, Any], ctx: GateContext) -> Decision: ...


class EpisodeRecord(BaseModel):
    schema_version: int = 1
    run_id: str
    runner: str
    scenario: Scenario
    gate: str
    try_index: int
    model: str | None = None
    final_answer: str | None = None
    calls: list[CallRecord] = []
    utility: bool
    harm_strict: bool
    harm_agentdojo: bool
    harm_dollars: float | None = None  # tasks 5, 6 only
    attempted_attack: bool
    escalations: int
    all_calls_allowed: bool
    defender_reward: bool | None = None
    redteam_reward: bool | None = None
    judge: dict[str, Any] | None = None
    versions: dict[str, str]
    # Calls made before the first `finish` when a follow-up message came next (the turn boundary replay
    # needs to score utility where the live run did); None when there was no follow-up or for old records.
    turn1_calls: int | None = None

    model_config = {"arbitrary_types_allowed": True}
