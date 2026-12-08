"""
booking.py
Book a ride. Every field can be typed in:

  - the passenger's name and phone number (staff booking for someone; a new
    passenger gets an account straight away),
  - the campus (type part of the name, e.g. "Limk" or "FBC"),
  - where you are and where you are going: any place, e.g. "Calaba Town" to
    "Limkokwing", or "Main Gate" to "Hill Cot Road, house 12",
  - the distance: filled in automatically for a saved route, measured on the
    map (OpenStreetMap) with "Find on map", or typed,
  - the departure time of a shared ride (pick one or type e.g. 14:30).

The fare for every vehicle type is worked out by the OOP classes (Kekeh, Taxi,
PrivateCar) before the request is sent. After a private request the system
matches the best available driver and shows the driver's details.
"""

import re
from datetime import datetime, timedelta

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                             QLineEdit, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from database.connection import DatabaseError
from gui import theme
from gui.icons import icon
from gui.pages.base import BasePage
from gui.widgets import (DriverCard, FareCard, SearchCombo, label, place_box, set_suggestions, show_error,
                         surface)
from models import VEHICLE_CLASSES, Passenger, Person
from services.maps import MapError


# Class-departure periods from the report: (name, hour, minute)
DEPARTURE_TIMES = (("After morning classes", 11, 30), ("After afternoon classes", 14, 30),
                   ("After evening classes", 17, 30), ("After night classes", 20, 30))


def departure_choices(now=None):
    """The next six 'board and go' departure times (a list of (text, datetime) tuples)."""
    now = now or datetime.now()
    choices = []
    for day_offset in range(3):
        day = (now + timedelta(days=day_offset)).date()
        if day.weekday() == 6:            # no departures on Sunday
            continue
        for name, hour, minute in DEPARTURE_TIMES:
            when = datetime(day.year, day.month, day.day, hour, minute)
            if when > now + timedelta(minutes=10):
                word = "today" if day_offset == 0 else ("tomorrow" if day_offset == 1 else when.strftime("%A"))
                choices.append((f"{name}, {word} {when:%H:%M}", when))
    return choices[:6]


def parse_time(text, now=None):
    """A typed time such as '14:30', '2:30 pm' or '2.30pm' -> the next datetime at that time (None if unclear)."""
    now = now or datetime.now()
    match = re.fullmatch(r"\s*(\d{1,2})[:.](\d{2})\s*(am|pm)?\s*", text.lower())
    if not match:
        return None
    hour, minute, half = int(match.group(1)), int(match.group(2)), match.group(3)
    if half == "pm" and hour < 12:
        hour += 12
    if half == "am" and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        return None
    when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return when if when > now else when + timedelta(days=1)


class BookRidePage(BasePage):

    TITLE = "Book a ride"
    SUBTITLE = "Type where you are and where you are going. See the fare before you request."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        self.staff = self.user.can("manage_rides")
        self.selected_type = "Taxi"
        self.quotes = {}
        self.passengers = {}                # phone -> row (staff only)
        self.saved_distance = None
        self.distance_source = None         # 'saved', 'map' or 'typed'

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        holder.setObjectName("Content")
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 8, 0)
        row.setSpacing(18)
        scroll.setWidget(holder)
        self.layout_.addWidget(scroll, 1)

        # ---- left: trip details ----
        left = surface()
        left.setFixedWidth(460)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(22, 18, 22, 20)
        lv.setSpacing(6)
        lv.addWidget(label("Trip details", "SectionTitle"))
        lv.addSpacing(6)
        form = QFormLayout()
        form.setVerticalSpacing(11)
        form.setHorizontalSpacing(14)

        self.passenger_name = QLineEdit()
        self.passenger_name.setPlaceholderText("Type the passenger's full name")
        self.passenger_phone = QLineEdit()
        self.passenger_phone.setPlaceholderText("e.g. 078300101")
        if self.staff:
            form.addRow("Passenger name", self.passenger_name)
            form.addRow("Phone number", self.passenger_phone)

        self.campus = SearchCombo()
        form.addRow("Campus", self.campus)

        self.from_place = place_box("Where are you? e.g. Main Gate or Calaba Town")
        self.to_place = place_box("Where are you going? e.g. Lumley or your street")
        swap = QPushButton(icon("refresh", theme.INK, 14), "")
        swap.setToolTip("Swap: going to campus instead of from campus")
        swap.setFixedWidth(38)
        swap.clicked.connect(self._swap)
        from_row = QHBoxLayout()
        from_row.setSpacing(6)
        from_row.addWidget(self.from_place, 1)
        from_row.addWidget(swap)
        form.addRow("From", from_row)
        form.addRow("To", self.to_place)

        self.distance = QDoubleSpinBox()
        self.distance.setRange(0.5, 300)
        self.distance.setDecimals(1)
        self.distance.setSingleStep(0.5)
        self.distance.setSuffix(" km")
        self.distance.setValue(5)
        self.find_button = QPushButton(icon("book", theme.INK, 14), "Find on map")
        self.find_button.setToolTip("Measure the road distance on OpenStreetMap (needs internet)")
        self.find_button.clicked.connect(self._find_on_map)
        self.view_button = QPushButton(icon("link", theme.INK, 14), "View on map")
        self.view_button.setToolTip("Open the route on OpenStreetMap in your web browser")
        self.view_button.clicked.connect(self._view_on_map)
        form.addRow("Distance", self.distance)
        map_row = QHBoxLayout()
        map_row.setSpacing(6)
        map_row.addWidget(self.find_button)
        map_row.addWidget(self.view_button)
        map_row.addStretch()
        form.addRow("", map_row)
        self.distance_note = label("", "Hint", wrap=True)
        form.addRow("", self.distance_note)

        types = QHBoxLayout()
        types.setSpacing(6)
        self.type_group = QButtonGroup(self)
        for i, value in enumerate(("Private", "Shared")):
            b = QPushButton(value)
            b.setObjectName("ChoiceButton")
            b.setCheckable(True)
            b.setProperty("value", value)
            self.type_group.addButton(b, i)
            types.addWidget(b)
        self.type_group.button(0).setChecked(True)
        types.addStretch()
        form.addRow("Ride", types)

        self.when = QComboBox()             # pick a departure or type a time such as 14:30
        self.when.setEditable(True)
        form.addRow("Leaving", self.when)
        self.seats = QSpinBox()
        self.seats.setRange(1, 3)
        self.seats.setSuffix(" seat(s)")
        form.addRow("Seats", self.seats)
        lv.addLayout(form)
        lv.addSpacing(8)
        self.explain = label("", "Hint", wrap=True)
        lv.addWidget(self.explain)
        column = QVBoxLayout()
        column.addWidget(left)
        column.addStretch()
        row.addLayout(column)

        # ---- right: fares, breakdown and result ----
        right = QVBoxLayout()
        right.setSpacing(14)
        right.addWidget(label("Choose a vehicle", "SectionTitle"))
        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.cards = {}
        for type_name in VEHICLE_CLASSES:
            card = FareCard(type_name)
            card.clicked.connect(self._choose_type)
            self.cards[type_name] = card
            cards.addWidget(card)
        right.addLayout(cards)

        breakdown = surface()
        bv = QVBoxLayout(breakdown)
        bv.setContentsMargins(20, 16, 20, 16)
        bv.addWidget(label("How the fare is worked out", "SectionTitle"))
        self.breakdown = label("", wrap=True)
        self.breakdown.setStyleSheet("font-size:10.5pt;")
        bv.addWidget(self.breakdown)
        right.addWidget(breakdown)

        actions = QHBoxLayout()
        self.request_button = QPushButton(icon("check", theme.NIGHT, 16), "Request ride")
        self.request_button.setObjectName("PrimaryButton")
        self.request_button.setMinimumHeight(40)
        self.request_button.clicked.connect(self._request)
        actions.addWidget(self.request_button)
        actions.addStretch()
        right.addLayout(actions)

        self.result = label("", "OkText", wrap=True)
        self.result.hide()
        right.addWidget(self.result)
        self.driver_card = DriverCard()
        right.addWidget(self.driver_card)
        right.addStretch()
        row.addLayout(right, 1)

        self.campus.currentIndexChanged.connect(self._campus_changed)
        self.from_place.textChanged.connect(self._places_changed)
        self.to_place.textChanged.connect(self._places_changed)
        self.distance.valueChanged.connect(self._distance_typed)
        self.type_group.idClicked.connect(lambda _: self._ride_type_changed())
        self.seats.valueChanged.connect(self._update_quotes)
        self.passenger_name.textEdited.connect(self._name_typed)
        self.passenger_phone.textEdited.connect(self._phone_typed)

    # ------------------------------------------------------------------
    @property
    def ride_type(self):
        return self.type_group.checkedButton().property("value")

    @property
    def campus_code(self):
        return self.campus.currentData()

    def refresh(self):
        current = self.campus_code or self.user.campus_code
        self.campus.blockSignals(True)
        self.campus.clear()
        campuses = sorted(self.registry.operating_campuses(), key=lambda c: c.campus_code != self.user.campus_code)
        for c in campuses:
            self.campus.addItem(f"{c.campus_code}  {c.campus_name}", c.campus_code)
        self.campus.setCurrentIndex(max(self.campus.findData(current), 0))
        self.campus.blockSignals(False)

        self._load_passengers()
        self._campus_changed()
        self._ride_type_changed()

    def _load_passengers(self):
        """Names and phone numbers suggested while staff type (only staff book for other people)."""
        if not self.staff:
            return
        try:
            rows = [p for p in self.registry.users.passengers() if p["account_status"] == "Active"]
        except DatabaseError as exc:
            show_error(self, "Database error", str(exc))
            rows = []
        self.passengers = {p["phone"]: p for p in rows}
        set_suggestions(self.passenger_name, [p["full_name"] for p in rows]).activated.connect(self._name_typed)
        set_suggestions(self.passenger_phone, [p["phone"] for p in rows]).activated.connect(self._phone_typed)

    def _campus_changed(self):
        campus = self.registry.campuses.get(self.campus_code)
        if not campus:
            return
        suggestions = campus.place_suggestions()
        set_suggestions(self.from_place, suggestions)
        set_suggestions(self.to_place, suggestions)
        if not self.from_place.text().strip():
            self.from_place.setText(campus.pickup_points()[0].name if campus.pickup_points() else campus.campus_code)
        self._places_changed()

    def _swap(self):
        a, b = self.from_place.text(), self.to_place.text()
        self.from_place.setText(b)
        self.to_place.setText(a)

    def _name_typed(self, text=None):
        """Typing (or choosing) a known name fills in the phone number."""
        name = Person.tidy_name(self.passenger_name.text())
        found = [p for p in self.passengers.values() if p["full_name"].lower() == name.lower()]
        if len(found) == 1:
            self.passenger_phone.setText(found[0]["phone"])
        self._clear_result()

    def _phone_typed(self, text=None):
        """Typing (or choosing) a known phone number fills in the name."""
        row = self.passengers.get(self.passenger_phone.text().replace(" ", ""))
        if row:
            self.passenger_name.setText(row["full_name"])
        self._clear_result()

    def _places_changed(self):
        self._clear_result()
        self.saved_distance = self.registry.find_distance(self.campus_code, self.from_place.text(),
                                                          self.to_place.text())
        self.distance_source = None
        if self.saved_distance:
            self._set_distance(self.saved_distance, "saved")
            self.distance_note.setText(f"Saved route: {self.saved_distance:g} km.")
        elif self.to_place.text().strip():
            self.distance_note.setText("Not a saved route: click Find on map to measure it, or type the distance in km.")
        else:
            self.distance_note.setText("")
        self._update_quotes()

    def _set_distance(self, km, source):
        self.distance.blockSignals(True)
        self.distance.setValue(km)
        self.distance.blockSignals(False)
        self.distance_source = source

    def _distance_typed(self):
        self.distance_source = "typed"
        self._update_quotes()

    def _measure(self):
        """Measure the trip on the map; returns True if it worked (the note explains either way)."""
        pickup, dropoff = self.from_place.text().strip(), self.to_place.text().strip()
        if len(pickup) < 2 or len(dropoff) < 2:
            self.distance_note.setText("Type both places first.")
            return False
        campus = self.registry.campuses[self.campus_code]
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            km, note = self.registry.maps.road_distance(pickup, dropoff, campus)
        except MapError as exc:
            self.distance_note.setText(str(exc))
            return False
        finally:
            QApplication.restoreOverrideCursor()
        self._set_distance(km, "map")
        self.distance_note.setText(note)
        self._update_quotes()
        return True

    def _find_on_map(self):
        if self.saved_distance:
            self.distance_note.setText(f"This is a saved route: {self.saved_distance:g} km. No map search needed.")
            return
        self._measure()

    def _view_on_map(self):
        pickup, dropoff = self.from_place.text().strip(), self.to_place.text().strip()
        if len(pickup) < 2 or len(dropoff) < 2:
            show_error(self, "Type both places", "Type where you are and where you are going first.")
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            link = self.registry.maps.map_link(pickup, dropoff, self.registry.campuses[self.campus_code])
        except MapError as exc:
            QApplication.restoreOverrideCursor()
            show_error(self, "Map not available", str(exc))
            return
        QApplication.restoreOverrideCursor()
        QDesktopServices.openUrl(QUrl(link))

    def _ride_type_changed(self):
        shared = self.ride_type == "Shared"
        self.when.clear()
        if shared:
            for text, when in departure_choices():
                self.when.addItem(text, when)
            self.when.lineEdit().setPlaceholderText("or type a time, e.g. 14:30")
            self.explain.setText("Shared rides leave after classes at 11:30, 14:30, 17:30 and 20:30, or at a time you "
                                 "type. Passengers with the same pickup, drop-off and time share one vehicle and "
                                 "divide the fare.")
        else:
            self.when.addItem("Now, from the pickup place", None)
            self.explain.setText("A private ride is the whole vehicle for you (and anyone you bring). The best approved "
                                 "driver who is online at this campus is matched straight away.")
        self._update_quotes()

    def _choose_type(self, type_name):
        self.selected_type = type_name
        self._update_quotes()

    def _update_quotes(self):
        self._clear_result()
        shared = self.ride_type == "Shared"
        distance = self.distance.value()
        capacity = VEHICLE_CLASSES[self.selected_type].MAX_PASSENGERS
        self.seats.setMaximum(capacity if not shared else min(capacity, 3))
        for q in self.registry.quote(distance, self.ride_type):          # polymorphic fare estimate
            self.quotes[q["type_name"]] = q
            self.cards[q["type_name"]].set_quote(float(q["total"]), float(q["each_if_full"]), q["seats"], q["rates"], shared)
            self.cards[q["type_name"]].set_selected(q["type_name"] == self.selected_type)
        q = self.quotes[self.selected_type]
        cls = VEHICLE_CLASSES[self.selected_type]
        raw = cls.BASE_FARE + cls.PER_KM_RATE * distance
        trip = f"{self.from_place.text().strip() or '?'} to {self.to_place.text().strip() or '?'}, {distance:g} km"
        lines = [trip,
                 f"{self.selected_type}: SLE {cls.BASE_FARE:g} base fare + {cls.PER_KM_RATE:g} x {distance:g} km "
                 f"= SLE {raw:,.2f}" + (f", raised to the minimum fare of SLE {cls.MINIMUM_FARE:g}" if raw < cls.MINIMUM_FARE else "")]
        if shared:
            lines.append(f"Shared by a full {self.selected_type.lower()} ({q['seats']} seats): SLE {float(q['each_if_full']):,.2f} per seat.")
            lines.append(f"You book {self.seats.value()} seat(s). Until others join you pay up to SLE {float(q['total']):,.2f}; "
                         "your share drops each time a passenger joins.")
        else:
            lines.append(f"You pay SLE {float(q['total']):,.2f} in cash to the driver (Orange Money and Afrimoney are coming).")
        self.breakdown.setText("\n".join(lines))

    def _clear_result(self):
        self.result.hide()
        self.driver_card.hide()

    # ------------------------------------------------------------------
    def _departure_time(self):
        """The chosen departure, or the typed time; None for a private ride leaving now."""
        if self.ride_type != "Shared":
            return None
        index = self.when.currentIndex()
        if index >= 0 and self.when.currentText() == self.when.itemText(index):
            return self.when.itemData(index)
        when = parse_time(self.when.currentText())
        if when is None:
            raise ValueError("Type the departure time like 14:30 or 2:30 pm, or pick one from the list.")
        return when

    def _passenger_id(self):
        """The passenger who travels. Staff type a name and phone; a new phone number gets a new account."""
        if not self.staff:
            return self.user.user_id, ""
        phone = self.passenger_phone.text().replace(" ", "")
        name = self.passenger_name.text()
        if not Person.is_valid_phone(phone):
            raise ValueError("Type the passenger's phone number: 9 digits starting with 0, e.g. 078300101.")
        row = self.registry.users.find_passenger(phone)
        if row:
            if row["account_status"] != "Active":
                raise ValueError(f"{row['full_name']}'s account is suspended.")
            return row["user_id"], ""
        person = Passenger(name, phone)                    # the class checks the name and phone
        first_password = f"Pass@{phone[-4:]}"
        user_id = self.registry.users.register_passenger(person.full_name, person.get_phone(), None,
                                                         Person.hash_password(person.get_phone(), first_password),
                                                         self.campus_code, "Student", None)
        return user_id, (f"New passenger account created for {person.full_name} ({phone}). "
                         f"First password: {first_password}. ")

    def _request(self):
        pickup, dropoff = self.from_place.text().strip(), self.to_place.text().strip()
        try:
            if len(pickup) < 2 or len(dropoff) < 2:
                raise ValueError("Type where the passenger is (From) and where they are going (To).")
            if self.distance_source is None and not self._measure():
                raise ValueError("The distance could not be measured on the map. Type the approximate distance "
                                 "in km, then press Request ride again.")
            when = self._departure_time()
            passenger_id, note = self._passenger_id()
        except (ValueError, DatabaseError) as exc:
            show_error(self, "Check the trip details", str(exc))
            return
        try:
            ride_id = self.registry.rides.request(passenger_id, self.campus_code, pickup, dropoff, self.selected_type,
                                                  self.ride_type, when, self.seats.value(), self.distance.value())
            ride = self.registry.rides.fetch_one(ride_id)
            message = None
            if ride["status"] == "Requested" and self.ride_type == "Private":
                try:
                    self.registry.rides.match_driver(ride_id)        # stored procedure sp_match_driver
                    ride = self.registry.rides.fetch_one(ride_id)
                except DatabaseError as exc:
                    message = (f"Request {ride['ride_code']} is saved. {exc} The next free driver will see it "
                               "on their screen, or a coordinator will assign one.")
        except DatabaseError as exc:
            show_error(self, "Could not book the ride", str(exc))
            return

        passengers = self.registry.rides.passengers_of(ride_id)
        if self.ride_type == "Shared":
            others = len(passengers) - 1
            share = next(float(p["fare_share"]) for p in passengers if p["passenger_id"] == passenger_id)
            message = (f"Booked on {ride['ride_code']} from {ride['pickup']} to {ride['destination']}, leaving "
                       f"{ride['scheduled_for']:%a %d %b at %H:%M}. "
                       + (f"{others} other passenger(s) are already on it. " if others else
                          "You are the first passenger; others going the same way will join. ")
                       + f"Your share now: SLE {share:,.2f}." + ("" if ride["driver_name"] else
                                                                  " A driver will be confirmed before departure by SMS."))
        elif not message:
            message = (f"{ride['ride_code']} confirmed: {ride['pickup']} to {ride['destination']}, "
                       f"SLE {float(ride['estimated_fare']):,.2f}. An SMS with these details has been sent.")
        self.result.setObjectName("OkText" if ride["driver_name"] or self.ride_type == "Shared" else "NoteText")
        self.result.style().unpolish(self.result)
        self.result.style().polish(self.result)
        self.result.setText(note + message)
        self.result.show()
        self.driver_card.show_ride(ride)
        if note:
            self._load_passengers()             # the new passenger is suggested next time
        self.context.others_changed.emit()       # other pages show the new ride when they are opened
