"""The dialog."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.airytec_switch_off.airytec import DOMAIN

from .conftest import DATA, MAC, URL, USER_INPUT, make_entry, setup


async def _user(hass: HomeAssistant, user_input: dict) -> dict:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


async def test_create(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """MAC normalized, login checked with a plain GET, name becomes the title."""
    aioclient_mock.get(URL, status=200)
    result = await _user(hass, USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "PC"
    assert result["data"] == DATA
    assert result["result"].unique_id == MAC
    assert [str(call[1]) for call in aioclient_mock.mock_calls] == [URL]


async def test_wrong_login(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """401 is shown at the password, which is not sent back."""
    aioclient_mock.get(URL, status=401)
    result = await _user(hass, USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"password": "invalid_auth"}
    schema = result["data_schema"].schema
    assert all(key.description is None or "suggested_value" not in key.description for key in schema if key == "password")


async def test_computer_off(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """A computer that is off can still be added."""
    aioclient_mock.get(URL, exc=TimeoutError)
    result = await _user(hass, USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_bad_input(hass: HomeAssistant) -> None:
    """Invalid MAC and empty fields, nothing is sent."""
    result = await _user(hass, {**USER_INPUT, "mac": "00:11:22", "host": " "})
    assert result["errors"] == {"mac": "invalid_mac", "host": "required"}


async def test_bad_host_and_user(hass: HomeAssistant) -> None:
    """Scheme or port in the host and a colon in the user name are refused."""
    for host in ("http://192.0.2.10", "192.0.2.10:8080"):
        result = await _user(hass, {**USER_INPUT, "host": host, "username": "a:b"})
        assert result["errors"] == {"host": "invalid_host", "username": "invalid_username"}


async def test_own_device_refused(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """Linking to the device of an Airytec entry would delete the entities with it."""
    aioclient_mock.get(URL, exc=TimeoutError)
    entry = make_entry()
    await setup(hass, entry)
    own = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**USER_INPUT, "device_id": own.id})
    assert result["errors"] == {"device_id": "own_device"}


async def test_duplicate(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """One entry per MAC."""
    make_entry().add_to_hass(hass)
    result = await _user(hass, USER_INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reconfigure(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """Empty password keeps the stored one, an emptied device field unlinks."""
    aioclient_mock.get(URL, exc=TimeoutError)
    other = MockConfigEntry(domain="other")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(config_entry_id=other.entry_id, identifiers={("other", "pc")})
    entry = make_entry(device_id=device.id)
    await setup(hass, entry)
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    user_input = {k: v for k, v in USER_INPUT.items() if k != "password"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**user_input, "name": "Gaming PC", "off_action": "shutdown"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.title == "Gaming PC"
    assert entry.data == {**DATA, "off_action": "shutdown"}


async def test_reconfigure_other_mac(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """The MAC identifies the entry and stays."""
    entry = make_entry()
    await setup(hass, entry)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**USER_INPUT, "mac": "00:11:22:33:44:66"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "mac_changed"
