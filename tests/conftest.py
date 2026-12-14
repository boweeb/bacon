import os
from collections.abc import Callable
from typing import TYPE_CHECKING

import httpx2
import pytest

from bacon.client import fetch


if TYPE_CHECKING:
    from bacon.domain import BaconQuery


type Handler = Callable[[httpx2.Request], httpx2.Response]


@pytest.fixture(autouse=True)
def _clean_bacon_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the developer's `BACON_*` variables from leaking into tests."""
    for name in [key for key in os.environ if key.startswith("BACON_")]:
        monkeypatch.delenv(name)


@pytest.fixture
def stub_api(monkeypatch: pytest.MonkeyPatch) -> Callable[[Handler], None]:
    """Route the CLI's `fetch` through a mock transport instead of the network."""

    def install(handler: Handler) -> None:
        def mocked_fetch(query: BaconQuery) -> str:
            return fetch(query, transport=httpx2.MockTransport(handler))

        monkeypatch.setattr("bacon.cli.entry.fetch", mocked_fetch)

    return install
