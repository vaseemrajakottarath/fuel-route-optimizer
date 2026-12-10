
import re
from collections import Counter, defaultdict

from routeplanner.models import FuelStation


def normalize(value):
    """Normalize names for exact identity comparison."""
    value = (value or "").lower()
    return re.sub(r"[^a-z0-9]", "", value)


def highway_identifiers(address):
    """
    Extract highway identifiers.
    Example: I-35 and IH 35 both become I35.
    """
    pattern = (
        r"\b(INTERSTATE|HIGHWAY|HWY|IH|I|US|SR|SH|FM)"
        r"\s*[-#]?\s*(\d+[A-Z]?)\b"
    )

    identifiers = set()

    for prefix, number in re.findall(
        pattern,
        address or "",
        flags=re.IGNORECASE,
    ):
        prefix = prefix.upper()

        if prefix in ("IH", "INTERSTATE"):
            prefix = "I"
        elif prefix in ("HIGHWAY", "HWY"):
            prefix = "HWY"

        identifiers.add(f"{prefix}{number.upper()}")

    return identifiers


def match_stations(overture_stations):
    """
    Conservatively match Overture locations to CSV fuel prices.

    A match requires:
    - Exact normalized station name.
    - Same city and state.
    - A shared highway identifier.
    - Unique identity in both datasets.
    """
    overture_keys = []

    for station in overture_stations:
        key = (
            normalize(station.get("name")),
            normalize(station.get("city")),
            (station.get("state") or "").upper(),
        )
        overture_keys.append(key)

    overture_counts = Counter(overture_keys)

    results = []

    for station, key in zip(overture_stations, overture_keys):
        name, city, state = key

        if not name or not city or not state:
            continue

        # Reject repeated Overture listings with the same identity.
        if overture_counts[key] != 1:
            continue

        csv_candidates = FuelStation.objects.filter(
            city__iexact=station["city"],
            state__iexact=state,
        )

        matches = []

        overture_roads = highway_identifiers(
            station.get("address")
        )

        if not overture_roads:
            continue

        for candidate in csv_candidates:
            if normalize(candidate.name) != name:
                continue

            csv_roads = highway_identifiers(candidate.address)

            if overture_roads.intersection(csv_roads):
                matches.append(candidate)

        # Never choose arbitrarily between multiple CSV records.
        if len(matches) != 1:
            continue

        matched = matches[0]

        results.append({
            "overture_id": station.get("overture_id"),
            "name": station.get("name"),
            "city": station.get("city"),
            "state": station.get("state"),
            "address": station.get("address"),
            "retail_price": str(matched.retail_price),
            "csv_station_name": matched.name,
            "csv_address": matched.address,
            "match_method": "exact_name_city_state_highway",
            "confidence": "strict",
        })

    return results
