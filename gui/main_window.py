"""
main_window.py
The main window: sidebar navigation on the left, pages on the right.
Each role sees its own pages (role-based access, report section 8).
"""

from PyQt6.QtCore import QObject, QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QMainWindow, QPushButton, QScrollArea,
                             QStackedWidget, QVBoxLayout, QWidget)

import config
from database.connection import DatabaseError
from gui import theme
from gui.icons import icon
from gui.pages.booking import BookRidePage
from gui.pages.dashboard import DashboardPage
from gui.pages.driver import DriverEarningsPage, DriverHomePage
from gui.pages.feedback import FeedbackPage
from gui.pages.finance import FinancePage
from gui.pages.people import DriversPage, PassengersPage
from gui.pages.reports import ReportsPage
from gui.pages.rides import DeparturesPage, DriverRidesPage, MyTripsPage, RidesPage
from gui.pages.settings import SettingsPage
from gui.pages.vehicles import VehiclesPage
from gui.widgets import label, show_error


class AppContext(QObject):
    """Shared objects that every page needs: the signed-in user and the registry."""

    changed = pyqtSignal()           # data changed: reload and refresh the page on screen
    others_changed = pyqtSignal()    # data changed, but keep the page on screen as it is

    def __init__(self, user, registry):
        super().__init__()
        self.user = user
        self.registry = registry

    def data_changed(self):
        """Called after any save: reload the objects, then tell the window."""
        try:
            self.registry.load_all()
        except DatabaseError as exc:
            show_error(None, "Database error", str(exc))
        self.changed.emit()


_STAFF_PAGES = (
    ("Today", "dashboard", DashboardPage),
    ("Book a ride", "book", BookRidePage),
    ("Rides", "rides", RidesPage),
    ("Departures", "departures", DeparturesPage),
    ("Drivers", "drivers", DriversPage),
    ("Vehicles", "vehicles", VehiclesPage),
    ("Passengers", "passengers", PassengersPage),
    ("Feedback", "feedback", FeedbackPage),
    ("Money", "money", FinancePage),
    ("Reports", "report", ReportsPage),
    ("Settings", "settings", SettingsPage),
)


class MainWindow(QMainWindow):

    # Dictionary: role -> tuple of (button text, icon name, page class)
    ROLE_PAGES = {
        "Admin": _STAFF_PAGES,
        "Coordinator": _STAFF_PAGES,
        "Driver": (("My shift", "home", DriverHomePage), ("My rides", "rides", DriverRidesPage),
                   ("Earnings", "money", DriverEarningsPage)),
        "Passenger": (("Book a ride", "book", BookRidePage), ("Departures", "departures", DeparturesPage),
                      ("My trips", "rides", MyTripsPage)),
    }

    signed_out = pyqtSignal()

    def __init__(self, user, registry):
        super().__init__()
        self.context = AppContext(user, registry)
        self.setWindowTitle(config.APP_NAME)
        self._fit_to_screen()
        self.page_list = self.ROLE_PAGES[user.get_role()]

        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_sidebar(user))

        self.stack = QStackedWidget()
        self.stack.setObjectName("Content")
        self.pages = []
        for _, _, page_class in self.page_list:
            page = page_class(self.context)
            self.pages.append(page)
            self.stack.addWidget(page)
        # The pages scroll (sideways too) when the laptop screen is smaller than the page
        page_scroll = QScrollArea()
        page_scroll.setWidgetResizable(True)
        page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        page_scroll.setWidget(self.stack)
        layout.addWidget(page_scroll, 1)
        self.setCentralWidget(root)

        self.stale = set(range(len(self.pages)))
        self.context.changed.connect(self._on_data_changed)
        self.context.others_changed.connect(self._mark_others_stale)
        self.show_page(0)

    def _build_sidebar(self, user):
        bar = QFrame()
        bar.setObjectName("Sidebar")
        bar.setFixedWidth(232)
        v = QVBoxLayout(bar)
        v.setContentsMargins(14, 22, 14, 18)
        v.setSpacing(3)

        brand = QHBoxLayout()
        logo = label("")
        logo.setPixmap(icon("kekeh", theme.KEKEH, 28).pixmap(28, 28))
        brand.addWidget(logo)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label(config.APP_SHORT_NAME, "BrandName"))
        names.addWidget(label("Campus rides, Freetown", "BrandSub"))
        brand.addLayout(names, 1)
        v.addLayout(brand)
        v.addSpacing(24)

        # The page buttons scroll on small screens, so "Sign out" below them is always visible
        nav_box = QWidget()
        nav_box.setObjectName("Sidebar")
        nav_layout = QVBoxLayout(nav_box)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(3)
        self.nav = QButtonGroup(self)
        self.nav.setExclusive(True)
        for index, (text, icon_name, _) in enumerate(self.page_list):
            button = QPushButton(icon(icon_name, theme.SIDEBAR_TEXT, 18), f"  {text}")
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.setIconSize(QSize(18, 18))
            button.clicked.connect(lambda _, i=index: self.show_page(i))
            self.nav.addButton(button, index)
            nav_layout.addWidget(button)
        nav_layout.addStretch()
        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setWidget(nav_box)
        v.addWidget(nav_scroll, 1)

        rule = QFrame()
        rule.setFixedHeight(1)
        rule.setStyleSheet(f"background:{theme.NIGHT_LINE};")
        v.addWidget(rule)
        v.addSpacing(10)
        v.addWidget(label(user.full_name, "UserName"))
        role = {"Admin": "Administrator", "Coordinator": "Campus coordinator"}.get(user.get_role(), user.get_role())
        v.addWidget(label(f"{role}, {user.campus_code}", "BrandSub"))
        v.addWidget(label(user.get_phone(), "BrandSub"))
        v.addSpacing(10)
        sign_out = QPushButton(icon("logout", theme.SIDEBAR_TEXT, 16), "  Sign out")
        sign_out.setObjectName("SignOut")
        sign_out.clicked.connect(self._sign_out)
        v.addWidget(sign_out)
        return bar

    def _fit_to_screen(self):
        """1440 x 900 on a big screen; on a small laptop screen fill the screen (maximised) instead."""
        self.setMinimumSize(800, 520)
        self.resize(1440, 900)
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        if area.width() < 1440 or area.height() < 900:
            self.resize(min(1440, area.width()), min(900, area.height() - 30))
            self.move(area.x(), area.y())
            self.setWindowState(Qt.WindowState.WindowMaximized)

    def show_page(self, index):
        self.nav.button(index).setChecked(True)
        self.stack.setCurrentIndex(index)
        if index in self.stale:
            self.pages[index].refresh()
            self.stale.discard(index)

    def open_page(self, page_class):
        """Jump to the page of this class (used by dashboard links)."""
        for i, page in enumerate(self.pages):
            if isinstance(page, page_class):
                self.show_page(i)
                return page

    def _on_data_changed(self):
        """Refresh the page on screen now and the others when they are opened."""
        self.stale = set(range(len(self.pages)))
        self.show_page(self.stack.currentIndex())

    def _mark_others_stale(self):
        self.stale = set(range(len(self.pages))) - {self.stack.currentIndex()}

    def _sign_out(self):
        self.signed_out.emit()
        self.close()