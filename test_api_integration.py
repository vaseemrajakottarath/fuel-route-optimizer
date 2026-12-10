import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from rest_framework.test import APIClient


from django.test import override_settings
from unittest.mock import patch
from rest_framework.test import APIClient

client = APIClient()

with override_settings(ALLOWED_HOSTS=["testserver"]):

    with patch(
        "routeplanner.views.geocode_address",
        side_effect=[
            {"latitude": 32.7763, "longitude": -96.7969, "display_name": "Dallas"},
            {"latitude": 30.2649, "longitude": -97.7474, "display_name": "Austin"},
        ],
    ), patch(
        "routeplanner.views.get_route",
        return_value={
            "distance_miles": 195,
            "duration_minutes": 208,
            "geometry": {
                "type": "LineString",
                "coordinates": [
                    [-96.7969, 32.7763],
                    [-97.7474, 30.2649],
                ],
            },
        },
    ), patch(
        "routeplanner.views.find_fuel_stations",
        return_value={
            "search_points": 2,
            "stations_found": 1,
            "stations": [],
        },
    ), patch(
        "routeplanner.views.match_stations",
        return_value=[],
    ):

        response = client.post(
            "/api/route/",
            {
                "start_location": "Dallas, Texas, USA",
                "end_location": "Austin, Texas, USA",
            },
            format="json",
        )

        assert response.status_code == 200, response.data
        assert response.data["status"] == "success"
        assert response.data["data"]["fuel_optimization"]["stops"] == []
        assert response.data["data"]["fuel_optimization"]["total_additional_cost"] == 0.0

        print("PASS: API integration with mocked external services.")
        print("Route distance:", response.data["data"]["route"]["distance_miles"])
        print("Fuel stops:", response.data["data"]["fuel_optimization"]["stops"])

    response = client.post(
        "/api/route/",
        {
            "start_location": "",
            "end_location": "Austin, Texas",
        },
        format="json",
    )

    assert response.status_code == 400
    print("PASS: API rejects missing start location.")