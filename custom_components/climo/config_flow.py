"""Config flow for the Climo integration."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

import probatio
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util import dt as dt_util

from .const import (
    CONF_API_KEY,
    CONF_PROVIDER,
    CONF_SCAN_INTERVAL,
    DEFAULT_REFRESH_INTERVAL,
    DOMAIN,
    PROVIDERS,
    REFRESH_INTERVALS,
)
from .coordinator import (
    ClimoCoordinator,
    ManualRefreshBlockedError,
    ManualRefreshFailedError,
    ManualRefreshInProgressError,
)
from .providers import (
    ProviderAuthError,
    ProviderConnectionError,
    ProviderOutOfCoverageError,
    ProviderRateLimitError,
    create_provider,
    get_provider_metadata,
)

RECOMMENDATION = (
    "We recommend a refresh interval of 10 minutes or longer to help prevent "
    "exhausting your weather provider's API request allowance."
)


def get_home_location(
    hass: HomeAssistant,
) -> tuple[float, float, float, str] | None:
    """Return the Home Assistant home location when it is valid."""
    latitude = hass.config.latitude
    longitude = hass.config.longitude
    if latitude is None or longitude is None:
        return None
    if not math.isfinite(latitude) or not math.isfinite(longitude):
        return None
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        return None
    if latitude == 0 and longitude == 0:
        return None
    return latitude, longitude, hass.config.elevation, hass.config.time_zone


def _interval_selector() -> SelectSelector:
    """Return the refresh interval dropdown."""
    return SelectSelector(
        SelectSelectorConfig(
            options=[str(interval) for interval in REFRESH_INTERVALS],
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


def _provider_selector() -> SelectSelector:
    """Return the provider dropdown."""
    return SelectSelector(
        SelectSelectorConfig(
            options=[
                {"value": provider, "label": get_provider_metadata(provider).name}
                for provider in PROVIDERS
            ],
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


class ClimoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Climo."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._provider: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ClimoOptionsFlow:
        """Create the options flow."""
        return ClimoOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select a weather provider."""
        if get_home_location(self.hass) is None:
            return self.async_abort(reason="missing_location")

        if user_input is not None:
            self._provider = user_input[CONF_PROVIDER]
            return await self.async_step_configure()

        return self.async_show_form(
            step_id="user",
            data_schema=probatio.Schema(
                {probatio.Required(CONF_PROVIDER): _provider_selector()}
            ),
        )

    async def async_step_configure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Collect provider settings and validate credentials."""
        location = get_home_location(self.hass)
        if location is None:
            return self.async_abort(reason="missing_location")
        if self._provider is None:
            return await self.async_step_user()

        errors: dict[str, str] = {}
        metadata = get_provider_metadata(self._provider)
        latitude, longitude, elevation, time_zone = location

        if user_input is not None:
            interval = int(user_input[CONF_SCAN_INTERVAL])
            api_key = user_input.get(CONF_API_KEY)
            if metadata.requires_api_key and not api_key:
                errors["base"] = "invalid_auth"
            else:
                error = await self._async_validate_provider(
                    self._provider, api_key, latitude, longitude
                )
                if error:
                    errors["base"] = error
                else:
                    unique_id = f"{self._provider}_{latitude:.4f}_{longitude:.4f}"
                    await self.async_set_unique_id(unique_id)
                    self._abort_if_unique_id_configured()
                    data = {
                        CONF_PROVIDER: self._provider,
                        CONF_SCAN_INTERVAL: interval,
                    }
                    if metadata.requires_api_key:
                        data[CONF_API_KEY] = api_key
                    return self.async_create_entry(title="Climo", data=data)

        schema: dict[Any, Any] = {
            probatio.Required(
                CONF_SCAN_INTERVAL, default=str(DEFAULT_REFRESH_INTERVAL)
            ): _interval_selector()
        }
        if metadata.requires_api_key:
            schema[probatio.Required(CONF_API_KEY)] = TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)
            )

        return self.async_show_form(
            step_id="configure",
            data_schema=probatio.Schema(schema),
            errors=errors,
            description_placeholders=self._placeholders(
                metadata, latitude, longitude, elevation, time_zone
            ),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Reconfigure provider, API key, or refresh interval."""
        location = get_home_location(self.hass)
        if location is None:
            return self.async_abort(reason="missing_location")

        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        latitude, longitude, elevation, time_zone = location
        current_provider = entry.data[CONF_PROVIDER]
        metadata = get_provider_metadata(current_provider)

        if user_input is not None:
            provider = user_input[CONF_PROVIDER]
            metadata = get_provider_metadata(provider)
            interval = int(user_input[CONF_SCAN_INTERVAL])
            api_key = user_input.get(CONF_API_KEY) or entry.data.get(CONF_API_KEY)
            if metadata.requires_api_key and not api_key:
                errors["base"] = "invalid_auth"
            else:
                error = await self._async_validate_provider(
                    provider, api_key, latitude, longitude
                )
                if error:
                    errors["base"] = error
                else:
                    data = {
                        CONF_PROVIDER: provider,
                        CONF_SCAN_INTERVAL: interval,
                    }
                    if metadata.requires_api_key:
                        data[CONF_API_KEY] = api_key
                    unique_id = f"{provider}_{latitude:.4f}_{longitude:.4f}"
                    return self.async_update_reload_and_abort(
                        entry,
                        unique_id=unique_id,
                        data=data,
                    )
            current_provider = provider
            metadata = get_provider_metadata(current_provider)

        schema: dict[Any, Any] = {
            probatio.Required(
                CONF_PROVIDER, default=entry.data[CONF_PROVIDER]
            ): _provider_selector(),
            probatio.Required(
                CONF_SCAN_INTERVAL,
                default=str(
                    entry.options.get(
                        CONF_SCAN_INTERVAL,
                        entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_REFRESH_INTERVAL),
                    )
                ),
            ): _interval_selector(),
        }
        if metadata.requires_api_key:
            schema[probatio.Optional(CONF_API_KEY)] = TextSelector(
                TextSelectorConfig(type=TextSelectorType.PASSWORD)
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=probatio.Schema(schema),
            errors=errors,
            description_placeholders=self._placeholders(
                metadata, latitude, longitude, elevation, time_zone
            ),
        )

    async def _async_validate_provider(
        self,
        provider_id: str,
        api_key: str | None,
        latitude: float,
        longitude: float,
    ) -> str | None:
        """Validate provider credentials and coverage once during setup."""
        provider = create_provider(
            self.hass,
            provider_id,
            api_key=api_key,
            latitude=latitude,
            longitude=longitude,
        )
        try:
            await provider.async_validate()
        except ProviderAuthError:
            return "invalid_auth"
        except ProviderOutOfCoverageError:
            return "out_of_coverage"
        except ProviderRateLimitError:
            return "rate_limited"
        except ProviderConnectionError:
            return "cannot_connect"
        except Exception:  # noqa: BLE001
            return "unknown"
        return None

    def _placeholders(
        self,
        metadata: Any,
        latitude: float,
        longitude: float,
        elevation: float,
        time_zone: str,
    ) -> dict[str, str]:
        """Build config-flow description placeholders."""
        capabilities = ", ".join(
            name.replace("_", " ")
            for name, enabled in metadata.capabilities.to_dict().items()
            if enabled
        )
        limits = []
        if metadata.hourly_limit is not None:
            limits.append(f"{metadata.hourly_limit}/hour")
        if metadata.daily_limit is not None:
            limits.append(f"{metadata.daily_limit}/day")
        if metadata.monthly_limit is not None:
            limits.append(f"{metadata.monthly_limit}/month")
        return {
            "provider_name": metadata.name,
            "requires_api_key": "Yes" if metadata.requires_api_key else "No",
            "free_tier": metadata.free_tier_summary,
            "limits": ", ".join(limits) if limits else "No published numeric quota",
            "coverage": metadata.coverage,
            "capabilities": capabilities,
            "docs_url": metadata.docs_url,
            "pricing_url": metadata.pricing_url,
            "latitude": f"{latitude:.4f}",
            "longitude": f"{longitude:.4f}",
            "elevation": str(elevation),
            "time_zone": time_zone,
            "recommendation": RECOMMENDATION,
        }


def _format_timestamp(value: datetime | None) -> str:
    """Format a stored timestamp for options-flow descriptions."""
    if value is None:
        return "Never"
    return dt_util.as_utc(value).strftime("%Y-%m-%d %H:%M:%S UTC")


class ClimoOptionsFlow(OptionsFlow):
    """Handle Climo options."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options menu."""
        return self.async_show_menu(
            step_id="init",
            menu_options=["settings", "manual_refresh"],
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Update the refresh interval."""
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])}
            )

        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_REFRESH_INTERVAL),
        )
        return self.async_show_form(
            step_id="settings",
            data_schema=probatio.Schema(
                {
                    probatio.Required(
                        CONF_SCAN_INTERVAL, default=str(current)
                    ): _interval_selector()
                }
            ),
            description_placeholders={"recommendation": RECOMMENDATION},
        )

    async def async_step_manual_refresh(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm and run a single manual weather refresh."""
        coordinator = self._coordinator()
        if coordinator is None:
            return self.async_abort(reason="not_loaded")

        errors: dict[str, str] = {}
        placeholders = self._manual_refresh_placeholders(coordinator)

        if user_input is not None:
            if user_input.get("confirm") is not True:
                errors["base"] = "confirmation_required"
            else:
                try:
                    await coordinator.async_manual_refresh()
                except ManualRefreshInProgressError:
                    errors["base"] = "refresh_in_progress"
                except ManualRefreshBlockedError as err:
                    if err.reason == "backoff":
                        errors["base"] = "rate_limited"
                    else:
                        errors["base"] = "quota_exceeded"
                except ManualRefreshFailedError as err:
                    errors["base"] = "refresh_failed"
                    placeholders["error"] = err.message
                else:
                    return self.async_abort(reason="manual_refresh_successful")

        return self.async_show_form(
            step_id="manual_refresh",
            data_schema=probatio.Schema(
                {probatio.Required("confirm", default=False): BooleanSelector()}
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _coordinator(self) -> ClimoCoordinator | None:
        """Return the loaded coordinator for this config entry."""
        return getattr(self.config_entry, "runtime_data", None)

    def _manual_refresh_placeholders(
        self, coordinator: ClimoCoordinator
    ) -> dict[str, str]:
        """Build confirmation-step description placeholders."""
        metadata = get_provider_metadata(coordinator.provider_id)
        return {
            "provider_name": metadata.name,
            "last_request_at": _format_timestamp(coordinator.last_request_at),
            "error": "",
        }
