"""
dialogs.py
Forms for adding and updating records. Every form inherits from RecordDialog
and overrides save() (polymorphism): the base class handles the layout,
the Save / Cancel buttons and showing errors, the subclass knows its fields.
"""

from datetime import date

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                             QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from database.connection import DatabaseError
from models import VEHICLE_CLASSES, Complaint, Driver, Passenger, Person
from gui.widgets import SearchCombo, label


# ----------------------------------------------------------------------
# small field builders
# ----------------------------------------------------------------------
def date_edit(value=None, allow_future=False):
    edit = QDateEdit()
    edit.setCalendarPopup(True)
    edit.setDisplayFormat("dd MMM yyyy")
    if not allow_future:
        edit.setMaximumDate(QDate.currentDate())
    edit.setDate(QDate(value.year, value.month, value.day) if value else QDate.currentDate())
    return edit


def py_date(edit):
    d = edit.date()
    return date(d.year(), d.month(), d.day())


def optional_number(minimum, maximum, decimals, empty_text, value=None, suffix=""):
    """Spin box whose lowest position means 'not entered'."""
    spin = QDoubleSpinBox()
    spin.setDecimals(decimals)
    spin.setRange(minimum - 10 ** -decimals, maximum)
    spin.setSpecialValueText(empty_text)
    spin.setSuffix(suffix)
    spin.setValue(float(value) if value is not None else spin.minimum())
    return spin


def spin_value(spin):
    return None if spin.value() == spin.minimum() else round(spin.value(), spin.decimals())


def combo(items, current=None):
    """items: list of (text, data). The list can be typed in to search it."""
    box = SearchCombo()
    for text, data in items:
        box.addItem(text, data)
    if current is not None:
        index = box.findData(current)
        if index >= 0:
            box.setCurrentIndex(index)
    return box


# ----------------------------------------------------------------------
# base class
# ----------------------------------------------------------------------
class RecordDialog(QDialog):

    def __init__(self, title, subtitle, parent=None, save_text="Save"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(520)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 22)
        outer.setSpacing(6)
        heading = label(title, "PageTitle")
        heading.setStyleSheet("font-size:15pt;")
        outer.addWidget(heading)
        outer.addWidget(label(subtitle, "PageSubtitle", wrap=True))
        outer.addSpacing(12)

        self.form = QFormLayout()
        self.form.setHorizontalSpacing(18)
        self.form.setVerticalSpacing(11)
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        outer.addLayout(self.form)

        self.hint = label("", "OkText", wrap=True)
        self.hint.hide()
        outer.addSpacing(8)
        outer.addWidget(self.hint)
        self.error = label("", "ErrorText", wrap=True)
        self.error.hide()
        outer.addWidget(self.error)
        outer.addSpacing(10)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        self.save_button = QPushButton(save_text)
        self.save_button.setObjectName("PrimaryButton")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._on_save)
        buttons.addWidget(cancel)
        buttons.addWidget(self.save_button)
        outer.addLayout(buttons)

    def add_row(self, text, widget):
        self.form.addRow(QLabel(text), widget)
        return widget

    def show_hint(self, text):
        self.hint.setText(text)
        self.hint.setVisible(bool(text))

    def _on_save(self):
        self.error.hide()
        try:
            self.save()
        except (ValueError, KeyError, DatabaseError) as exc:
            self.error.setText(str(exc).strip("'\""))
            self.error.show()
            return
        self.accept()

    def save(self):
        raise NotImplementedError("Each form overrides save().")


def text_or_none(edit):
    value = edit.text().strip()
    return value or None


def money_spin(value=0, maximum=100000):
    spin = QDoubleSpinBox()
    spin.setDecimals(2)
    spin.setRange(0, maximum)
    spin.setPrefix("SLE ")
    spin.setValue(float(value or 0))
    return spin


# ----------------------------------------------------------------------
# People
# ----------------------------------------------------------------------
class PassengerDialog(RecordDialog):
    """Register a passenger (also used on the sign-in screen) or edit one."""

    def __init__(self, registry, row=None, parent=None, self_signup=False, campus_codes=("LUCT",)):
        title = "Create your passenger account" if self_signup else ("Edit passenger" if row else "Register passenger")
        super().__init__(title, "Passengers sign up with a phone number, so ride confirmations can also be sent by SMS.",
                         parent, "Create account" if self_signup else "Save")
        self.registry, self.row = registry, row
        self.name = self.add_row("Full name", QLineEdit(row["full_name"] if row else ""))
        self.phone = self.add_row("Phone number", QLineEdit(row["phone"] if row else ""))
        self.phone.setPlaceholderText("e.g. 076512340")
        self.email = self.add_row("Email (optional)", QLineEdit(row["email"] or "" if row else ""))
        self.category = self.add_row("I am a", combo([(c, c) for c in Passenger.CATEGORIES], row["category"] if row else None))
        self.uni_id = self.add_row("University ID", QLineEdit(row["university_id"] or "" if row else ""))
        self.campus = None
        if not row:
            self.campus = self.add_row("Campus", combo([(c, c) for c in campus_codes]))
            self.password = self.add_row("Password", QLineEdit())
            self.password.setEchoMode(QLineEdit.EchoMode.Password)
            self.password2 = self.add_row("Repeat password", QLineEdit())
            self.password2.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_user_id = None

    def save(self):
        # Creating the object first lets the class check the name and phone (encapsulation)
        person = Passenger(self.name.text(), self.phone.text(), self.category.currentData(), self.uni_id.text().strip())
        if self.row:
            self.registry.users.update_passenger(self.row["user_id"], person.full_name, person.get_phone(),
                                                 self.email.text().strip(), person.category, person.university_id)
            return
        if len(self.password.text()) < 6:
            raise ValueError("The password must have at least 6 characters.")
        if self.password.text() != self.password2.text():
            raise ValueError("The two passwords are different.")
        self.new_user_id = self.registry.users.register_passenger(
            person.full_name, person.get_phone(), self.email.text().strip(),
            Person.hash_password(person.get_phone(), self.password.text()),
            self.campus.currentData(), person.category, person.university_id)


class DriverDialog(RecordDialog):

    def __init__(self, registry, row=None, parent=None, self_signup=False):
        if self_signup:
            title, subtitle, save_text = ("Apply to drive with KampusKar",
                                          "Your application is saved as Pending. A campus coordinator checks your licence, "
                                          "approves you and gives you a vehicle. You can sign in now and see your status.",
                                          "Send application")
        else:
            title = "Edit driver" if row else "Register driver"
            subtitle, save_text = ("A new driver is saved as Pending and cannot receive bookings until an administrator "
                                   "approves the account and the vehicle."), "Save"
        super().__init__(title, subtitle, parent, save_text)
        self.registry, self.row, self.self_signup = registry, row, self_signup
        self.name = self.add_row("Full name", QLineEdit(row["full_name"] if row else ""))
        self.phone = self.add_row("Phone number", QLineEdit(row["phone"] if row else ""))
        self.email = self.add_row("Email (optional)", QLineEdit((row["email"] or "") if row else ""))
        self.licence = self.add_row("Licence number", QLineEdit(row["licence_no"] if row else ""))
        self.expiry = self.add_row("Licence valid until", date_edit(row["licence_expiry"] if row else date(date.today().year + 1, 12, 31),
                                                                   allow_future=True))
        self.employment = self.add_row("Works as", combo([("Independent driver (own vehicle, pays 5% commission)", "Independent"),
                                                         ("Employed by KampusKar (partnership or company vehicle)", "Employed")],
                                                        row["employment_type"] if row else None))
        if not row:
            self.campus = self.add_row("Campus", combo([(c, c) for c in registry.campuses if registry.campuses[c].is_operating()]))
            if self_signup:
                self.password = self.add_row("Password", QLineEdit())
                self.password.setEchoMode(QLineEdit.EchoMode.Password)
                self.password2 = self.add_row("Repeat password", QLineEdit())
                self.password2.setEchoMode(QLineEdit.EchoMode.Password)
            else:
                self.password = self.add_row("First password", QLineEdit("Driver@123"))
                self.show_hint("The driver signs in with this phone number and password and can change the password later.")

    def save(self):
        driver = Driver(self.name.text(), self.phone.text(), self.licence.text(), py_date(self.expiry),
                        self.employment.currentData())
        if driver.licence_expiry < date.today():
            raise ValueError("The driving licence has already expired.")
        if self.row:
            self.registry.driver_repo.update(self.row["driver_id"], driver.full_name, driver.get_phone(),
                                             self.email.text().strip(), driver.licence_no, driver.licence_expiry,
                                             driver.employment_type)
        else:
            if self.self_signup:
                if len(self.password.text()) < 6:
                    raise ValueError("The password must have at least 6 characters.")
                if self.password.text() != self.password2.text():
                    raise ValueError("The two passwords are different.")
            self.registry.driver_repo.register(driver.full_name, driver.get_phone(), self.email.text().strip(),
                                               Person.hash_password(driver.get_phone(), self.password.text()),
                                               self.campus.currentData(), driver.licence_no, driver.licence_expiry,
                                               driver.employment_type)


class AssignVehicleDialog(RecordDialog):

    def __init__(self, registry, driver_row, parent=None):
        super().__init__("Assign a vehicle", f"Choose the vehicle {driver_row['full_name']} will drive. "
                         "A driver drives one vehicle at a time.", parent, "Assign")
        self.registry, self.driver_id = registry, driver_row["driver_id"]
        wanted = "Independent" if driver_row["employment_type"] == "Independent" else None
        items = []
        for vid, v in registry.vehicles.items():
            if (wanted and v.supply_model != wanted) or (not wanted and v.supply_model == "Independent"):
                continue
            current = f", now with {v.driver_name}" if v.driver_name else ""
            items.append((f"{v.registration_no}   {v.TYPE_NAME}, {v.supply_model}, {v.approval_status}{current}", vid))
        if not items:
            items = [("No suitable vehicle. Register the vehicle first.", None)]
        self.vehicle = self.add_row("Vehicle", combo(items))

    def save(self):
        if self.vehicle.currentData() is None:
            raise ValueError("Register the vehicle first on the Vehicles page.")
        self.registry.driver_repo.assign_vehicle(self.driver_id, self.vehicle.currentData())


# ----------------------------------------------------------------------
# Vehicles
# ----------------------------------------------------------------------
class VehicleDialog(RecordDialog):

    def __init__(self, registry, row=None, parent=None):
        super().__init__("Edit vehicle" if row else "Register vehicle",
                         "Roadworthiness and insurance must be valid before the vehicle can be approved.", parent)
        self.registry, self.row = registry, row
        self.reg = self.add_row("Registration", QLineEdit(row["registration_no"] if row else ""))
        self.reg.setPlaceholderText("e.g. AKT 213")
        self.type = self.add_row("Vehicle type", combo([(t, t) for t in registry.vehicle_types], row["type_name"] if row else None))
        self.make = self.add_row("Make and model", QLineEdit(row["make_model"] if row else ""))
        self.colour = self.add_row("Colour", QLineEdit(row["colour"] if row else ""))
        self.model = self.add_row("Supply model", combo(
            [("Independent driver (95% driver, 5% KampusKar)", "Independent"),
             ("Owner partnership (25% owner, 75% KampusKar)", "Partnership"),
             ("Company fleet (100% KampusKar)", "Company")], row["supply_model"] if row else None))
        owners = [("No owner (not a partnership)", None)] + [(f"{o['full_name']}  ({o['agreement_ref']})", o["owner_id"])
                                                            for o in registry.vehicle_repo.owners()]
        self.owner = self.add_row("Vehicle owner", combo(owners, row["owner_id"] if row else None))
        next_year = date(date.today().year + 1, 6, 30)
        self.roadworthy = self.add_row("Roadworthy until", date_edit(row["roadworthy_expiry"] if row else next_year, True))
        self.insurance = self.add_row("Insured until", date_edit(row["insurance_expiry"] if row else next_year, True))
        self.model.currentIndexChanged.connect(self._model_changed)
        self.type.currentIndexChanged.connect(self._model_changed)
        self._model_changed()

    def _model_changed(self):
        partnership = self.model.currentData() == "Partnership"
        self.owner.setEnabled(partnership)
        if not partnership:
            self.owner.setCurrentIndex(0)
        vehicle_class = VEHICLE_CLASSES[self.type.currentData()]
        self.show_hint(f"A 6 km {vehicle_class.TYPE_NAME.lower()} trip costs SLE {vehicle_class.estimate_fare(6)}; "
                       f"up to {vehicle_class.MAX_PASSENGERS} passengers.")

    def save(self):
        vehicle_class = VEHICLE_CLASSES[self.type.currentData()]
        owner_name = self.owner.currentText() if self.owner.currentData() else None
        vehicle = vehicle_class(self.reg.text(), self.make.text().strip(), self.colour.text().strip(),
                                self.model.currentData(), py_date(self.roadworthy), py_date(self.insurance),
                                owner_name=owner_name)
        problems = vehicle.validate()                      # Storable interface
        if problems:
            raise ValueError(" ".join(problems))
        record = vehicle.to_record()
        record["owner_id"] = self.owner.currentData()
        self.registry.vehicle_repo.save(record, self.row["vehicle_id"] if self.row else None)


class OwnerDialog(RecordDialog):

    def __init__(self, registry, parent=None):
        super().__init__("Add vehicle owner", "An owner who gives a vehicle to KampusKar under the partnership "
                         "model receives 25% of the fares it earns.", parent)
        self.registry = registry
        self.name = self.add_row("Full name", QLineEdit())
        self.phone = self.add_row("Phone number", QLineEdit())
        n = len(registry.vehicle_repo.owners()) + 1
        self.ref = self.add_row("Agreement reference", QLineEdit(f"KK-PA-{date.today().year}-{n:03d}"))
        self.signed = self.add_row("Agreement signed", date_edit())

    def save(self):
        if not Person.is_valid_phone(self.phone.text().strip()):
            raise ValueError("Phone must be 9 digits starting with 0.")
        if len(self.name.text().strip()) < 3:
            raise ValueError("Enter the owner's full name.")
        self.registry.vehicle_repo.add_owner(self.name.text().strip(), self.phone.text().strip(),
                                             self.ref.text().strip(), py_date(self.signed))


# ----------------------------------------------------------------------
# Rides and feedback
# ----------------------------------------------------------------------
class CancelRideDialog(RecordDialog):

    REASONS = ("Passenger cancelled", "No driver available", "Driver could not reach the pickup point",
               "Passenger did not come to the pickup point", "Vehicle broke down")

    def __init__(self, registry, ride, parent=None):
        super().__init__(f"Cancel {ride['ride_code']}", "Every passenger on the ride receives an SMS with the reason.",
                         parent, "Cancel ride")
        self.registry, self.ride = registry, ride
        self.reason = QComboBox()                    # pick a reason or type your own
        self.reason.setEditable(True)
        self.reason.addItems(self.REASONS)
        self.add_row("Reason", self.reason)

    def save(self):
        self.registry.rides.set_status(self.ride["ride_id"], "Cancelled", self.reason.currentText().strip() or "Cancelled")


class RatingDialog(RecordDialog):

    def __init__(self, registry, ride, passenger_id, parent=None):
        super().__init__(f"Rate your ride {ride['ride_code']}",
                         f"How was the trip with {ride['driver_name']} to {ride['destination']}?", parent, "Send rating")
        self.registry, self.ride, self.passenger_id = registry, ride, passenger_id
        row = QHBoxLayout()
        self.stars = 5
        self.star_buttons = []
        for n in range(1, 6):
            b = QPushButton("★")
            b.setObjectName("ChoiceButton")
            b.setFixedWidth(44)
            b.setStyleSheet("font-size:15pt; padding:4px;")
            b.clicked.connect(lambda _, n=n: self._set(n))
            self.star_buttons.append(b)
            row.addWidget(b)
        row.addStretch()
        holder = QWidget()
        holder.setLayout(row)
        row.setContentsMargins(0, 0, 0, 0)
        self.add_row("Stars", holder)
        self.comment = self.add_row("Comment", QPlainTextEdit())
        self.comment.setFixedHeight(70)
        self._set(5)

    def _set(self, n):
        self.stars = n
        for i, b in enumerate(self.star_buttons):
            b.setStyleSheet(f"font-size:15pt; padding:4px; color:{'#D9A300' if i < n else '#C7CCD6'};")
        words = {1: "Very poor", 2: "Poor", 3: "Okay", 4: "Good", 5: "Excellent"}
        self.show_hint(f"{n} star{'s' if n > 1 else ''}: {words[n]}")

    def save(self):
        rating = self.registry.new_rating(self.ride["ride_code"], "", self.stars, self.comment.toPlainText())
        self.registry.feedback.add_rating(self.ride["ride_id"], self.passenger_id, rating.stars, rating.comment)


class ComplaintDialog(RecordDialog):

    def __init__(self, registry, passenger_id, ride=None, parent=None, passengers=None):
        super().__init__("Report a problem",
                         "Safety complaints are investigated at once and the driver is taken offline until "
                         "a coordinator has checked what happened.", parent, "Send complaint")
        self.registry, self.passenger_id, self.ride = registry, passenger_id, ride
        self.passenger = None
        if passengers is not None:
            self.passenger = self.add_row("Passenger", combo([(p["full_name"], p["user_id"]) for p in passengers]))
        self.add_row("Ride", QLabel(f"{ride['ride_code']} to {ride['destination']} with {ride['driver_name'] or 'no driver'}"
                                    if ride else "Not about a particular ride"))
        self.category = self.add_row("What happened", combo([(c, c) for c in Complaint.CATEGORIES]))
        self.text = self.add_row("Details", QPlainTextEdit())
        self.text.setFixedHeight(90)

    def save(self):
        passenger_id = self.passenger.currentData() if self.passenger else self.passenger_id
        complaint = self.registry.new_complaint("", self.category.currentData(), self.text.toPlainText(),
                                                self.ride["ride_code"] if self.ride else None)
        self.registry.feedback.add_complaint(passenger_id, complaint.category, complaint.description,
                                             self.ride["ride_id"] if self.ride else None)


class ResolveComplaintDialog(RecordDialog):

    def __init__(self, registry, complaint, handler_id, can_suspend, parent=None):
        super().__init__(f"Close complaint {complaint['complaint_id']}",
                         f"{complaint['category']} complaint from {complaint['passenger']}: {complaint['description']}",
                         parent, "Close complaint")
        self.registry, self.complaint, self.handler_id = registry, complaint, handler_id
        self.status = self.add_row("Outcome", combo([("Resolved (the complaint was right)", "Resolved"),
                                                     ("Dismissed (no fault found)", "Dismissed")]))
        self.resolution = self.add_row("What was done", QPlainTextEdit())
        self.resolution.setFixedHeight(80)
        self.suspend = QCheckBox(f"Suspend the driver ({complaint['driver'] or 'none'})")
        self.suspend.setEnabled(bool(complaint["driver"]) and can_suspend)
        self.add_row("", self.suspend)
        if not can_suspend:
            self.show_hint("Only an administrator can suspend a driver.")

    def save(self):
        text = self.resolution.toPlainText().strip()
        if len(text) < 5:
            raise ValueError("Write what was done about the complaint.")
        self.registry.feedback.resolve(self.complaint["complaint_id"], self.handler_id, self.status.currentData(),
                                       text, self.suspend.isChecked() and self.status.currentData() == "Resolved")


# ----------------------------------------------------------------------
# Money
# ----------------------------------------------------------------------
class PaymentDialog(RecordDialog):

    def __init__(self, registry, unpaid_row, parent=None):
        super().__init__("Record payment", f"{unpaid_row['passenger']} on {unpaid_row['ride_code']}. "
                         "The amount must match the passenger's fare share.", parent, "Record payment")
        self.registry, self.row = registry, unpaid_row
        self.amount = self.add_row("Amount", money_spin(unpaid_row["fare_share"]))
        self.method = self.add_row("Paid by", combo([("Cash (pilot)", "Cash"), ("Orange Money", "Orange Money"),
                                                    ("Afrimoney", "Afrimoney")]))

    def save(self):
        self.registry.finance.record_payment(self.row["ride_id"], self.row["passenger_id"],
                                             round(self.amount.value(), 2), self.method.currentData())


class SettleDialog(RecordDialog):

    def __init__(self, registry, settlement, parent=None):
        super().__init__("Record commission payment",
                         f"{settlement['driver']} owes SLE {settlement['amount_due']:,.2f} for the week of "
                         f"{settlement['week_start']:%d %b} to {settlement['week_end']:%d %b %Y}.", parent, "Record payment")
        self.registry, self.row = registry, settlement
        self.amount = self.add_row("Amount received", money_spin(settlement["amount_due"]))
        self.method = self.add_row("Paid by", combo([("Orange Money", "Orange Money"), ("Afrimoney", "Afrimoney"),
                                                    ("Cash", "Cash")]))
        self.reference = self.add_row("Transaction reference", QLineEdit())
        self.reference.setPlaceholderText("e.g. OM-26120411")

    def save(self):
        if self.method.currentData() != "Cash" and len(self.reference.text().strip()) < 4:
            raise ValueError("Enter the mobile money transaction reference.")
        self.registry.finance.settle(self.row["settlement_id"], round(self.amount.value(), 2), self.method.currentData(),
                                     self.reference.text().strip() or None)


class ExpenseDialog(RecordDialog):

    CATEGORIES = ("Fuel", "Maintenance", "Insurance", "Driver Pay", "Repairs", "Other")

    def __init__(self, registry, parent=None):
        super().__init__("Record vehicle expense", "KampusKar pays the running costs of partnership and company "
                         "vehicles, so their costs are recorded to work out monthly profit.", parent)
        self.registry = registry
        vehicles = [(f"{v.registration_no}   {v.TYPE_NAME}, {v.supply_model}", vid)
                    for vid, v in registry.vehicles.items() if v.supply_model != "Independent"]
        self.vehicle = self.add_row("Vehicle", combo(vehicles))
        self.day = self.add_row("Date", date_edit())
        self.category = self.add_row("Category", combo([(c, c) for c in self.CATEGORIES]))
        self.amount = self.add_row("Amount", money_spin(0))
        self.notes = self.add_row("Notes", QLineEdit())

    def save(self):
        if self.amount.value() <= 0:
            raise ValueError("Enter the amount spent.")
        self.registry.finance.add_expense(self.vehicle.currentData(), py_date(self.day), self.category.currentData(),
                                          round(self.amount.value(), 2), self.notes.text().strip())


# ----------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------
class RatesDialog(RecordDialog):

    def __init__(self, registry, type_row, parent=None):
        super().__init__(f"{type_row['type_name']} fares", "Rates change with fuel prices and local transport "
                         "conditions. New rates apply to new bookings only.", parent)
        self.registry, self.row = registry, type_row
        self.base = self.add_row("Base fare", money_spin(type_row["base_fare"], 1000))
        self.per_km = self.add_row("Rate per km", money_spin(type_row["per_km_rate"], 1000))
        self.minimum = self.add_row("Minimum fare", money_spin(type_row["minimum_fare"], 1000))
        for spin in (self.base, self.per_km, self.minimum):
            spin.valueChanged.connect(self._preview)
        self._preview()

    def _preview(self):
        fare = max(self.base.value() + self.per_km.value() * 6, self.minimum.value())
        self.show_hint(f"A 6 km trip would cost SLE {fare:,.2f}.")

    def save(self):
        if self.per_km.value() <= 0:
            raise ValueError("The rate per km must be more than 0.")
        self.registry.campus_repo.update_rates(self.row["type_id"], self.base.value(), self.per_km.value(),
                                               self.minimum.value())


class RouteDialog(RecordDialog):

    def __init__(self, registry, parent=None):
        super().__init__("Add destination", "Distances are measured from the campus by road.", parent)
        self.registry = registry
        self.campus = self.add_row("Campus", combo([(f"{c.campus_code}  {c.campus_name}", c.campus_code)
                                                    for c in registry.campuses.values()]))
        self.zone = self.add_row("Destination area", QLineEdit())
        self.zone.setPlaceholderText("e.g. Lumley")
        self.km = QDoubleSpinBox()
        self.km.setRange(0.5, 200)
        self.km.setDecimals(1)
        self.km.setSuffix(" km")
        self.km.setValue(5)
        self.add_row("Distance", self.km)

    def save(self):
        zone = " ".join(self.zone.text().split()).title()
        if len(zone) < 3:
            raise ValueError("Enter the destination area.")
        self.registry.campus_repo.add_route(self.campus.currentData(), zone, self.km.value())


class PickupPointDialog(RecordDialog):

    def __init__(self, registry, parent=None):
        super().__init__("Add pickup point", "Standby points are where drivers wait during busy periods.", parent)
        self.registry = registry
        self.campus = self.add_row("Campus", combo([(f"{c.campus_code}  {c.campus_name}", c.campus_code)
                                                    for c in registry.campuses.values()]))
        self.name = self.add_row("Name", QLineEdit())
        self.description = self.add_row("Description", QLineEdit())
        self.standby = QCheckBox("Drivers wait here at peak times")
        self.add_row("", self.standby)

    def save(self):
        if len(self.name.text().strip()) < 3:
            raise ValueError("Enter the name of the pickup point.")
        self.registry.campus_repo.add_pickup_point(self.campus.currentData(), self.name.text().strip(),
                                                   self.description.text().strip(), self.standby.isChecked())


class PasswordDialog(RecordDialog):

    def __init__(self, registry, user, parent=None):
        super().__init__("Change password", "Use at least 6 characters.", parent)
        self.registry, self.user = registry, user
        self.p1 = self.add_row("New password", QLineEdit())
        self.p2 = self.add_row("Repeat password", QLineEdit())
        for e in (self.p1, self.p2):
            e.setEchoMode(QLineEdit.EchoMode.Password)

    def save(self):
        if len(self.p1.text()) < 6:
            raise ValueError("The password must have at least 6 characters.")
        if self.p1.text() != self.p2.text():
            raise ValueError("The two passwords are different.")
        self.registry.users.change_password(self.user.user_id, Person.hash_password(self.user.get_phone(), self.p1.text()))