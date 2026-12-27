"""Shared HTTP mocks and payloads for Climo tests."""

from __future__ import annotations

import re
from typing import Any

WEATHERAPI_PAYLOAD: dict[str, Any] = {
    "location": {"tz_id": "America/New_York"},
    "current": {
        "temp_c": 21.5,
        "feelslike_c": 20.1,
        "humidity": 55,
        "pressure_mb": 1012,
        "wind_kph": 12.2,
        "wind_degree": 180,
        "gust_kph": 18.0,
        "uv": 4.0,
        "vis_km": 16.0,
        "cloud": 40,
        "precip_mm": 0.0,
        "dewpoint_c": 12.0,
        "is_day": 1,
        "condition": {"code": 1000, "icon": "//cdn.weatherapi.com/sunny.png"},
    },
    "forecast": {
        "forecastday": [
            {
                "date": "2026-12-27",
                "day": {
                    "maxtemp_c": 22.0,
                    "mintemp_c": 10.0,
                    "totalprecip_mm": 0.2,
                    "daily_chance_of_rain": 20,
                    "maxwind_kph": 15.0,
                    "avghumidity": 50,
                    "uv": 4.0,
                    "condition": {"code": 1003},
                },
                "astro": {"sunrise": "07:20 AM", "sunset": "04:50 PM"},
                "hour": [
                    {
                        "time": "2026-12-27T12:00:00+00:00",
                        "temp_c": 21.0,
                        "precip_mm": 0.0,
                        "chance_of_rain": 10,
                        "wind_kph": 11.0,
                        "gust_kph": 16.0,
                        "wind_degree": 170,
                        "humidity": 54,
                        "cloud": 30,
                        "uv": 3.0,
                        "pressure_mb": 1013,
                        "dewpoint_c": 11.5,
                        "is_day": 1,
                        "condition": {"code": 1000},
                    }
                ],
            }
        ]
    },
    "alerts": {
        "alert": [
            {
                "event": "Wind Advisory",
                "headline": "Wind Advisory",
                "severity": "Moderate",
                "desc": "Windy",
                "effective": "2026-12-27T10:00:00+00:00",
                "expires": "2026-12-27T18:00:00+00:00",
                "sender_name": "NWS",
            }
        ]
    },
}

TOMORROW_PAYLOAD: dict[str, Any] = {
    "timelines": {
        "hourly": [
            {
                "time": "2026-12-27T12:00:00Z",
                "values": {
                    "temperature": 18.0,
                    "temperatureApparent": 17.0,
                    "humidity": 60,
                    "pressureSurfaceLevel": 1010,
                    "windSpeed": 3.0,
                    "windDirection": 90,
                    "windGust": 5.0,
                    "uvIndex": 2,
                    "visibility": 12,
                    "cloudCover": 20,
                    "rainIntensity": 0,
                    "rainAccumulation": 0,
                    "precipitationProbability": 5,
                    "dewPoint": 9,
                    "weatherCode": 1101,
                },
            }
        ],
        "daily": [
            {
                "time": "2026-12-27T06:00:00Z",
                "values": {
                    "temperatureMax": 19.0,
                    "temperatureMin": 8.0,
                    "rainAccumulation": 0.1,
                    "precipitationProbability": 10,
                    "windSpeedMax": 4.0,
                    "weatherCodeMax": 1000,
                },
            }
        ],
    }
}

OPENWEATHER_CURRENT: dict[str, Any] = {
    "weather": [{"id": 800, "icon": "01d"}],
    "main": {"temp": 16.0, "feels_like": 15.0, "humidity": 48, "pressure": 1015},
    "wind": {"speed": 2.5, "deg": 200, "gust": 4.0},
    "clouds": {"all": 10},
    "visibility": 10000,
    "sys": {"sunrise": 1798358400, "sunset": 1798394400},
}

OPENWEATHER_FORECAST: dict[str, Any] = {
    "list": [
        {
            "dt": 1798372800,
            "dt_txt": "2026-12-27 12:00:00",
            "main": {"temp": 16.5, "humidity": 47, "pressure": 1014},
            "weather": [{"id": 801, "icon": "02d"}],
            "clouds": {"all": 20},
            "wind": {"speed": 2.0, "deg": 210, "gust": 3.5},
            "pop": 0.15,
            "sys": {"pod": "d"},
        },
        {
            "dt": 1798383600,
            "dt_txt": "2026-12-27 15:00:00",
            "main": {"temp": 17.0, "humidity": 45, "pressure": 1013},
            "weather": [{"id": 800, "icon": "01d"}],
            "clouds": {"all": 5},
            "wind": {"speed": 2.2, "deg": 220},
            "pop": 0.05,
            "sys": {"pod": "d"},
        },
    ]
}

VISUAL_CROSSING_PAYLOAD: dict[str, Any] = {
    "queryCost": 1,
    "currentConditions": {
        "temp": 14.0,
        "feelslike": 13.0,
        "humidity": 70,
        "pressure": 1008,
        "windspeed": 9.0,
        "winddir": 250,
        "windgust": 14.0,
        "uvindex": 1,
        "visibility": 15,
        "cloudcover": 80,
        "precip": 0.0,
        "dew": 8.0,
        "icon": "cloudy",
        "conditions": "Cloudy",
        "sunrise": "07:21:00",
        "sunset": "16:51:00",
    },
    "days": [
        {
            "datetime": "2026-12-27",
            "tempmax": 15.0,
            "tempmin": 6.0,
            "precip": 0.0,
            "precipprob": 10,
            "windspeed": 10.0,
            "windgust": 16.0,
            "winddir": 240,
            "humidity": 68,
            "cloudcover": 75,
            "uvindex": 2,
            "pressure": 1009,
            "dew": 7.5,
            "icon": "partly-cloudy-day",
            "conditions": "Partially cloudy",
            "sunrise": "07:21:00",
            "sunset": "16:51:00",
            "hours": [
                {
                    "datetime": "12:00:00",
                    "temp": 14.5,
                    "precip": 0.0,
                    "precipprob": 5,
                    "windspeed": 9.5,
                    "windgust": 13.0,
                    "winddir": 245,
                    "humidity": 69,
                    "cloudcover": 70,
                    "uvindex": 1,
                    "pressure": 1008,
                    "dew": 8.0,
                    "icon": "cloudy",
                    "conditions": "Cloudy",
                }
            ],
        }
    ],
    "alerts": [
        {
            "event": "Frost Advisory",
            "headline": "Frost Advisory",
            "severity": "Minor",
            "description": "Frost possible",
            "onset": "2026-12-28T05:00:00+00:00",
            "ends": "2026-12-28T12:00:00+00:00",
            "sender": "NWS",
        }
    ],
}

NOAA_POINTS = {
    "properties": {
        "forecast": "https://api.weather.gov/gridpoints/LWX/96,70/forecast",
        "forecastHourly": "https://api.weather.gov/gridpoints/LWX/96,70/forecast/hourly",
        "observationStations": "https://api.weather.gov/gridpoints/LWX/96,70/stations",
    }
}

NOAA_STATIONS = {"features": [{"properties": {"stationIdentifier": "KDCA"}}]}

NOAA_FORECAST = {
    "properties": {
        "periods": [
            {
                "startTime": "2026-12-27T12:00:00+00:00",
                "isDaytime": True,
                "temperature": 8,
                "probabilityOfPrecipitation": {"value": 10},
                "windSpeed": "12 km/h",
                "windDirection": "NW",
                "shortForecast": "Partly Sunny",
            },
            {
                "startTime": "2026-12-27T23:00:00+00:00",
                "isDaytime": False,
                "temperature": 1,
                "probabilityOfPrecipitation": {"value": 5},
                "windSpeed": "8 km/h",
                "windDirection": "N",
                "shortForecast": "Clear",
            },
        ]
    }
}

NOAA_HOURLY = {
    "properties": {
        "periods": [
            {
                "startTime": "2026-12-27T12:00:00+00:00",
                "isDaytime": True,
                "temperature": 7,
                "probabilityOfPrecipitation": {"value": 8},
                "windSpeed": "10 km/h",
                "windDirection": "NW",
                "relativeHumidity": {"value": 50},
                "dewpoint": {"value": -1},
                "shortForecast": "Sunny",
            }
        ]
    }
}

NOAA_OBSERVATION = {
    "properties": {
        "temperature": {"value": 6.5},
        "dewpoint": {"value": -0.5},
        "relativeHumidity": {"value": 52},
        "barometricPressure": {"value": 101200},
        "windSpeed": {"value": 11.0},
        "windGust": {"value": None},
        "windDirection": {"value": 310},
        "visibility": {"value": 16090},
        "heatIndex": {"value": None},
        "windChill": {"value": 4.0},
        "precipitationLastHour": {"value": None},
        "textDescription": "Sunny",
    }
}

NOAA_ALERTS = {
    "features": [
        {
            "properties": {
                "event": "Frost Advisory",
                "headline": "Frost Advisory",
                "severity": "Minor",
                "description": "Frost",
                "effective": "2026-12-28T05:00:00+00:00",
                "expires": "2026-12-28T12:00:00+00:00",
                "senderName": "NWS Baltimore",
            }
        }
    ]
}


def mock_weatherapi(aioclient_mock, payload: dict[str, Any] | None = None) -> None:
    """Mock a successful WeatherAPI.com refresh."""
    aioclient_mock.get(
        re.compile(r"https://api\.weatherapi\.com/v1/forecast\.json.*"),
        json=payload or WEATHERAPI_PAYLOAD,
        headers={"X-RateLimit-Limit": "10", "X-RateLimit-Remaining": "9"},
    )


def mock_tomorrow(aioclient_mock, payload: dict[str, Any] | None = None) -> None:
    """Mock a successful Tomorrow.io refresh."""
    aioclient_mock.get(
        re.compile(r"https://api\.tomorrow\.io/v4/weather/forecast.*"),
        json=payload or TOMORROW_PAYLOAD,
    )


def mock_openweather(aioclient_mock) -> None:
    """Mock successful OpenWeather 2.5 refreshes."""
    aioclient_mock.get(
        re.compile(r"https://api\.openweathermap\.org/data/2\.5/weather.*"),
        json=OPENWEATHER_CURRENT,
    )
    aioclient_mock.get(
        re.compile(r"https://api\.openweathermap\.org/data/2\.5/forecast.*"),
        json=OPENWEATHER_FORECAST,
    )


def mock_visual_crossing(aioclient_mock, payload: dict[str, Any] | None = None) -> None:
    """Mock a successful Visual Crossing refresh."""
    aioclient_mock.get(
        re.compile(
            r"https://weather\.visualcrossing\.com/VisualCrossingWebServices/rest/services/timeline/.*"
        ),
        json=payload or VISUAL_CROSSING_PAYLOAD,
    )


def mock_noaa(aioclient_mock) -> None:
    """Mock a successful NOAA refresh."""
    aioclient_mock.get(
        re.compile(r"https://api\.weather\.gov/points/.*"),
        json=NOAA_POINTS,
    )
    aioclient_mock.get(
        "https://api.weather.gov/gridpoints/LWX/96,70/stations",
        json=NOAA_STATIONS,
    )
    aioclient_mock.get(
        re.compile(
            r"https://api\.weather\.gov/gridpoints/LWX/96,70/forecast\?units=si"
        ),
        json=NOAA_FORECAST,
    )
    aioclient_mock.get(
        re.compile(
            r"https://api\.weather\.gov/gridpoints/LWX/96,70/forecast/hourly\?units=si"
        ),
        json=NOAA_HOURLY,
    )
    aioclient_mock.get(
        "https://api.weather.gov/stations/KDCA/observations/latest",
        json=NOAA_OBSERVATION,
    )
    aioclient_mock.get(
        re.compile(r"https://api\.weather\.gov/alerts/active.*"),
        json=NOAA_ALERTS,
    )


def mock_provider(aioclient_mock, provider: str) -> None:
    """Mock the HTTP endpoints for a provider."""
    {
        "weatherapi": mock_weatherapi,
        "tomorrow_io": mock_tomorrow,
        "openweather": mock_openweather,
        "visual_crossing": mock_visual_crossing,
        "noaa": mock_noaa,
    }[provider](aioclient_mock)
