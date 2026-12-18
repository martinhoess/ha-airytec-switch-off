"""Switch and buttons for computers running Airytec Switch Off, set up in the UI."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_DEVICE_ID, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .airytec import BUTTONS, CONF_BUTTONS, DOMAIN, Airytec

PLATFORMS = [Platform.BUTTON, Platform.SWITCH]

type AirytecConfigEntry = ConfigEntry[Airytec]


async def async_setup_entry(hass: HomeAssistant, entry: AirytecConfigEntry) -> bool:
    """Set up one computer."""
    entry.runtime_data = Airytec(hass, entry.data)
    _remove_unused_buttons(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # only now: the entities have moved to the chosen device, removing ours no longer takes them along
    _remove_own_device_if_linked(hass, entry)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AirytecConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


@callback
def _remove_unused_buttons(hass: HomeAssistant, entry: AirytecConfigEntry) -> None:
    """A button switched off in the settings goes away."""
    registry = er.async_get(hass)
    unused = {f"{entry.unique_id}_{key}" for key in BUTTONS if key not in entry.data[CONF_BUTTONS]}
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id in unused:
            registry.async_remove(entity.entity_id)


@callback
def _remove_own_device_if_linked(hass: HomeAssistant, entry: AirytecConfigEntry) -> None:
    """Entities on another device leave our own one empty."""
    registry = dr.async_get(hass)
    linked = entry.data.get(CONF_DEVICE_ID)
    own = registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    # removing a device takes its entities along, so never the one they are on
    if own and linked and linked != own.id and registry.async_get(linked):
        registry.async_remove_device(own.id)
