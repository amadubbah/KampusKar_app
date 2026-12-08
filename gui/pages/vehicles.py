"""
vehicles.py
Vehicles (kekeh, taxi, private car) under the three supply models, and the
owners of partnership vehicles.
"""

from datetime import date

from PyQt6.QtWidgets import QTabWidget

from gui.dialogs import OwnerDialog, VehicleDialog
from gui.pages.base import BasePage, TablePage
from gui.widgets import confirm, info, show_error


class _VehicleTable(TablePage):
    TITLE = "Vehicles"
    COLUMNS = ("Registration", "Type", "Make and model", "Colour", "Supply model", "Owner", "Driver",
               "Roadworthy until", "Insured until", "Rides", "Approval")
    BADGE_COLUMNS = (4, 10)
    SEARCH_HINT = "Search registration, driver, owner"

    def build_buttons(self, toolbar):
        self.add_button("add", "Register vehicle", "plus", self.add, primary=True, toolbar=toolbar)
        self.add_button("edit", "Edit", "edit", self._edit_selected, toolbar=toolbar)
        self.add_button("approve", "Approve", "check", lambda: self.decide("Approved"), toolbar=toolbar)
        self.add_button("reject", "Reject", "close", lambda: self.decide("Rejected"), danger=True, toolbar=toolbar)
        self.add_button("delete", "Delete", "trash", self._delete_selected, danger=True, toolbar=toolbar)
        if not self.user.can("approve_vehicles"):
            for name in ("approve", "reject"):
                self.buttons[name].setEnabled(False)
                self.buttons[name].setToolTip("Only an administrator can approve or reject vehicles.")

    def load(self):
        rows = self.registry.vehicle_repo.fetch_all()
        self._rows = {r["vehicle_id"]: r for r in rows}
        return [(r["registration_no"], r["type_name"], r["make_model"], r["colour"], r["supply_model"],
                 r["owner_name"] or "-", r["driver_name"] or "No driver", r["roadworthy_expiry"], r["insurance_expiry"],
                 r["rides"], r["approval_status"]) for r in rows], [r["vehicle_id"] for r in rows]

    def add(self):
        self.open_dialog(VehicleDialog(self.registry, parent=self))

    def edit(self, key):
        self.open_dialog(VehicleDialog(self.registry, self._rows[key], self))

    def open_item(self, key):
        vehicle = self.registry.vehicles[key]
        info(self, vehicle.registration_no, vehicle.display_info() + "\n\n" + vehicle.description()
             + "\n" + vehicle.revenue_model.explain())

    def describe(self, key):
        return f"vehicle {self._rows[key]['registration_no']}"

    def delete(self, key):
        if self._rows[key]["rides"]:
            raise ValueError("This vehicle has completed rides, so it is kept for the accounts. Reject it instead.")
        self.registry.vehicle_repo.delete(key)

    def decide(self, decision):
        key = self.selected_or_warn()
        if key is None:
            return
        row = self._rows[key]
        if decision == "Approved" and min(row["roadworthy_expiry"], row["insurance_expiry"]) < date.today():
            show_error(self, "Documents expired", "Renew the roadworthiness or insurance certificate first (Edit).")
            return
        verb = "Approve" if decision == "Approved" else "Reject"
        if confirm(self, f"{verb} vehicle", f"{verb} {row['registration_no']}?", verb):
            if self.run(self.registry.vehicle_repo.decide, key, decision):
                self.context.data_changed()


class _OwnerTable(TablePage):
    TITLE = "Vehicle owners"
    COLUMNS = ("Owner", "Phone", "Agreement", "Signed", "Vehicles")
    SEARCH_HINT = "Search owners"

    def build_buttons(self, toolbar):
        self.add_button("add", "Add owner", "plus", self.add, primary=True, toolbar=toolbar)

    def load(self):
        rows = self.registry.vehicle_repo.owners()
        return [(r["full_name"], r["phone"], r["agreement_ref"], r["agreement_date"], r["vehicles"]) for r in rows], \
               [r["owner_id"] for r in rows]

    def add(self):
        self.open_dialog(OwnerDialog(self.registry, self))


class VehiclesPage(BasePage):

    TITLE = "Vehicles"
    SUBTITLE = "Independent drivers' vehicles, owner partnerships and the KampusKar fleet, tracked separately."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        self.tabs = QTabWidget()
        self.vehicles = _VehicleTable(context, embedded=True)
        self.owners = _OwnerTable(context, embedded=True)
        self.tabs.addTab(self.vehicles, "Vehicles")
        self.tabs.addTab(self.owners, "Partnership owners")
        self.layout_.addWidget(self.tabs, 1)

    def refresh(self):
        self.vehicles.refresh()
        self.owners.refresh()
