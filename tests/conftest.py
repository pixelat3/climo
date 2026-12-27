"""Shared fixtures for Climo tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from homeassistant.core import HomeAssistant

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def configure_home_location(hass: HomeAssistant) -> None:
    """Give every test a valid Home Assistant home location."""
    hass.config.latitude = 38.8894
    hass.config.longitude = -77.0352
    hass.config.elevation = 10
    hass.config.time_zone = "America/New_York"
