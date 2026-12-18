"""Common base: own device, or one chosen in the settings."""

from __future__ import annotations

from homeassistant.const import CONF_DEVICE_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from . import AirytecConfigEntry
from .airytec import DOMAIN, AirytecError


class AirytecEntity(Entity):
    """Belongs to the chosen device if it still exists, else to one of its own."""

    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant, entry: AirytecConfigEntry, key: str | None) -> None:
        """Key None is the main entity."""
        self._client = entry.runtime_data
        self._attr_unique_id = f"{entry.unique_id}_{key}" if key else entry.unique_id
        # like the template helpers: link to a main or child device, not to a composite one
        if (device_id := entry.data.get(CONF_DEVICE_ID)) and (
            device := dr.async_get(hass).async_get(device_id, include_composite_devices=False)
        ):
            self.device_entry = device
        else:
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, entry.entry_id)}, name=entry.title, manufacturer="Airytec", model="Switch Off"
            )

    async def _async_run(self, action: str) -> None:
        """Run an action, errors go to the caller as HomeAssistantError."""
        try:
            await self._client.async_call(action)
        except AirytecError as err:
            raise HomeAssistantError(str(err)) from err
