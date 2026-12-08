"""
feedback.py
Complaints (investigated and closed by coordinators) and passenger ratings.
"""

from PyQt6.QtWidgets import QTabWidget

from gui.dialogs import ComplaintDialog, ResolveComplaintDialog
from gui.pages.base import BasePage, TablePage
from gui.widgets import info, show_error


class _ComplaintTable(TablePage):
    TITLE = "Complaints"
    COLUMNS = ("No.", "Received", "Category", "Passenger", "Ride", "Driver", "Handled by", "Status")
    BADGE_COLUMNS = (7,)
    SEARCH_HINT = "Search complaints"
    EMPTY_TEXT = "No complaints."

    def build_buttons(self, toolbar):
        self.add_button("add", "Record complaint", "plus", self.add, primary=True, toolbar=toolbar)
        self.add_button("investigate", "Start investigation", "search", self.investigate, toolbar=toolbar)
        self.add_button("close", "Close complaint", "check", self.close_complaint, toolbar=toolbar)

    def load(self):
        rows = self.registry.feedback.fetch_all()
        self._rows = {r["complaint_id"]: r for r in rows}
        return [(r["complaint_id"], r["created_at"].strftime("%d %b %H:%M"), r["category"], r["passenger"],
                 r["ride_code"] or "-", r["driver"] or "-", r["handler"] or "Not assigned", r["status"]) for r in rows], \
               [r["complaint_id"] for r in rows]

    def open_item(self, key):
        r = self._rows[key]
        text = f"{r['description']}\n\nPassenger: {r['passenger']} ({r['passenger_phone']})\nStatus: {r['status']}"
        if r["resolution"]:
            text += f"\nOutcome: {r['resolution']}"
        info(self, f"{r['category']} complaint", text)

    def add(self):
        passengers = [p for p in self.registry.users.passengers()]
        self.open_dialog(ComplaintDialog(self.registry, None, None, self, passengers=passengers))

    def investigate(self):
        key = self.selected_or_warn()
        if key is None:
            return
        if self._rows[key]["status"] != "Open":
            show_error(self, "Already handled", f"This complaint is {self._rows[key]['status'].lower()}.")
            return
        if self.run(self.registry.feedback.investigate, key, self.user.user_id):
            self.context.data_changed()

    def close_complaint(self):
        key = self.selected_or_warn()
        if key is None:
            return
        row = self._rows[key]
        if row["status"] in ("Resolved", "Dismissed"):
            show_error(self, "Already closed", f"This complaint was {row['status'].lower()}.")
            return
        self.open_dialog(ResolveComplaintDialog(self.registry, row, self.user.user_id, self.user.can("approve_drivers"), self))


class _RatingTable(TablePage):
    TITLE = "Ratings"
    COLUMNS = ("Date", "Ride", "Passenger", "Driver", "Stars", "Comment")
    SEARCH_HINT = "Search ratings"

    def load(self):
        rows = self.registry.feedback.ratings()
        return [(r["created_at"].strftime("%d %b %Y"), r["ride_code"], r["passenger"], r["driver"],
                 "★" * r["stars"] + "☆" * (5 - r["stars"]), r["comment"] or "-") for r in rows], [r["rating_id"] for r in rows]


class FeedbackPage(BasePage):

    TITLE = "Feedback"
    SUBTITLE = "Safety complaints take the driver offline at once until a coordinator has checked what happened."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        self.tabs = QTabWidget()
        self.complaints = _ComplaintTable(context, embedded=True)
        self.ratings = _RatingTable(context, embedded=True)
        self.tabs.addTab(self.complaints, "Complaints")
        self.tabs.addTab(self.ratings, "Ratings")
        self.layout_.addWidget(self.tabs, 1)

    def refresh(self):
        self.complaints.refresh()
        self.ratings.refresh()
