"""Map provider weather codes and text to Home Assistant conditions."""

from __future__ import annotations

from homeassistant.components.weather.const import (
    ATTR_CONDITION_CLEAR_NIGHT,
    ATTR_CONDITION_CLOUDY,
    ATTR_CONDITION_EXCEPTIONAL,
    ATTR_CONDITION_FOG,
    ATTR_CONDITION_HAIL,
    ATTR_CONDITION_LIGHTNING,
    ATTR_CONDITION_LIGHTNING_RAINY,
    ATTR_CONDITION_PARTLYCLOUDY,
    ATTR_CONDITION_POURING,
    ATTR_CONDITION_RAINY,
    ATTR_CONDITION_SNOWY,
    ATTR_CONDITION_SNOWY_RAINY,
    ATTR_CONDITION_SUNNY,
    ATTR_CONDITION_WINDY,
)

WEATHERAPI_CONDITIONS: dict[int, str] = {
    1000: ATTR_CONDITION_SUNNY,
    1003: ATTR_CONDITION_PARTLYCLOUDY,
    1006: ATTR_CONDITION_CLOUDY,
    1009: ATTR_CONDITION_CLOUDY,
    1030: ATTR_CONDITION_FOG,
    1063: ATTR_CONDITION_RAINY,
    1066: ATTR_CONDITION_SNOWY,
    1069: ATTR_CONDITION_SNOWY_RAINY,
    1072: ATTR_CONDITION_RAINY,
    1087: ATTR_CONDITION_LIGHTNING,
    1114: ATTR_CONDITION_SNOWY,
    1117: ATTR_CONDITION_SNOWY,
    1135: ATTR_CONDITION_FOG,
    1147: ATTR_CONDITION_FOG,
    1150: ATTR_CONDITION_RAINY,
    1153: ATTR_CONDITION_RAINY,
    1168: ATTR_CONDITION_RAINY,
    1171: ATTR_CONDITION_RAINY,
    1180: ATTR_CONDITION_RAINY,
    1183: ATTR_CONDITION_RAINY,
    1186: ATTR_CONDITION_RAINY,
    1189: ATTR_CONDITION_RAINY,
    1192: ATTR_CONDITION_POURING,
    1195: ATTR_CONDITION_POURING,
    1198: ATTR_CONDITION_RAINY,
    1201: ATTR_CONDITION_RAINY,
    1204: ATTR_CONDITION_SNOWY_RAINY,
    1207: ATTR_CONDITION_SNOWY_RAINY,
    1210: ATTR_CONDITION_SNOWY,
    1213: ATTR_CONDITION_SNOWY,
    1216: ATTR_CONDITION_SNOWY,
    1219: ATTR_CONDITION_SNOWY,
    1222: ATTR_CONDITION_SNOWY,
    1225: ATTR_CONDITION_SNOWY,
    1237: ATTR_CONDITION_HAIL,
    1240: ATTR_CONDITION_RAINY,
    1243: ATTR_CONDITION_POURING,
    1246: ATTR_CONDITION_POURING,
    1249: ATTR_CONDITION_SNOWY_RAINY,
    1252: ATTR_CONDITION_SNOWY_RAINY,
    1255: ATTR_CONDITION_SNOWY,
    1258: ATTR_CONDITION_SNOWY,
    1261: ATTR_CONDITION_HAIL,
    1264: ATTR_CONDITION_HAIL,
    1273: ATTR_CONDITION_LIGHTNING_RAINY,
    1276: ATTR_CONDITION_LIGHTNING_RAINY,
    1279: ATTR_CONDITION_LIGHTNING,
    1282: ATTR_CONDITION_LIGHTNING,
}

TOMORROW_IO_CONDITIONS: dict[int, str] = {
    1000: ATTR_CONDITION_SUNNY,
    1100: ATTR_CONDITION_SUNNY,
    1101: ATTR_CONDITION_PARTLYCLOUDY,
    1102: ATTR_CONDITION_PARTLYCLOUDY,
    1001: ATTR_CONDITION_CLOUDY,
    2000: ATTR_CONDITION_FOG,
    2100: ATTR_CONDITION_FOG,
    4000: ATTR_CONDITION_RAINY,
    4001: ATTR_CONDITION_RAINY,
    4200: ATTR_CONDITION_RAINY,
    4201: ATTR_CONDITION_POURING,
    5000: ATTR_CONDITION_SNOWY,
    5001: ATTR_CONDITION_SNOWY,
    5100: ATTR_CONDITION_SNOWY,
    5101: ATTR_CONDITION_SNOWY,
    6000: ATTR_CONDITION_RAINY,
    6001: ATTR_CONDITION_RAINY,
    6200: ATTR_CONDITION_RAINY,
    6201: ATTR_CONDITION_RAINY,
    7000: ATTR_CONDITION_HAIL,
    7101: ATTR_CONDITION_HAIL,
    7102: ATTR_CONDITION_HAIL,
    8000: ATTR_CONDITION_LIGHTNING_RAINY,
}


def weatherapi_condition(code: int | None, is_day: bool | None) -> str | None:
    """Map a WeatherAPI condition code to a Home Assistant condition."""
    if code is None:
        return None
    condition = WEATHERAPI_CONDITIONS.get(code)
    if condition == ATTR_CONDITION_SUNNY and is_day is False:
        return ATTR_CONDITION_CLEAR_NIGHT
    return condition


def tomorrow_io_condition(code: int | None, is_day: bool | None = None) -> str | None:
    """Map a Tomorrow.io weatherCode to a Home Assistant condition."""
    if code is None:
        return None
    condition = TOMORROW_IO_CONDITIONS.get(code)
    if condition == ATTR_CONDITION_SUNNY and is_day is False:
        return ATTR_CONDITION_CLEAR_NIGHT
    if condition is None and 1103 <= code <= 8003:
        # Mixed daily codes: prefer the precipitation or cloud half when known.
        if 4200 <= code <= 4299:
            return ATTR_CONDITION_RAINY
        if 5000 <= code <= 5199:
            return ATTR_CONDITION_SNOWY
        if 6000 <= code <= 6299:
            return ATTR_CONDITION_RAINY
        if 2000 <= code <= 2199:
            return ATTR_CONDITION_FOG
        if 8000 <= code <= 8099:
            return ATTR_CONDITION_LIGHTNING_RAINY
        return ATTR_CONDITION_PARTLYCLOUDY
    return condition


def openweather_condition(code: int | None, icon: str | None = None) -> str | None:
    """Map an OpenWeather condition ID to a Home Assistant condition."""
    if code is None:
        return None
    night = bool(icon and icon.endswith("n"))
    if 200 <= code <= 232:
        return ATTR_CONDITION_LIGHTNING_RAINY
    if 300 <= code <= 321:
        return ATTR_CONDITION_RAINY
    if code in {502, 503, 504, 522, 531}:
        return ATTR_CONDITION_POURING
    if 500 <= code <= 531:
        return ATTR_CONDITION_RAINY
    if code in {611, 612, 613, 615, 616}:
        return ATTR_CONDITION_SNOWY_RAINY
    if 600 <= code <= 622:
        return ATTR_CONDITION_SNOWY
    if code in {701, 711, 721, 731, 741, 751, 761, 762}:
        return ATTR_CONDITION_FOG
    if code in {771, 781}:
        return ATTR_CONDITION_EXCEPTIONAL
    if code == 800:
        return ATTR_CONDITION_CLEAR_NIGHT if night else ATTR_CONDITION_SUNNY
    if code == 801:
        return ATTR_CONDITION_PARTLYCLOUDY
    if 802 <= code <= 804:
        return ATTR_CONDITION_CLOUDY
    return None


def text_condition(text: str | None, is_day: bool | None = None) -> str | None:
    """Map free-text provider conditions to Home Assistant conditions."""
    if not text:
        return None
    lowered = text.lower()
    if any(token in lowered for token in ("thunder", "tstm", "lightning")):
        if "rain" in lowered or "shower" in lowered:
            return ATTR_CONDITION_LIGHTNING_RAINY
        return ATTR_CONDITION_LIGHTNING
    if any(token in lowered for token in ("hail", "ice pellet", "sleet")):
        if "rain" in lowered:
            return ATTR_CONDITION_SNOWY_RAINY
        return ATTR_CONDITION_HAIL
    if "snow" in lowered and "rain" in lowered:
        return ATTR_CONDITION_SNOWY_RAINY
    if any(token in lowered for token in ("blizzard", "snow", "flurr")):
        return ATTR_CONDITION_SNOWY
    if any(token in lowered for token in ("pour", "heavy rain", "downpour")):
        return ATTR_CONDITION_POURING
    if any(token in lowered for token in ("rain", "drizzle", "shower")):
        return ATTR_CONDITION_RAINY
    if any(token in lowered for token in ("fog", "mist", "haze")):
        return ATTR_CONDITION_FOG
    if "wind" in lowered:
        return ATTR_CONDITION_WINDY
    if any(token in lowered for token in ("overcast", "cloudy")):
        if "partly" in lowered or "mostly clear" in lowered or "few" in lowered:
            return ATTR_CONDITION_PARTLYCLOUDY
        return ATTR_CONDITION_CLOUDY
    if any(token in lowered for token in ("partly", "mostly sunny", "mostly clear")):
        return ATTR_CONDITION_PARTLYCLOUDY
    if any(token in lowered for token in ("sunny", "clear")):
        if is_day is False or "night" in lowered:
            return ATTR_CONDITION_CLEAR_NIGHT
        return ATTR_CONDITION_SUNNY
    return None


def visual_crossing_condition(icon: str | None, conditions: str | None) -> str | None:
    """Map Visual Crossing icon/conditions to a Home Assistant condition."""
    mapping = {
        "clear-day": ATTR_CONDITION_SUNNY,
        "clear-night": ATTR_CONDITION_CLEAR_NIGHT,
        "partly-cloudy-day": ATTR_CONDITION_PARTLYCLOUDY,
        "partly-cloudy-night": ATTR_CONDITION_PARTLYCLOUDY,
        "cloudy": ATTR_CONDITION_CLOUDY,
        "rain": ATTR_CONDITION_RAINY,
        "showers-day": ATTR_CONDITION_RAINY,
        "showers-night": ATTR_CONDITION_RAINY,
        "thunder-rain": ATTR_CONDITION_LIGHTNING_RAINY,
        "thunder-showers-day": ATTR_CONDITION_LIGHTNING_RAINY,
        "thunder-showers-night": ATTR_CONDITION_LIGHTNING_RAINY,
        "snow": ATTR_CONDITION_SNOWY,
        "snow-showers-day": ATTR_CONDITION_SNOWY,
        "snow-showers-night": ATTR_CONDITION_SNOWY,
        "fog": ATTR_CONDITION_FOG,
        "wind": ATTR_CONDITION_WINDY,
    }
    if icon and icon in mapping:
        return mapping[icon]
    return text_condition(conditions)
