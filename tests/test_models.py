"""
Unit tests for the KampusKar OOP classes (no database needed).

    python -m unittest discover tests -v
"""

import unittest
from datetime import date, timedelta
from decimal import Decimal

from models import (Administrator, Campus, PickupPoint, CompanyFleetModel, Complaint, Coordinator, Driver, IndependentDriverModel,
                    Kekeh, OwnerPartnershipModel, Passenger, PrivateCar, PrivateRide, Rating, SharedRide, Taxi, Vehicle)

NEXT_YEAR = date.today() + timedelta(days=365)


class FareTests(unittest.TestCase):
    def test_report_examples_for_6_km(self):
        self.assertEqual(Kekeh.estimate_fare(6), Decimal("51.00"))
        self.assertEqual(Taxi.estimate_fare(6), Decimal("85.00"))
        self.assertEqual(PrivateCar.estimate_fare(6), Decimal("124.00"))

    def test_minimum_fare_applies(self):
        self.assertEqual(Kekeh.estimate_fare(0.5), Decimal("20.00"))     # 15 + 3 = 18 -> minimum 20

    def test_distance_must_be_positive(self):
        with self.assertRaises(ValueError):
            Taxi.estimate_fare(0)


class RevenueModelTests(unittest.TestCase):
    def test_three_models_split_85(self):
        self.assertEqual(IndependentDriverModel().split(85)["kampuskar"], Decimal("4.25"))
        self.assertEqual(OwnerPartnershipModel().split(85)["owner"], Decimal("21.25"))
        self.assertEqual(CompanyFleetModel().split(85)["kampuskar"], Decimal("85.00"))

    def test_split_always_adds_up(self):
        for model in (IndependentDriverModel(), OwnerPartnershipModel(), CompanyFleetModel()):
            s = model.split("123.45")
            self.assertEqual(s["driver"] + s["owner"] + s["kampuskar"], s["gross"])

    def test_report_projection(self):
        gross = Decimal(75) * 150 * 26
        self.assertEqual(IndependentDriverModel().split(gross)["kampuskar"], Decimal("14625.00"))


class PeopleTests(unittest.TestCase):
    def test_phone_validation(self):
        with self.assertRaises(ValueError):
            Passenger("Mohamed Alpha Dumbuya", "12345")
        self.assertEqual(Passenger("Mohamed Alpha Dumbuya", "078 300 101").get_phone(), "078300101")

    def test_permissions_by_role(self):
        self.assertFalse(Coordinator("Mariama Sesay", "076100002").can("approve_drivers"))
        self.assertTrue(Administrator("Admin", "076100001").can("approve_drivers"))
        self.assertTrue(Administrator("Admin", "076100001").can("handle_complaints"))   # inherited

    def test_pending_driver_cannot_go_online(self):
        driver = Driver("Alpha Kargbo", "077210020", "SL-DL-1", NEXT_YEAR)
        with self.assertRaises(ValueError):
            driver.is_online = True

    def test_driver_mro_and_ratings(self):
        driver = Driver("Alusine Conteh", "077210012", "SL-DL-2", NEXT_YEAR, approval_status="Approved")
        driver.add_rating(5)
        driver.add_rating(4)
        self.assertEqual(driver.average_rating, 4.5)
        self.assertEqual(Driver.__mro__[1].__name__, "RatableMixin")


class VehicleTests(unittest.TestCase):
    def test_abstract_vehicle(self):
        with self.assertRaises(TypeError):
            Vehicle("AKT 1", "Toyota", "Yellow", "Independent", NEXT_YEAR, NEXT_YEAR)

    def test_partnership_needs_owner(self):
        with self.assertRaises(ValueError):
            Taxi("AKT 999", "Toyota", "Yellow", "Partnership", NEXT_YEAR, NEXT_YEAR)

    def test_expired_documents_block_approval(self):
        with self.assertRaises(ValueError):
            Taxi("AKT 998", "Toyota", "Yellow", "Independent", date(2020, 1, 1), NEXT_YEAR, "Approved")


class RideTests(unittest.TestCase):
    def test_shared_fare_divided(self):
        ride = SharedRide("KK-1", "Taxi", "Main Gate", "Congo Cross", 6, Taxi.estimate_fare(6))
        for name in ("A", "B", "C"):
            ride.add_passenger(name)
        self.assertEqual(ride.fare_for("A"), Decimal("28.33"))

    def test_capacity(self):
        ride = SharedRide("KK-2", "Kekeh", "Main Gate", "Lumley", 9, Kekeh.estimate_fare(9))
        ride.add_passenger("A", 3)
        with self.assertRaises(ValueError):
            ride.add_passenger("B")

    def test_status_flow(self):
        ride = PrivateRide("KK-3", "Taxi", "Main Gate", "Jui", 18, Taxi.estimate_fare(18))
        with self.assertRaises(ValueError):
            ride.change_status("Completed")
        for status in ("Accepted", "In Progress", "Completed"):
            ride.change_status(status)
        self.assertEqual(ride.final_fare, Decimal("205.00"))


class OtherTests(unittest.TestCase):
    def test_campus_routes(self):
        campus = Campus("LUCT", "Limkokwing", "Freetown", "Pilot", 2)
        campus.add_route("Jui", 18)
        self.assertEqual(campus.distance_to("Jui"), 18)
        with self.assertRaises(ValueError):
            Campus("luct", "x", "y")

    def test_typed_places(self):
        campus = Campus("LUCT", "Limkokwing University of Creative Technology", "Freetown", "Pilot", 2)
        campus.add_pickup_point(PickupPoint("Main Gate", is_standby=True))
        campus.add_route("Calaba Town", 15)
        self.assertEqual(campus.find_distance("Main Gate", "calaba  town"), 15)      # from campus
        self.assertEqual(campus.find_distance("Calaba Town", "Limkokwing"), 15)      # to campus, by part of its name
        self.assertEqual(campus.find_distance("LUCT", "Calaba Town"), 15)            # by campus code
        self.assertIsNone(campus.find_distance("Main Gate", "Hill Cot Road"))         # not saved: distance is typed

    def test_feedback(self):
        with self.assertRaises(ValueError):
            Rating("KK-1", "A", 6)
        self.assertTrue(Complaint("A", "Safety", "Driver was speeding badly.").is_serious())


if __name__ == "__main__":
    unittest.main()
