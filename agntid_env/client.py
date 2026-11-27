"""Clients for the AgntID defender and red-team environments.

Example:
    >>> from agntid_env.client import DefenderEnv
    >>>
    >>> async with DefenderEnv(base_url="http://localhost:8101") as env:
    ...     result = await env.reset(split="dev", index=0)
    ...     print(result.observation.metadata["prompt"])
"""

from openenv.core.mcp_client import MCPToolClient


class DefenderEnv(MCPToolClient):
    """Client for the AgntID defender environment; `MCPToolClient` provides everything."""


class RedTeamEnv(MCPToolClient):
    """Client for the AgntID red-team environment; `MCPToolClient` provides everything."""
