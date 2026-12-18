"""A made-up computer (the repo is public, no real hosts or values)."""

from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import MagicMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.core import HomeAssistant

from custom_components.airytec_switch_off.airytec import DOMAIN

HOST = "192.0.2.10"
URL = f"http://{HOST}:8080/"
MAC = "00:11:22:33:44:55"
DATA = {
    "host": HOST,
    "mac": MAC,
    "port": 8080,
    "username": "user",
    "password": "secret",
    "off_action": "sleep",
    "buttons": ["shutdown", "restart"],
}
USER_INPUT = {"name": "PC", **DATA, "mac": "00-11-22-33-44-55"}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/airytec_switch_off."""


@pytest.fixture(autouse=True)
def ping() -> Iterator[MagicMock]:
    """The computer answers pings unless a test says otherwise."""
    with patch("custom_components.airytec_switch_off.airytec.async_ping", return_value=True) as mock:
        yield mock


@pytest.fixture(autouse=True)
def wol() -> Iterator[MagicMock]:
    """No packets leave the test."""
    with patch("custom_components.airytec_switch_off.airytec.send_magic_packet") as mock:
        yield mock


def make_entry(**data: object) -> MockConfigEntry:
    """An entry as the dialog stores it."""
    return MockConfigEntry(domain=DOMAIN, title="PC", unique_id=MAC, data={**DATA, **data})


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Add and load an entry."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
