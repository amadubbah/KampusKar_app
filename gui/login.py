"""
login.py
Sign-in window: phone number and password are checked against the users table.
New passengers can create their own account here.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QApplication, QDialog, QFormLayout, QFrame, QHBoxLayout, QLineEdit, QPushButton, QScrollArea, QSpinBox,
                             QVBoxLayout, QWidget)

import config
from database.connection import DatabaseConnection, DatabaseError
from gui import theme
from gui.dialogs import DriverDialog, PassengerDialog
from gui.icons import icon
from gui.widgets import label
from models import Person
from services import KampusKarRegistry


class LoginDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user = None
        self.registry = None
        self.setWindowTitle(f"Sign in - {config.APP_SHORT_NAME}")
        self._fit(600)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- left panel ----
        panel = QFrame()
        panel.setObjectName("Sidebar")
        panel.setFixedWidth(380)
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(36, 40, 36, 32)
        brand = QHBoxLayout()
        logo = label("")
        logo.setPixmap(icon("kekeh", theme.KEKEH, 32).pixmap(32, 32))
        brand.addWidget(logo)
        brand.addWidget(label(config.APP_SHORT_NAME, "BrandName"))
        brand.addStretch()
        pv.addLayout(brand)
        pv.addStretch()
        big = label("Classes end. Your ride is already at the gate.")
        big.setWordWrap(True)
        big.setStyleSheet("color:white; font-size:21pt; font-weight:700;")
        pv.addWidget(big)
        pv.addSpacing(14)
        sub = label("Book a kekeh, taxi or private car from campus, see the fare before you go, "
                    "and share the ride with classmates heading the same way.")
        sub.setWordWrap(True)
        sub.setStyleSheet(f"color:{theme.SIDEBAR_TEXT}; font-size:10.5pt;")
        pv.addWidget(sub)
        pv.addSpacing(18)
        strip = QHBoxLayout()
        for colour in (theme.KEKEH, theme.KEKEH, theme.KEKEH, "#56658A"):
            dot = QFrame()
            dot.setFixedSize(12, 12)
            dot.setStyleSheet(f"background:{colour}; border-radius:6px;" if colour == theme.KEKEH
                              else f"border:1.5px solid {colour}; border-radius:6px;")
            strip.addWidget(dot)
        seats = label("3 of 4 seats taken, SLE 28.33 each")
        seats.setStyleSheet(f"color:{theme.SIDEBAR_TEXT}; font-size:9pt; padding-left:6px;")
        strip.addWidget(seats)
        strip.addStretch()
        pv.addLayout(strip)
        pv.addStretch()
        pv.addWidget(label(f"Limkokwing pilot  v{config.APP_VERSION}", "BrandSub"))
        outer.addWidget(panel)

        # ---- right: form ----
        right = QWidget()
        right.setObjectName("Content")
        rv = QVBoxLayout(right)
        rv.setContentsMargins(56, 50, 56, 34)
        rv.setSpacing(8)
        rv.addWidget(label("Sign in", "PageTitle"))
        rv.addWidget(label("Passengers, drivers and campus staff all sign in with their phone number.", "PageSubtitle", wrap=True))
        rv.addSpacing(16)
        rv.addWidget(label("Phone number"))
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("e.g. 078300101")
        rv.addWidget(self.phone)
        rv.addSpacing(4)
        rv.addWidget(label("Password"))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        rv.addWidget(self.password)
        self.error = label("", "ErrorText", wrap=True)
        self.error.hide()
        rv.addSpacing(6)
        rv.addWidget(self.error)
        rv.addSpacing(8)
        sign_in = QPushButton("Sign in")
        sign_in.setObjectName("PrimaryButton")
        sign_in.setDefault(True)
        sign_in.setMinimumHeight(38)
        sign_in.clicked.connect(self._sign_in)
        rv.addWidget(sign_in)
        # New users: passengers create an account, drivers apply (an administrator approves them)
        create = QPushButton("New passenger? Create an account")
        create.setMinimumHeight(36)
        create.clicked.connect(self._create_account)
        rv.addWidget(create)
        apply = QPushButton("Want to drive? Apply as a driver")
        apply.setMinimumHeight(36)
        apply.clicked.connect(self._apply_as_driver)
        rv.addWidget(apply)
        rv.addSpacing(6)
        rv.addWidget(label("Demo accounts: admin 076100001 / Admin@123, coordinator 076100002 / Coord@123, "
                           "driver 077210012 / Driver@123, passenger 078300101 / Pass@123", "Hint", wrap=True))
        rv.addStretch()

        # database settings (hidden until needed)
        self.settings_button = QPushButton("Database settings")
        self.settings_button.setFlat(True)
        self.settings_button.setStyleSheet(f"color:{theme.FOCUS}; border:none; text-align:left; padding:0;")
        self.settings_button.clicked.connect(self._toggle_settings)
        rv.addWidget(self.settings_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.settings = QWidget()
        form = QFormLayout(self.settings)
        form.setContentsMargins(0, 6, 0, 0)
        s = config.load_db_settings()
        self.host = QLineEdit(str(s["host"]))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(int(s["port"]))
        self.dbname = QLineEdit(s["dbname"])
        self.dbuser = QLineEdit(s["user"])
        self.dbpass = QLineEdit(s["password"])
        self.dbpass.setEchoMode(QLineEdit.EchoMode.Password)
        row = QHBoxLayout()
        row.addWidget(self.host, 3)
        row.addWidget(self.port, 1)
        form.addRow("Server and port", row)
        form.addRow("Database", self.dbname)
        form.addRow("PostgreSQL user", self.dbuser)
        form.addRow("PostgreSQL password", self.dbpass)
        self.settings.hide()
        rv.addWidget(self.settings)
        scroll = QScrollArea()                 # scrolls on small laptop screens
        scroll.setWidgetResizable(True)
        scroll.setWidget(right)
        outer.addWidget(scroll, 1)
        self.phone.setFocus()

    def _fit(self, height):
        """Use the wanted height, but never more than the screen can show (small laptop screens)."""
        screen = QApplication.primaryScreen()
        if screen is not None:
            height = min(height, screen.availableGeometry().height() - 40)
        self.setFixedSize(900, height)
        if screen is not None:
            self.move(self.x(), max(screen.availableGeometry().y(), self.y()))

    def _toggle_settings(self):
        visible = not self.settings.isVisible()
        self.settings.setVisible(visible)
        self._fit(760 if visible else 600)

    def _db_settings(self):
        return {"host": self.host.text().strip(), "port": self.port.value(), "dbname": self.dbname.text().strip(),
                "user": self.dbuser.text().strip(), "password": self.dbpass.text()}

    def _connect(self):
        """Open the connection and load the registry. Returns False and shows the error if it fails."""
        settings = self._db_settings()
        try:
            db = DatabaseConnection.reset(settings)
            db.connect()
            self.registry = KampusKarRegistry(db)
            self.registry.load_all()
        except DatabaseError as exc:
            self._fail(str(exc))
            self.settings.show()
            self._fit(760)
            return False
        config.save_db_settings(settings)
        return True

    def _create_account(self):
        self.error.hide()
        if not self._connect():
            return
        codes = [c.campus_code for c in self.registry.operating_campuses()]
        dialog = PassengerDialog(self.registry, parent=self, self_signup=True, campus_codes=codes)
        if dialog.exec():
            self.phone.setText(dialog.phone.text().strip())
            self.password.setText(dialog.password.text())
            self._sign_in()

    def _apply_as_driver(self):
        """A new driver fills in the application, then is signed in and sees "Account pending"."""
        self.error.hide()
        if not self._connect():
            return
        dialog = DriverDialog(self.registry, parent=self, self_signup=True)
        if dialog.exec():
            self.phone.setText(dialog.phone.text().strip())
            self.password.setText(dialog.password.text())
            self._sign_in()

    def _sign_in(self):
        self.error.hide()
        phone = self.phone.text().replace(" ", "")
        if not phone or not self.password.text():
            self._fail("Enter your phone number and password.")
            return
        if not self._connect():
            return
        try:
            row = self.registry.users.authenticate(phone, Person.hash_password(phone, self.password.text()))
        except DatabaseError as exc:
            self._fail(str(exc))
            return
        if row is None:
            self._fail("The phone number or password is not correct.")
            return
        if row["account_status"] != "Active" and row["role"] != "Driver":
            self._fail("This account is suspended. Please contact the campus coordinator.")
            return
        self.user = self.registry.make_user(row)          # Passenger, Driver, Coordinator or Administrator object
        self.accept()

    def _fail(self, message):
        self.error.setText(message)
        self.error.show()