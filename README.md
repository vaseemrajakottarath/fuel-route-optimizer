
# Fuel Route Optimizer

A Django REST Framework API that calculates driving routes and identifies fuel stations along the route. It uses supplied fuel-price data to produce an economical refuelling plan.

## Features

- US address geocoding using OpenStreetMap Nominatim.
- Driving route calculation using OSRM.
- Fuel station discovery using the Overture Maps API.
- Route corridor filtering and station route-position calculation.
- Strict matching of station identities against the supplied fuel-price CSV.
- Fuel stop optimization using dynamic programming.
- Persistent caching to reduce external API requests.
- JSON API responses with validation and error handling.

## Technology Stack

- Python 3.12
- Django
- Django REST Framework
- SQLite
- OSRM
- OpenStreetMap Nominatim
- Overture Maps API
- Requests
- python-dotenv

## Setup

Clone the repository:

```bash
git clone YOUR_REPOSITORY_URL
cd fuel_optimizer
```

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows:

```cmd
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```env
OVERTURE_API_KEY=your_api_key_here
```

Apply migrations:

```bash
python manage.py migrate
```

Import the supplied fuel-price CSV using the project's management command:

```bash
python manage.py import_fuel_stations
```

Start the development server:

```bash
python manage.py runserver
```

## API

### POST `/api/route/`

Request:

```json
{
  "start_location": "Dallas, Texas, USA",
  "end_location": "Austin, Texas, USA"
}
```

The response includes:

- Geocoded start and destination.
- Route distance and estimated duration.
- Route GeoJSON geometry.
- Nearby fuel stations.
- Stations with strictly verified CSV prices.
- Fuel optimization result and selected stops.

### Example response structure

```json
{
  "status": "success",
  "message": "Route and fuel analysis retrieved.",
  "data": {
    "route": {
      "distance_miles": 195,
      "duration_minutes": 208,
      "geometry": {}
    },
    "verified_price_matches_count": 0,
    "fuel_optimization": {
      "status": "success",
      "stops": [],
      "total_additional_cost": 0.0
    }
  }
}
```

The values above illustrate response structure, not a guaranteed live response.

## Fuel Optimization Assumptions

| Parameter | Value |
|---|---:|
| Vehicle maximum range | 500 miles |
| Fuel efficiency | 10 MPG |
| Tank capacity | 50 gallons |
| Initial fuel | Full tank |
| Price source | Supplied CSV |
| Currency | USD |

The optimizer uses dynamic programming to select a lowest-cost feasible sequence of stops under a full-refill-at-each-stop assumption.

The cost calculation excludes the initial full tank and calculates additional fuel purchases at selected stations.

## Price Matching and Data Quality

Fuel stations discovered through Overture are matched against the supplied CSV using strict identity, city, state, and highway-identifier checks.

Fuzzy matches are intentionally excluded to avoid assigning a fuel price to the wrong physical station.

The supplied dataset contains duplicate and conflicting station records. Where duplicate price records were encountered, the import process selected the minimum observed price because the CSV does not provide timestamps.

Only verified matches are used for fuel-price optimization. Nearby stations without verified prices are not assigned invented prices.

## Caching and API Efficiency

- Geocoding results are cached.
- Fuel station results are cached using a hash of route geometry.
- Django file-based caching persists across server restarts.
- External station discovery is avoided when a cached route result exists.

## Testing

Run Django checks:

```bash
python manage.py check
```

Run the independent optimizer tests:

```bash
python manage.py shell -c "exec(open('test_fuel_optimizer.py', encoding='utf-8').read())"
```

Run mocked API integration tests:

```bash
python manage.py shell -c "exec(open('test_api_integration.py', encoding='utf-8').read())"
```

Run strict price matching diagnostics:

```bash
python manage.py shell -c "exec(open('test_strict_matching.py', encoding='utf-8').read())"
```

Synthetic prices used in optimizer tests are test fixtures only and are not real fuel-price recommendations.

## Known Limitations

- Fuel-price coverage depends on the supplied dataset and strict station identity matching.
- Overture station discovery depends on external API availability and quota.
- The optimizer assumes full refills at selected stops; it does not model every possible partial-refuelling strategy.
- The supplied CSV does not contain price timestamps, so prices cannot be guaranteed current.
- The route corridor uses a configurable distance threshold.
- The API depends on external geocoding and routing services.

## Security

- API keys are stored in environment variables.
- `.env`, virtual environments, local databases, and cache files must not be committed.

