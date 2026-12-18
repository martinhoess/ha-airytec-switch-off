"""Config flow: one entry per computer, everything changeable via reconfigure."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import (
    CONF_DEVICE_ID,
    CONF_HOST,
    CONF_MAC,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_USERNAME,
)
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.selector import (
    DeviceSelector,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .airytec import (
    BUTTONS,
    CONF_BUTTONS,
    CONF_OFF_ACTION,
    DOMAIN,
    MAC,
    OFF_ACTIONS,
    Airytec,
    AirytecAuthError,
    AirytecError,
)

PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _schema(password: vol.Marker) -> vol.Schema:
    """The stored password is not sent to the browser, on reconfigure an empty field keeps it."""
    return vol.Schema(
        {
            vol.Required(CONF_NAME): str,
            vol.Required(CONF_HOST): str,
            vol.Required(CONF_MAC): str,
            vol.Required(CONF_PORT, default=8080): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Required(CONF_USERNAME): str,
            password: PASSWORD,
            vol.Required(CONF_OFF_ACTION, default="sleep"): SelectSelector(
                SelectSelectorConfig(options=OFF_ACTIONS, translation_key=CONF_OFF_ACTION)
            ),
            vol.Required(CONF_BUTTONS, default=["shutdown", "restart"]): SelectSelector(
                SelectSelectorConfig(options=BUTTONS, multiple=True, translation_key=CONF_BUTTONS)
            ),
            vol.Optional(CONF_DEVICE_ID): DeviceSelector(),
        }
    )


USER_SCHEMA = _schema(vol.Required(CONF_PASSWORD))
RECONFIGURE_SCHEMA = _schema(vol.Optional(CONF_PASSWORD))


class AirytecConfigFlow(ConfigFlow, domain=DOMAIN):
    """One entry per computer, identified by its MAC."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Add a computer."""
        return await self._step("user", USER_SCHEMA, user_input)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change anything but the MAC."""
        return await self._step("reconfigure", RECONFIGURE_SCHEMA, user_input)

    async def _step(self, step_id: str, schema: vol.Schema, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry() if step_id == "reconfigure" else None
        errors: dict[str, str] = {}
        suggested = None
        if user_input is not None:
            suggested = {k: v for k, v in user_input.items() if k != CONF_PASSWORD}
            data = {k: v.strip() if isinstance(v, str) else v for k, v in user_input.items()}
            data = {k: v for k, v in data.items() if v != ""}
            data[CONF_MAC] = dr.format_mac(data.get(CONF_MAC, ""))
            errors = {k: "required" for k in (CONF_NAME, CONF_HOST, CONF_USERNAME) if k not in data}
            if not MAC.match(data[CONF_MAC]):
                errors[CONF_MAC] = "invalid_mac"
            if any(c in data.get(CONF_HOST, "") for c in ":/ "):
                errors[CONF_HOST] = "invalid_host"
            if ":" in data.get(CONF_USERNAME, ""):
                errors[CONF_USERNAME] = "invalid_username"  # basic auth cannot carry it
            if (device_id := data.get(CONF_DEVICE_ID)) and (device := dr.async_get(self.hass).async_get(device_id)):
                if any(domain == DOMAIN for domain, _ in device.identifiers):
                    errors[CONF_DEVICE_ID] = "own_device"
            if entry is None and CONF_PASSWORD not in data:
                errors[CONF_PASSWORD] = "required"
            if not errors:
                await self.async_set_unique_id(data[CONF_MAC])
                if entry is None:
                    self._abort_if_unique_id_configured()
                else:
                    self._abort_if_unique_id_mismatch(reason="mac_changed")
                name = data.pop(CONF_NAME)
                # an emptied device field means: no longer linked
                data = {**{k: v for k, v in (entry.data if entry else {}).items() if k != CONF_DEVICE_ID}, **data}
                try:
                    await Airytec(self.hass, data).async_call()
                except AirytecAuthError:
                    errors[CONF_PASSWORD] = "invalid_auth"
                except AirytecError:
                    pass  # the computer may be off or asleep, the login is checked once it answers
                if not errors:
                    if entry is None:
                        return self.async_create_entry(title=name, data=data)
                    return self.async_update_reload_and_abort(entry, title=name, data=data)
        elif entry is not None:
            suggested = {CONF_NAME: entry.title, **{k: v for k, v in entry.data.items() if k != CONF_PASSWORD}}
        return self.async_show_form(
            step_id=step_id, data_schema=self.add_suggested_values_to_schema(schema, suggested), errors=errors
        )
