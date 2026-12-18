"""Switch, buttons, device link."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.entity_component import async_update_entity

from custom_components.airytec_switch_off.airytec import DOMAIN, async_ping, magic_packet

from .conftest import MAC, URL, make_entry, setup


def _own(hass: HomeAssistant, entry_id: str) -> dr.DeviceEntry | None:
    return dr.async_get(hass).async_get_device_by_identifier((DOMAIN, entry_id), entry_id)


async def test_entities(hass: HomeAssistant, ping: MagicMock) -> None:
    """Switch named like the device, the chosen buttons, state by ping."""
    await setup(hass, make_entry())
    assert hass.states.get("switch.pc").state == "on"
    assert hass.states.get("button.pc_shutdown")
    assert hass.states.get("button.pc_restart")
    assert hass.states.get("button.pc_hibernate") is None
    assert hass.states.get("button.pc_sleep") is None
    device = _own(hass, hass.config_entries.async_entries(DOMAIN)[0].entry_id)
    assert device.name == "PC"
    ping.return_value = False
    await async_update_entity(hass, "switch.pc")
    assert hass.states.get("switch.pc").state == "off"


async def test_turn_on(hass: HomeAssistant, wol: MagicMock) -> None:
    """On sends the magic packet to the MAC."""
    await setup(hass, make_entry())
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.pc"}, blocking=True)
    wol.assert_called_once_with(MAC)


@pytest.mark.parametrize(("off_action", "action"), [("sleep", "System.Sleep"), ("shutdown", "System.Shutdown")])
async def test_turn_off(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, off_action: str, action: str) -> None:
    """Off runs the action chosen in the dialog."""
    aioclient_mock.get(URL, params={"action": action}, status=200)
    await setup(hass, make_entry(off_action=off_action))
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.pc"}, blocking=True)
    assert [str(call[1]) for call in aioclient_mock.mock_calls] == [f"{URL}?action={action}"]


async def test_buttons(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """Every button runs its action; an error reaches the caller."""
    aioclient_mock.get(URL, params={"action": "System.Sleep"}, status=200)
    aioclient_mock.get(URL, params={"action": "System.Restart"}, status=200)
    aioclient_mock.get(URL, params={"action": "System.Hibernate"}, status=500)
    await setup(hass, make_entry(off_action="shutdown", buttons=["sleep", "restart", "hibernate"]))
    await hass.services.async_call("button", "press", {"entity_id": "button.pc_sleep"}, blocking=True)
    await hass.services.async_call("button", "press", {"entity_id": "button.pc_restart"}, blocking=True)
    assert [str(call[1]) for call in aioclient_mock.mock_calls] == [f"{URL}?action=System.Sleep", f"{URL}?action=System.Restart"]
    with pytest.raises(HomeAssistantError, match="HTTP 500"):
        await hass.services.async_call("button", "press", {"entity_id": "button.pc_hibernate"}, blocking=True)


async def test_unreachable(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """No answer is an error, not a silent success."""
    aioclient_mock.get(URL, params={"action": "System.Sleep"}, exc=TimeoutError)
    await setup(hass, make_entry())
    with pytest.raises(HomeAssistantError, match="no answer"):
        await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.pc"}, blocking=True)


async def test_button_removed(hass: HomeAssistant) -> None:
    """A button switched off in the settings disappears from the registry."""
    entry = make_entry(buttons=["shutdown", "restart", "hibernate"])
    await setup(hass, entry)
    registry = er.async_get(hass)
    assert registry.async_get("button.pc_hibernate")
    hass.config_entries.async_update_entry(entry, data={**entry.data, "buttons": ["shutdown"]})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get("button.pc_hibernate") is None
    assert registry.async_get("button.pc_restart") is None
    assert registry.async_get("button.pc_shutdown")


async def test_linked_device(hass: HomeAssistant) -> None:
    """Linking moves the entities and removes the own device, unlinking brings it back."""
    other = MockConfigEntry(domain="other")
    other.add_to_hass(hass)
    devices = dr.async_get(hass)
    agent = devices.async_get_or_create(config_entry_id=other.entry_id, identifiers={("other", "pc")}, name="Agent PC")
    entry = make_entry()
    await setup(hass, entry)
    entities = er.async_get(hass)
    own = _own(hass, entry.entry_id)
    assert entities.async_get("switch.pc").device_id == own.id

    hass.config_entries.async_update_entry(entry, data={**entry.data, "device_id": agent.id})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert {e.device_id for e in er.async_entries_for_config_entry(entities, entry.entry_id)} == {agent.id}
    assert _own(hass, entry.entry_id) is None
    assert entities.async_get("switch.pc") and entities.async_get("button.pc_shutdown")
    assert devices.async_get(agent.id).config_entry_id == other.entry_id

    hass.config_entries.async_update_entry(entry, data={k: v for k, v in entry.data.items() if k != "device_id"})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    own = _own(hass, entry.entry_id)
    assert {e.device_id for e in er.async_entries_for_config_entry(entities, entry.entry_id)} == {own.id}


async def test_linked_to_own_device(hass: HomeAssistant) -> None:
    """Stored link to the own device (dialog refuses it): entities stay."""
    entry = make_entry()
    await setup(hass, entry)
    own = _own(hass, entry.entry_id)
    hass.config_entries.async_update_entry(entry, data={**entry.data, "device_id": own.id})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert er.async_get(hass).async_get("switch.pc").device_id == own.id


async def test_linked_device_gone(hass: HomeAssistant) -> None:
    """A deleted device falls back to the own one."""
    entry = make_entry(device_id="deleted")
    await setup(hass, entry)
    own = _own(hass, entry.entry_id)
    assert er.async_get(hass).async_get("switch.pc").device_id == own.id


def test_magic_packet() -> None:
    """Six 0xff and the MAC 16 times."""
    packet = magic_packet(MAC)
    assert len(packet) == 102
    assert packet[:6] == b"\xff" * 6
    assert packet[6:12] == bytes.fromhex("001122334455") == packet[-6:]


async def test_ping() -> None:
    """The real ping: localhost answers, the documentation network does not."""
    assert await async_ping("127.0.0.1")
    assert not await async_ping("192.0.2.1")
