"""
theme.py
KampusKar colours, fonts and the Qt style sheet (QSS).

The look comes from a Freetown campus at night: a deep indigo sidebar and the
yellow of a kekeh as the one accent colour (buttons, the departure board).
"""

from pathlib import Path

from PyQt6.QtGui import QColor, QFont, QFontDatabase

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

# ---- colour tokens ----
NIGHT = "#14213D"         # sidebar, departure board
NIGHT_SOFT = "#1F2F52"
NIGHT_LINE = "#2B3B60"
INK = "#172033"           # main text
CANVAS = "#F3F4F7"        # window background
PAPER = "#FFFFFF"         # surfaces
LINE = "#DCE0E8"          # borders
MUTED = "#5F6878"         # secondary text
KEKEH = "#F2B705"         # accent: primary buttons, highlights
KEKEH_DARK = "#D9A300"
KEKEH_PALE = "#FFF4CC"
FOCUS = "#3355C9"         # keyboard focus ring
SIDEBAR_TEXT = "#AEB8CF"

# Status colours: (strong colour, pale background, dark text)
_BLUE = ("#3366CC", "#E3EBFA", "#244A99")
_PURPLE = ("#7A4FC4", "#EEE7FA", "#57339A")
_AMBER = ("#D98E04", "#FDF0D5", "#8A5900")
_GREEN = ("#2E9E5B", "#E0F3E8", "#1D6E3E")
_GREY = ("#6B7280", "#ECEEF2", "#434A56")
_RED = ("#CC3D3D", "#FBE3E3", "#992626")

STATUS_COLOURS = {
    # ride stages
    "Requested": _BLUE, "Accepted": _PURPLE, "In Progress": _AMBER, "Completed": _GREEN, "Cancelled": _GREY,
    # approvals and accounts
    "Pending": _AMBER, "Approved": _GREEN, "Rejected": _RED, "Suspended": _RED, "Active": _GREEN,
    # complaints
    "Open": _BLUE, "Investigating": _AMBER, "Resolved": _GREEN, "Dismissed": _GREY,
    # money and messages
    "Settled": _GREEN, "Queued": _AMBER, "Sent": _GREEN,
    # campuses
    "Pilot": _AMBER, "Planned": _GREY,
    # drivers
    "Online": _GREEN, "Offline": _GREY,
    # departure board
    "Boarding": _GREEN, "Driver confirmed": _PURPLE, "Finding a driver": _BLUE, "Departed": _GREY,
    # supply models
    "Independent": _BLUE, "Partnership": _PURPLE, "Company": _AMBER,
    # ride types
    "Private": _GREY, "Shared": _BLUE,
    # yes / no
    "Yes": _GREEN, "No": _GREY,
}

VEHICLE_COLOURS = {"Kekeh": "#F2B705", "Taxi": "#3366CC", "Private Car": "#7A4FC4"}
MODEL_COLOURS = {"Independent": "#3366CC", "Partnership": "#7A4FC4", "Company": "#D98E04"}

FONT_FAMILY = "Inter"


def load_fonts():
    """Load the bundled Inter font so the app looks the same on every computer."""
    global FONT_FAMILY
    loaded = False
    for file in FONT_DIR.glob("*.otf"):
        if QFontDatabase.addApplicationFont(str(file)) != -1:
            loaded = True
    if not loaded:
        FONT_FAMILY = "Segoe UI"


def font(size=10, weight=QFont.Weight.Normal):
    f = QFont(FONT_FAMILY)
    f.setPointSizeF(size)
    f.setWeight(weight)
    return f


def colour(hex_value, alpha=255):
    c = QColor(hex_value)
    c.setAlpha(alpha)
    return c


def stylesheet():
    return f"""
    * {{ font-family: "{FONT_FAMILY}"; font-size: 10pt; color: {INK}; }}
    QMainWindow, QDialog, #Content {{ background: {CANVAS}; }}
    QToolTip {{ background: {NIGHT}; color: white; border: none; padding: 6px 8px; border-radius: 6px; }}

    /* ---- sidebar ---- */
    #Sidebar {{ background: {NIGHT}; }}
    #Sidebar QLabel {{ color: {SIDEBAR_TEXT}; }}
    #BrandName {{ color: white; font-size: 14pt; font-weight: 700; }}
    #BrandSub {{ color: {SIDEBAR_TEXT}; font-size: 8.5pt; }}
    #NavButton {{
        background: transparent; border: none; border-left: 3px solid transparent; border-radius: 0;
        color: {SIDEBAR_TEXT}; text-align: left; padding: 9px 12px; font-size: 10pt; font-weight: 500;
    }}
    #NavButton:hover {{ background: {NIGHT_SOFT}; color: white; }}
    #NavButton:checked {{ background: {NIGHT_SOFT}; color: white; font-weight: 600; border-left: 3px solid {KEKEH}; }}
    #NavGroup {{ color: #7783A0; font-size: 8.5pt; font-weight: 600; padding-left: 12px; }}
    #UserName {{ color: white; font-weight: 600; }}
    #SignOut {{ background: transparent; border: 1px solid {NIGHT_LINE}; color: {SIDEBAR_TEXT};
               border-radius: 7px; padding: 6px 10px; }}
    #SignOut:hover {{ background: {NIGHT_SOFT}; color: white; }}

    /* ---- page text ---- */
    #PageTitle {{ font-size: 19pt; font-weight: 700; color: {INK}; }}
    #PageSubtitle {{ color: {MUTED}; font-size: 10pt; }}
    #SectionTitle {{ font-size: 11.5pt; font-weight: 650; }}
    #Muted {{ color: {MUTED}; }}
    #Hint {{ color: {MUTED}; font-size: 9pt; }}
    #BigNumber {{ font-size: 24pt; font-weight: 700; }}
    #ErrorText {{ color: #992626; background: #FBE3E3; border-radius: 8px; padding: 8px 10px; }}
    #OkText {{ color: #1D6E3E; background: #E0F3E8; border-radius: 8px; padding: 8px 10px; }}
    #NoteText {{ color: #6B4E00; background: {KEKEH_PALE}; border-radius: 8px; padding: 8px 10px; }}

    /* ---- surfaces ---- */
    #Surface {{ background: {PAPER}; border: 1px solid {LINE}; border-radius: 10px; }}
    #StatStrip {{ background: {PAPER}; border: 1px solid {LINE}; border-radius: 10px; }}
    #StatValue {{ font-size: 22pt; font-weight: 700; }}
    #StatLabel {{ color: {MUTED}; }}
    #Board {{ background: {NIGHT}; border-radius: 12px; }}
    #FareCard {{ background: {PAPER}; border: 1px solid {LINE}; border-radius: 12px; }}
    #FareCard[selected="true"] {{ border: 2px solid {KEKEH}; background: #FFFCF0; }}
    #DriverCard {{ background: {NIGHT}; border-radius: 12px; }}

    /* ---- buttons ---- */
    QPushButton {{
        background: {PAPER}; border: 1px solid {LINE}; border-radius: 8px;
        padding: 7px 14px; font-weight: 500;
    }}
    QPushButton:hover {{ border-color: #B9C0CE; background: #F8F9FB; }}
    QPushButton:pressed {{ background: #EEF0F4; }}
    QPushButton:disabled {{ color: #A3AAB8; background: #F5F6F8; border-color: #E6E8EE; }}
    QPushButton:focus {{ border: 2px solid {FOCUS}; }}
    #PrimaryButton {{ background: {KEKEH}; border: 1px solid {KEKEH}; color: {NIGHT}; font-weight: 650; }}
    #PrimaryButton:hover {{ background: {KEKEH_DARK}; border-color: {KEKEH_DARK}; }}
    #PrimaryButton:focus {{ border: 2px solid {NIGHT}; }}
    #PrimaryButton:disabled {{ background: #F6E3A6; border-color: #F6E3A6; color: #7E7A6C; }}
    #DangerButton {{ color: #992626; }}
    #DangerButton:hover {{ background: #FBE3E3; border-color: #EDB8B8; }}
    #ChoiceButton {{ padding: 7px 12px; }}
    #ChoiceButton:checked {{ background: {NIGHT}; color: white; border-color: {NIGHT}; }}

    /* ---- inputs ---- */
    QLineEdit, QComboBox, QDateEdit, QDateTimeEdit, QSpinBox, QDoubleSpinBox, QPlainTextEdit {{
        background: {PAPER}; border: 1px solid {LINE}; border-radius: 8px; padding: 6px 9px;
        selection-background-color: {KEKEH_PALE}; selection-color: {INK};
    }}
    QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDateTimeEdit:focus, QSpinBox:focus,
    QDoubleSpinBox:focus, QPlainTextEdit:focus {{
        border: 2px solid {FOCUS}; padding: 5px 8px;
    }}
    QLineEdit:read-only {{ background: #F5F6F8; color: {MUTED}; }}
    #SearchBox {{ padding-left: 10px; min-width: 240px; }}
    QComboBox::drop-down, QDateEdit::drop-down, QDateTimeEdit::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{
        background: white; border: 1px solid {LINE}; selection-background-color: {KEKEH_PALE};
        selection-color: {INK}; outline: none; padding: 4px;
    }}
    QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; }}
    QCheckBox {{ spacing: 7px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid #AEB5C2; border-radius: 4px; background: white; }}
    QCheckBox::indicator:checked {{ background: {NIGHT}; border-color: {NIGHT}; }}

    /* ---- tables ---- */
    QTableView {{
        background: {PAPER}; border: 1px solid {LINE}; border-radius: 10px;
        gridline-color: transparent; selection-background-color: {KEKEH_PALE}; selection-color: {INK};
        alternate-background-color: #FAFBFC; outline: none;
    }}
    QTableView::item {{ padding: 0 10px; border-bottom: 1px solid #EFF1F5; }}
    QHeaderView::section {{
        background: {PAPER}; color: {MUTED}; font-weight: 600; font-size: 9pt;
        border: none; border-bottom: 1px solid {LINE}; padding: 9px 10px;
    }}
    QTableCornerButton::section {{ background: {PAPER}; border: none; }}

    /* ---- tabs ---- */
    QTabWidget::pane {{ border: none; top: -1px; }}
    QTabBar::tab {{
        background: transparent; color: {MUTED}; padding: 8px 16px; margin-right: 4px;
        border: none; border-bottom: 2px solid transparent; font-weight: 600;
    }}
    QTabBar::tab:selected {{ color: {INK}; border-bottom: 2px solid {KEKEH}; }}
    QTabBar::tab:hover {{ color: {INK}; }}

    /* ---- scroll bars ---- */
    QScrollArea {{ border: none; background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: #C7CCD6; border-radius: 4px; min-height: 30px; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: #C7CCD6; border-radius: 4px; min-width: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}

    QMessageBox {{ background: {PAPER}; }}
    QMessageBox QLabel {{ min-width: 280px; }}
    """
