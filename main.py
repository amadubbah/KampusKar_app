"""
main.py
KampusKar - Campus Ride-Hailing and Transport Management System
Start the application:

    python main.py
"""

import sys

from PyQt6.QtWidgets import QApplication

import config
from gui import theme
from gui.login import LoginDialog
from gui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_NAME)
    theme.load_fonts()
    app.setFont(theme.font(10))
    app.setStyleSheet(theme.stylesheet())

    windows = []

    def show_login():
        login = LoginDialog()
        if not login.exec():
            app.quit()
            return
        window = MainWindow(login.user, login.registry)
        window.signed_out.connect(show_login)
        windows.append(window)          # keep a reference so the window is not garbage-collected
        window.show()

    show_login()
    if windows:
        sys.exit(app.exec())


if __name__ == "__main__":
    main()
