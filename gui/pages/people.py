"""
people.py
Drivers and passengers. Only an administrator can approve, reject or suspend
a driver (role-based access): the buttons are disabled for coordinators.
"""

from PyQt6.QtWidgets import QComboBox

from gui.dialogs import AssignVehicleDialog, DriverDialog, PassengerDialog
from gui.pages.base import TablePage
from gui.widgets import SearchCombo, confirm, info, show_error


class DriversPage(TablePage):

    TITLE = "Drivers"
    SUBTITLE = "Drivers receive bookings only after an administrator approves the driver and the vehicle."
    COLUMNS = ("Driver", "Phone", "Vehicle", "Supply model", "Approval", "Now", "Rating", "Rides", "Complaints",
               "Owed (SLE)")
    BADGE_COLUMNS = (3, 4, 5)
    BUTTONS_IN_TOOLBAR = True
    SEARCH_HINT = "Search name, phone, vehicle"

    def build_filters(self, toolbar):
        self.status_filter = SearchCombo()
        self.status_filter.addItem("All drivers", None)
        for s in ("Pending", "Approved", "Suspended", "Rejected"):
            self.status_filter.addItem(s, s)
        self.status_filter.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self.status_filter)

    def build_buttons(self, toolbar):
        self.add_button("add", "Register driver", "plus", self.add, primary=True, toolbar=toolbar)
        self.add_button("edit", "Edit", "edit", self._edit_selected, toolbar=toolbar)
        self.add_button("assign", "Assign vehicle", "vehicles", self.assign, toolbar=toolbar)
        self.add_button("approve", "Approve", "check", lambda: self.decide("Approved"), toolbar=toolbar)
        self.add_button("suspend", "Suspend", "close", lambda: self.decide("Suspended"), danger=True, toolbar=toolbar)
        self.add_button("reject", "Reject", "trash", lambda: self.decide("Rejected"), danger=True, toolbar=toolbar)
        if not self.user.can("approve_drivers"):
            for name in ("approve", "suspend", "reject"):
                self.buttons[name].setEnabled(False)
                self.buttons[name].setToolTip("Only an administrator can approve, suspend or reject drivers.")

    def load(self):
        rows = self.registry.driver_repo.fetch_all()
        wanted = self.status_filter.currentData()
        rows = [r for r in rows if wanted is None or r["approval_status"] == wanted]
        self._rows = {r["driver_id"]: r for r in rows}
        return [(r["full_name"], r["phone"],
                 f"{r['vehicle_type']} {r['registration_no']}" if r["registration_no"] else "None assigned",
                 r["supply_model"] or "-", r["approval_status"], "Online" if r["is_online"] else "Offline",
                 r["rating_avg"] if r["rating_count"] else None, r["completed_rides"], r["complaints"],
                 r["commission_owed"]) for r in rows], [r["driver_id"] for r in rows]

    def add(self):
        self.open_dialog(DriverDialog(self.registry, parent=self))

    def edit(self, key):
        self.open_dialog(DriverDialog(self.registry, self.registry.driver_repo.fetch_one(key), self))

    def open_item(self, key):
        driver = self.registry.drivers.get(key)
        if driver:
            info(self, driver.full_name, driver.display_info())       # the Driver object describes itself

    def assign(self):
        key = self.selected_or_warn()
        if key is not None:
            self.open_dialog(AssignVehicleDialog(self.registry, self._rows[key], self))

    def decide(self, decision):
        key = self.selected_or_warn()
        if key is None:
            return
        row = self._rows[key]
        if row["approval_status"] == decision:
            show_error(self, "No change", f"{row['full_name']} is already {decision.lower()}.")
            return
        if decision == "Approved" and not row["registration_no"]:
            show_error(self, "No vehicle", "Assign an approved vehicle to the driver before approving the account.")
            return
        verb = {"Approved": "Approve", "Suspended": "Suspend", "Rejected": "Reject"}[decision]
        if confirm(self, f"{verb} driver", f"{verb} {row['full_name']}? The driver will receive an SMS.", verb):
            if self.run(self.registry.driver_repo.decide, key, self.user.user_id, decision):
                self.context.data_changed()


class PassengersPage(TablePage):

    TITLE = "Passengers"
    SUBTITLE = "Students, lecturers and staff who book rides. Passengers can also sign up themselves."
    COLUMNS = ("Name", "Phone", "Category", "University ID", "Campus", "Trips", "Spent (SLE)", "Joined", "Account")
    BADGE_COLUMNS = (8,)
    SEARCH_HINT = "Search name, phone, ID"

    def build_buttons(self, toolbar):
        self.add_button("add", "Register passenger", "plus", self.add, primary=True, toolbar=toolbar)
        self.add_button("edit", "Edit", "edit", self._edit_selected, toolbar=toolbar)
        self.add_button("status", "Suspend or reactivate", "power", self.toggle, toolbar=toolbar)

    def load(self):
        rows = self.registry.users.passengers()
        self._rows = {r["user_id"]: r for r in rows}
        return [(r["full_name"], r["phone"], r["category"], r["university_id"] or "-", r["campus_code"], r["trips"],
                 r["spent"], r["joined"], r["account_status"]) for r in rows], [r["user_id"] for r in rows]

    def add(self):
        codes = [c.campus_code for c in self.registry.operating_campuses()]
        self.open_dialog(PassengerDialog(self.registry, parent=self, campus_codes=codes))

    def edit(self, key):
        self.open_dialog(PassengerDialog(self.registry, self._rows[key], self))

    def toggle(self):
        key = self.selected_or_warn()
        if key is None:
            return
        row = self._rows[key]
        new = "Active" if row["account_status"] == "Suspended" else "Suspended"
        verb = "Reactivate" if new == "Active" else "Suspend"
        if confirm(self, f"{verb} passenger", f"{verb} {row['full_name']}'s account?", verb):
            if self.run(self.registry.users.set_account_status, key, new):
                self.context.data_changed()
