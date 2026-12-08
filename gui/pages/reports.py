"""
reports.py
Reports for evaluating the pilot (report section 8): waiting time, completion,
shared rides, ratings, complaints and income; driver performance; the campus
roll-out plan; the SMS outbox and the audit log.
"""

from datetime import date, timedelta
from decimal import Decimal

from PyQt6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QScrollArea, QSpinBox, QTabWidget,
                             QVBoxLayout, QWidget)

from database.connection import DatabaseError
from gui import theme
from gui.pages.base import BasePage, TablePage
from gui.pages.dashboard import section
from gui.widgets import SearchCombo, BarChart, StatStrip, label, show_error
from models import Campus, IndependentDriverModel


class _EvaluationTab(QWidget):

    def __init__(self, page):
        super().__init__()
        self.page = page
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 12, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("Content")
        v = QVBoxLayout(body)
        v.setContentsMargins(0, 0, 8, 0)
        v.setSpacing(14)
        scroll.setWidget(body)
        outer.addWidget(scroll)

        filters = QHBoxLayout()
        self.campus = SearchCombo()
        self.campus.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.month = SearchCombo()
        today = date.today()
        for back in range(4):
            y, m = today.year, today.month - back
            while m <= 0:
                y, m = y - 1, m + 12
            start = date(y, m, 1)
            end = date(y + (m == 12), m % 12 + 1, 1)
            self.month.addItem(start.strftime("%B %Y"), (start, end))
        filters.addWidget(label("Campus"))
        filters.addWidget(self.campus)
        filters.addSpacing(10)
        filters.addWidget(label("Month"))
        filters.addWidget(self.month)
        filters.addStretch()
        v.addLayout(filters)
        self.stats = StatStrip()
        v.addWidget(self.stats)

        row = QHBoxLayout()
        row.setSpacing(14)
        daily, dv = section("Completed rides per day", "The last 14 days, all campuses.")
        self.daily = BarChart()
        self.daily.label_width = 80
        dv.addWidget(self.daily)
        dv.addStretch()
        row.addWidget(daily, 3)

        proj, pv = section("Monthly commission projection",
                           "The business plan's estimate: rides a day x working days x average fare x 5% commission.")
        form = QFormLayout()
        self.per_day = QSpinBox()
        self.per_day.setRange(1, 5000)
        self.per_day.setValue(150)
        self.days = QSpinBox()
        self.days.setRange(1, 31)
        self.days.setValue(26)
        self.avg = QDoubleSpinBox()
        self.avg.setRange(1, 10000)
        self.avg.setPrefix("SLE ")
        self.avg.setValue(75)
        form.addRow("Rides a day", self.per_day)
        form.addRow("Working days", self.days)
        form.addRow("Average fare", self.avg)
        pv.addLayout(form)
        self.projection = label("", "BigNumber")
        pv.addWidget(self.projection)
        self.projection_note = label("", "Hint", wrap=True)
        pv.addWidget(self.projection_note)
        pv.addStretch()
        row.addWidget(proj, 2)
        v.addLayout(row)
        v.addStretch()

        for w in (self.per_day, self.days, self.avg):
            w.valueChanged.connect(self._project)
        self.campus.currentIndexChanged.connect(self.refresh)
        self.month.currentIndexChanged.connect(self.refresh)

    def _project(self):
        model = IndependentDriverModel()
        rides = self.per_day.value() * self.days.value()
        gross = Decimal(str(self.avg.value())) * rides
        commission = model.split(gross)["kampuskar"]
        self.projection.setText(f"SLE {commission:,.2f}")
        self.projection_note.setText(f"{rides:,} rides a month bring in SLE {gross:,.2f} of fares; "
                                     f"KampusKar's 5% is shown above (independent drivers only).")

    def load_campuses(self):
        current = self.campus.currentData()
        self.campus.blockSignals(True)
        self.campus.clear()
        for c in self.page.registry.campuses.values():
            if c.is_operating():
                self.campus.addItem(f"{c.campus_code}  {c.campus_name}", c.campus_code)
        self.campus.setCurrentIndex(max(self.campus.findData(current), 0))
        self.campus.blockSignals(False)

    def refresh(self):
        if self.campus.currentData() is None:
            return
        start, end = self.month.currentData()
        try:
            k = self.page.registry.reports.campus_kpis(self.campus.currentData(), start, end - timedelta(days=1))
            daily = self.page.registry.reports.daily_rides(14)
        except DatabaseError as exc:
            show_error(self, "Database error", str(exc))
            return
        def pct(v):
            return "-" if v is None else f"{float(v):g}%"
        self.stats.set_stats([
            (k["requests"], "Requests", f"{k['completed']} completed", None),
            (pct(k["completion_pct"]), "Completed", "share of requests", None),
            ("-" if k["avg_wait_minutes"] is None else f"{float(k['avg_wait_minutes']):.1f} min", "Average wait",
             "request to driver accepting", None),
            (pct(k["shared_pct"]), "Shared rides", "share of requests", None),
            ("-" if k["avg_rating"] is None else f"{float(k['avg_rating']):.2f}", "Average rating", "out of 5 stars", None),
            (k["complaints"], "Complaints", "received this month", "#CC3D3D" if k["complaints"] else None),
            (f"{float(k['fares_sle']):,.0f}", "Fares (SLE)", "completed rides", None),
        ])
        self.daily.value_format = str
        self.daily.set_data([(r["day"].strftime("%a %d"), r["completed"], theme.KEKEH) for r in daily])
        self._project()


class _DriverPerformance(TablePage):
    TITLE = "Driver performance"
    COLUMNS = ("Driver", "Vehicle", "Supply model", "Approval", "Rating", "Ratings", "Completed", "Cancelled",
               "Complaints", "Fares (SLE)", "Earned (SLE)")
    BADGE_COLUMNS = (2, 3)
    SEARCH_HINT = "Search driver"

    def load(self):
        rows = self.registry.driver_repo.fetch_all()
        rows.sort(key=lambda r: (-int(r["completed_rides"]), r["full_name"]))
        return [(r["full_name"], r["registration_no"] or "-", r["supply_model"] or "-", r["approval_status"],
                 r["rating_avg"] if r["rating_count"] else None, r["rating_count"], r["completed_rides"],
                 r["cancelled_rides"], r["complaints"], r["fares_collected"], r["driver_earnings"]) for r in rows], \
               [r["driver_id"] for r in rows]


class _Campuses(TablePage):
    TITLE = "Campuses"
    COLUMNS = ("Code", "Campus", "City", "Roll-out phase", "Status", "Pickup points", "Destinations", "Passengers")
    BADGE_COLUMNS = (4,)
    SEARCH_HINT = "Search campus"

    def load(self):
        rows = self.registry.campus_repo.fetch_all()
        return [(r["campus_code"], r["campus_name"], r["city"], f"{r['launch_phase']}. {Campus.PHASES[r['launch_phase'] - 1]}",
                 r["status"], r["pickup_points"], r["routes"], r["passengers"]) for r in rows], [r["campus_id"] for r in rows]


class _SmsOutbox(TablePage):
    TITLE = "SMS outbox"
    COLUMNS = ("No.", "Created", "To", "Phone", "Message", "Status")
    BADGE_COLUMNS = (5,)
    SEARCH_HINT = "Search messages"
    EMPTY_TEXT = "No messages yet."

    def build_buttons(self, toolbar):
        self.add_button("send", "Mark queued as sent", "check", self.send, toolbar=toolbar)

    def load(self):
        rows = self.registry.reports.sms_outbox()
        return [(r["sms_id"], r["created_at"].strftime("%d %b %H:%M"), r["full_name"], r["phone"], r["message"],
                 r["status"]) for r in rows], [r["sms_id"] for r in rows]

    def send(self):
        if self.run(self.registry.reports.mark_sms_sent):
            self.refresh()


class _AuditLog(TablePage):
    TITLE = "Audit log"
    COLUMNS = ("When", "Table", "Record", "Action", "Before", "After", "By")
    SEARCH_HINT = "Search the log"
    EMPTY_TEXT = "Nothing recorded yet."

    def load(self):
        rows = self.registry.reports.fetch_all()
        return [(r["changed_at"].strftime("%d %b %H:%M"), r["table_name"], r["record_id"], r["action"],
                 r["old_value"] or "-", r["new_value"] or "-", r["changed_by"]) for r in rows], [r["log_id"] for r in rows]


class ReportsPage(BasePage):

    TITLE = "Reports"
    SUBTITLE = "Measures for judging the pilot: waiting time, completed requests, ratings, complaints and income."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        self.tabs = QTabWidget()
        self.evaluation = _EvaluationTab(self)
        self.tables = [_DriverPerformance(context, True), _Campuses(context, True), _SmsOutbox(context, True),
                       _AuditLog(context, True)]
        self.tabs.addTab(self.evaluation, "Pilot evaluation")
        for table, name in zip(self.tables, ("Driver performance", "Campuses and roll-out", "SMS outbox", "Audit log")):
            self.tabs.addTab(table, name)
        self.layout_.addWidget(self.tabs, 1)

    def refresh(self):
        self.evaluation.load_campuses()
        self.evaluation.refresh()
        for table in self.tables:
            table.refresh()
