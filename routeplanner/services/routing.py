
import requests


OSRM_BASE_URL = "https://router.project-osrm.org/route/v1/driving"

METERS_TO_MILES = 0.000621371


class RoutingError(Exception):
    """Raised when the routing service cannot calculate a route."""


def validate_coordinates(latitude, longitude):
    """Validate latitude and longitude values."""

    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")

    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")


def get_route(start_latitude, start_longitude, end_latitude, end_longitude):
    """
    Calculate a driving route using OSRM.

    Coordinates are accepted as latitude/longitude.
    OSRM expects longitude/latitude in its URL.
    """

    validate_coordinates(start_latitude, start_longitude)
    validate_coordinates(end_latitude, end_longitude)

    # OSRM coordinate order: longitude,latitude
    coordinates = (
        f"{start_longitude},{start_latitude};"
        f"{end_longitude},{end_latitude}"
    )

    url = f"{OSRM_BASE_URL}/{coordinates}"

    params = {
        "overview": "full",
        "geometries": "geojson",
        "steps": "false",
        "alternatives": "false",
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()

    except requests.RequestException as exc:
        raise RoutingError(
            f"Unable to connect to routing service: {exc}"
        ) from exc

    except ValueError as exc:
        raise RoutingError(
            "Routing service returned an invalid JSON response."
        ) from exc

    if data.get("code") != "Ok" or not data.get("routes"):
        raise RoutingError(
            data.get("message", "No route could be found.")
        )

    route = data["routes"][0]

    distance_meters = route["distance"]
    duration_seconds = route["duration"]

    return {
        "distance_meters": distance_meters,
        "distance_miles": round(
            distance_meters * METERS_TO_MILES, 2
        ),
        "duration_seconds": duration_seconds,
        "duration_minutes": round(duration_seconds / 60, 2),
        "geometry": route["geometry"],
    }

