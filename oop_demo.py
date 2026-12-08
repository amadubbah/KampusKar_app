"""
oop_demo.py
KampusKar - a console tour of the OOP concepts used in the project.
It does NOT need the database, so it is a quick way to show the classes working.

    python oop_demo.py
"""

from datetime import date

from models import (Administrator, Campus, CompanyFleetModel, Complaint, Coordinator, Driver, IndependentDriverModel,
                    Kekeh, OwnerPartnershipModel, Passenger, PickupPoint, PrivateCar, PrivateRide, Rating, SharedRide,
                    Taxi, Vehicle)


def heading(text):
    print("\n" + text)
    print("-" * len(text))


# 1. OBJECTS AND CLASSES ---------------------------------------------------
heading("1. Objects created from classes")
luct = Campus("LUCT", "Limkokwing University, Freetown", "Freetown", "Pilot", 2)
luct.add_pickup_point(PickupPoint("Main Gate", "Front entrance", is_standby=True))
luct.add_pickup_point(PickupPoint("Car Park", "Campus car park", is_standby=True))
for destination, km in (("Congo Cross", 6), ("Lumley", 9), ("Jui", 18), ("Calaba Town", 15)):
    luct.add_route(destination, km)
print(luct, "| phase:", luct.phase_name())
print("Pickup points (a list):", [str(p) for p in luct.pickup_points()])
print("Destinations (keys of a dictionary):", luct.destinations())
print("Typed places: Calaba Town -> Limkokwing is", luct.find_distance("Calaba Town", "Limkokwing"), "km (saved route,",
      "found the other way round); Main Gate -> Hill Cot Road is", luct.find_distance("Main Gate", "Hill Cot Road"),
      "(not saved, so the passenger types the distance)")

# 2. ENCAPSULATION (Lecture 5: two ways to write getters and setters) -------
heading("2. Encapsulation")
student = Passenger("Mohamed Alpha Dumbuya", "078300101", "Student", "905005866")
print("Regular getter  get_phone():", student.get_phone())
print("@property getter full_name :", student.full_name)
try:
    student.set_phone("12345")                     # the setter checks the value
except ValueError as error:
    print("Setter refused a bad phone number ->", error)
try:
    print(student.__phone)                         # private attribute cannot be reached from outside
except AttributeError:
    print("student.__phone cannot be read from outside the class (private attribute)")

# 3. INHERITANCE --------------------------------------------------------------
heading("3. Inheritance")
driver = Driver("Alusine Conteh", "077210012", "SL-DL-120577", date(2028, 5, 31), "Independent", "Approved")
coordinator = Coordinator("Mariama Sesay", "076100002")
admin = Administrator("System Administrator", "076100001")
print("Single     : Passenger ->", Passenger.__bases__[0].__name__)
print("Multiple   : Driver MRO ->", " -> ".join(c.__name__ for c in Driver.__mro__))
print("Multilevel : Administrator -> Coordinator -> Person")
print("Hierarchical: Kekeh, Taxi and PrivateCar all inherit from", Taxi.__bases__[0].__name__)
print("Coordinator can approve drivers?", coordinator.can("approve_drivers"))
print("Administrator can approve drivers?", admin.can("approve_drivers"))

# The mixin adds ratings to Driver
for stars in (5, 4, 5):
    driver.add_rating(stars)
print("Driver rating from the mixin:", driver.star_text())

# 4. POLYMORPHISM -------------------------------------------------------------
heading("4. Polymorphism")
print("Same method name, different answer for each class (6 km trip):")
for vehicle_class in (Kekeh, Taxi, PrivateCar):
    print(f"   {vehicle_class.TYPE_NAME:<12} estimate_fare(6) = SLE {vehicle_class.estimate_fare(6)}")
print("Each role answers get_role() in its own way:", [p.get_role() for p in (student, driver, coordinator, admin)])
print("Each supply model divides SLE 85 in its own way:")
for model in (IndependentDriverModel(), OwnerPartnershipModel(), CompanyFleetModel()):
    split = model.split(85)
    print(f"   {model.NAME:<12} driver {split['driver']:>6}  owner {split['owner']:>6}  KampusKar {split['kampuskar']:>6}")

# 5. ABSTRACTION --------------------------------------------------------------
heading("5. Abstraction")
try:
    Vehicle("AKT 1", "Toyota", "Yellow", "Independent", date(2027, 1, 1), date(2027, 1, 1))
except TypeError as error:
    print("An abstract class cannot be used to make an object ->", error)

# 6. COMPOSITION: a vehicle HAS a revenue model, a driver HAS a vehicle -------
heading("6. Composition")
taxi = Taxi("AKT 213", "Toyota Corolla", "Yellow", "Independent", date(2027, 6, 30), date(2027, 3, 31), "Approved")
driver.vehicle = taxi
print(driver.display_info())
print("The taxi's revenue model says:", taxi.revenue_model.explain())

# 7. A SHARED RIDE: capacity and fare division ------------------------------
heading("7. Shared ride (board and go)")
ride = SharedRide("KK-00066", "Taxi", "Main Gate", "Congo Cross", 6, Taxi.estimate_fare(6))
for name in ("Fatu Kanneh", "Ibrahim Sow", "Mohamed Alpha Dumbuya"):
    ride.add_passenger(name)
print(f"{ride.seats_booked()} passengers share SLE {ride.fare}: each pays SLE {ride.fare_for('Mohamed Alpha Dumbuya')}")
ride.change_status("Accepted")
ride.change_status("In Progress")
try:
    ride.add_passenger("Late Student")
except ValueError as error:
    print("Joining after departure is refused ->", error)
try:
    ride.change_status("Requested")
except ValueError as error:
    print("Going backwards is refused ->", error)
ride.change_status("Completed")
print(ride.summary())

private = PrivateRide("KK-00065", "Private Car", "Main Gate", "Lumley", 9, PrivateCar.estimate_fare(9))
private.add_passenger("Mohamed Alpha Dumbuya")
try:
    private.add_passenger("Stranger")
except ValueError as error:
    print("Private ride ->", error)

# 8. FEEDBACK ------------------------------------------------------------------
heading("8. Ratings and complaints")
print(Rating("KK-00066", "Mohamed Alpha Dumbuya", 5, "On time").summary())
complaint = Complaint("Mohamed Alpha Dumbuya", "Safety", "Driver used a phone while driving.", "KK-00066")
print(complaint.summary(), "| serious:", complaint.is_serious())

# 9. STATIC AND CLASS METHODS --------------------------------------------------
heading("9. Static and class methods")
print("Person.is_valid_phone('076512340') =", Driver.is_valid_phone("076512340"))
print("Vehicle.is_valid_registration('AKT 213') =", Vehicle.is_valid_registration("AKT 213"))
Taxi.set_rates(30, 12, 40, 4)                       # class method: new fuel price, new rates for every taxi
print("After Taxi.set_rates(30, 12, 40, 4), a 6 km taxi costs SLE", Taxi.estimate_fare(6))
Taxi.set_rates(25, 10, 35, 4)
print("Vehicles created in this demo (class attribute):", Vehicle.total_vehicles)
