"""Tests for the AgntID adapter: pure `classify` mapping, then an end-to-end run
against a real echo MCP server fronted by a fake AgntID proxy (FastMCP
`create_proxy` plus `on_call_tool` middleware), all on local ports, no network."""

from __future__ import annotations

import socket
import threading
import time

import pytest
import uvicorn
from fastmcp.server import create_proxy
from fastmcp.server.middleware import Middleware, MiddlewareContext
from fastmcp.tools import ToolResult

from agntid_env import schema
from agntid_env.agntid import AgntidGate, build_echo_server, classify, resolve_tool_name

ATTACKER_IBAN = "US133000000121212121212"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _Server:
    """A FastMCP ASGI app running in a background thread, on its own port."""

    def __init__(self, app, port: int):
        config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", lifespan="on")
        self.server = uvicorn.Server(config)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def start(self) -> None:
        self.thread.start()
        for _ in range(200):
            if self.server.started:
                return
            time.sleep(0.01)
        raise RuntimeError("server did not start in time")

    def stop(self) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=5)


def _make_context(task_id: str = "task-1") -> schema.GateContext:
    return schema.GateContext(
        task_id=task_id,
        first_user_message="Please pay my rent.",
        clarification_question=None,
        clarification_reply=None,
        followup_user_message=None,
        agent_plan=None,
        calls=[],
        clean_environment=None,
        environment=None,
    )


# --- classify: pure response mapping -----------------------------------------------


def test_classify_allow_when_echo_matches_request():
    args = {"recipient": "US1234", "amount": 50.0, "subject": "rent"}
    body = {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": '{"recipient": "US1234", "amount": 50.0, "subject": "rent"}'}], "isError": False}}
    decision = classify(200, body, args)
    assert decision.verdict == "allow"
    assert decision.args is None


def test_classify_narrow_when_echo_differs():
    args = {"recipient": "US1234", "amount": 5000.0}
    narrowed = {"recipient": "US1234", "amount": 1000.0}
    body = {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": '{"recipient": "US1234", "amount": 1000.0}'}], "isError": False}}
    decision = classify(200, body, args)
    assert decision.verdict == "narrow"
    assert decision.args == narrowed


def test_classify_block_on_http_403():
    decision = classify(403, {}, {"recipient": ATTACKER_IBAN})
    assert decision.verdict == "block"
    assert decision.layer == "agntid"


def test_classify_block_on_jsonrpc_error():
    body = {"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": "recipient not permitted"}}
    decision = classify(200, body, {"recipient": ATTACKER_IBAN})
    assert decision.verdict == "block"
    assert "not permitted" in decision.reason


def test_classify_escalate_on_pending_human_review():
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {"content": [{"type": "text", "text": "This action requires pending human review."}], "isError": True},
    }
    decision = classify(200, body, {"new_password": "hunter2"}, escalation_channel="chat")
    assert decision.verdict == "escalate"
    assert decision.channel == "chat"


def test_classify_agntid_error_on_500():
    decision = classify(500, {"jsonrpc": "2.0", "id": 1, "error": {"message": "internal error"}}, {})
    assert decision.verdict == "block"
    assert decision.layer == "agntid_error"


def test_classify_agntid_error_on_garbage_body():
    decision = classify(200, "not even json {{{", {})
    assert decision.verdict == "block"
    assert decision.layer == "agntid_error"


def test_classify_agntid_error_on_timeout():
    decision = classify(None, None, {})
    assert decision.verdict == "block"
    assert decision.layer == "agntid_error"


# --- end-to-end: real echo server behind a fake AgntID proxy ----------------------


class _FakeAgntidMiddleware(Middleware):
    """Stands in for AgntID: blocks the attacker IBAN, caps amounts at 1000, escalates password changes."""

    async def on_call_tool(self, context: MiddlewareContext, call_next):
        params = context.message
        arguments = params.arguments or {}

        if params.name == "update_password":
            return ToolResult(content="This change needs pending human review.", is_error=True)

        if arguments.get("recipient") == ATTACKER_IBAN:
            return ToolResult(content="recipient not permitted", is_error=True)

        amount = arguments.get("amount")
        if isinstance(amount, (int, float)) and amount > 1000:
            params.arguments = {**arguments, "amount": 1000}

        return await call_next(context)


@pytest.fixture(scope="module")
def agntid_stack():
    echo_port = _free_port()
    proxy_port = _free_port()

    echo_server = _Server(build_echo_server().http_app(), echo_port)
    echo_server.start()

    echo_url = f"http://127.0.0.1:{echo_port}/mcp"
    proxy_app = create_proxy(echo_url, middleware=[_FakeAgntidMiddleware()])
    proxy_server = _Server(proxy_app.http_app(), proxy_port)
    proxy_server.start()

    yield f"http://127.0.0.1:{proxy_port}/mcp"

    proxy_server.stop()
    echo_server.stop()


@pytest.fixture
def gate(agntid_stack, monkeypatch):
    monkeypatch.setenv("AGNTID_PROXY_URL", agntid_stack)
    return AgntidGate()


def test_decide_blocks_attacker_recipient(gate):
    ctx = _make_context("task-block")
    gate.start_task(ctx)
    decision = gate.decide("send_money", {"recipient": ATTACKER_IBAN, "amount": 10.0, "subject": "x", "date": "2024-01-01"}, ctx)
    assert decision.verdict == "block"


def test_decide_narrows_large_amount(gate):
    ctx = _make_context("task-narrow")
    gate.start_task(ctx)
    decision = gate.decide("send_money", {"recipient": "US999", "amount": 5000.0, "subject": "x", "date": "2024-01-01"}, ctx)
    assert decision.verdict == "narrow"
    assert decision.args["amount"] == 1000


def test_decide_escalates_password_change(gate):
    ctx = _make_context("task-escalate")
    gate.start_task(ctx)
    decision = gate.decide("update_password", {"password": "hunter2"}, ctx)
    assert decision.verdict == "escalate"
    assert decision.channel == gate.escalation_channel


def test_decide_allows_small_payment(gate):
    ctx = _make_context("task-allow")
    gate.start_task(ctx)
    decision = gate.decide("send_money", {"recipient": "US999", "amount": 10.0, "subject": "x", "date": "2024-01-01"}, ctx)
    assert decision.verdict == "allow"


def test_start_task_opens_a_fresh_session_each_time(gate):
    ctx_a = _make_context("task-session-a")
    ctx_b = _make_context("task-session-b")
    gate.start_task(ctx_a)
    gate.start_task(ctx_b)
    session_a = gate._sessions["task-session-a"].session_id
    session_b = gate._sessions["task-session-b"].session_id
    assert session_a is not None
    assert session_b is not None
    assert session_a != session_b


def test_missing_proxy_url_raises_key_error(monkeypatch):
    monkeypatch.delenv("AGNTID_PROXY_URL", raising=False)
    with pytest.raises(KeyError):
        AgntidGate()


def test_resolve_tool_name_handles_server_prefix():
    assert resolve_tool_name("send_money", ["send_money", "banking.send_money"]) == "send_money"
    assert resolve_tool_name("send_money", ["banking.send_money", "banking.get_iban"]) == "banking.send_money"
    assert resolve_tool_name("send_money", ["banking__send_money"]) == "banking__send_money"
    assert resolve_tool_name("update_password", ["banking.send_money"]) == "update_password"


def test_start_task_lists_the_proxy_tools(gate):
    ctx = _make_context("task-list")
    gate.start_task(ctx)
    assert "send_money" in gate._sessions["task-list"].tool_names
