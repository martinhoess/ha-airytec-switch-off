"""Airytec Switch Off web interface, Wake-on-LAN and ping."""

from __future__ import annotations

import asyncio
import re
import socket
from typing import Any

import aiohttp

from homeassistant.const import CONF_HOST, CONF_MAC, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

DOMAIN = "airytec_switch_off"
CONF_OFF_ACTION = "off_action"
CONF_BUTTONS = "buttons"

# what the switch may do when turned off, and which buttons there are
OFF_ACTIONS = ["sleep", "shutdown"]
BUTTONS = ["sleep", "shutdown", "restart", "hibernate"]
ACTIONS = {
    "sleep": "System.Sleep",
    "shutdown": "System.Shutdown",
    "restart": "System.Restart",
    "hibernate": "System.Hibernate",
}
TIMEOUT = 5
PING_TIMEOUT = 1
MAC = re.compile(r"^([0-9a-f]{2}:){5}[0-9a-f]{2}$")


class AirytecError(Exception):
    """No answer, or an HTTP error."""


class AirytecAuthError(AirytecError):
    """User name or password rejected."""


def magic_packet(mac: str) -> bytes:
    """Six 0xff, then the MAC 16 times."""
    return bytes.fromhex("ff" * 6 + mac.replace(":", "") * 16)


def send_magic_packet(mac: str) -> None:
    """Broadcast a magic packet to port 9, like the wake_on_lan integration does by default."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(magic_packet(mac), ("255.255.255.255", 9))


async def async_ping(host: str) -> bool:
    """One ping, as the wake_on_lan switch does it."""
    proc = await asyncio.create_subprocess_exec(
        "ping", "-c", "1", "-W", str(PING_TIMEOUT), host,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
    )
    return await proc.wait() == 0


class Airytec:
    """One computer running Airytec Switch Off."""

    def __init__(self, hass: HomeAssistant, data: dict[str, Any]) -> None:
        """Keep what the calls need."""
        self._hass = hass
        self._session = async_get_clientsession(hass)
        self.host: str = data[CONF_HOST]
        self.mac: str = data[CONF_MAC]
        self._url = f"http://{self.host}:{data[CONF_PORT]}/"
        self._headers = {"Authorization": aiohttp.encode_basic_auth(data[CONF_USERNAME], data[CONF_PASSWORD])}

    async def async_call(self, action: str | None = None) -> None:
        """Run an action, or with None only check the login."""
        params = {"action": ACTIONS[action]} if action else None
        try:
            async with self._session.get(
                self._url, params=params, headers=self._headers, timeout=aiohttp.ClientTimeout(total=TIMEOUT)
            ) as resp:
                if resp.status == 401:
                    raise AirytecAuthError("login rejected")
                if resp.status >= 400:
                    raise AirytecError(f"HTTP {resp.status}")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise AirytecError(f"no answer from {self.host}: {err}") from err

    async def async_is_on(self) -> bool:
        """The computer answers a ping."""
        return await async_ping(self.host)

    async def async_wake(self) -> None:
        """Send the magic packet."""
        await self._hass.async_add_executor_job(send_magic_packet, self.mac)
