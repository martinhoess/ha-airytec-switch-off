"""Switch: on sends Wake-on-LAN, off puts the computer to sleep or shuts it down, state by ping."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import AirytecConfigEntry
from .airytec import CONF_OFF_ACTION
from .entity import AirytecEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: AirytecConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """One switch per computer."""
    async_add_entities([AirytecSwitch(hass, entry)], update_before_add=True)


class AirytecSwitch(AirytecEntity, SwitchEntity):
    """Named like the device."""

    _attr_name = None
    _attr_is_on = False

    def __init__(self, hass: HomeAssistant, entry: AirytecConfigEntry) -> None:
        """Main entity of the device."""
        super().__init__(hass, entry, None)
        self._off_action: str = entry.data[CONF_OFF_ACTION]

    async def async_update(self) -> None:
        """On while it answers a ping; asleep and off look the same."""
        self._attr_is_on = await self._client.async_is_on()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Wake it up; the state follows with the next ping."""
        await self._client.async_wake()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Sleep or shut down, as set up."""
        await self._async_run(self._off_action)
