
from routeplanner.services.fuel_optimizer import optimize_fuel_stops


# Test 1: Dallas to Austin - no stops required.
result = optimize_fuel_stops(195, [])

assert result["status"] == "success"
assert result["stops"] == []
assert result["total_additional_cost"] == 0.0

print("PASS: Short route requires no refuelling.")


# Synthetic test data only - NOT real fuel prices.
stations = [
    {
        "name": "Sample Station A",
        "route_position_miles": 400,
        "retail_price": 3.50,
    },
    {
        "name": "Sample Station B",
        "route_position_miles": 700,
        "retail_price": 2.50,
    },
    {
        "name": "Sample Station C",
        "route_position_miles": 950,
        "retail_price": 3.00,
    },
]


# Test 2: Multi-stop economical route.
result = optimize_fuel_stops(1200, stations)

assert result["status"] == "success"
assert [s["station_name"] for s in result["stops"]] == [
    "Sample Station A",
    "Sample Station B",
]

assert result["stops"][0]["gallons_to_purchase"] == 40.0
assert result["stops"][0]["estimated_cost"] == 140.0

assert result["stops"][1]["gallons_to_purchase"] == 30.0
assert result["stops"][1]["estimated_cost"] == 75.0

assert result["total_additional_cost"] == 215.0

print("PASS: Multi-stop economical route.")
print("Selected stops:", [s["station_name"] for s in result["stops"]])
print("Estimated cost: $", result["total_additional_cost"])


# Test 3: No verified-price stations available.
result = optimize_fuel_stops(1200, [])

assert result["status"] == "insufficient_price_coverage"
assert result["stops"] == []

print("PASS: Insufficient price coverage handled.")


# Test 4: Invalid negative route distance.
try:
    optimize_fuel_stops(-100, [])
    raise AssertionError("Negative distance should fail.")
except ValueError:
    print("PASS: Invalid route distance rejected.")


print("\nAll fuel optimizer tests passed.")
