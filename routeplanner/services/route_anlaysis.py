
import math

EARTH_RADIUS_MILES = 3958.7613


def haversine_miles(lon1, lat1, lon2, lat2):
    lat1, lat2 = math.radians(lat1), math.radians(lat2)
    dlat = lat2 - lat1
    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * EARTH_RADIUS_MILES * math.asin(
        math.sqrt(a)
    )


def find_station_route_position(station, coordinates):
    station_lon = station.get("longitude")
    station_lat = station.get("latitude")

    if station_lon is None or station_lat is None:
        return None

    cumulative_distance = 0
    nearest_distance = float("inf")
    nearest_route_position = None

    cos_lat = math.cos(math.radians(station_lat))

    for index in range(len(coordinates) - 1):
        lon1, lat1 = coordinates[index]
        lon2, lat2 = coordinates[index + 1]

        # Convert segment endpoints to local miles
        x1 = EARTH_RADIUS_MILES * math.radians(
            lon1 - station_lon
        ) * cos_lat
        y1 = EARTH_RADIUS_MILES * math.radians(
            lat1 - station_lat
        )

        x2 = EARTH_RADIUS_MILES * math.radians(
            lon2 - station_lon
        ) * cos_lat
        y2 = EARTH_RADIUS_MILES * math.radians(
            lat2 - station_lat
        )

        dx = x2 - x1
        dy = y2 - y1

        segment_squared = dx * dx + dy * dy

        if segment_squared == 0:
            fraction = 0
        else:
            fraction = -(
                x1 * dx + y1 * dy
            ) / segment_squared

            fraction = max(0, min(1, fraction))

        closest_x = x1 + fraction * dx
        closest_y = y1 + fraction * dy

        distance = math.sqrt(
            closest_x ** 2 + closest_y ** 2
        )

        segment_length = haversine_miles(
            lon1, lat1, lon2, lat2
        )

        if distance < nearest_distance:
            nearest_distance = distance
            nearest_route_position = (
                cumulative_distance
                + fraction * segment_length
            )

        cumulative_distance += segment_length

    return {
        "distance_from_route_miles": round(
            nearest_distance, 2
        ),
        "route_position_miles": round(
            nearest_route_position, 2
        ),
    }


def find_stations_near_route(
    stations,
    geometry,
    corridor_miles=5,
):
    coordinates = geometry["coordinates"]

    results = []

    for station in stations:
        position = find_station_route_position(
            station, coordinates
        )

        if position is None:
            continue

        if position["distance_from_route_miles"] <= corridor_miles:
            results.append({
                **station,
                **position,
            })

    results.sort(
        key=lambda station: station["route_position_miles"]
    )

    return results

