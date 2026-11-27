import os

import pytest

os.environ.setdefault("ASPI_DATA_DIR", "/Users/aman.behera/Desktop/aspi-check/aspi/data")


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "requires_openrouter: needs a live OpenRouter call, skipped without OPENROUTER_API_KEY",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if os.environ.get("OPENROUTER_API_KEY"):
        return
    skip_marker = pytest.mark.skip(reason="OPENROUTER_API_KEY not set")
    for item in items:
        if "requires_openrouter" in item.keywords:
            item.add_marker(skip_marker)
