"""OpenWeatherMap live European corridor weather service with 15-minute cache."""

import time
from typing import Any, Optional

from ..config import settings
from .http_client import get_http_client

# Real coordinates for the 8 European hubs + Brenner Pass Alpine corridor
HUB_COORDS: dict[str, tuple[float, float, str]] = {
    "NL-RTM": (51.9244, 4.4777, "Rotterdam"),
    "BE-ANR": (51.2194, 4.4025, "Antwerp"),
    "DE-HAM": (53.5511, 9.9937, "Hamburg"),
    "DE-FRA": (50.1109, 8.6821, "Frankfurt"),
    "FR-LYS": (45.7640, 4.8357, "Lyon"),
    "IT-MIL": (45.4642, 9.1900, "Milan"),
    "ES-MAD": (40.4168, -3.7038, "Madrid"),
    "PL-GDN": (54.3520, 18.6466, "Gdańsk"),
    "BRENNER": (47.0036, 11.5089, "Brenner Pass"),
}

# 15-minute in-memory cache per hub_id
_WEATHER_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SECS = 900.0


def openweather_configured() -> bool:
    key = (settings.openweather_api_key or "").strip().strip('"').strip("'")
    return bool(key)


def _clean_key() -> str:
    return (settings.openweather_api_key or "").strip().strip('"').strip("'")


def compute_weather_severity(payload: dict[str, Any]) -> float:
    """Convert OpenWeatherMap telemetry into a 0.5-9.8 severity index for XGBoost."""
    weather_list = payload.get("weather") or [{}]
    wid = int(weather_list[0].get("id", 800))
    wind_ms = float((payload.get("wind") or {}).get("speed", 0.0))
    vis_m = float(payload.get("visibility", 10000))
    rain_1h = float((payload.get("rain") or {}).get("1h", 0.0))
    snow_1h = float((payload.get("snow") or {}).get("1h", 0.0))
    temp_c = float((payload.get("main") or {}).get("temp", 12.0))

    score = 0.8  # clear baseline

    # Weather condition group weights
    if 200 <= wid < 300:       # Thunderstorm
        score += 4.2
    elif 600 <= wid < 700:     # Snow
        score += 4.6
    elif 500 <= wid < 600:     # Rain
        score += 2.2 if wid < 502 else 3.6
    elif 300 <= wid < 400:     # Drizzle
        score += 1.4
    elif 700 <= wid < 800:     # Fog / Mist / Haze
        score += 2.6 if wid in (741, 701) else 1.8
    elif wid >= 803:           # Overcast clouds
        score += 0.5

    # Wind impact
    if wind_ms >= 14.0:
        score += 2.5
    elif wind_ms >= 9.0:
        score += 1.5
    elif wind_ms >= 6.0:
        score += 0.6

    # Visibility impact (fog / blizzard)
    if vis_m <= 1000:
        score += 2.4
    elif vis_m <= 3000:
        score += 1.3
    elif vis_m <= 6000:
        score += 0.5

    # Precipitation volume & freezing risk
    score += min(1.8, rain_1h * 0.4 + snow_1h * 0.8)
    if temp_c <= 0.0 and (rain_1h > 0 or snow_1h > 0 or 500 <= wid < 700):
        score += 0.8

    return round(max(0.5, min(9.8, score)), 1)


def fetch_hub_weather(hub_id: str) -> Optional[dict[str, Any]]:
    """Fetch current weather for a European hub (cached for 15 minutes)."""
    if not openweather_configured() or hub_id not in HUB_COORDS:
        return None

    now = time.monotonic()
    cached = _WEATHER_CACHE.get(hub_id)
    if cached is not None and (now - cached[0]) <= _CACHE_TTL_SECS:
        return cached[1]

    lat, lon, label = HUB_COORDS[hub_id]
    resp = get_http_client().get(
        "https://api.openweathermap.org/data/2.5/weather",
        params={"lat": lat, "lon": lon, "appid": _clean_key(), "units": "metric"},
        timeout=6.0,
    )
    resp.raise_for_status()
    data = resp.json()

    weather_info = (data.get("weather") or [{}])[0]
    condition = str(weather_info.get("description", "clear")).title()
    temp_c = round(float((data.get("main") or {}).get("temp", 10.0)), 1)
    wind_ms = round(float((data.get("wind") or {}).get("speed", 0.0)), 1)
    vis_km = round(float(data.get("visibility", 10000)) / 1000.0, 1)
    severity = compute_weather_severity(data)

    parsed = {
        "hubId": hub_id,
        "hubName": label,
        "condition": condition,
        "tempC": temp_c,
        "windMs": wind_ms,
        "visibilityKm": vis_km,
        "severity": severity,
        "signalText": f"Live OpenWeather ({label}): {condition}, {temp_c}°C, Wind {wind_ms} m/s, Vis {vis_km} km",
    }
    _WEATHER_CACHE[hub_id] = (now, parsed)
    return parsed


def get_shipment_live_weather(shipment) -> Optional[dict[str, Any]]:
    """Select the primary weather checkpoint for a European shipment."""
    if not openweather_configured():
        return None
    if shipment.id == "SHP-4092":
        return fetch_hub_weather("BRENNER")
    if shipment.id == "SHP-4108":
        return fetch_hub_weather("NL-RTM")
    return fetch_hub_weather(shipment.dest_id) or fetch_hub_weather(shipment.origin_id)


def list_europe_hub_weather() -> dict[str, Any]:
    """Return live weather snapshot across European hubs if key is configured."""
    if not openweather_configured():
        return {"configured": False, "hubs": [], "error": "OPENWEATHER_API_KEY not set"}

    results = []
    errors = []
    for hub_id in HUB_COORDS:
        try:
            item = fetch_hub_weather(hub_id)
            if item:
                results.append(item)
        except Exception as exc:
            errors.append(f"{hub_id}: {type(exc).__name__}")
    return {
        "configured": True,
        "hubs": results,
        "error": "; ".join(errors) if errors else None,
    }
