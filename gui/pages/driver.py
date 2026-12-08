"""
driver.py
Pages for drivers: the shift screen (go online, accept requests, start and
complete trips) and earnings with weekly commission.
"""

from datetime import date

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

from database.connection import DatabaseError
from gui import theme
from gui.dialogs import CancelRideDialog
from gui.icons import icon
from gui.pages.base import BasePage, TablePage
from gui.pages.dashboard import clear, section
from gui.widgets import DataTable, StatStrip, info, label, show_error


class DriverHomePage(BasePage):

    TITLE = "My shift"
    SUBTITLE = "Go online to receive bookings. Requests for your type of vehicle appear below."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("Content")
        v = QVBoxLayout(body)
        v.setContentsMargins(0, 0, 8, 0)
        v.setSpacing(16)
        scroll.setWidget(body)
        self.layout_.addWidget(scroll, 1)

        # status card
        self.card = QWidget()
        self.card.setObjectName("DriverCard")
        self.card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        cv = QHBoxLayout(self.card)
        cv.setContentsMargins(24, 20, 24, 20)
        texts = QVBoxLayout()
        self.state = label("")
        self.state.setStyleSheet(f"color:{theme.KEKEH}; font-weight:650;")
        self.name = label("")
        self.name.setStyleSheet("color:white; font-size:18pt; font-weight:700;")
        self.vehicle = label("", wrap=True)
        self.vehicle.setStyleSheet(f"color:{theme.SIDEBAR_TEXT};")
        texts.addWidget(self.state)
        texts.addWidget(self.name)
        texts.addWidget(self.vehicle)
        cv.addLayout(texts, 1)
        self.toggle = QPushButton()
        self.toggle.setObjectName("PrimaryButton")
        self.toggle.setMinimumSize(150, 42)
        self.toggle.clicked.connect(self._toggle_online)
        cv.addWidget(self.toggle)
        v.addWidget(self.card)
        self.notice = label("", "NoteText", wrap=True)
        self.notice.hide()
        v.addWidget(self.notice)

        self.stats = StatStrip()
        v.addWidget(self.stats)

        current, self.current_box = section("Your current ride", "Start the trip when everyone has boarded, "
                                            "and complete it at the destination. The fare is collected in cash.")
        v.addWidget(current)

        waiting, wv = section("Requests waiting for a driver", "Requests for your type of vehicle at your campus, "
                              "earliest first. Accept one to send the passengers your details by SMS.")
        self.requests = DataTable(("Ride", "Type", "When", "Pickup", "Destination", "Seats", "Fare (SLE)"), (1,))
        self.requests.setMinimumHeight(220)
        wv.addWidget(self.requests)
        accept_row = QHBoxLayout()
        self.accept_button = QPushButton(icon("check", theme.NIGHT, 16), "Accept request")
        self.accept_button.setObjectName("PrimaryButton")
        self.accept_button.clicked.connect(self._accept)
        accept_row.addWidget(self.accept_button)
        accept_row.addStretch()
        wv.addLayout(accept_row)
        v.addWidget(waiting)
        v.addStretch()

    # ------------------------------------------------------------------
    def refresh(self):
        try:
            row = self.registry.driver_repo.fetch_one(self.user.user_id)
            rides = self.registry.rides.for_driver(self.user.user_id)
            today = self.registry.driver_repo.earnings(self.user.user_id, date.today(), date.today())
        except DatabaseError as exc:
            show_error(self, "Database error", str(exc))
            return
        self.row = row
        vehicle = self.registry.vehicle_of(self.user.user_id)
        self.vehicle_obj = vehicle
        approved = row["approval_status"] == "Approved"
        self.name.setText(row["full_name"])
        rating = f"rating {float(row['rating_avg']):.2f} from {row['rating_count']}" if row["rating_count"] else "no ratings yet"
        self.vehicle.setText((vehicle.summary() + f", {vehicle.supply_model} model" if vehicle else "No vehicle assigned")
                             + f"\n{rating}")
        if not approved:
            self.state.setText(f"Account {row['approval_status'].lower()}")
            self.toggle.setText("Go online")
            self.toggle.setEnabled(False)
            self.notice.setText("Your account is waiting for an administrator to check your licence and vehicle. "
                                "You will receive an SMS when it is approved." if row["approval_status"] == "Pending"
                                else f"Your account is {row['approval_status'].lower()}. Please contact the campus coordinator.")
            self.notice.show()
        else:
            self.notice.hide()
            self.toggle.setEnabled(True)
            self.state.setText("You are online and can receive bookings" if row["is_online"] else "You are offline")
            self.toggle.setText("Go offline" if row["is_online"] else "Go online")

        self.stats.set_stats([
            (today["rides"], "Rides today", "completed", None),
            (f"{float(today['driver_amount']):,.2f}", "Earned today (SLE)", "your share of fares", None),
            (f"{float(row['commission_owed']):,.2f}", "Commission owed (SLE)", "5%, settled weekly" if
             row["employment_type"] == "Independent" else "not for employed drivers", None),
            (row["completed_rides"], "Rides in total", f"{row['cancelled_rides']} cancelled", None),
        ])

        clear(self.current_box, 3)
        live = [r for r in rides if r["status"] in ("Accepted", "In Progress")]
        live.sort(key=lambda r: (r["status"] != "In Progress", r["scheduled_for"] or r["requested_at"]))
        if not live:
            self.current_box.addWidget(label("No ride at the moment.", "Muted"))
        for ride in live[:2]:
            self._ride_block(ride)

        self.requests.set_rows([])
        if approved and vehicle:
            waiting = self.registry.rides.waiting_for_driver(self.registry.vehicle_types[vehicle.TYPE_NAME]["type_id"],
                                                             row.get("campus_code") or self.user.campus_code)
            self.requests.set_rows([(r["ride_code"], r["ride_type"], r["scheduled_for"].strftime("%a %H:%M") if r["scheduled_for"]
                                     else "Now", r["pickup"], r["destination"], r["seats_booked"], r["estimated_fare"])
                                    for r in waiting], [r["ride_id"] for r in waiting])
        self.accept_button.setEnabled(approved and bool(row["is_online"]) and vehicle is not None)

    def _ride_block(self, ride):
        title = label(f"{ride['ride_code']}  {ride['pickup']} to {ride['destination']}")
        title.setStyleSheet("font-weight:650; font-size:11pt;")
        self.current_box.addWidget(title)
        when = f"leaves {ride['scheduled_for']:%a %d %b %H:%M}" if ride["scheduled_for"] else "now"
        self.current_box.addWidget(label(f"{ride['ride_type']} ride, {ride['status']}, {when}, {ride['distance_km']:g} km, "
                                         f"fare SLE {float(ride['estimated_fare']):,.2f}", "Hint"))
        for p in self.registry.rides.passengers_of(ride["ride_id"]):
            self.current_box.addWidget(label(f"   {p['full_name']}  {p['phone']}  {p['seats']} seat(s), pays SLE "
                                             f"{float(p['fare_share']):,.2f}"))
        buttons = QHBoxLayout()
        if ride["status"] == "Accepted":
            start = QPushButton(icon("play", theme.NIGHT, 16), "Start trip")
            start.setObjectName("PrimaryButton")
            start.clicked.connect(lambda _, r=ride: self._move(r, "In Progress"))
            cancel = QPushButton(icon("close", "#992626", 16), "Cancel")
            cancel.setObjectName("DangerButton")
            cancel.clicked.connect(lambda _, r=ride: self._cancel(r))
            buttons.addWidget(start)
            buttons.addWidget(cancel)
        else:
            done = QPushButton(icon("check", theme.NIGHT, 16), "Complete trip")
            done.setObjectName("PrimaryButton")
            done.clicked.connect(lambda _, r=ride: self._move(r, "Completed"))
            buttons.addWidget(done)
        buttons.addStretch()
        holder = QWidget()
        holder.setLayout(buttons)
        buttons.setContentsMargins(0, 6, 0, 10)
        self.current_box.addWidget(holder)

    def _toggle_online(self):
        if self.run(self.registry.driver_repo.set_online, self.user.user_id, not self.row["is_online"]):
            self.context.data_changed()

    def _accept(self):
        key = self.requests.selected_key()
        if key is None:
            show_error(self, "Nothing selected", "Click a request in the table first.")
            return
        if self.run(self.registry.rides.accept, key, self.user.user_id, self.vehicle_obj.vehicle_id):
            ride = self.registry.rides.fetch_one(key)
            info(self, "Ride accepted", f"{ride['ride_code']}: pick up at {ride['pickup']}. The passengers have been "
                                        "sent your name, phone number and vehicle registration.")
            self.context.data_changed()

    def _move(self, ride, status):
        if self.run(self.registry.rides.set_status, ride["ride_id"], status):
            if status == "Completed":
                fresh = self.registry.rides.fetch_one(ride["ride_id"])
                split = self.registry.split_fare(fresh["vehicle_id"], fresh["final_fare"])
                info(self, "Trip completed", f"Fare SLE {split['gross']}. Your share SLE {split['driver']}; "
                                             f"KampusKar SLE {split['kampuskar']}" +
                                             (f"; vehicle owner SLE {split['owner']}" if split["owner"] else "") + ".")
            self.context.data_changed()

    def _cancel(self, ride):
        dialog = CancelRideDialog(self.registry, ride, self)
        if dialog.exec():
            self.context.data_changed()


class DriverEarningsPage(TablePage):

    TITLE = "Earnings"
    SUBTITLE = "Your share of every completed fare, week by week, and the commission you settle by mobile money."
    COLUMNS = ("Week starting", "Rides", "Fares (SLE)", "You earned (SLE)", "Commission (SLE)", "Settlement")
    BADGE_COLUMNS = (5,)
    SEARCH_HINT = "Search"
    EMPTY_TEXT = "No completed rides yet."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        self.stats = StatStrip()
        self.layout_.insertWidget(2, self.stats)

    def load(self):
        first = date.today().replace(day=1)
        month = self.registry.driver_repo.earnings(self.user.user_id, first, date.today())
        row = self.registry.driver_repo.fetch_one(self.user.user_id)
        self.stats.set_stats([
            (month["rides"], "Rides this month", f"since {first:%d %b}", None),
            (f"{float(month['gross_fare']):,.2f}", "Fares collected (SLE)", "this month", None),
            (f"{float(month['driver_amount']):,.2f}", "Your earnings (SLE)", "this month", "#1D6E3E"),
            (f"{float(row['commission_owed']):,.2f}", "Commission owed (SLE)", "all unsettled weeks", None),
        ])
        settled = {s["week_start"]: s["status"] for s in self.registry.finance.settlements()
                   if s["driver_id"] == self.user.user_id}
        rows = self.registry.driver_repo.weekly_earnings(self.user.user_id)
        return [(r["week"], r["rides"], r["fares"], r["earned"], r["commission"],
                 settled.get(r["week"], "-" if not r["commission"] else "Pending")) for r in rows], \
               [r["week"] for r in rows]
