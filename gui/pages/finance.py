"""
finance.py
Money: how fares are divided under the three supply models, weekly commission
from independent drivers, profit of partnership and company vehicles,
vehicle expenses and passenger payments.
"""

from datetime import date, timedelta

from PyQt6.QtWidgets import QFrame, QHBoxLayout, QTabWidget, QVBoxLayout

from database.connection import DatabaseError
from gui import theme
from gui.dialogs import ExpenseDialog, PaymentDialog, SettleDialog
from gui.pages.base import BasePage, TablePage
from gui.widgets import info, label, show_error, surface
from models import REVENUE_MODELS


class _SettlementTable(TablePage):
    TITLE = "Weekly commission"
    COLUMNS = ("Driver", "Phone", "Week", "Due (SLE)", "Paid (SLE)", "Method", "Reference", "Status")
    BADGE_COLUMNS = (7,)
    SEARCH_HINT = "Search driver or reference"

    def build_buttons(self, toolbar):
        self.add_button("pay", "Record payment", "check", self.settle, primary=True, toolbar=toolbar)
        self.add_button("bill", "Bill last week", "refresh", self.bill, toolbar=toolbar)

    def load(self):
        rows = self.registry.finance.settlements()
        self._rows = {r["settlement_id"]: r for r in rows}
        return [(r["driver"], r["phone"], f"{r['week_start']:%d %b} to {r['week_end']:%d %b}", r["amount_due"],
                 r["amount_paid"] if r["status"] == "Settled" else None, r["method"] or "-", r["reference"] or "-",
                 r["status"]) for r in rows], [r["settlement_id"] for r in rows]

    def settle(self):
        key = self.selected_or_warn()
        if key is None:
            return
        if self._rows[key]["status"] == "Settled":
            show_error(self, "Already settled", "This week has already been paid.")
            return
        self.open_dialog(SettleDialog(self.registry, self._rows[key], self))

    def bill(self):
        monday = date.today() - timedelta(days=date.today().weekday() + 7)
        if self.run(self.registry.finance.generate_week, monday):
            info(self, "Commission billed", f"Commission for the week of {monday:%d %b} to {monday + timedelta(days=6):%d %b} "
                                             "was worked out for every independent driver (5% of their fares).")
            self.context.data_changed()


class _ProfitTable(TablePage):
    TITLE = "Vehicle profit"
    COLUMNS = ("Month", "Vehicle", "Type", "Supply model", "Rides", "Fares (SLE)", "Owner 25% (SLE)",
               "KampusKar share (SLE)", "Expenses (SLE)", "Profit (SLE)")
    BADGE_COLUMNS = (3,)
    SEARCH_HINT = "Search vehicle"

    def build_buttons(self, toolbar):
        self.add_button("expense", "Record expense", "plus", self.add, primary=True, toolbar=toolbar)

    def load(self):
        rows = self.registry.finance.vehicle_profit()
        return [(r["month"].strftime("%b %Y"), r["registration_no"], r["type_name"], r["supply_model"], r["rides"],
                 r["gross_fare"], r["owner_share"], r["kampuskar_share"], r["expenses"], r["profit"]) for r in rows], \
               list(range(len(rows)))

    def add(self):
        self.open_dialog(ExpenseDialog(self.registry, self))


class _ExpenseTable(TablePage):
    TITLE = "Expenses"
    COLUMNS = ("Date", "Vehicle", "Supply model", "Category", "Amount (SLE)", "Notes")
    BADGE_COLUMNS = (2,)
    SEARCH_HINT = "Search expenses"

    def build_buttons(self, toolbar):
        self.add_button("expense", "Record expense", "plus", lambda: self.open_dialog(ExpenseDialog(self.registry, self)),
                        primary=True, toolbar=toolbar)

    def load(self):
        rows = self.registry.finance.expenses()
        return [(r["expense_date"], r["registration_no"], r["supply_model"], r["category"], r["amount"], r["notes"] or "-")
                for r in rows], [r["expense_id"] for r in rows]


class _SplitTable(TablePage):
    TITLE = "Fare split"
    COLUMNS = ("Ride", "Completed", "Driver", "Vehicle", "Supply model", "Fare (SLE)", "Driver (SLE)", "Owner (SLE)",
               "KampusKar (SLE)")
    BADGE_COLUMNS = (4,)
    SEARCH_HINT = "Search ride or driver"

    def load(self):
        rows = self.registry.finance.fetch_all()
        return [(r["ride_code"], r["completed_at"].strftime("%d %b %H:%M"), r["driver"], r["registration_no"],
                 r["model_name"], r["gross_fare"], r["driver_amount"], r["owner_amount"], r["company_amount"])
                for r in rows], [r["ride_id"] for r in rows]


class _UnpaidTable(TablePage):
    TITLE = "Unpaid fares"
    COLUMNS = ("Ride", "Completed", "Passenger", "Fare share (SLE)")
    SEARCH_HINT = "Search passenger"
    EMPTY_TEXT = "Every completed ride has been paid."

    def build_buttons(self, toolbar):
        self.add_button("pay", "Record payment", "check", self.pay, primary=True, toolbar=toolbar)

    def load(self):
        rows = self.registry.finance.unpaid()
        self._rows = {(r["ride_id"], r["passenger_id"]): r for r in rows}
        return [(r["ride_code"], r["completed_at"].strftime("%d %b %H:%M"), r["passenger"], r["fare_share"]) for r in rows], \
               [(r["ride_id"], r["passenger_id"]) for r in rows]

    def pay(self):
        key = self.selected_or_warn()
        if key is not None:
            self.open_dialog(PaymentDialog(self.registry, self._rows[tuple(key)], self))


class _PaymentTable(TablePage):
    TITLE = "Payments"
    COLUMNS = ("Paid", "Ride", "Passenger", "Method", "Amount (SLE)")
    SEARCH_HINT = "Search payments"

    def load(self):
        rows = self.registry.finance.payments()
        return [(r["paid_at"].strftime("%d %b %H:%M"), r["ride_code"], r["passenger"], r["method"], r["amount"])
                for r in rows], [r["payment_id"] for r in rows]


class FinancePage(BasePage):

    TITLE = "Money"
    SUBTITLE = "The three vehicle-supply models are kept apart in the accounts, as the business plan requires."

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        self.model_row = QHBoxLayout()
        self.model_row.setSpacing(14)
        self.layout_.addLayout(self.model_row)
        self.tabs = QTabWidget()
        self.tables = [_SettlementTable(context, True), _ProfitTable(context, True), _ExpenseTable(context, True),
                       _SplitTable(context, True), _UnpaidTable(context, True), _PaymentTable(context, True)]
        for table, name in zip(self.tables, ("Weekly commission", "Fleet and partnership profit", "Vehicle expenses",
                                             "Fare split per ride", "Unpaid fares", "Payments received")):
            self.tabs.addTab(table, name)
        self.layout_.addWidget(self.tabs, 1)

    def refresh(self):
        while self.model_row.count():
            item = self.model_row.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        try:
            totals = {r["model_name"]: r for r in self.registry.finance.totals_by_model()}
        except DatabaseError as exc:
            show_error(self, "Database error", str(exc))
            return
        for name in ("Independent", "Partnership", "Company"):
            t = totals.get(name)
            model = REVENUE_MODELS[name]()            # polymorphism: each model explains itself
            card = surface()
            v = QVBoxLayout(card)
            v.setContentsMargins(18, 14, 18, 14)
            v.setSpacing(2)
            head = QHBoxLayout()
            bar = QFrame()
            bar.setFixedSize(4, 18)
            bar.setStyleSheet(f"background:{theme.MODEL_COLOURS[name]}; border-radius:2px;")
            head.addWidget(bar)
            head.addWidget(label({"Independent": "Independent drivers", "Partnership": "Owner partnerships",
                                  "Company": "Company fleet"}[name], "SectionTitle"), 1)
            head.addWidget(label(f"{t['rides']} rides", "Hint"))
            v.addLayout(head)
            big = label(f"SLE {float(t['kampuskar']):,.2f}", "BigNumber")
            v.addWidget(big)
            v.addWidget(label(f"to KampusKar from SLE {float(t['gross']):,.2f} of fares", "Hint"))
            v.addSpacing(4)
            v.addWidget(label(model.explain(), "Hint", wrap=True))
            self.model_row.addWidget(card, 1)
        for table in self.tables:
            table.refresh()
