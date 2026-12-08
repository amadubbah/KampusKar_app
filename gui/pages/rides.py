"""
rides.py
Ride lists: all rides (staff), the departure board (staff and passengers),
a passenger's own trips and a driver's own rides.
"""

from PyQt6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QInputDialog, QPushButton, QTabWidget, QVBoxLayout)

from database.connection import DatabaseError
from gui import theme
from gui.dialogs import CancelRideDialog, ComplaintDialog, RatingDialog
from gui.pages.base import BasePage, TablePage
from gui.widgets import SearchCombo, DataTable, DepartureBoard, confirm, info, label, show_error


def when_text(r):
    when = r["scheduled_for"] or r["requested_at"]
    return when.strftime("%d %b %H:%M") if when else "-"


class RideDetailsDialog(QDialog):
    """Shows a ride through its OOP object (PrivateRide or SharedRide) and its passengers."""

    def __init__(self, registry, ride_id, parent=None):
        super().__init__(parent)
        row = registry.rides.fetch_one(ride_id)
        passengers = registry.rides.passengers_of(ride_id)
        ride = registry.make_ride(row, passengers)          # factory: PrivateRide or SharedRide object
        self.setWindowTitle(row["ride_code"])
        self.setMinimumWidth(760)
        v = QVBoxLayout(self)
        v.setContentsMargins(26, 22, 26, 20)
        v.setSpacing(8)
        title = label(f"{row['ride_code']}  {row['pickup']} to {row['destination']}", "PageTitle")
        title.setStyleSheet("font-size:15pt;")
        v.addWidget(title)
        v.addWidget(label(f"{type(ride).__name__} object, status {ride.status}. Next possible steps: "
                          f"{', '.join(ride.next_actions()) or 'none (finished)'}.", "PageSubtitle", wrap=True))
        text = label(ride.display_info())
        text.setStyleSheet("font-family:'DejaVu Sans Mono','Consolas',monospace; font-size:9.5pt; background:white;"
                           f"border:1px solid {theme.LINE}; border-radius:8px; padding:10px;")
        v.addWidget(text)
        times = [("Requested", row["requested_at"]), ("Accepted", row["accepted_at"]), ("Started", row["started_at"]),
                 ("Completed", row["completed_at"]), ("Cancelled", row["cancelled_at"])]
        v.addWidget(label("   ".join(f"{name} {t:%d %b %H:%M}" for name, t in times if t)
                          + (f"   Reason: {row['cancel_reason']}" if row["cancel_reason"] else ""), "Hint", wrap=True))
        v.addSpacing(6)
        v.addWidget(label("Passengers", "SectionTitle"))
        table = DataTable(("Passenger", "Phone", "Seats", "Fare share (SLE)", "Paid"), badge_columns=(4,))
        table.set_rows([(p["full_name"], p["phone"], p["seats"], p["fare_share"], p["paid"]) for p in passengers])
        table.setMinimumHeight(60 + 42 * max(len(passengers), 1))
        v.addWidget(table)
        if row["vehicle_id"] and ride.status == "Completed":
            split = registry.split_fare(row["vehicle_id"], ride.fare)
            model = registry.vehicles[row["vehicle_id"]].supply_model
            v.addWidget(label(f"Fare split ({model} model): driver SLE {split['driver']}, owner SLE {split['owner']}, "
                              f"KampusKar SLE {split['kampuskar']}.", "OkText", wrap=True))
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        h = QHBoxLayout()
        h.addStretch()
        h.addWidget(close)
        v.addLayout(h)


class RideActionsMixin:
    """Shared actions for pages that list rides (a mixin used with TablePage)."""

    def current_ride(self):
        key = self.selected_or_warn()
        return None if key is None else self.registry.rides.fetch_one(key)

    def show_details(self, key=None):
        key = key if key is not None else self.selected_or_warn()
        if key is not None:
            RideDetailsDialog(self.registry, key, self).exec()

    def find_driver(self):
        ride = self.current_ride()
        if not ride:
            return
        if ride["status"] != "Requested":
            show_error(self, "Driver already assigned", f"{ride['ride_code']} is {ride['status']}.")
            return
        try:
            self.registry.rides.match_driver(ride["ride_id"])
        except DatabaseError as exc:
            show_error(self, "No driver matched", str(exc))
            return
        ride = self.registry.rides.fetch_one(ride["ride_id"])
        info(self, "Driver matched", f"{ride['driver_name']} ({ride['driver_phone']}, rating {ride['driver_rating']}) "
                                     f"will drive {ride['ride_code']} in {ride['vehicle_type']} {ride['registration_no']}.\n\n"
                                     "Every passenger has been sent an SMS with these details.")
        self.context.data_changed()

    def move_to(self, status):
        ride = self.current_ride()
        if ride and self.run(self.registry.rides.set_status, ride["ride_id"], status):
            self.context.data_changed()

    def cancel_ride(self):
        ride = self.current_ride()
        if ride:
            if ride["status"] not in ("Requested", "Accepted"):
                show_error(self, "Cannot cancel", f"{ride['ride_code']} is {ride['status']}.")
                return
            self.open_dialog(CancelRideDialog(self.registry, ride, self))


# ----------------------------------------------------------------------
class RidesPage(RideActionsMixin, TablePage):

    TITLE = "Rides"
    SUBTITLE = "Every request from every campus. Select a ride to match a driver or move it to the next stage."
    COLUMNS = ("Ride", "Type", "Status", "When", "Pickup", "Destination", "Vehicle", "Driver", "Seats", "Fare (SLE)")
    BADGE_COLUMNS = (1, 2)
    SEARCH_HINT = "Search ride, driver, place"
    BUTTONS_IN_TOOLBAR = True
    EMPTY_TEXT = "No rides match."

    def build_filters(self, toolbar):
        self.status_filter = SearchCombo()
        self.status_filter.addItem("All stages", None)
        for s in ("Requested", "Accepted", "In Progress", "Completed", "Cancelled"):
            self.status_filter.addItem(s, s)
        self.status_filter.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self.status_filter)

    def build_buttons(self, toolbar):
        self.add_button("match", "Find a driver", "drivers", self.find_driver, primary=True, toolbar=toolbar)
        self.add_button("start", "Start trip", "play", lambda: self.move_to("In Progress"), toolbar=toolbar)
        self.add_button("complete", "Complete", "check", lambda: self.move_to("Completed"), toolbar=toolbar)
        self.add_button("cancel", "Cancel ride", "close", self.cancel_ride, danger=True, toolbar=toolbar)
        self.add_button("details", "Details", "search", self.show_details, toolbar=toolbar)

    def load(self):
        rows = self.registry.rides.fetch_all(self.status_filter.currentData())
        return [(r["ride_code"], r["ride_type"], r["status"], when_text(r), r["pickup"], r["destination"],
                 f"{r['vehicle_type']} {r['registration_no'] or ''}".strip(), r["driver_name"] or "-",
                 r["seats_booked"], r["final_fare"] or r["estimated_fare"]) for r in rows], [r["ride_id"] for r in rows]

    def open_item(self, key):
        self.show_details(key)


# ----------------------------------------------------------------------
class DeparturesPage(RideActionsMixin, TablePage):

    TITLE = "Departures"
    SUBTITLE = "Shared 'board and go' rides leaving after classes. Join one going your way and the fare is divided."
    COLUMNS = ("Ride", "Leaves", "Period", "From", "To", "Vehicle", "Driver", "Seats taken", "Total (SLE)",
               "Each (SLE)", "Board")
    BADGE_COLUMNS = (10,)
    SEARCH_HINT = "Search destination"
    EMPTY_TEXT = "No shared departures yet."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        self.board = DepartureBoard("Leaving soon")
        self.layout_.insertWidget(2, self.board)

    def build_buttons(self, toolbar):
        if self.user.can("join_shared_ride"):
            self.add_button("join", "Join this ride", "plus", self.join, primary=True, toolbar=toolbar)
            self.add_button("leave", "Leave ride", "close", self.leave, danger=True, toolbar=toolbar)
        else:
            self.add_button("match", "Find a driver", "drivers", self.find_driver, primary=True, toolbar=toolbar)
            self.add_button("cancel", "Cancel ride", "close", self.cancel_ride, danger=True, toolbar=toolbar)
        self.add_button("details", "Details", "search", self.show_details, toolbar=toolbar)

    def load(self):
        rows = self.registry.rides.departure_board()
        self.board.set_rows(rows[:5], "the next five, earliest first")
        return [(r["ride_code"], r["scheduled_for"].strftime("%a %d %b %H:%M"), r["slot"], f"{r['pickup']} ({r['campus_code']})", r["destination"],
                 f"{r['vehicle_type']} {r['registration_no'] if r['registration_no'] != '-' else ''}".strip(),
                 r["driver_name"], f"{r['seats_booked']} of {r['capacity']}", r["total_fare"], r["share_now"],
                 r["board_status"]) for r in rows], [r["ride_id"] for r in rows]

    def open_item(self, key):
        self.show_details(key)

    def join(self):
        ride = self.current_ride()
        if not ride:
            return
        left = int(self.registry.vehicle_types[ride["vehicle_type"]]["max_passengers"]) - int(ride["seats_booked"])
        if left <= 0:
            show_error(self, "Ride is full", f"{ride['ride_code']} has no seats left. Book a new shared ride instead.")
            return
        seats, ok = QInputDialog.getInt(self, f"Join {ride['ride_code']}",
                                        f"To {ride['destination']} at {ride['scheduled_for']:%H:%M}. How many seats? "
                                        f"({left} left)", 1, 1, left)
        if ok and self.run(self.registry.rides.join, ride["ride_id"], self.user.user_id, seats):
            each = float(ride["estimated_fare"]) / (int(ride["seats_booked"]) + seats)
            info(self, "You are on the ride", f"You joined {ride['ride_code']}. Your share is now about "
                                              f"SLE {each * seats:,.2f} and will drop if more passengers join.")
            self.context.data_changed()

    def leave(self):
        ride = self.current_ride()
        if ride and confirm(self, "Leave ride", f"Leave {ride['ride_code']} to {ride['destination']}? The fare will "
                                                "be divided between the passengers who stay.", "Leave ride"):
            if self.run(self.registry.rides.leave, ride["ride_id"], self.user.user_id):
                self.context.data_changed()


# ----------------------------------------------------------------------
class _TripsTable(RideActionsMixin, TablePage):
    COLUMNS = ("Ride", "When", "Type", "From", "To", "Vehicle", "Driver", "Fare (SLE)", "Status", "Paid", "Stars")
    BADGE_COLUMNS = (2, 8, 9)
    SEARCH_HINT = "Search your trips"
    EMPTY_TEXT = "No trips yet. Book your first ride."
    TITLE = "My trips"

    def build_buttons(self, toolbar):
        self.add_button("rate", "Rate driver", "star", self.rate, primary=True, toolbar=toolbar)
        self.add_button("complain", "Report a problem", "flag", self.complain, toolbar=toolbar)
        self.add_button("leave", "Cancel booking", "close", self.leave, danger=True, toolbar=toolbar)
        self.add_button("details", "Details", "search", self.show_details, toolbar=toolbar)

    def load(self):
        rows = self.registry.rides.for_passenger(self.user.user_id)
        self._rows = {r["ride_id"]: r for r in rows}
        return [(r["ride_code"], when_text(r), r["ride_type"], r["pickup"], r["destination"],
                 f"{r['vehicle_type']} {r['registration_no'] or ''}".strip(), r["driver_name"] or "Finding a driver",
                 r["fare_share"], r["status"], r["paid"] if r["status"] == "Completed" else None,
                 "★" * r["my_stars"] if r["my_stars"] else "-") for r in rows], [r["ride_id"] for r in rows]

    def open_item(self, key):
        self.show_details(key)

    def rate(self):
        key = self.selected_or_warn()
        if key is None:
            return
        ride = self._rows[key]
        if ride["status"] != "Completed":
            show_error(self, "Not finished yet", "You can rate the driver once the ride is completed.")
        elif ride["my_stars"]:
            show_error(self, "Already rated", f"You gave this ride {ride['my_stars']} stars.")
        else:
            self.open_dialog(RatingDialog(self.registry, ride, self.user.user_id, self))

    def complain(self):
        key = self.table.selected_key()
        self.open_dialog(ComplaintDialog(self.registry, self.user.user_id, self._rows.get(key), self))

    def leave(self):
        key = self.selected_or_warn()
        if key is None:
            return
        ride = self._rows[key]
        if confirm(self, "Cancel booking", f"Cancel your booking on {ride['ride_code']} to {ride['destination']}?",
                   "Cancel booking") and self.run(self.registry.rides.leave, key, self.user.user_id):
            self.context.data_changed()


class _MessagesTable(TablePage):
    COLUMNS = ("Sent", "Message", "Status")
    BADGE_COLUMNS = (2,)
    SEARCH_HINT = "Search messages"
    EMPTY_TEXT = "No text messages yet."
    TITLE = "Messages"

    def load(self):
        rows = self.registry.reports.sms_outbox(self.user.user_id)
        return [(r["created_at"].strftime("%d %b %H:%M"), r["message"], r["status"]) for r in rows], [r["sms_id"] for r in rows]


class MyTripsPage(BasePage):

    TITLE = "My trips"
    SUBTITLE = "Your rides, what you paid, and the text messages sent to your phone."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        self.tabs = QTabWidget()
        self.trips = _TripsTable(context, embedded=True)
        self.messages = _MessagesTable(context, embedded=True)
        self.tabs.addTab(self.trips, "Trips")
        self.tabs.addTab(self.messages, "Text messages")
        self.layout_.addWidget(self.tabs, 1)

    def refresh(self):
        self.trips.refresh()
        self.messages.refresh()


# ----------------------------------------------------------------------
class DriverRidesPage(RideActionsMixin, TablePage):

    TITLE = "My rides"
    SUBTITLE = "Every ride you have accepted, with the fare and what you earned."
    COLUMNS = ("Ride", "When", "Type", "From", "To", "Passengers", "Fare (SLE)", "You earned (SLE)", "Status")
    BADGE_COLUMNS = (2, 8)
    SEARCH_HINT = "Search your rides"
    EMPTY_TEXT = "No rides yet."

    def build_buttons(self, toolbar):
        self.add_button("details", "Details", "search", self.show_details, toolbar=toolbar)

    def load(self):
        rows = self.registry.rides.for_driver(self.user.user_id)
        return [(r["ride_code"], when_text(r), r["ride_type"], r["pickup"], r["destination"], r["seats_booked"],
                 r["final_fare"] or r["estimated_fare"], r["driver_amount"], r["status"]) for r in rows], \
               [r["ride_id"] for r in rows]

    def open_item(self, key):
        self.show_details(key)
