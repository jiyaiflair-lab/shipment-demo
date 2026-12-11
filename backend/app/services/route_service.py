"""OSRM public European highway routing service with in-memory corridor caching."""

from typing import Any, Optional

from .http_client import get_http_client
from .weather_service import HUB_COORDS

OSRM_BASE_URL = "https://router.project-osrm.org/route/v1/driving"
_ROUTE_CACHE: dict[str, dict[str, Any]] = {}


def parse_osrm_response(
    origin_id: str,
    dest_id: str,
    payload: dict[str, Any],
) -> Optional[dict[str, Any]]:
    """Convert an OSRM GeoJSON route payload into Leaflet [lat, lon] coordinates."""
    routes = payload.get("routes") or []
    if not routes:
        return None
    best = routes[0]
    raw_coords = (best.get("geometry") or {}).get("coordinates") or []
    if len(raw_coords) < 2:
        return None

    # OSRM returns [lon, lat]; Leaflet expects [lat, lon]
    lat_lons = [[round(float(pt[1]), 5), round(float(pt[0]), 5)] for pt in raw_coords if len(pt) >= 2]
    if len(lat_lons) < 2:
        return None

    return {
        "key": f"{origin_id}->{dest_id}",
        "originId": origin_id,
        "destId": dest_id,
        "coords": lat_lons,
        "distanceKm": round(float(best.get("distance", 0.0)) / 1000.0, 1),
        "durationHrs": round(float(best.get("duration", 0.0)) / 3600.0, 1),
        "source": "osrm",
    }


def get_road_route(origin_id: str, dest_id: str) -> Optional[dict[str, Any]]:
    """Fetch and cache real European driving highway geometry between two hubs from OSRM."""
    key = f"{origin_id}->{dest_id}"
    if key in _ROUTE_CACHE:
        return _ROUTE_CACHE[key]

    orig = HUB_COORDS.get(origin_id)
    dest = HUB_COORDS.get(dest_id)
    if not orig or not dest or origin_id == dest_id:
        return None

    lat1, lon1, _ = orig
    lat2, lon2, _ = dest
    url = f"{OSRM_BASE_URL}/{lon1},{lat1};{lon2},{lat2}"

    try:
        resp = get_http_client().get(
            url,
            params={"overview": "simplified", "geometries": "geojson"},
            timeout=4.0,
        )
        resp.raise_for_status()
        parsed = parse_osrm_response(origin_id, dest_id, resp.json())
        if parsed:
            _ROUTE_CACHE[key] = parsed
            return parsed
    except Exception as exc:
        print(f"[OSRM Fallback] {key}: {type(exc).__name__}")

    return None


def get_active_road_corridors(shipments) -> list[dict[str, Any]]:
    """Resolve OSRM highway geometries for all unique active Road shipment corridors."""
    seen: set[str] = set()
    corridors: list[dict[str, Any]] = []
    for shp in shipments:
        if getattr(shp, "mode", None) != "Road" or getattr(shp, "status", None) == "Delivered":
            continue
        key = f"{shp.origin_id}->{shp.dest_id}"
        if key in seen:
            continue
        seen.add(key)
        route = get_road_route(shp.origin_id, shp.dest_id)
        if route:
            corridors.append(route)
    return corridors
