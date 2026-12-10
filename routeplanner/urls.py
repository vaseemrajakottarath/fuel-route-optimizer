
from django.urls import path
from routeplanner.views import RouteFuelPlannerView

urlpatterns = [
    path(
        "api/route/",
        RouteFuelPlannerView.as_view(),
        name="route-fuel-planner",
    ),
]

