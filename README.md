# Climo

Climo is a lightweight, multi-provider Home Assistant weather integration distributed through HACS. It exposes native Home Assistant entities, detects your Home Assistant home location automatically, keeps refresh scheduling persistent across restarts, and protects provider API quotas with provider-aware request budgeting.

Climo uses Home Assistant's built-in weather and sensor platforms. It does not ship a custom frontend or dashboard.

## Features

- Native `weather` entity with current conditions plus hourly and daily forecasts
- Capability-gated `sensor` entities that appear only when the selected provider supplies the matching data
- Support for WeatherAPI.com, National Weather Service (NOAA), Tomorrow.io, OpenWeather, and Visual Crossing
- Automatic use of the Home Assistant home location
- Persistent, restart-safe refresh scheduling
- Provider-aware API quota protection
- UI configuration through a Home Assistant config flow
- Diagnostics with API keys redacted

## Supported providers

Exact verified free-tier quotas and plan restrictions will be filled in alongside each provider adapter. The table below lists coverage and API key requirements only.

| Provider | Provider ID | API key | Coverage | Free-tier quota and plan restrictions |
| --- | --- | --- | --- | --- |
| [WeatherAPI.com](https://www.weatherapi.com/) | `weatherapi` | Required | Global | To be documented with the WeatherAPI.com adapter |
| [National Weather Service (NOAA)](https://www.weather.gov/) | `noaa` | Not required | United States only | To be documented with the NOAA adapter |
| [Tomorrow.io](https://www.tomorrow.io/) | `tomorrow_io` | Required | Global | To be documented with the Tomorrow.io adapter |
| [OpenWeather](https://openweathermap.org/) | `openweather` | Required | Global | To be documented with the OpenWeather adapter |
| [Visual Crossing](https://www.visualcrossing.com/) | `visual_crossing` | Required | Global | To be documented with the Visual Crossing adapter |

National Weather Service (NOAA) coverage is limited to the United States. If the Home Assistant home location is outside NOAA coverage, choose another provider.

## Requirements

- Home Assistant 2026.12.0 or newer
- HACS, for the recommended installation path
- An API key for every provider except NOAA
- A correctly configured Home Assistant home location (**Settings → System → General**)

## Installation

### HACS

1. Open HACS in Home Assistant.
2. Open the menu in the top right and choose **Custom repositories**.
3. Add `https://github.com/pixelat3/climo`.
4. Set the category to **Integration**.
5. Search for **Climo** and install it.
6. Restart Home Assistant.
7. Go to **Settings → Devices & services → Add integration**, search for **Climo**, and complete the config flow.

### Manual

1. Download or clone this repository.
2. Copy the `custom_components/climo` directory into the `custom_components` directory of your Home Assistant configuration folder. Create `custom_components` if it does not already exist.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration**, search for **Climo**, and complete the config flow.

The resulting layout should look like this:

```text
config/
└── custom_components/
    └── climo/
        ├── __init__.py
        ├── manifest.json
        └── ...
```

## Configuration

Climo is configured entirely from the Home Assistant UI.

1. Select a weather provider.
2. Enter the provider API key. The API key field is hidden when National Weather Service (NOAA) is selected, because NOAA does not require a key.
3. Confirm the refresh interval.

Climo reads latitude and longitude from the Home Assistant home location. You do not enter coordinates in the config flow. If you later move the home location, reload or reconfigure Climo so forecasts follow the new coordinates.

### Refresh interval

The refresh interval controls how often Climo requests new data from the selected provider.

| Setting | Value |
| --- | --- |
| Allowed intervals | 1, 2, 5, 10, 15, 20, 30, 45, and 60 minutes |
| Default | 10 minutes |
| Recommendation | Keep the default of 10 minutes unless you have a specific reason to poll more or less often |

Shorter intervals produce fresher data and consume more of the provider quota. Longer intervals conserve quota and still keep typical home dashboards current. Climo uses the selected interval together with provider-aware quota protection so a restart or a burst of reloads does not stampede the API.

## Entities

Climo creates native Home Assistant entities. Entity availability depends on the selected provider.

### Weather

Each Climo config entry creates one `weather` entity. The entity reports current conditions and exposes hourly and daily forecasts through the standard Home Assistant weather forecast interfaces. Lovelace weather cards, more-info forecast views, and automations that consume `weather` entities work with Climo without extra frontend code.

### Sensors

Climo also creates `sensor` entities for measurements the selected provider actually returns. Sensors are capability-gated: if a provider does not supply a value, Climo does not create that sensor. Typical sensor candidates include temperature, humidity, pressure, wind, precipitation, visibility, UV index, and related observations when the provider includes them.

After you change provider, reload the integration so the weather entity and the capability-gated sensors match the new source.

## Persistent refresh scheduling and restart protection

Climo stores the timestamp of the last successful refresh and the next scheduled refresh. After a Home Assistant restart, Climo restores that schedule instead of immediately fetching again.

That behavior matters for two reasons:

- A restart loop cannot generate a burst of provider requests.
- The configured interval continues across downtime, so quota accounting stays consistent with the last successful update.

If the restored next-refresh time is still in the future, Climo waits until that time before calling the provider. If the scheduled time has already passed, Climo refreshes once and then resumes the normal interval.

## API quota protection

Each provider adapter is responsible for the request pattern that provider allows. Climo combines the configured refresh interval with provider-aware quota protection so routine polling stays within the limits of the selected plan.

Until each adapter lands, treat the provider's own documentation as the source of truth for free-tier quotas and plan restrictions. This README will list the verified numbers next to each provider once those adapters are implemented and checked.

## Diagnostics and privacy

Climo supports Home Assistant diagnostics for a config entry. Download diagnostics from the integration page when you need to share setup details for troubleshooting.

API keys are redacted in diagnostics output. Climo stores the key in the config entry so the integration can authenticate to the provider, and it keeps that value out of diagnostics dumps.

Climo sends the Home Assistant home coordinates, and the API key when the provider requires one, to the selected weather provider. NOAA requests use location data only. Climo does not operate a separate cloud service of its own.

## Troubleshooting

### Climo does not appear in the integration list

- Confirm `custom_components/climo/manifest.json` exists in the Home Assistant configuration directory.
- Restart Home Assistant after installing or updating the integration.
- Confirm Home Assistant is version 2026.12.0 or newer.

### The config flow rejects the API key

- Confirm the key belongs to the selected provider.
- Confirm the provider account is active and the key has permission to call the weather endpoints Climo uses.
- NOAA does not use an API key. If you selected NOAA, the API key field stays hidden.

### NOAA setup fails or returns no data

- NOAA coverage is United States only. Check that the Home Assistant home location is inside NOAA coverage.
- Confirm Home Assistant can reach `api.weather.gov`.

### Forecasts are for the wrong place

- Check **Settings → System → General** and confirm the home location is correct.
- Reload Climo after changing the home location.

### Entities are missing after a provider change

- Reload the Climo config entry. Capability-gated sensors are created from the data the current provider supplies.
- Check **Settings → Devices & services → Climo** for the current entity list.

### Updates stop after a restart

- Wait until the restored refresh time. Climo intentionally avoids an immediate fetch when the previous schedule is still in the future.
- Check the Home Assistant logs for provider errors, authentication failures, or quota responses.

### Quota or rate-limit errors

- Keep the default 10-minute refresh interval unless you need a different cadence.
- Confirm the provider plan still allows the request volume created by that interval.
- Avoid repeated manual reloads while a quota window is exhausted.

If a problem persists, open an issue at [https://github.com/pixelat3/climo/issues](https://github.com/pixelat3/climo/issues) and include the Climo version, Home Assistant version, selected provider, and a redacted diagnostics download.

## Development

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install ruff pytest pytest-asyncio
ruff check
ruff format --check
pytest
```

## License

Climo is licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE) for the full text.

```text
Copyright 2026 Climo contributors

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
```
