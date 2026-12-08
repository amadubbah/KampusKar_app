"""
people.py
KampusKar - Person class and its subclasses (the four user roles in the report)

    Person (abstract base class)
      |-- Passenger                       SINGLE inheritance
      |-- Driver(RatableMixin, Person)    MULTIPLE inheritance
      |-- Coordinator
            |-- Administrator             MULTILEVEL inheritance: Person -> Coordinator -> Administrator

Lecture 5 shows two ways to write getters and setters. Both are used here:
  1. Regular methods:          get_phone() / set_phone()
  2. The @property decorator:  full_name, approval_status, is_online
"""

import hashlib
from abc import ABC, abstractmethod
from datetime import date

from models.interfaces import Displayable
from models.mixins import RatableMixin


class Person(Displayable, ABC):

    # Class attributes
    PHONE_LENGTH = 9                    # Sierra Leone numbers: 0 + 8 digits, e.g. 076512340
    ROLES = ("Passenger", "Driver", "Coordinator", "Admin")
    PERMISSIONS = ()                    # each role overrides this tuple

    def __init__(self, full_name, phone, user_id=None, campus_code="LUCT", account_status="Active"):
        # Private attributes
        self.__full_name = ""
        self.__phone = None
        self.__user_id = user_id
        self.full_name = full_name      # @property setter
        self.set_phone(phone)           # regular setter method
        # Public attributes
        self.campus_code = campus_code
        self.account_status = account_status

    # 1. Getter and setter using REGULAR METHODS (Lecture 5, method 1)
    def get_phone(self):
        return self.__phone

    def set_phone(self, new_phone):
        new_phone = str(new_phone or "").replace(" ", "")
        if not Person.is_valid_phone(new_phone):
            raise ValueError("Phone must be 9 digits starting with 0, e.g. 076512340.")
        self.__phone = new_phone

    # 2. Getter and setter using the @property DECORATOR (Lecture 5, method 2)
    @property
    def full_name(self):
        return self.__full_name

    @full_name.setter
    def full_name(self, value):
        value = Person.tidy_name(value)
        if len(value) < 3:
            raise ValueError("Full name must have at least 3 characters.")
        self.__full_name = value

    @property
    def user_id(self):
        return self.__user_id

    # Abstract method: every role must say what it is
    @abstractmethod
    def get_role(self):
        """Return the role name stored in the users table."""

    # Instance methods
    def can(self, permission):
        """True if this role has the permission (each subclass overrides PERMISSIONS)."""
        return permission in self.PERMISSIONS

    def is_active(self):
        return self.account_status == "Active"

    def display_info(self):
        return (f"Name    : {self.__full_name}\n"
                f"Role    : {self.get_role()}\n"
                f"Phone   : {self.__phone}\n"
                f"Campus  : {self.campus_code}")

    # Displayable interface
    def to_row(self):
        return (self.__full_name, self.get_role(), self.__phone, self.campus_code, self.account_status)

    def summary(self):
        return f"{self.__full_name} ({self.get_role()}, {self.__phone})"

    # Static methods
    @staticmethod
    def is_valid_phone(phone):
        phone = str(phone)
        return len(phone) == Person.PHONE_LENGTH and phone.startswith("0") and phone.isdigit()

    @staticmethod
    def tidy_name(name):
        """'  coolest   bah ' -> 'coolest bah' (extra spaces removed)."""
        return " ".join(str(name or "").split())

    @staticmethod
    def hash_password(phone, password):
        """SHA-256 hash of 'phone:password' - the plain password is never stored."""
        return hashlib.sha256(f"{phone}:{password}".encode("utf-8")).hexdigest()

    def __str__(self):
        return self.summary()


class Passenger(Person):

    CATEGORIES = ("Student", "Lecturer", "Staff")
    PERMISSIONS = ("book_ride", "join_shared_ride", "rate_ride", "complain", "view_own_rides")

    def __init__(self, full_name, phone, category="Student", university_id="", **details):
        super().__init__(full_name, phone, **details)
        if category not in Passenger.CATEGORIES:
            raise ValueError(f"Category must be one of: {', '.join(Passenger.CATEGORIES)}.")
        self.category = category
        self.university_id = university_id

    def get_role(self):
        return "Passenger"

    def display_info(self):
        return super().display_info() + f"\nCategory: {self.category} ({self.university_id or 'no ID'})"


class Driver(RatableMixin, Person):
    """MRO: Driver -> RatableMixin -> Person -> Displayable -> ABC"""

    APPROVAL_STATUSES = ("Pending", "Approved", "Rejected", "Suspended")
    EMPLOYMENT_TYPES = ("Independent", "Employed")
    PERMISSIONS = ("go_online", "accept_ride", "update_ride_status", "view_own_earnings")

    def __init__(self, full_name, phone, licence_no, licence_expiry, employment_type="Independent",
                 approval_status="Pending", is_online=False, **details):
        super().__init__(full_name, phone, **details)        # RatableMixin, then Person
        if not str(licence_no).strip():
            raise ValueError("Driving licence number is required.")
        if employment_type not in Driver.EMPLOYMENT_TYPES:
            raise ValueError("Employment type must be Independent or Employed.")
        self.__licence_no = str(licence_no).strip().upper()   # private and read-only
        self.licence_expiry = licence_expiry
        self.employment_type = employment_type
        self.__approval_status = "Pending"
        self.__is_online = False
        self.approval_status = approval_status
        self.is_online = is_online
        self.vehicle = None                                     # a Vehicle object (composition)

    @property
    def licence_no(self):
        return self.__licence_no

    @property
    def approval_status(self):
        return self.__approval_status

    @approval_status.setter
    def approval_status(self, value):
        if value not in Driver.APPROVAL_STATUSES:
            raise ValueError(f"Approval status must be one of: {', '.join(Driver.APPROVAL_STATUSES)}.")
        self.__approval_status = value
        if value != "Approved":
            self.__is_online = False

    @property
    def is_online(self):
        return self.__is_online

    @is_online.setter
    def is_online(self, value):
        if value and not self.can_receive_bookings(check_online=False):
            raise ValueError("Only an approved driver with a valid licence can go online.")
        self.__is_online = bool(value)

    def get_role(self):
        return "Driver"

    def can_receive_bookings(self, check_online=True):
        """The report's rule: no bookings until the driver is approved."""
        licence_ok = self.licence_expiry is None or self.licence_expiry >= date.today()
        online_ok = self.__is_online if check_online else True
        return self.__approval_status == "Approved" and licence_ok and online_ok and self.is_active()

    def display_info(self):
        vehicle = self.vehicle.summary() if self.vehicle else "No vehicle assigned"
        return (super().display_info()
                + f"\nLicence : {self.__licence_no}\nStatus  : {self.__approval_status}"
                + f"\nRating  : {self.star_text()}\nVehicle : {vehicle}")


class Coordinator(Person):
    """Campus coordinator: manages rides, departures, drivers' daily work and complaints."""

    PERMISSIONS = ("book_ride", "manage_rides", "manage_departures", "handle_complaints",
                   "view_reports", "register_vehicles", "record_settlements")

    def get_role(self):
        return "Coordinator"


class Administrator(Coordinator):
    """An Administrator can do everything a Coordinator can, plus approvals,
    fare settings and deleting records (MULTILEVEL inheritance)."""

    PERMISSIONS = Coordinator.PERMISSIONS + ("approve_drivers", "approve_vehicles", "edit_fares", "delete_records")

    def get_role(self):
        return "Admin"


# Dictionary used to create the right object from a database row (factory)
ROLE_CLASSES = {"Passenger": Passenger, "Driver": Driver, "Coordinator": Coordinator, "Admin": Administrator}
