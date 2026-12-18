# Airytec Switch Off for Home Assistant

Custom integration for Windows computers running [Airytec Switch Off](https://www.airytec.com/en/switch-off/) with its
web interface. Set up in the UI, no YAML.

- one entry per computer
- a switch: on sends Wake-on-LAN, off puts the computer to sleep or shuts it down, the state comes from a ping
- buttons for sleep, shutdown, restart and hibernate, each one optional, e.g. sleep for a computer whose switch shuts it down
- the entities can go on a device of their own or on an existing one, e.g. the device of a companion app

Airytec Switch Off runs as a Windows service, so it works without anyone logged in. It speaks plain HTTP with basic
authentication; use it in a trusted network only.

<!-- ha-marketplace:exclude-start -->
## Installation

Requires Home Assistant 2026.12 or later.

Marketplace: Settings → Marketplace → add this repository as a custom repository (type integration), install.
Manually: copy `custom_components/airytec_switch_off` into your `custom_components` folder and restart.
<!-- ha-marketplace:exclude-end -->

## Setup

Settings → Devices & services → Add integration → Airytec Switch Off.

| Field | Description |
| :---- | :---------- |
| Name | name of the device, if it gets its own |
| Host | IP address or host name, also used for the ping |
| MAC address | of the network card that wakes the computer; identifies the entry and cannot be changed later |
| Port | of the web interface, 8080 by default |
| User name, password | login of the web interface |
| Switching off | sleep or shut down |
| Buttons | sleep, shutdown, restart, hibernate; shutdown and restart by default |
| Device | optional: an existing device for switch and buttons |

If the computer is off while you add it, the login is not checked. Everything but the MAC can be changed later with
**Reconfigure**; a button switched off there is removed.

## What the computer needs

- Airytec Switch Off with the web interface enabled, and a firewall rule for its port in the network profile in use
  (Windows often files a new network under "Public").
- For Wake-on-LAN: "Wake on Magic Packet" on the network card. To wake it after a full shutdown as well, Wake-on-LAN
  in the BIOS (often "ErP" off) and Windows fast startup off.
- Hibernate only works if Windows has it enabled (`powercfg /a`).

Wake-on-LAN goes out as a broadcast to port 9, so Home Assistant and the computer have to be in the same network
segment. Asleep and off look the same: neither answers a ping.

## Development

```bash
uv run -q --python 3.14 --no-project --with-requirements requirements_test.txt python -m pytest -q -p no:cacheprovider
```

License: WTFPL.
