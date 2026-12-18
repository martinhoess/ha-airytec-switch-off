# ha-airytec-switch-off — Verify-Kontrakt

Diese Datei sagt Prüf-Agents, was in diesem Repo gilt. Was hier nicht steht, wird nicht geraten.
Öffentliches Repo: keine echten Hosts, MACs, Zugänge oder Namen, auch nicht in Tests und Commits.
Beispieladressen kommen aus `192.0.2.0/24`, die MAC ist `00:11:22:33:44:55`.

## Prüfen

```bash
uv run -q --python 3.14 --no-project --with-requirements requirements_test.txt python -m pytest -q -p no:cacheprovider
```

- Stand 2026-12-18: 18 grün (HA 2026.12.2).
- `requirements_test.txt` pinnt `pytest-homeassistant` (Paketversion = HA-Version); `hacs.json` → `homeassistant` ist
  die Mindestversion.
- `tests/test_init.py::test_ping` ruft das echte `ping` auf (127.0.0.1 antwortet, 192.0.2.1 nicht). Alle übrigen Tests
  ersetzen Ping, Magic Packet und HTTP (`tests/conftest.py`, `aioclient_mock`).
- `pytest.ini` braucht `-p no:respx`, sonst bricht der Start am httpx-Alias.
- Geräte-Verknüpfung wie die Template-Helfer in 2026.12: `entity.device_entry` setzen. `device_info` mit fremden
  Identifiern und `DeviceRegistry.async_get_device` sind dort abgekündigt und werfen in Tests.
- `hassfest` lokal (Beleg 2026-12-18: „Invalid integrations: 0“), Core-Skripte im Tag der Testversion, **ohne** den
  Ordner `homeassistant` der Core-Kopie (sonst verdeckt er das installierte Paket):

  ```bash
  git clone -q --depth 1 --branch 2026.12.2 --filter=blob:none --sparse https://github.com/home-assistant/core.git <tmp>/core
  git -C <tmp>/core sparse-checkout set --no-cone '/script/' '/packages/hassfest/'
  cd <tmp>/core && PYTHONPATH=packages/hassfest uv run -q --python 3.14 --no-project --with-requirements <repo>/requirements_test.txt \
    --with ruff --with tqdm python -m script.hassfest --integration-path <repo>/custom_components/airytec_switch_off
  ```

- GitHub Actions (`.github/workflows/validate.yml`): hassfest, HACS-Prüfung (gilt auch für den Marketplace), pytest.

## Deploy (führt niemand automatisch aus)

- Version: `custom_components/airytec_switch_off/manifest.json` → `version`; vor jedem Ausrollen hochzählen. Der
  Release-Tag heißt `v<version>`.
- Weg: Tag und GitHub-Release, dann als eigenes Repository über den Marketplace.
- Beleg, dass der Stand läuft: Einträge im Zustand `loaded` (Config-Entries-API), Schalter `on`/`off` passend zum Ping,
  keine Meldung von `airytec_switch_off` im Systemlog und `/config/custom_components/airytec_switch_off/manifest.json`
  mit der erwarteten `version`.
- Aktionen (Standby, Herunterfahren, Neustart) nie zum Prüfen an echte Rechner schicken, ohne dass der Besitzer zustimmt.
