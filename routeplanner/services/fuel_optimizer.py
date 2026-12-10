
FUEL_EFFICIENCY_MPG = 10
MAX_RANGE_MILES = 500
TANK_CAPACITY_GALLONS = MAX_RANGE_MILES / FUEL_EFFICIENCY_MPG


def optimize_fuel_stops(
    route_distance_miles,
    stations,
    initial_fuel_gallons=TANK_CAPACITY_GALLONS,
):
    """Find the lowest-cost feasible refuelling plan.

    The vehicle starts with its specified fuel.
    At each selected station, it refills the tank to full capacity.
    The initial fuel is treated as already paid for.
    """

    route_distance_miles = float(route_distance_miles)
    initial_fuel_gallons = float(initial_fuel_gallons)

    if route_distance_miles < 0:
        raise ValueError("Route distance cannot be negative.")

    if not 0 <= initial_fuel_gallons <= TANK_CAPACITY_GALLONS:
        raise ValueError("Initial fuel must be between 0 and tank capacity.")

    if route_distance_miles <= initial_fuel_gallons * FUEL_EFFICIENCY_MPG:
        return {
            "status": "success",
            "stops": [],
            "total_additional_cost": 0.0,
            "message": "No refuelling stops required.",
            "strategy": "Dynamic programming with full-tank refuelling.",
        }

    valid_stations = []

    for station in stations:
        position = float(station["route_position_miles"])
        price = float(station["retail_price"])

        if 0 < position < route_distance_miles and price > 0:
            valid_stations.append({
                **station,
                "route_position_miles": position,
                "retail_price": price,
            })

    valid_stations.sort(key=lambda s: s["route_position_miles"])

    nodes = [{"route_position_miles": 0.0}]
    nodes.extend(valid_stations)
    nodes.append({
        "route_position_miles": route_distance_miles,
        "is_destination": True,
    })

    count = len(nodes)
    costs = [float("inf")] * count
    previous = [None] * count
    costs[0] = 0.0

    for current in range(1, count):
        current_position = nodes[current]["route_position_miles"]

        for prior in range(current):
            prior_position = nodes[prior]["route_position_miles"]
            distance = current_position - prior_position

            available_range = (
                initial_fuel_gallons * FUEL_EFFICIENCY_MPG
                if prior == 0
                else MAX_RANGE_MILES
            )

            if distance <= 0 or distance > available_range:
                continue

            if costs[prior] == float("inf"):
                continue

            # The destination does not require a purchase.
            if current == count - 1:
                leg_cost = 0.0
            else:
                # Fuel remaining when arriving at this station.
                if prior == 0:
                    remaining_fuel = (
                        initial_fuel_gallons
                        - distance / FUEL_EFFICIENCY_MPG
                    )
                else:
                    remaining_fuel = (
                        TANK_CAPACITY_GALLONS
                        - distance / FUEL_EFFICIENCY_MPG
                    )

                # Refill the tank to full capacity.
                gallons_to_buy = TANK_CAPACITY_GALLONS - remaining_fuel
                leg_cost = gallons_to_buy * nodes[current]["retail_price"]

            candidate_cost = costs[prior] + leg_cost

            if candidate_cost < costs[current]:
                costs[current] = candidate_cost
                previous[current] = prior

    destination = count - 1

    if costs[destination] == float("inf"):
        return {
            "status": "insufficient_price_coverage",
            "stops": [],
            "total_additional_cost": None,
            "message": (
                "No feasible route can be completed using "
                "the available verified-price stations."
            ),
        }

    path = []
    current = destination

    while current != 0:
        path.append(current)
        current = previous[current]

    path.reverse()

    stops = []

    for path_index, station_index in enumerate(path[:-1]):
        station = nodes[station_index]
        previous_index = (
            0 if path_index == 0 else path[path_index - 1]
        )

        distance = (
            station["route_position_miles"]
            - nodes[previous_index]["route_position_miles"]
        )

        if previous_index == 0:
            remaining_fuel = (
                initial_fuel_gallons
                - distance / FUEL_EFFICIENCY_MPG
            )
        else:
            remaining_fuel = (
                TANK_CAPACITY_GALLONS
                - distance / FUEL_EFFICIENCY_MPG
            )

        gallons = TANK_CAPACITY_GALLONS - remaining_fuel
        price = station["retail_price"]

        stops.append({
            "station_name": station.get("name", "Unknown"),
            "route_position_miles": round(
                station["route_position_miles"], 2
            ),
            "price_per_gallon": round(price, 4),
            "gallons_to_purchase": round(gallons, 2),
            "estimated_cost": round(gallons * price, 2),
        })

    return {
        "status": "success",
        "stops": stops,
        "total_additional_cost": round(costs[destination], 2),
        "message": "Economical refuelling plan calculated.",
        "strategy": "Dynamic programming with full-tank refuelling.",
    }
