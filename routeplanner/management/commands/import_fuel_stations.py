
import csv
import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from routeplanner.models import FuelStation


US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
    "DC",
}


def clean_text(value):
    return " ".join((value or "").strip().split())


def make_location_key(opis_id, name, address, city, state, rack_id):
    """
    Build a station identity key.

    Prefer the address when available. Use the name as a fallback
    when the address is missing. Price is not part of station identity.
    """
    identity = [
        opis_id,
        (address or name).casefold(),
        city.casefold(),
        state,
        rack_id,
    ]

    raw = json.dumps(identity, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class Command(BaseCommand):
    help = "Validate, normalize and import fuel stations from a CSV file."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", type=str)
        parser.add_argument(
            "--replace",
            action="store_true",
            help="Replace all existing fuel stations with this import.",
        )

    def handle(self, *args, **options):
        csv_path = Path(options["csv_path"])

        if not csv_path.is_file():
            raise CommandError(f"CSV file not found: {csv_path}")

        if FuelStation.objects.exists() and not options["replace"]:
            raise CommandError(
                "Fuel stations already exist. Use --replace to perform "
                "a fresh import and avoid inserting duplicates."
            )

        required = {
            "OPIS Truckstop ID",
            "Truckstop Name",
            "Address",
            "City",
            "State",
            "Rack ID",
            "Retail Price",
        }

        stations = {}
        exact_seen = set()
        rejected_rows = []
        total_rows = 0
        exact_duplicates = 0

        with csv_path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:
            reader = csv.DictReader(file)

            if not reader.fieldnames or not required.issubset(
                set(reader.fieldnames)
            ):
                raise CommandError(
                    f"CSV is missing required columns: "
                    f"{sorted(required)}"
                )

            original_headers = reader.fieldnames

            for row_number, row in enumerate(reader, start=2):
                total_rows += 1

                try:
                    opis_raw = clean_text(row.get("OPIS Truckstop ID"))
                    rack_raw = clean_text(row.get("Rack ID"))

                    if not opis_raw:
                        raise ValueError("Missing OPIS Truckstop ID")

                    opis_id = int(opis_raw)

                    if opis_id <= 0:
                        raise ValueError("OPIS ID must be positive")

                    rack_id = int(rack_raw) if rack_raw else None

                    name = clean_text(row.get("Truckstop Name"))
                    address = clean_text(row.get("Address"))
                    city = clean_text(row.get("City"))
                    state = clean_text(row.get("State")).upper()
                    price_raw = clean_text(row.get("Retail Price"))

                    if not name:
                        raise ValueError("Missing station name")

                    if not city:
                        raise ValueError("Missing city")

                    if state not in US_STATES:
                        raise ValueError(f"Invalid state code: {state!r}")

                    if not price_raw:
                        raise ValueError("Missing retail price")

                    price = Decimal(price_raw)

                    if not price.is_finite() or price <= 0 or price > 20:
                        raise ValueError(
                            f"Fuel price outside accepted range: {price_raw!r}"
                        )

                    location_key = make_location_key(
                        opis_id, name, address, city, state, rack_id
                    )

                    # Exact duplicate means same station details and price.
                    exact_key = (
                        location_key,
                        name.casefold(),
                        price,
                    )

                    if exact_key in exact_seen:
                        exact_duplicates += 1
                        continue

                    exact_seen.add(exact_key)

                    if location_key not in stations:
                        stations[location_key] = {
                            "opis_id": opis_id,
                            "name": name,
                            "address": address,
                            "city": city,
                            "state": state,
                            "rack_id": rack_id,
                            "location_key": location_key,
                            "prices": set(),
                            "names": set(),
                            "source_rows": 0,
                        }

                    station = stations[location_key]
                    station["prices"].add(price)
                    station["names"].add(name)
                    station["source_rows"] += 1

                except (
                    ValueError,
                    TypeError,
                    InvalidOperation,
                    AttributeError,
                ) as exc:
                    rejected_rows.append({
                        "row_number": row_number,
                        "reason": str(exc),
                        "data": row,
                    })

        # Create one database record per normalized station.
        objects = []
        conflict_rows = []

        for station in stations.values():
            prices = sorted(station["prices"])
            selected_price = prices[0]

            objects.append(
                FuelStation(
                    opis_id=station["opis_id"],
                    name=station["name"],
                    address=station["address"],
                    city=station["city"],
                    state=station["state"],
                    rack_id=station["rack_id"],
                    retail_price=selected_price,
                    location_key=station["location_key"],
                )
            )

            if len(prices) > 1:
                conflict_rows.append({
                    "opis_id": station["opis_id"],
                    "name": station["name"],
                    "name_variants": " | ".join(sorted(station["names"])),
                    "address": station["address"],
                    "city": station["city"],
                    "state": station["state"],
                    "observed_prices": " | ".join(map(str, prices)),
                    "selected_price": selected_price,
                    "source_rows": station["source_rows"],
                })

        # Write rejected-row report.
        rejected_path = csv_path.with_name(
            f"{csv_path.stem}_rejected_rows.csv"
        )

        with rejected_path.open(
            "w", encoding="utf-8-sig", newline=""
        ) as file:
            headers = ["row_number", "reason"] + original_headers
            writer = csv.DictWriter(file, fieldnames=headers)
            writer.writeheader()

            for item in rejected_rows:
                writer.writerow({
                    "row_number": item["row_number"],
                    "reason": item["reason"],
                    **item["data"],
                })

        # Write price-conflict report.
        conflicts_path = csv_path.with_name(
            f"{csv_path.stem}_price_conflicts.csv"
        )

        conflict_headers = [
            "opis_id",
            "name",
            "name_variants",
            "address",
            "city",
            "state",
            "observed_prices",
            "selected_price",
            "source_rows",
        ]

        with conflicts_path.open(
            "w", encoding="utf-8-sig", newline=""
        ) as file:
            writer = csv.DictWriter(
                file, fieldnames=conflict_headers
            )
            writer.writeheader()
            writer.writerows(conflict_rows)

        # Replace existing records and insert the new dataset atomically.
        with transaction.atomic():
            if options["replace"]:
                FuelStation.objects.all().delete()

            FuelStation.objects.bulk_create(
                objects,
                batch_size=1000,
            )

        self.stdout.write(self.style.SUCCESS(
            f"Import completed.\n"
            f"Rows processed: {total_rows}\n"
            f"Stations imported: {len(objects)}\n"
            f"Rejected rows: {len(rejected_rows)}\n"
            f"Exact duplicates: {exact_duplicates}\n"
            f"Stations with price conflicts: {len(conflict_rows)}\n"
            f"Rejected report: {rejected_path}\n"
            f"Price conflict report: {conflicts_path}"
        ))
