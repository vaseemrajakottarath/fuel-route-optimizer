
from rest_framework.views import APIView
from rest_framework.response import Response

from routeplanner.services.geocoding import (
    geocode_address,
    GeocodingError,
)
from routeplanner.services.routing import get_route, RoutingError
from routeplanner.services.station_finder import (
    find_fuel_stations,
    StationFinderError,
)
from routeplanner.services.route_anlaysis import find_stations_near_route
from routeplanner.services.price_matcher import match_stations
from routeplanner.services.fuel_optimizer import optimize_fuel_stops


class RouteFuelPlannerView(APIView):

    def post(self, request):
        start_location = request.data.get("start_location")
        end_location = request.data.get("end_location")

        if not isinstance(start_location, str) or not start_location.strip():
            return Response({
                "status": "error",
                "message": "A valid start_location is required.",
                "data": None,
            }, status=400)

        if not isinstance(end_location, str) or not end_location.strip():
            return Response({
                "status": "error",
                "message": "A valid end_location is required.",
                "data": None,
            }, status=400)

        try:
            start = geocode_address(start_location)
            end = geocode_address(end_location)

            route = get_route(
                start["latitude"],
                start["longitude"],
                end["latitude"],
                end["longitude"],
            )

            station_result = find_fuel_stations(route["geometry"])

            nearby_stations = find_stations_near_route(
                station_result["stations"],
                route["geometry"],
                corridor_miles=5,
            )

            # Match only stations with strict, verified CSV prices.
            price_matches = match_stations(station_result["stations"])
            matches_by_id = {
                match["overture_id"]: match
                for match in price_matches
            }

            priced_stations = []

            for station in nearby_stations:
                match = matches_by_id.get(station.get("overture_id"))

                if not match:
                    continue

                priced_stations.append({
                    **station,
                    "retail_price": match["retail_price"],
                    "csv_station_name": match["csv_station_name"],
                    "csv_address": match["csv_address"],
                    "price_source": "supplied_csv",
                })

            optimization = optimize_fuel_stops(
                route["distance_miles"],
                priced_stations,
            )

            return Response({
                "status": "success",
                "message": "Route and fuel analysis retrieved.",
                "data": {
                    "start": start,
                    "end": end,
                    "route": {
                        "distance_miles": route["distance_miles"],
                        "duration_minutes": route["duration_minutes"],
                        "geometry": route["geometry"],
                    },
                    "station_search": {
                        "search_points": station_result["search_points"],
                        "stations_found": station_result["stations_found"],
                        "nearby_stations_count": len(nearby_stations),
                        "corridor_miles": 5,
                    },
                    "verified_price_matches_count": len(priced_stations),
                    "verified_priced_stations": priced_stations,
                    "fuel_optimization": optimization,
                    "nearby_stations": nearby_stations,
                },
            }, status=200)

        except (GeocodingError, RoutingError, StationFinderError) as exc:
            return Response({
                "status": "error",
                "message": str(exc),
                "data": None,
            }, status=502)

        except ValueError as exc:
            return Response({
                "status": "error",
                "message": str(exc),
                "data": None,
            }, status=400)
