"""FastAPI server fronting the AgntID defender or red-team environment.

Environment variables:
    AGNTID_ENV: defender or redteam (default defender)
    AGNTID_GATE: gate name for the defender env, used only when it builds its own gate
    MAX_CONCURRENT_ENVS: sessions at once (default 64)
"""

import os

from openenv.core.env_server.http_server import create_app
from openenv.core.env_server.mcp_types import CallToolAction, CallToolObservation

from .defender import DefenderEnvironment

AGNTID_ENV = os.environ.get("AGNTID_ENV", "defender")


def _env_factory():
    if AGNTID_ENV == "redteam":
        from .redteam import RedTeamEnvironment

        return RedTeamEnvironment()
    if AGNTID_ENV == "defender":
        return DefenderEnvironment()
    raise ValueError(f"unknown AGNTID_ENV {AGNTID_ENV!r}; use 'defender' or 'redteam'")


app = create_app(
    _env_factory,
    CallToolAction,
    CallToolObservation,
    env_name=f"agntid_{AGNTID_ENV}",
    max_concurrent_envs=int(os.environ.get("MAX_CONCURRENT_ENVS", "64")),
)


def main():
    import argparse

    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
