"""
ride.py
KampusKar - Ride class and its subclasses

    Ride (abstract base class)            <- implements Displayable
      |-- PrivateRide     one passenger (or one booking), the whole fare
      |-- SharedRide      'board and go': several passengers divide the fare

A ride moves through these stages (report section 3):
    Requested -> Accepted -> In Progress -> Completed      (or Cancelled)
"""

from abc import abstractmethod
from decimal import Decimal

from models.interfaces import Displayable
from models.revenue import money


class Ride(Displayable):

    # Class attributes: the allowed status changes (a dictionary of tuples)
    STATUSES = ("Requested", "Accepted", "In Progress", "Completed", "Cancelled")
    NEXT_STATUS = {
        "Requested": ("Accepted", "Cancelled"),
        "Accepted": ("In Progress", "Cancelled"),
        "In Progress": ("Completed",),
        "Completed": (),
        "Cancelled": (),
    }
    RIDE_TYPE = ""

    def __init__(self, ride_code, vehicle_type, pickup, destination, distance_km, estimated_fare,
                 status="Requested", driver_name=None, registration_no=None, ride_id=None, final_fare=None,
                 scheduled_for=None, requested_at=None):
        # Private attributes
        self.__ride_code = ride_code
        self.__status = status if status in Ride.STATUSES else "Requested"
        self.__ride_id = ride_id
        # Protected: the passengers dictionary is used by the subclasses
        self._passengers = {}               # passenger name -> seats booked
        # Public attributes
        self.vehicle_type = vehicle_type
        self.pickup = pickup
        self.destination = destination
        self.distance_km = float(distance_km)
        self.estimated_fare = money(estimated_fare)
        self.final_fare = money(final_fare) if final_fare is not None else None
        self.driver_name = driver_name
        self.registration_no = registration_no
        self.scheduled_for = scheduled_for
        self.requested_at = requested_at

    # Abstract methods
    @abstractmethod
    def capacity(self):
        """How many seats can be booked on this ride."""

    @abstractmethod
    def fare_for(self, passenger):
        """What one passenger pays."""

    # Properties
    @property
    def ride_code(self):
        return self.__ride_code

    @property
    def ride_id(self):
        return self.__ride_id

    @property
    def status(self):
        return self.__status

    @property
    def fare(self):
        return self.final_fare if self.final_fare is not None else self.estimated_fare

    # Instance methods
    def change_status(self, new_status):
        """Move to the next stage, refusing changes the report does not allow."""
        if new_status not in Ride.NEXT_STATUS[self.__status]:
            raise ValueError(f"Ride {self.__ride_code} cannot change from {self.__status} to {new_status}.")
        self.__status = new_status
        if new_status == "Completed" and self.final_fare is None:
            self.final_fare = self.estimated_fare

    def next_actions(self):
        return Ride.NEXT_STATUS[self.__status]

    def is_live(self):
        return self.__status in ("Requested", "Accepted", "In Progress")

    def add_passenger(self, name, seats=1):
        if self.__status not in ("Requested", "Accepted"):
            raise ValueError(f"Ride {self.__ride_code} has already started or finished.")
        if self.seats_booked() + seats > self.capacity():
            raise ValueError(f"Only {self.seats_left()} seat(s) left on ride {self.__ride_code}.")
        self._passengers[name] = self._passengers.get(name, 0) + seats

    def seats_booked(self):
        return sum(self._passengers.values())

    def seats_left(self):
        return self.capacity() - self.seats_booked()

    def passengers(self):
        return dict(self._passengers)

    def display_info(self):
        driver = f"{self.driver_name} ({self.registration_no})" if self.driver_name else "Waiting for a driver"
        return (f"Ride        : {self.__ride_code} ({self.RIDE_TYPE})\n"
                f"Status      : {self.__status}\n"
                f"From        : {self.pickup}\n"
                f"To          : {self.destination} ({self.distance_km:g} km)\n"
                f"Vehicle     : {self.vehicle_type}\n"
                f"Driver      : {driver}\n"
                f"Fare        : SLE {self.fare}")

    # Displayable interface
    def to_row(self):
        return (self.__ride_code, self.RIDE_TYPE, self.pickup, self.destination, self.vehicle_type,
                float(self.fare), self.__status)

    def summary(self):
        return f"{self.__ride_code} {self.pickup} -> {self.destination}, {self.vehicle_type}, SLE {self.fare} [{self.__status}]"

    # Class method: factory
    @classmethod
    def from_db_row(cls, row):
        ride_class = SharedRide if row["ride_type"] == "Shared" else PrivateRide
        return ride_class(row["ride_code"], row["vehicle_type"], row["pickup"], row["destination"], row["distance_km"],
                          row["estimated_fare"], row["status"], row.get("driver_name"), row.get("registration_no"),
                          row.get("ride_id"), row.get("final_fare"), row.get("scheduled_for"), row.get("requested_at"))

    def __str__(self):
        return self.summary()


class PrivateRide(Ride):
    RIDE_TYPE = "Private"
    CAPACITY_BY_TYPE = {"Kekeh": 3, "Taxi": 4, "Private Car": 4}

    def capacity(self):
        return PrivateRide.CAPACITY_BY_TYPE.get(self.vehicle_type, 1)

    def add_passenger(self, name, seats=1):
        if self._passengers and name not in self._passengers:
            raise ValueError("A private ride is booked by one passenger only.")
        super().add_passenger(name, seats)

    def fare_for(self, passenger):
        return self.fare if passenger in self._passengers else Decimal("0.00")


class SharedRide(Ride):
    """Passengers travelling in the same direction share one vehicle and divide the fare."""

    RIDE_TYPE = "Shared"
    CAPACITY_BY_TYPE = {"Kekeh": 3, "Taxi": 4, "Private Car": 4}

    def capacity(self):
        return SharedRide.CAPACITY_BY_TYPE.get(self.vehicle_type, 1)

    def fare_for(self, passenger):
        """The fare is divided by seats: SLE 85 shared by 3 people = SLE 28.33 each."""
        seats = self._passengers.get(passenger, 0)
        if not seats:
            return Decimal("0.00")
        return money(self.fare * seats / self.seats_booked())

    def share_if_full(self):
        return money(self.fare / self.capacity())

    def display_info(self):
        text = super().display_info()
        if self.scheduled_for:
            text += f"\nDeparture   : {self.scheduled_for:%d %b %H:%M}"
        return text + f"\nSeats       : {self.seats_booked()} of {self.capacity()} booked"
