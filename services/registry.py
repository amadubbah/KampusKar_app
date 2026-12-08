"""
registry.py
KampusKar - KampusKarRegistry

The registry is the bridge between the OOP classes (models) and the database
(repositories). It loads rows from PostgreSQL, turns them into objects
(Campus, Kekeh, Taxi, PrivateCar, Driver ...) and keeps them in dictionaries
so the GUI can find them quickly. Changes are written through the repositories,
then the objects are loaded again.

It uses COMPOSITION: the registry HAS repositories and HAS model objects.
"""

from database.repositories import (CampusRepository, DriverRepository, FeedbackRepository, FinanceRepository,
                                   PlaceRepository, ReportRepository, RideRepository, UserRepository, VehicleRepository)
from services.maps import MapService
from models import (REVENUE_MODELS, ROLE_CLASSES, VEHICLE_CLASSES, Campus, Complaint, Driver, Passenger, PickupPoint,
                    Rating, Ride, SharedRide, Vehicle)


class KampusKarRegistry:

    def __init__(self, db=None):
        # Repositories (composition)
        self.users = UserRepository(db)
        self.driver_repo = DriverRepository(db)
        self.vehicle_repo = VehicleRepository(db)
        self.campus_repo = CampusRepository(db)
        self.rides = RideRepository(db)
        self.feedback = FeedbackRepository(db)
        self.finance = FinanceRepository(db)
        self.reports = ReportRepository(db)
        self.places = PlaceRepository(db)
        self.maps = MapService(self.places)          # road distances from OpenStreetMap
        # Model objects kept in dictionaries (key -> object)
        self.campuses = {}          # "LUCT" -> Campus
        self.vehicles = {}          # vehicle_id -> Kekeh / Taxi / PrivateCar
        self.drivers = {}           # driver_id -> Driver
        self.vehicle_types = {}     # "Taxi" -> row with type_id, rates, seats
        self.pickup_points = {}     # point_id -> (campus_code, PickupPoint)

    # ------------------------------------------------------------------
    def load_all(self):
        self._load_rates()
        self._load_campuses()
        self._load_vehicles()
        self._load_drivers()

    def _load_rates(self):
        """Fare rates are stored in the database (they change with fuel prices), so the
        class attributes of Kekeh, Taxi and PrivateCar are set from it (class method)."""
        self.vehicle_types = {}
        for row in self.campus_repo.vehicle_types():
            VEHICLE_CLASSES[row["type_name"]].set_rates(row["base_fare"], row["per_km_rate"], row["minimum_fare"],
                                                        row["max_passengers"])
            self.vehicle_types[row["type_name"]] = row
        for row in self.campus_repo.revenue_models():
            REVENUE_MODELS[row["model_name"]].set_percentages(row["driver_pct"], row["owner_pct"], row["company_pct"])

    def _load_campuses(self):
        self.campuses, self.pickup_points = {}, {}
        for row in self.campus_repo.fetch_all():
            self.campuses[row["campus_code"]] = Campus(row["campus_code"], row["campus_name"], row["city"], row["status"],
                                                       row["launch_phase"], row["campus_id"])
        for row in self.campus_repo.pickup_points():
            point = PickupPoint(row["point_name"], row["description"] or "", row["is_standby"], row["point_id"])
            self.campuses[row["campus_code"]].add_pickup_point(point)
            self.pickup_points[row["point_id"]] = (row["campus_code"], point)
        for row in self.campus_repo.routes():
            self.campuses[row["campus_code"]].add_route(row["zone_name"], row["distance_km"])

    def _load_vehicles(self):
        self.vehicles = {}
        for row in self.vehicle_repo.fetch_all():
            vehicle = Vehicle.from_db_row(row)           # factory class method
            vehicle.driver_id = row["driver_id"]
            vehicle.driver_name = row["driver_name"]
            vehicle.completed_rides = row["rides"]
            self.vehicles[row["vehicle_id"]] = vehicle

    def _load_drivers(self):
        self.drivers = {}
        for row in self.driver_repo.fetch_all():
            driver = self.make_driver(row)
            for vehicle in self.vehicles.values():
                if vehicle.driver_id == row["driver_id"]:
                    driver.vehicle = vehicle
            self.drivers[row["driver_id"]] = driver

    # ------------------------------------------------------------------
    # factories: database rows -> objects
    @staticmethod
    def make_driver(row):
        return Driver(row["full_name"], row["phone"], row["licence_no"], row["licence_expiry"], row["employment_type"],
                      row["approval_status"], bool(row["is_online"]) and row["approval_status"] == "Approved",
                      user_id=row["driver_id"] if "driver_id" in row else row["user_id"],
                      campus_code=row.get("campus_code") or "LUCT",
                      rating_avg=row["rating_avg"], rating_count=row["rating_count"])

    def make_user(self, row):
        """Turn the signed-in user's row into a Passenger, Driver, Coordinator or Administrator object."""
        role_class = ROLE_CLASSES[row["role"]]
        common = {"user_id": row["user_id"], "campus_code": row["campus_code"] or "LUCT",
                  "account_status": row["account_status"]}
        if role_class is Passenger:
            return Passenger(row["full_name"], row["phone"], row["category"], row["university_id"] or "", **common)
        if role_class is Driver:
            return self.make_driver(row)
        return role_class(row["full_name"], row["phone"], **common)

    @staticmethod
    def make_ride(row, passengers=()):
        ride = Ride.from_db_row(row)
        for p in passengers:
            ride._passengers[p["full_name"]] = int(p["seats"])     # already checked by the database
        return ride

    # ------------------------------------------------------------------
    # services used by the pages
    def operating_campuses(self):
        return [c for c in self.campuses.values() if c.is_operating() and c.pickup_points()]

    def quote(self, distance, ride_type="Private"):
        """Fare estimate for every vehicle type for a trip of this many km
        (POLYMORPHISM: each class has its own rates). Returns a list of dictionaries."""
        distance = float(distance)
        quotes = []
        for type_name, vehicle_class in VEHICLE_CLASSES.items():
            total = vehicle_class.estimate_fare(distance)
            seats = vehicle_class.MAX_PASSENGERS
            quotes.append({"type_name": type_name, "distance": distance, "total": total, "seats": seats,
                           "each_if_full": round(total / seats, 2), "rates": vehicle_class.rates_text(),
                           "shared": ride_type == "Shared"})
        return quotes

    def find_distance(self, campus_code, place_a, place_b):
        """Saved distance between two typed places at this campus, or None (then the user types it)."""
        campus = self.campuses.get(campus_code)
        return campus.find_distance(place_a, place_b) if campus else None

    def vehicle_of(self, driver_id):
        driver = self.drivers.get(driver_id)
        return driver.vehicle if driver else None

    def vehicles_without_driver(self):
        return [v for v in self.vehicles.values() if v.driver_id is None]

    def split_fare(self, vehicle_id, fare):
        """How a fare is divided for this vehicle (delegates to its revenue model object)."""
        return self.vehicles[vehicle_id].split_fare(fare)

    @staticmethod
    def new_rating(ride_code, passenger, stars, comment):
        return Rating(ride_code, passenger, stars, comment)       # validates 1-5 stars

    @staticmethod
    def new_complaint(passenger, category, description, ride_code=None):
        return Complaint(passenger, category, description, ride_code)

    @staticmethod
    def shared_share(ride_row, passengers):
        ride = KampusKarRegistry.make_ride(ride_row, passengers)
        return ride.share_if_full() if isinstance(ride, SharedRide) else ride.fare
