"""
base.py
BasePage and TablePage: every screen of the app inherits from one of them.

TablePage does the work that all list screens share (search box, table, buttons,
CSV export). Each subclass overrides only what is different: COLUMNS, load(),
add(), edit() and delete(). This is inheritance and polymorphism in the GUI.
"""

import csv
from datetime import date

from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget

from database.connection import DatabaseError
from gui.icons import icon
from gui.widgets import DataTable, confirm, label, show_error


class BasePage(QWidget):

    TITLE = ""
    SUBTITLE = ""

    def __init__(self, context, embedded=False):
        super().__init__()
        self.context = context            # gives access to the registry, reports and the signed-in user
        self.layout_ = QVBoxLayout(self)
        if embedded:
            self.layout_.setContentsMargins(0, 12, 0, 0)
        else:
            self.layout_.setContentsMargins(34, 28, 34, 24)
        self.layout_.setSpacing(14)
        if not embedded:
            header = QHBoxLayout()
            titles = QVBoxLayout()
            titles.setSpacing(3)
            titles.addWidget(label(self.TITLE, "PageTitle"))
            self.subtitle = label(self.SUBTITLE, "PageSubtitle")
            titles.addWidget(self.subtitle)
            header.addLayout(titles, 1)
            self.header_actions = QHBoxLayout()
            self.header_actions.setSpacing(8)
            header.addLayout(self.header_actions)
            self.layout_.addLayout(header)
            self.layout_.addSpacing(4)

    @property
    def registry(self):
        return self.context.registry

    @property
    def user(self):
        return self.context.user

    def refresh(self):
        """Reload the data shown on the page (overridden by every page)."""

    def run(self, action, *args):
        """Run a database action and show any error in a message box."""
        try:
            action(*args)
            return True
        except (DatabaseError, ValueError) as exc:
            show_error(self, "Could not complete the action", str(exc))
            return False


class TablePage(BasePage):

    COLUMNS = ()
    BADGE_COLUMNS = ()
    ADD_TEXT = ""                 # text of the primary button; empty = no add button
    EDIT_TEXT = "Edit"
    SEARCH_HINT = "Search"
    EMPTY_TEXT = "No records yet."
    BUTTONS_IN_TOOLBAR = False    # pages with many buttons put them beside the search box

    def __init__(self, context, embedded=False):
        super().__init__(context, embedded)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.search = QLineEdit()
        self.search.setObjectName("SearchBox")
        self.search.setPlaceholderText(self.SEARCH_HINT)
        self.search.addAction(icon("search", "#5F6878", 16), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        toolbar.addWidget(self.search)
        self.build_filters(toolbar)
        toolbar.addStretch()

        self.buttons = {}
        # full pages put their buttons beside the title; pages inside tabs use the toolbar
        self.button_bar = toolbar if (embedded or self.BUTTONS_IN_TOOLBAR) else self.header_actions
        self.build_buttons(self.button_bar)
        if "delete" in self.buttons and not self.can_delete():
            self.buttons["delete"].setEnabled(False)
            self.buttons["delete"].setToolTip(f"Only an Admin can delete. You are signed in as {self.user.get_role()}.")
        self.layout_.addLayout(toolbar)

        self.table = DataTable(self.COLUMNS, self.BADGE_COLUMNS)
        self.table.rowActivated.connect(lambda key: key is not None and self.open_item(key))
        self.layout_.addWidget(self.table, 1)
        footer = QHBoxLayout()
        self.count_label = label("", "Hint")
        footer.addWidget(self.count_label)
        footer.addStretch()
        export = QPushButton(icon("download", "#172033", 16), "Export CSV")
        export.setToolTip("Save the rows shown above as a CSV file (opens in Excel or Google Sheets)")
        export.clicked.connect(self.export_csv)
        footer.addWidget(export)
        self.layout_.addLayout(footer)
        self.search.textChanged.connect(self._search_changed)

    # ---- hooks that subclasses override ----
    def build_filters(self, toolbar):
        pass

    def build_buttons(self, toolbar):
        if self.ADD_TEXT:
            self.add_button("add", self.ADD_TEXT, "plus", self.add, primary=True, toolbar=toolbar)
            self.add_button("edit", self.EDIT_TEXT, "edit", self._edit_selected, toolbar=toolbar)
            self.add_button("delete", "Delete", "trash", self._delete_selected, danger=True, toolbar=toolbar)

    def load(self):
        """Return (rows, keys) for the table."""
        return [], []

    def add(self):
        pass

    def edit(self, key):
        pass

    def delete(self, key):
        pass

    def describe(self, key):
        return str(key)

    def open_item(self, key):
        self.edit(key)

    def can_delete(self):
        return self.user.can("delete_records")

    # ---- shared behaviour ----
    def add_button(self, name, text, icon_name, slot, primary=False, danger=False, toolbar=None):
        colour = "#FFFFFF" if primary else ("#9B2B25" if danger else "#172033")
        button = QPushButton(icon(icon_name, colour, 16), text)
        if primary:
            button.setObjectName("PrimaryButton")
        if danger:
            button.setObjectName("DangerButton")
        button.clicked.connect(slot)
        (toolbar or self.button_bar).addWidget(button)
        self.buttons[name] = button
        return button

    def refresh(self):
        try:
            rows, keys = self.load()
        except DatabaseError as exc:
            show_error(self, "Database error", str(exc))
            return
        self.table.set_rows(rows, keys)
        self.table.set_search(self.search.text())
        if "delete" in self.buttons:
            self.buttons["delete"].setEnabled(self.can_delete())
            if not self.can_delete():
                self.buttons["delete"].setToolTip(f"Only an Admin can delete. You are signed in as {self.user.get_role()}.")
        self._update_count()

    def _search_changed(self, text):
        self.table.set_search(text)
        self._update_count()

    def _update_count(self):
        shown = self.table.row_count()
        self.count_label.setText(f"{shown} record{'s' if shown != 1 else ''} shown" if shown else self.EMPTY_TEXT)

    def selected_or_warn(self):
        key = self.table.selected_key()
        if key is None:
            show_error(self, "Nothing selected", "Click a row in the table first.")
        return key

    def _edit_selected(self):
        key = self.selected_or_warn()
        if key is not None:
            self.edit(key)

    def _delete_selected(self):
        key = self.selected_or_warn()
        if key is None:
            return
        if confirm(self, "Delete record", f"Delete {self.describe(key)}?\n\nThis cannot be undone."):
            if self.run(self.delete, key):
                self.context.data_changed()

    def open_dialog(self, dialog):
        if dialog.exec():
            self.context.data_changed()

    def export_csv(self):
        default = f"{self.TITLE or 'report'}_{date.today():%Y-%m-%d}.csv".replace(" ", "_").lower()
        path, _ = QFileDialog.getSaveFileName(self, "Export to CSV", default, "CSV files (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(self.table.columns)
            writer.writerows(self.table.visible_rows())
        self.count_label.setText(f"Saved {self.table.row_count()} rows to {path}")
