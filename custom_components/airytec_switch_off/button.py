"""Buttons for sleep, shutdown, restart and hibernate, each one optional."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import AirytecConfigEntry
from .airytec import BUTTONS, CONF_BUTTONS
from .entity import AirytecEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: AirytecConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """The buttons chosen in the settings, in a fixed order."""
    async_add_entities(AirytecButton(hass, entry, key) for key in BUTTONS if key in entry.data[CONF_BUTTONS])


class AirytecButton(AirytecEntity, ButtonEntity):
    """Runs one action."""

    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, entry: AirytecConfigEntry, key: str) -> None:
        """Key is the action and the translation key."""
        super().__init__(hass, entry, key)
        self._key = key
        self._attr_translation_key = key

    async def async_press(self) -> None:
        """Run the action."""
        await self._async_run(self._key)
