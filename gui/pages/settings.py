"""
settings.py
Fare rates, destinations, pickup points and the supply-model percentages.
Only an administrator can change them; coordinators can look.
"""

from PyQt6.QtWidgets import QTabWidget

from gui.dialogs import PickupPointDialog, RatesDialog, RouteDialog
from gui.pages.base import BasePage, TablePage
from models import VEHICLE_CLASSES


class _AdminTable(TablePage):
    """Disables its buttons for anyone who is not an administrator."""

    def lock_for_coordinators(self):
        if not self.user.can("edit_fares"):
            for button in self.buttons.values():
                button.setEnabled(False)
                button.setToolTip("Only an administrator can change settings.")


class _FareTable(_AdminTable):
    TITLE = "Fares"
    COLUMNS = ("Vehicle type", "Base fare (SLE)", "Per km (SLE)", "Minimum (SLE)", "Seats", "6 km trip (SLE)",
               "Shared by a full vehicle (SLE each)")
    SEARCH_HINT = "Search"

    def build_buttons(self, toolbar):
        self.add_button("edit", "Change rates", "edit", self._edit_selected, primary=True, toolbar=toolbar)
        self.lock_for_coordinators()

    def load(self):
        rows = self.registry.campus_repo.vehicle_types()
        self._rows = {r["type_id"]: r for r in rows}
        result = []
        for r in rows:
            vehicle_class = VEHICLE_CLASSES[r["type_name"]]           # class method on each subclass
            fare = vehicle_class.estimate_fare(6)
            result.append((r["type_name"], r["base_fare"], r["per_km_rate"], r["minimum_fare"], r["max_passengers"],
                           fare, round(fare / r["max_passengers"], 2)))
        return result, [r["type_id"] for r in rows]

    def edit(self, key):
        if self.user.can("edit_fares"):
            self.open_dialog(RatesDialog(self.registry, self._rows[key], self))


class _RouteTable(_AdminTable):
    TITLE = "Destinations"
    COLUMNS = ("Campus", "Destination", "City", "Distance (km)", "Kekeh (SLE)", "Taxi (SLE)", "Private car (SLE)")
    SEARCH_HINT = "Search destination"

    def build_buttons(self, toolbar):
        self.add_button("add", "Add destination", "plus", lambda: self.open_dialog(RouteDialog(self.registry, self)),
                        primary=True, toolbar=toolbar)
        self.lock_for_coordinators()

    def load(self):
        rows = self.registry.campus_repo.routes()
        return [(r["campus_code"], r["zone_name"], r["city"], r["distance_km"],
                 *[VEHICLE_CLASSES[t].estimate_fare(r["distance_km"]) for t in ("Kekeh", "Taxi", "Private Car")])
                for r in rows], [r["route_id"] for r in rows]


class _PickupTable(_AdminTable):
    TITLE = "Pickup points"
    COLUMNS = ("Campus", "Pickup point", "Description", "Standby point")
    BADGE_COLUMNS = (3,)
    SEARCH_HINT = "Search pickup points"

    def build_buttons(self, toolbar):
        self.add_button("add", "Add pickup point", "plus", lambda: self.open_dialog(PickupPointDialog(self.registry, self)),
                        primary=True, toolbar=toolbar)
        self.lock_for_coordinators()

    def load(self):
        rows = self.registry.campus_repo.pickup_points()
        return [(r["campus_code"], r["point_name"], r["description"] or "-", r["is_standby"]) for r in rows], \
               [r["point_id"] for r in rows]


class _ModelTable(TablePage):
    TITLE = "Supply models"
    COLUMNS = ("Supply model", "Driver %", "Owner %", "KampusKar %", "How it works")
    BADGE_COLUMNS = (0,)
    SEARCH_HINT = "Search"

    def load(self):
        rows = self.registry.campus_repo.revenue_models()
        return [(r["model_name"], r["driver_pct"], r["owner_pct"], r["company_pct"], r["description"]) for r in rows], \
               [r["model_name"] for r in rows]


class _PlaceTable(TablePage):
    TITLE = "Map places"
    COLUMNS = ("Address as searched", "Name on OpenStreetMap", "Latitude", "Longitude", "Found")
    SEARCH_HINT = "Search places"
    EMPTY_TEXT = "No places yet. They are saved here when Find on map is used on Book a ride."

    def load(self):
        rows = self.registry.places.fetch_all()
        return [(r["place_key"], r["display_name"], r["latitude"], r["longitude"], r["looked_up_at"].strftime("%d %b %Y"))
                for r in rows], [r["place_id"] for r in rows]


class SettingsPage(BasePage):

    TITLE = "Settings"
    SUBTITLE = "Fares change with fuel prices; new rates apply to new bookings only."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        self.tabs = QTabWidget()
        self.tables = [_FareTable(context, True), _RouteTable(context, True), _PickupTable(context, True),
                       _ModelTable(context, True), _PlaceTable(context, True)]
        for table, name in zip(self.tables, ("Fares", "Destinations", "Pickup points", "Supply models", "Map places")):
            self.tabs.addTab(table, name)
        self.layout_.addWidget(self.tabs, 1)

    def refresh(self):
        for table in self.tables:
            table.refresh()
