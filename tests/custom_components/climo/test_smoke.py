"""Smoke tests for Climo packaging metadata."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[3]
MANIFEST_PATH = ROOT / "custom_components" / "climo" / "manifest.json"
HACS_PATH = ROOT / "hacs.json"
CONST_PATH = ROOT / "custom_components" / "climo" / "const.py"


def _load_const() -> ModuleType:
    """Load const.py without importing the Home Assistant package entry point."""
    spec = importlib.util.spec_from_file_location("climo_const", CONST_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_manifest_metadata() -> None:
    """The integration manifest exposes the expected Climo metadata."""
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    assert manifest["domain"] == "climo"
    assert manifest["name"] == "Climo"
    assert manifest["version"] == "0.1.0"
    assert manifest["codeowners"] == ["@pixelat3"]
    assert manifest["config_flow"] is True
    assert manifest["documentation"] == "https://github.com/pixelat3/climo"
    assert manifest["issue_tracker"] == "https://github.com/pixelat3/climo/issues"
    assert manifest["integration_type"] == "service"
    assert manifest["iot_class"] == "cloud_polling"
    assert manifest["requirements"] == []


def test_hacs_metadata() -> None:
    """HACS packaging declares the Climo name and minimum Home Assistant version."""
    hacs = json.loads(HACS_PATH.read_text(encoding="utf-8"))

    assert hacs["name"] == "Climo"
    assert hacs["homeassistant"] == "2026.12.0"


def test_const_domain_providers_and_refresh_intervals() -> None:
    """Domain, provider IDs, and refresh interval constants stay stable."""
    const = _load_const()

    assert const.DOMAIN == "climo"
    assert const.DEFAULT_REFRESH_INTERVAL == 10
    assert const.REFRESH_INTERVALS == (1, 2, 5, 10, 15, 20, 30, 45, 60)
    assert const.DEFAULT_REFRESH_INTERVAL in const.REFRESH_INTERVALS
    assert const.PROVIDERS == (
        const.PROVIDER_WEATHERAPI,
        const.PROVIDER_NOAA,
        const.PROVIDER_TOMORROW_IO,
        const.PROVIDER_OPENWEATHER,
        const.PROVIDER_VISUAL_CROSSING,
    )
    assert const.PROVIDER_WEATHERAPI == "weatherapi"
    assert const.PROVIDER_NOAA == "noaa"
    assert const.PROVIDER_TOMORROW_IO == "tomorrow_io"
    assert const.PROVIDER_OPENWEATHER == "openweather"
    assert const.PROVIDER_VISUAL_CROSSING == "visual_crossing"
