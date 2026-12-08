"""OOP model classes of KampusKar."""

from models.campus import Campus, PickupPoint
from models.feedback import Complaint, Rating
from models.interfaces import Displayable, Storable
from models.mixins import RatableMixin
from models.people import ROLE_CLASSES, Administrator, Coordinator, Driver, Passenger, Person
from models.revenue import (REVENUE_MODELS, CompanyFleetModel, IndependentDriverModel, OwnerPartnershipModel,
                            RevenueModel)
from models.ride import PrivateRide, Ride, SharedRide
from models.vehicle import VEHICLE_CLASSES, Kekeh, PrivateCar, Taxi, Vehicle
