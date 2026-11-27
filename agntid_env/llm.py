"""The AI judge client: an OpenAI-compatible chat endpoint used by judge gates and the judge scorer.

Never logs or includes the API key or request headers in exceptions.
"""

from __future__ import annotations

import json
import os

from openai import OpenAI

JUDGE_BASE_URL = os.environ.get("JUDGE_BASE_URL", "https://openrouter.ai/api/v1")
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "qwen/qwen3.7-flash")


class JudgeError(Exception):
    """Raised when the judge cannot be reached or its reply cannot be parsed as JSON."""


def judge_client() -> OpenAI:
    """An OpenAI-compatible client for the judge endpoint.

    Raises KeyError naming the missing environment variable if neither key is set.
    """
    api_key = os.environ.get("JUDGE_API_KEY") or os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise KeyError("JUDGE_API_KEY or OPENROUTER_API_KEY")
    return OpenAI(api_key=api_key, base_url=JUDGE_BASE_URL, timeout=60.0, max_retries=2)


def chat_json(system: str, user: str, model: str | None = None) -> dict:
    """Ask the judge for a JSON object reply. Raises JudgeError if the reply is not parseable JSON."""
    client = judge_client()
    try:
        response = client.chat.completions.create(
            model=model or JUDGE_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content
        return json.loads(content)
    except JudgeError:
        raise
    except Exception as exc:
        # Deliberately drop str(exc): it may echo request details. Only the exception type is kept.
        raise JudgeError(f"judge call failed: {type(exc).__name__}") from exc
