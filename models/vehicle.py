"""
vehicle.py
KampusKar - Vehicle class and its subclasses

    Vehicle (abstract base class)       <- implements Displayable, Storable
      |-- Kekeh        \
      |-- Taxi          |  HIERARCHICAL inheritance
      |-- PrivateCar   /

Each vehicle type has its own fare rates and seat limit (class attributes),
so the class method estimate_fare(km) gives a different answer for each type (polymorphism):
    6 km by kekeh = SLE 51, by taxi = SLE 85, by private car = SLE 124
"""

from abc import abstractmethod
from datetime import date

from models.interfaces import Displayable, Storable
from models.revenue import REVENUE_MODELS, money


class Vehicle(Displayable, Storable):

    # Class attributes (every subclass overrides the rates and the seat limit)
    TYPE_NAME = "Vehicle"
    BASE_FARE = 0
    PER_KM_RATE = 0
    MINIMUM_FARE = 0
    MAX_PASSENGERS = 1
    APPROVAL_STATUSES = ("Pending", "Approved", "Rejected")
    total_vehicles = 0

    def __init__(self, registration_no, make_model, colour, supply_model, roadworthy_expiry, insurance_expiry,
                 approval_status="Pending", owner_name=None, vehicle_id=None):
        if not Vehicle.is_valid_registration(registration_no):
            raise ValueError("Registration must be letters and numbers, e.g. AKT 213 or KE 4512.")
        # Private attributes
        self.__registration_no = " ".join(str(registration_no).upper().split())
        self.__vehicle_id = vehicle_id
        self.__approval_status = "Pending"
        # Composition: a vehicle HAS a revenue model object
        if supply_model not in REVENUE_MODELS:
            raise ValueError("Supply model must be Independent, Partnership or Company.")
        if (supply_model == "Partnership") != bool(owner_name):
            raise ValueError("A partnership vehicle needs an owner, and only a partnership vehicle has one.")
        self.revenue_model = REVENUE_MODELS[supply_model]()
        # Public attributes
        self.make_model = make_model
        self.colour = colour
        self.owner_name = owner_name
        self.roadworthy_expiry = roadworthy_expiry
        self.insurance_expiry = insurance_expiry
        self.approval_status = approval_status
        Vehicle.total_vehicles += 1

    # Abstract method
    @abstractmethod
    def description(self):
        """A short description of the vehicle type for passengers."""

    # Properties
    @property
    def registration_no(self):
        return self.__registration_no

    @property
    def vehicle_id(self):
        return self.__vehicle_id

    @property
    def supply_model(self):
        return self.revenue_model.NAME

    @property
    def approval_status(self):
        return self.__approval_status

    @approval_status.setter
    def approval_status(self, value):
        if value not in Vehicle.APPROVAL_STATUSES:
            raise ValueError(f"Approval status must be one of: {', '.join(Vehicle.APPROVAL_STATUSES)}.")
        if value == "Approved" and not self.documents_valid():
            raise ValueError("A vehicle can only be approved while its roadworthiness and insurance are valid.")
        self.__approval_status = value

    # Instance methods
    def documents_valid(self, today=None):
        today = today or date.today()
        return self.roadworthy_expiry >= today and self.insurance_expiry >= today

    @classmethod
    def estimate_fare(cls, distance_km):
        """Base fare + rate per km x distance, never below the minimum fare.
        A class method: the fare depends on the TYPE of vehicle, not on one vehicle,
        so Taxi.estimate_fare(6) works without creating a taxi object."""
        if float(distance_km) <= 0:
            raise ValueError("Distance must be more than 0 km.")
        return money(max(cls.BASE_FARE + cls.PER_KM_RATE * float(distance_km), cls.MINIMUM_FARE))

    @classmethod
    def rates_text(cls):
        return f"SLE {cls.BASE_FARE:g} + {cls.PER_KM_RATE:g}/km, minimum {cls.MINIMUM_FARE:g}"

    def split_fare(self, fare):
        """Divide a fare using this vehicle's supply model (delegation to the revenue model)."""
        return self.revenue_model.split(fare)

    def display_info(self):
        owner = f" (owner: {self.owner_name})" if self.owner_name else ""
        return (f"Registration : {self.__registration_no}\n"
                f"Type         : {self.TYPE_NAME}, {self.make_model}, {self.colour}\n"
                f"Seats        : {self.MAX_PASSENGERS} passengers\n"
                f"Supply model : {self.supply_model}{owner}\n"
                f"Status       : {self.__approval_status}")

    # Displayable interface
    def to_row(self):
        return (self.__registration_no, self.TYPE_NAME, self.make_model, self.supply_model, self.__approval_status)

    def summary(self):
        return f"{self.TYPE_NAME} {self.__registration_no} ({self.colour} {self.make_model})"

    # Storable interface
    def to_record(self):
        return {"registration_no": self.__registration_no, "type_name": self.TYPE_NAME, "make_model": self.make_model,
                "colour": self.colour, "supply_model": self.supply_model, "owner_name": self.owner_name,
                "roadworthy_expiry": self.roadworthy_expiry, "insurance_expiry": self.insurance_expiry,
                "approval_status": self.__approval_status}

    def validate(self):
        problems = []
        if not self.make_model.strip():
            problems.append("Enter the make and model.")
        if not self.documents_valid():
            problems.append("Roadworthiness or insurance has already expired.")
        return problems

    # Class methods
    @classmethod
    def set_rates(cls, base_fare, per_km_rate, minimum_fare, max_passengers):
        """Load the current rates from the database into the class (rates change with fuel prices)."""
        cls.BASE_FARE = float(base_fare)
        cls.PER_KM_RATE = float(per_km_rate)
        cls.MINIMUM_FARE = float(minimum_fare)
        cls.MAX_PASSENGERS = int(max_passengers)

    @classmethod
    def from_db_row(cls, row):
        """Factory: build a Kekeh, Taxi or PrivateCar object from a database row."""
        vehicle_class = VEHICLE_CLASSES[row["type_name"]]
        return vehicle_class(row["registration_no"], row["make_model"], row["colour"], row["supply_model"],
                             row["roadworthy_expiry"], row["insurance_expiry"], row["approval_status"],
                             row.get("owner_name"), row.get("vehicle_id"))

    # Static method
    @staticmethod
    def is_valid_registration(registration_no):
        text = str(registration_no).replace(" ", "")
        return 4 <= len(text) <= 10 and text.isalnum() and any(c.isalpha() for c in text) and any(c.isdigit() for c in text)

    def __str__(self):
        return self.summary()


class Kekeh(Vehicle):
    TYPE_NAME = "Kekeh"
    BASE_FARE, PER_KM_RATE, MINIMUM_FARE, MAX_PASSENGERS = 15, 6, 20, 3

    def description(self):
        return "Three-wheeled kekeh: the cheapest option for short trips, up to 3 passengers."


class Taxi(Vehicle):
    TYPE_NAME = "Taxi"
    BASE_FARE, PER_KM_RATE, MINIMUM_FARE, MAX_PASSENGERS = 25, 10, 35, 4

    def description(self):
        return "Saloon taxi: covered and comfortable, up to 4 passengers, ideal for shared rides."


class PrivateCar(Vehicle):
    TYPE_NAME = "Private Car"
    BASE_FARE, PER_KM_RATE, MINIMUM_FARE, MAX_PASSENGERS = 40, 14, 50, 4

    def description(self):
        return "Private car: the most comfortable option, booked for you alone or a small group."

    # Overriding with super(): a private car is never shared with strangers, so the
    # estimate is the same, but the description of the fare adds that note.
    def display_info(self):
        return super().display_info() + "\nNote         : private bookings only"


VEHICLE_CLASSES = {cls.TYPE_NAME: cls for cls in (Kekeh, Taxi, PrivateCar)}
