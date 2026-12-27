# 🌤️ Climo

Lightweight, multi-provider weather for Home Assistant.

[![GitHub Release](https://img.shields.io/github/v/release/pixelat3/climo)](https://github.com/pixelat3/climo/releases)
[![GitHub Downloads](https://img.shields.io/github/downloads/pixelat3/climo/total)](https://github.com/pixelat3/climo/releases)
[![Build Status](https://img.shields.io/github/actions/workflow/status/pixelat3/climo/ci.yml?label=build)](https://github.com/pixelat3/climo/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/pixelat3/climo)](https://github.com/pixelat3/climo/blob/main/LICENSE)

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-pixelat3-FFDD00?logo=buy-me-a-coffee&logoColor=black)](https://buymeacoffee.com/pixelat3)

Climo is a lightweight, multi-provider Home Assistant weather integration. It exposes native Home Assistant entities, detects your Home Assistant home location automatically, keeps refresh scheduling persistent across restarts, and protects provider API quotas with provider-aware request budgeting.

Climo uses Home Assistant's built-in weather and sensor platforms. It does not ship a custom frontend or dashboard.

## ✨ Features

- 🌡️ Native `weather` entity with current conditions plus hourly and daily forecasts
- 📈 Capability-gated `sensor` entities that appear only when the selected provider supplies the matching data
- 🌍 Support for WeatherAPI.com, National Weather Service (NOAA), Tomorrow.io, OpenWeather, and Visual Crossing
- 📍 Automatic use of the Home Assistant home location
- 🔁 Persistent, restart-safe refresh scheduling
- 🛡️ Provider-aware API quota protection
- 🔄 Confirmed manual refresh from the integration options or `climo.manual_refresh`
- 🖥️ UI configuration through a Home Assistant config flow
- 🔒 Diagnostics with API keys redacted

## 📦 Installation

Home Assistant does not list custom integrations in the official **Integrations** tab. Custom integrations such as Climo are added as a custom repository instead of through that official catalog. Install Climo by adding `https://github.com/pixelat3/climo` as a custom repository, then restart Home Assistant and add Climo under **Settings → Devices & services**.

### ✅ Requirements

- Home Assistant 2026.12.0 or newer
- The Marketplace tab (Home Assistant 2026.11+) or HACS, unless you install manually
- An API key for every provider except NOAA
- A correctly configured Home Assistant home location (**Settings → System → General**)

### 💡 Where to add the custom repository

You can add that custom repository in either of these places:

- Home Assistant's **Marketplace** tab on Home Assistant 2026.11 or newer
- **HACS**, if you still use HACS
- The My Home Assistant install badge below, which opens the repository in your Home Assistant instance

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=pixelat3&repository=climo&category=integration)

### 🛒 Marketplace (Home Assistant 2026.11+)

1. Open the **Marketplace** tab in Home Assistant.
2. Add `https://github.com/pixelat3/climo` as a custom repository.
3. Set the category to **Integration**.
4. Install **Climo**.
5. Restart Home Assistant.
6. Go to **Settings → Devices & services → Add integration**, search for **Climo**, and complete the config flow.

### 🧩 HACS

1. Open HACS in Home Assistant.
2. Open the menu in the top right and choose **Custom repositories**.
3. Add `https://github.com/pixelat3/climo`.
4. Set the category to **Integration**.
5. Search for **Climo** and install it.
6. Restart Home Assistant.
7. Go to **Settings → Devices & services → Add integration**, search for **Climo**, and complete the config flow.

### 📁 Manual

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

## ⚙️ Setup & Configuration

Climo is configured entirely from the Home Assistant UI.

1. Select a weather provider.
2. Enter the provider API key. The API key field is hidden when National Weather Service (NOAA) is selected, because NOAA does not require a key.
3. Confirm the refresh interval.

### 📍 Home location

Climo reads latitude and longitude from the Home Assistant home location. You do not enter coordinates in the config flow. If you later move the home location, reload or reconfigure Climo so forecasts follow the new coordinates.

### ⏱️ Refresh interval

The refresh interval controls how often Climo requests new data from the selected provider.

| Setting | Value |
| --- | --- |
| Allowed intervals | 1, 2, 5, 10, 15, 20, 30, 45, and 60 minutes |
| Default | 10 minutes |
| Recommendation | Keep the default of 10 minutes unless you have a specific reason to poll more or less often |

Shorter intervals produce fresher data and consume more of the provider quota. Longer intervals conserve quota and still keep typical home dashboards current. Climo uses the selected interval together with provider-aware quota protection so a restart or a burst of reloads does not stampede the API.

## 🌍 Supported Weather Providers & Free-Tier Limits

The free-tier allowances below were verified on 27 December 2026. Provider plans can change, so confirm the current terms on the official pricing page before you rely on a quota.

| Provider | Provider ID | API key | Coverage | Verified free-tier allowance | Docs | Pricing |
| --- | --- | --- | --- | --- | --- | --- |
| WeatherAPI.com | `weatherapi` | Required | Global | 100,000 calls/month, 10 requests/second, 3-day forecast, limited alerts | [Docs](https://www.weatherapi.com/docs/) | [Pricing](https://www.weatherapi.com/pricing.aspx) |
| National Weather Service (NOAA) | `noaa` | Not required | United States only | Free public API; User-Agent required; no published numeric quota | [Docs](https://www.weather.gov/documentation/services-web-api) | [API](https://www.weather.gov/documentation/services-web-api) |
| Tomorrow.io | `tomorrow_io` | Required | Global | 500 requests/day, 25 requests/hour, 3 requests/second; Climo enforces a 5-minute minimum interval | [Docs](https://docs.tomorrow.io/reference/weather-forecast) | [Pricing](https://www.tomorrow.io/pricing/) |
| OpenWeather | `openweather` | Required | Global | 60 calls/minute and 1,000,000 calls/month on the free 2.5 current-weather and 5-day/3-hour forecast endpoints; no credit card required | [Docs](https://openweathermap.org/api) | [Pricing](https://openweathermap.org/price) |
| Visual Crossing | `visual_crossing` | Required | Global | 1,000 records/day, concurrency 1; a forecast query costs 1 record; Climo enforces a 2-minute minimum interval | [Docs](https://www.visualcrossing.com/resources/documentation/weather-api/timeline-weather-api/) | [Pricing](https://www.visualcrossing.com/weather-data-pricing/) |

National Weather Service (NOAA) coverage is limited to the United States. If the Home Assistant home location is outside NOAA coverage, choose another provider.

Climo uses one WeatherAPI.com, Tomorrow.io, or Visual Crossing request per refresh, two OpenWeather 2.5 requests per refresh, and several NOAA requests per refresh. NOAA caches `/points` metadata for 24 hours so later refreshes skip that lookup.

## 🔄 Manual Refresh

Climo can fetch weather immediately when you ask it to, but only after you confirm. A confirmed refresh makes exactly one provider refresh cycle, then resets the next scheduled refresh to now plus the configured interval.

### From the integration options

1. Open **Settings → Devices & Services → Climo → Configure**.
2. Choose **Refresh weather now**.
3. Review the provider name and last request time.
4. Check **Yes, make one API refresh now** and submit.

If the confirmation box is left unchecked, Climo shows an error and makes no API call. If a refresh is already running, or a rate-limit cooldown is active, Climo reports that and does not start a second request.

You can still change the automatic refresh interval from the same Configure menu by choosing **Refresh interval**.

### From the `climo.manual_refresh` action

Call `climo.manual_refresh` with `confirm: true`. If more than one Climo config entry exists, also pass `entry_id`. The action defaults `confirm` to `false` and rejects the call without contacting the provider unless confirmation is explicit.

A Lovelace button can use Home Assistant's built-in confirmation dialog:

```yaml
type: button
name: Refresh weather
tap_action:
  action: perform-action
  perform_action: climo.manual_refresh
  data:
    confirm: true
  confirmation:
    text: Refresh weather now? This makes one API call to your weather provider.
```

## 📊 Entities & Diagnostics

Climo creates native Home Assistant entities. Entity availability depends on the selected provider.

### Weather

Each Climo config entry creates one `weather` entity. The entity reports current conditions and exposes hourly and daily forecasts through the standard Home Assistant weather forecast interfaces. Lovelace weather cards, more-info forecast views, and automations that consume `weather` entities work with Climo without extra frontend code.

### Sensors

Climo also creates `sensor` entities for measurements the selected provider actually returns. Sensors are capability-gated: if a provider does not supply a value, Climo does not create that sensor. Typical sensor candidates include temperature, humidity, pressure, wind, precipitation, visibility, UV index, and related observations when the provider includes them.

After you change provider, reload the integration so the weather entity and the capability-gated sensors match the new source.

### 🔒 Diagnostics and privacy

Climo supports Home Assistant diagnostics for a config entry. Download diagnostics from the integration page when you need to share setup details for troubleshooting.

API keys are redacted in diagnostics output. Climo stores the key in the config entry so the integration can authenticate to the provider, and it keeps that value out of diagnostics dumps.

Climo sends the Home Assistant home coordinates, and the API key when the provider requires one, to the selected weather provider. NOAA requests use location data only. Climo does not operate a separate cloud service of its own.

## 🛡️ Quota Protection & Scheduling Architecture

### Persistent refresh scheduling and restart protection

Climo stores the timestamp of the last successful refresh and the next scheduled refresh. After a Home Assistant restart, Climo restores that schedule instead of immediately fetching again.

That behavior matters for two reasons:

- A restart loop cannot generate a burst of provider requests.
- The configured interval continues across downtime, so quota accounting stays consistent with the last successful update.

If the restored next-refresh time is still in the future, Climo waits until that time before calling the provider. If the scheduled time has already passed, Climo refreshes once and then resumes the normal interval.

### API quota protection

Each provider adapter is responsible for the request pattern that provider allows. Climo combines the configured refresh interval with provider-aware quota protection so routine polling stays within the limits of the selected plan.

Tomorrow.io cannot safely refresh every 1 or 2 minutes on the free plan because those cadences exceed 25 requests/hour. Visual Crossing cannot safely refresh every 1 minute on the free plan because 1,440 daily refreshes exceed 1,000 records/day. Climo raises those intervals to the provider minimum when needed.

## 🔮 Future Providers (Open-Meteo)

Open-Meteo is a candidate future provider. Its free API is limited to non-commercial use, including personal home automation, with 10,000 calls/day, 5,000 calls/hour, and 600 calls/minute. Commercial use requires a paid plan. See the [Open-Meteo terms](https://open-meteo.com/en/terms) and [pricing](https://open-meteo.com/en/pricing).

## 🧰 Troubleshooting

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

## 🧪 Development / Testing

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install ruff pytest pytest-asyncio "pytest-homeassistant==2026.12.3"
ruff check
ruff format --check
pytest
```

## 📄 License / Support

Climo is licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE) for the full text.

Questions, bugs, and feature requests belong on the [issue tracker](https://github.com/pixelat3/climo/issues). If Climo is useful to you, you can support development on [Buy Me a Coffee](https://buymeacoffee.com/pixelat3).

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
