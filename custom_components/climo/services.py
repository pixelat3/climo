"""Actions for the Climo integration."""

from __future__ import annotations

import probatio
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import service

from .const import ATTR_CONFIRM, ATTR_ENTRY_ID, DOMAIN, SERVICE_MANUAL_REFRESH
from .coordinator import (
    ClimoCoordinator,
    ManualRefreshBlockedError,
    ManualRefreshFailedError,
    ManualRefreshInProgressError,
)

MANUAL_REFRESH_SCHEMA = probatio.Schema(
    {
        probatio.Optional(ATTR_ENTRY_ID): cv.string,
        probatio.Required(ATTR_CONFIRM, default=False): cv.boolean,
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions of the Climo integration."""

    async def async_handle_manual_refresh(call: ServiceCall) -> None:
        """Refresh weather once after an explicit confirmation."""
        if call.data.get(ATTR_CONFIRM) is not True:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="confirmation_required",
            )

        entry = service.async_get_config_entry(
            hass, DOMAIN, call.data.get(ATTR_ENTRY_ID)
        )
        coordinator: ClimoCoordinator = entry.runtime_data
        try:
            await coordinator.async_manual_refresh()
        except ManualRefreshInProgressError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="refresh_in_progress",
            ) from err
        except ManualRefreshBlockedError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="refresh_blocked",
                translation_placeholders={"reason": err.reason},
            ) from err
        except ManualRefreshFailedError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="refresh_failed",
                translation_placeholders={"error": err.message},
            ) from err

    hass.services.async_register(
        DOMAIN,
        SERVICE_MANUAL_REFRESH,
        async_handle_manual_refresh,
        schema=MANUAL_REFRESH_SCHEMA,
    )
