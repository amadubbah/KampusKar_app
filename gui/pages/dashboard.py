"""
dashboard.py
'Today' page for coordinators and administrators: the day's figures, the
departure board, rides on the road and what needs attention.
"""

from datetime import datetime

from PyQt6.QtWidgets import QGridLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

from database.connection import DatabaseError
from gui import theme
from gui.icons import icon
from gui.pages.base import BasePage
from gui.widgets import AlertRow, BarChart, DepartureBoard, StatStrip, label, show_error, surface


def section(title, note=""):
    """A white surface with a title; returns (frame, layout)."""
    frame = surface()
    v = QVBoxLayout(frame)
    v.setContentsMargins(20, 16, 20, 16)
    v.setSpacing(4)
    v.addWidget(label(title, "SectionTitle"))
    if note:
        v.addWidget(label(note, "Hint", wrap=True))
    v.addSpacing(6)
    return frame, v


def clear(layout, keep=0):
    while layout.count() > keep:
        item = layout.takeAt(keep)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()


class DashboardPage(BasePage):

    TITLE = "Today"
    SUBTITLE = "Live rides, shared departures and anything that needs a decision."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        book = QPushButton(icon("plus", theme.NIGHT, 16), "Book a ride")
        book.setObjectName("PrimaryButton")
        book.clicked.connect(self._open_booking)
        refresh = QPushButton(icon("refresh", theme.INK, 16), "Refresh")
        refresh.clicked.connect(self.refresh)
        self.header_actions.addWidget(refresh)
        self.header_actions.addWidget(book)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("Content")
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(0, 0, 8, 0)
        self.body.setSpacing(16)
        scroll.setWidget(body)
        self.layout_.addWidget(scroll, 1)

        self.stats = StatStrip()
        self.body.addWidget(self.stats)
        self.board = DepartureBoard("Board and go departures")
        self.body.addWidget(self.board)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)
        live, self.live_list = section("Rides on the road", "Requested, accepted and in-progress rides, earliest first.")
        attention, self.attention_list = section("Needs a decision", "Approvals, complaints and commission waiting for staff.")
        dest, dv = section("Where students go", "Completed rides by destination since the pilot started.")
        self.destinations = BarChart()
        self.destinations.label_width = 100
        dv.addWidget(self.destinations)
        slots, sv = section("When they travel", "Completed rides by class-departure period.")
        self.slots = BarChart()
        self.slots.label_width = 100
        sv.addWidget(self.slots)
        grid.addWidget(live, 0, 0)
        grid.addWidget(attention, 0, 1)
        grid.addWidget(dest, 1, 0)
        grid.addWidget(slots, 1, 1)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        self.body.addLayout(grid)
        self.body.addStretch()

    def _open_booking(self):
        from gui.pages.booking import BookRidePage
        self.window().open_page(BookRidePage)

    def refresh(self):
        try:
            d = self.registry.reports.dashboard()
            board = self.registry.rides.departure_board()
            live = self.registry.rides.live()
            pending = self.registry.reports.pending_approvals()
            complaints = [c for c in self.registry.feedback.fetch_all() if c["status"] in ("Open", "Investigating")]
            destinations = self.registry.reports.rides_by_destination()
            slots = {r["slot"]: r["rides"] for r in self.registry.reports.rides_by_slot()}
        except DatabaseError as exc:
            show_error(self, "Database error", str(exc))
            return

        self.stats.set_stats([
            (d["rides_today"], "Rides today", "requested since midnight", None),
            (d["waiting"], "Waiting for a driver", "requests not yet matched", "#3366CC" if d["waiting"] else None),
            (d["drivers_free"], "Drivers free now", f"{d['drivers_online']} online, {d['drivers_approved']} approved", None),
            (d["complaints_open"], "Open complaints", "open or being investigated", "#CC3D3D" if d["complaints_open"] else None),
            (f"{float(d['income_month']):,.0f}", "KampusKar income (SLE)", "commission and fleet share this month", None),
        ])
        self.board.set_rows(board, f"{len(board)} departure{'s' if len(board) != 1 else ''}, updated {datetime.now():%H:%M}")

        clear(self.live_list, 3)
        if not live:
            self.live_list.addWidget(label("No rides on the road right now.", "Muted"))
        for r in live:
            colour = theme.STATUS_COLOURS[r["status"]][0]
            when = f"departs {r['scheduled_for']:%a %H:%M}" if r["scheduled_for"] else f"requested {r['requested_at']:%H:%M}"
            who = f"{r['driver_name']}, {r['vehicle_type']} {r['registration_no']}" if r["driver_name"] else f"{r['vehicle_type']}, no driver yet"
            self.live_list.addWidget(AlertRow(f"{r['ride_code']}  {r['pickup']} to {r['destination']}",
                                              f"{r['ride_type']} ride, {r['seats_booked']} seat(s), {who}, {when}",
                                              r["status"], colour))

        clear(self.attention_list, 3)
        rows = 0
        for p in pending:
            self.attention_list.addWidget(AlertRow(f"{p['item']} waiting for approval", f"{p['name']}, {p['document']}",
                                                   "Pending", theme.STATUS_COLOURS["Pending"][0]))
            rows += 1
        for c in complaints:
            self.attention_list.addWidget(AlertRow(f"{c['category']} complaint from {c['passenger']}",
                                                   f"{c['ride_code'] or 'No ride'}, driver {c['driver'] or '-'}, "
                                                   f"{c['created_at']:%d %b}", c["status"],
                                                   theme.STATUS_COLOURS[c["status"]][0]))
            rows += 1
        if float(d["commission_owed"]) > 0:
            self.attention_list.addWidget(AlertRow("Commission not yet settled",
                                                   "Independent drivers pay their 5% weekly by mobile money",
                                                   f"SLE {float(d['commission_owed']):,.2f}", "#D98E04"))
            rows += 1
        if not rows:
            self.attention_list.addWidget(label("Nothing is waiting. Well done.", "Muted"))
        self.attention_list.addStretch()
        self.live_list.addStretch()

        self.destinations.value_format = lambda v: f"{v}"
        self.destinations.set_data([(r["destination"], r["rides"], theme.KEKEH) for r in destinations])
        order = ("Morning", "Afternoon", "Evening", "Night", "Off-peak", "On demand")
        self.slots.set_data([(s, slots.get(s, 0), theme.NIGHT) for s in order if s in slots])
