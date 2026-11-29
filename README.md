# Pollen

[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-Integration-18BCF2?style=for-the-badge&logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![HACS Marketplace](https://img.shields.io/badge/HACS-Marketplace-41BDF5?style=for-the-badge&logo=homeassistantcommunitystore&logoColor=white)](https://www.home-assistant.io/integrations/marketplace/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)
[![Donate](https://img.shields.io/badge/Donate-Ko--fi-red?style=for-the-badge&logo=kofi&logoColor=white)](https://ko-fi.com/tempi_marathon/tip)

Home Assistant custom integration for **pollen levels and forecasts**.

v1 uses the [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api) (CAMS European pollen). No API key. Coverage is **Europe only**.

## Features

- Six species sensors: alder, birch, grass, mugwort, olive, ragweed (grains/m³)
- One **Overall** sensor: `none` / `low` / `medium` / `high` plus dominant species
- Full hourly forecast (~4 days) and daily peaks on every sensor as attributes
- Diagnostic entities (disabled by default): last fetch, provider data time, last error, and a refresh button
- Config flow with location (defaults to Home Assistant home)
- Optional display language (Configure → Language): show entity names and localized level / species attributes in Czech, Dutch or English regardless of the Home Assistant language
- Refuses setup outside CAMS coverage (all pollen fields `null`)

## Install

Requires **Home Assistant 2024.6.0 or newer**.

On **Home Assistant 2026.11 or newer**, install and updates are under **Settings → Marketplace**.

[![Open Pollen in the Home Assistant Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=tempi-marathon&repository=ha-pollen&category=integration)

1. Use the button above, or open **Settings → Marketplace** and search for **Pollen** (add as a custom repository if needed)
2. Download **Pollen**, restart Home Assistant
3. Add the integration:

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=pollen)

### Home Assistant 2026.10 and older (HACS)

[![Open Pollen on Home Assistant Community Store (HACS).](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=tempi-marathon&repository=ha-pollen&category=integration)

Open HACS → search for **Pollen** (or use the button above, custom repository if needed), download it, restart Home Assistant, then add the integration as above.

## Entities

One device per config entry. Seven primary sensors plus four diagnostic entities (disabled by default). Entity IDs are derived by Home Assistant from the device and entity names (not hardcoded), so a second location gets distinct IDs. Typical first-install IDs when the device is named "Pollen":

| Entity (typical) | Name | State | Attributes |
| --- | --- | --- | --- |
| `sensor.pollen_overall` | Overall | `none` / `low` / `medium` / `high` | `provider`, `species`, `unit`, `level`, `level_label`, `level_localized`, `dominant_species`, `dominant_species_localized`, `forecast_hourly`, `forecast_daily`, `attribution` |
| `sensor.pollen_alder` | Alder | grains/m³ | `provider`, `species`, `unit`, `level`, `level_label`, `forecast_hourly`, `forecast_daily`, `attribution` |
| `sensor.pollen_birch` | Birch | grains/m³ | same as alder |
| `sensor.pollen_grass` | Grass | grains/m³ | same as alder |
| `sensor.pollen_mugwort` | Mugwort | grains/m³ | same as alder |
| `sensor.pollen_olive` | Olive | grains/m³ | same as alder |
| `sensor.pollen_ragweed` | Ragweed | grains/m³ | same as alder |
| `sensor.pollen_last_fetch` | Last fetch | timestamp (diagnostic) | `provider`, `latitude`, `longitude`, `in_coverage` |
| `sensor.pollen_data_time` | Data time | timestamp (diagnostic) | — |
| `sensor.pollen_last_error` | Last error | text (diagnostic) | — |
| `button.pollen_refresh` | Refresh | press to re-fetch (diagnostic) | — |

Attribute contract (provider-neutral for a future US source):

- `provider` — `open_meteo`
- `species` — `overall` \| `alder` \| `birch` \| `grass` \| `mugwort` \| `olive` \| `ragweed`
- `unit` — `level` (overall) or `grains_m3` (species)
- `level` / `level_label` — `0\|1\|2\|3` and `none\|low\|medium\|high` (midpoint between onset and peak → medium)
- `dominant_species` — overall only; highest active species key, or `null` when none
- `level_localized` / `dominant_species_localized` — overall only; the level and dominant species translated into the display language (see below), or `null` when there is no level / no dominant species
- `forecast_hourly` — `[{ "t": "<iso>", "value": number\|null }, …]` full horizon (~4 days). Overall forecast values are **max grains/m³ across species**, not max severity (species thresholds differ).
- `forecast_daily` — `[{ "date": "YYYY-MM-DD", "value": number }, …]` daily peaks (overall: max grains across species, same as hourly)
- `attribution` — Open-Meteo / CAMS credit string

## Display language

By default everything follows the Home Assistant language. Under **Configure** you can pick *English*, *Čeština* or *Nederlands* instead:

- Entity **names** are shown in the chosen language.
- `level_localized` and `dominant_species_localized` on the Overall sensor hold the translated level and species names. Raw values never change: the state and `level_label` / `dominant_species` stay `none|low|medium|high` and species keys, and entity IDs always come from the Home Assistant language, so automations keep working. Naming rule: raw values keep their names, translated ones end in `_localized`.
- The Overall sensor's state text itself is shown in the Home Assistant language; to display it in another language, show `level_localized` on your dashboard.
- The entity settings page may still show the Home Assistant-language name. A name you set yourself is never overwritten.

## Works with Veðurkort

[Veðurkort Weather Card](https://github.com/tempi-marathon/vedurkort-weather-card) can show a pollen chip/detail sheet by pointing `pollen_device` at this integration’s device.

## Privacy

The integration needs no account or API key. Every hour it sends one request to Open-Meteo containing your configured latitude and longitude **rounded to two decimals (about 1 km)** — no name, no identifiers. Your exact coordinates stay in your Home Assistant configuration. Error messages shown in the *Last error* diagnostic sensor never contain the request URL or coordinates.

## Attribution

Data provided by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0). Generated using Copernicus Atmosphere Monitoring Service information.

The HACS / Home Assistant brand icon (`custom_components/pollen/brand/icon.png`) is a static export of the **pollen-grass** icon from [Meteocons](https://meteocons.com/) by [Bas Milius](https://github.com/basmilius/meteocons) (MIT).

## Development

The tests run against a real Home Assistant instance via `pytest-homeassistant-custom-component`, which needs **Python 3.14.2 or newer** (shipped code stays Python 3.12-compatible).

```bash
python3.14 -m venv .venv && . .venv/bin/activate
pip install --require-hashes --no-deps -r requirements_test.txt
ruff check custom_components tests && ruff format --check custom_components tests
mypy
pytest            # coverage gate (85%) is enforced from pyproject.toml
```

`requirements_test.txt` is generated and hash-pinned: edit `requirements_test.in`, then run `uv pip compile requirements_test.in --universal --python-version 3.14.2 --generate-hashes --override requirements_test.overrides -o requirements_test.txt`. The overrides file documents why each override exists; a weekly workflow (`Lock overrides`) fails when one can be removed. `tests/fixtures/generate_contract.py` regenerates the entity/attribute contract baseline from the pre-hardening release (only needed if the documented contract changes on purpose).

## Donate

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/Z6A229BZSN)

## License

MIT — see [LICENSE](LICENSE).
