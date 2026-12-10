

import time
import requests

from django.core.cache import cache
import hashlib


NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

USER_AGENT = "fuel-optimizer-assessment/1.0"

_last_request_time = 0


class GeocodingError(Exception):
    """Raised when an address cannot be geocoded."""


def geocode_address(address):
    """
    Convert a US address into latitude and longitude.
    Cache successful results to avoid repeated API requests.
    """
    global _last_request_time

    if not address or not address.strip():
        raise ValueError("Address cannot be empty.")

    address = address.strip()

    address_hash = hashlib.sha256(
        address.lower().encode("utf-8")
    ).hexdigest()

    cache_key = f"geocode_us_{address_hash}"

    cached_result = cache.get(cache_key)

    if cached_result:
        return cached_result

    # Nominatim usage policy: maximum one request per second.
    elapsed = time.monotonic() - _last_request_time

    if elapsed < 1:
        time.sleep(1 - elapsed)

    try:
        response = requests.get(
            NOMINATIM_URL,
            params={
                "q": address,
                "format": "jsonv2",
                "limit": 1,
                "countrycodes": "us",
            },
            headers={"User-Agent": USER_AGENT},
            timeout=15,
        )

        _last_request_time = time.monotonic()
        response.raise_for_status()
        results = response.json()

    except (requests.RequestException, ValueError) as exc:
        raise GeocodingError(
            f"Unable to geocode address: {exc}"
        ) from exc

    if not results:
        raise GeocodingError(
            f"No US location found for: {address}"
        )

    result = {
        "latitude": float(results[0]["lat"]),
        "longitude": float(results[0]["lon"]),
        "display_name": results[0]["display_name"],
    }

    cache.set(cache_key, result, timeout=60 * 60 * 24)

    return result
