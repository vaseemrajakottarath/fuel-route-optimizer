from django.db import models

# Create your models here.


from django.db import models


class FuelStation(models.Model):
    opis_id = models.PositiveIntegerField(db_index=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=500, blank=True)
    city = models.CharField(max_length=120)
    state = models.CharField(max_length=2, db_index=True)
    rack_id = models.PositiveIntegerField(null=True, blank=True)

    # Retail price in USD per gallon
    retail_price = models.DecimalField(max_digits=9, decimal_places=6)
    # Stable normalized address key for matching/deduplication
    location_key = models.CharField(max_length=700, db_index=True)

    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    imported_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["state", "retail_price"]),
            models.Index(fields=["location_key", "retail_price"]),
        ]
        ordering = ["retail_price", "state", "city"]

    def __str__(self):
        return f"{self.name} — {self.city}, {self.state} (${self.retail_price})"
