
import hashlib
import json
import math
import os
import requests

from dotenv import load_dotenv
from django.core.cache import cache


load_dotenv()

OVERTURE_URL = "https://api.overturemapsapi.com/places"
EARTH_RADIUS_KM = 6371
SEARCH_RADIUS_METERS = 25000
SAMPLE_SPACING_KM = 30

# Keep station results cached for 30 days.
CACHE_TIMEOUT = 60 * 60 * 24 * 30


class StationFinderError(Exception):
    """Raised when fuel-station discovery fails."""


def haversine_km(point1, point2):
    """Calculate distance between two [longitude, latitude] points."""
    lon1, lat1 = map(math.radians, point1)
    lon2, lat2 = map(math.radians, point2)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def sample_route(geometry, spacing_km=SAMPLE_SPACING_KM):
    """Select route coordinates at regular distance intervals."""
    coordinates = geometry["coordinates"]

    if not coordinates:
        return []

    samples = [coordinates[0]]
    distance_since_sample = 0

    for index in range(1, len(coordinates)):
        previous = coordinates[index - 1]
        current = coordinates[index]

        distance_since_sample += haversine_km(previous, current)

        if distance_since_sample >= spacing_km:
            samples.append(current)
            distance_since_sample = 0

    if samples[-1] != coordinates[-1]:
        samples.append(coordinates[-1])

    return samples


def get_route_cache_key(geometry):
    """Generate a consistent cache key for route geometry."""
    geometry_json = json.dumps(
        geometry,
        sort_keys=True,
        separators=(",", ":"),
    )

    geometry_hash = hashlib.sha256(
        geometry_json.encode("utf-8")
    ).hexdigest()

    return f"overture_stations_{geometry_hash}"


def find_fuel_stations(geometry):
    """Find fuel stations along a route using Overture Maps."""

    # 1. Check whether we already have results for this route.
    cache_key = get_route_cache_key(geometry)
    cached_result = cache.get(cache_key)

    if cached_result is not None:
        return cached_result

    # 2. Only contact Overture if no cached result exists.
    api_key = os.getenv("OVERTURE_API_KEY")

    if not api_key:
        raise StationFinderError("OVERTURE_API_KEY is missing.")

    sample_points = sample_route(geometry)
    unique_stations = {}

    for index, point in enumerate(sample_points):
        longitude, latitude = point

        try:
            response = requests.get(
                OVERTURE_URL,
                headers={"x-api-key": api_key},
                params={
                    "lat": latitude,
                    "lng": longitude,
                    "radius": SEARCH_RADIUS_METERS,
                    "categories": "gas_station",
                    "limit": 100,
                    "format": "geojson",
                },
                timeout=30,
            )

            response.raise_for_status()
            data = response.json()

        except (requests.RequestException, ValueError) as exc:
            raise StationFinderError(
                f"Station search failed at route sample {index}: {exc}"
            ) from exc

        for feature in data.get("features", []):
            properties = feature.get("properties", {})
            geometry_data = feature.get("geometry") or {}

            coordinates = geometry_data.get("coordinates")

            if not coordinates or len(coordinates) < 2:
                continue

            status = properties.get("operating_status")

            if status == "permanently_closed":
                continue

            addresses = properties.get("addresses") or []
            address = addresses[0] if addresses else {}

            station_id = feature.get("id")

            if not station_id:
                station_id = f"{coordinates[0]}_{coordinates[1]}"

            unique_stations[station_id] = {
                "overture_id": station_id,
                "name": (
                    properties.get("names", {}).get("primary")
                    or "Unknown"
                ),
                "address": address.get("freeform"),
                "city": address.get("locality"),
                "state": (
                    address.get("region", "").replace("US-", "")
                ),
                "country": address.get("country"),
                "longitude": coordinates[0],
                "latitude": coordinates[1],
                "operating_status": status,
            }

    # 3. Save successful results for future requests.
    result = {
        "search_points": len(sample_points),
        "stations_found": len(unique_stations),
        "stations": list(unique_stations.values()),
    }

    cache.set(cache_key, result, timeout=CACHE_TIMEOUT)

    return result
