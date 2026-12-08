"""
widgets.py
Reusable widgets: data table with status badges, bar chart, statistic strip,
the departure board and small helpers.
"""

from datetime import date
from decimal import Decimal

from PyQt6.QtCore import QRectF, QSortFilterProxyModel, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QCompleter, QFrame, QHBoxLayout, QHeaderView, QLabel,
                             QLineEdit, QMessageBox,
                             QStyledItemDelegate, QStyle, QTableView, QToolTip, QVBoxLayout, QWidget)

from gui import theme

KEY_ROLE = Qt.ItemDataRole.UserRole + 1


# ----------------------------------------------------------------------
# Text helpers
# ----------------------------------------------------------------------
def label(text, object_name=None, wrap=False):
    lbl = QLabel(text)
    if object_name:
        lbl.setObjectName(object_name)
    lbl.setWordWrap(wrap)
    return lbl


def fmt(value):
    """Format a database value for a table cell."""
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, date):
        return value.strftime("%d %b %Y")
    if isinstance(value, Decimal):
        if value.as_tuple().exponent == -2:          # money columns are NUMERIC(10,2): always show 2 decimals
            return f"{value:,.2f}"
        value = float(value)
    if isinstance(value, float):
        return f"{value:,.2f}".rstrip("0").rstrip(".") if value % 1 else f"{value:,.0f}"
    return str(value)


def surface():
    frame = QFrame()
    frame.setObjectName("Surface")
    return frame


def show_error(parent, title, message):
    box = QMessageBox(QMessageBox.Icon.Warning, title, message, QMessageBox.StandardButton.Ok, parent)
    box.exec()


def confirm(parent, title, message, action="Delete"):
    box = QMessageBox(QMessageBox.Icon.Question, title, message, parent=parent)
    yes = box.addButton(action, QMessageBox.ButtonRole.DestructiveRole)
    box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is yes


def info(parent, title, message):
    QMessageBox(QMessageBox.Icon.Information, title, message, QMessageBox.StandardButton.Ok, parent).exec()


# ----------------------------------------------------------------------
# Status badge painted inside table cells
# ----------------------------------------------------------------------
class BadgeDelegate(QStyledItemDelegate):
    """Draws known status words (Requested, Completed, Approved ...) as coloured pills."""

    def paint(self, painter, option, index):
        text = index.data(Qt.ItemDataRole.DisplayRole)
        colours = theme.STATUS_COLOURS.get(text)
        if not colours:
            super().paint(painter, option, index)
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, QColor(theme.KEKEH_PALE))
        elif index.row() % 2:
            painter.fillRect(option.rect, QColor("#FAFBFC"))
        strong, pale, dark = colours
        f = theme.font(8.8, QFont.Weight.DemiBold)
        painter.setFont(f)
        width = painter.fontMetrics().horizontalAdvance(text) + 26
        rect = QRectF(option.rect.x() + 10, option.rect.center().y() - 11, width, 22)
        path = QPainterPath()
        path.addRoundedRect(rect, 11, 11)
        painter.fillPath(path, QColor(pale))
        painter.setBrush(QColor(strong))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(rect.x() + 9, rect.center().y() - 3, 6, 6))
        painter.setPen(QColor(dark))
        painter.drawText(rect.adjusted(19, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
        painter.restore()


# ----------------------------------------------------------------------
# Data table (QTableView + model + search filter)
# ----------------------------------------------------------------------
class DataTable(QTableView):

    rowActivated = pyqtSignal(object)        # emits the row key on double-click

    def __init__(self, columns, badge_columns=(), parent=None):
        super().__init__(parent)
        self._columns = columns
        self._model = QStandardItemModel(0, len(columns))
        self._model.setHorizontalHeaderLabels(columns)
        self._proxy = QSortFilterProxyModel()
        self._proxy.setSourceModel(self._model)
        self._proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._proxy.setFilterKeyColumn(-1)
        self.setModel(self._proxy)

        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setSortingEnabled(True)
        self.setWordWrap(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)   # columns are fitted instead
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(42)
        header = self.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setHighlightSections(False)
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._badge_columns = tuple(badge_columns)
        delegate = BadgeDelegate(self)
        for col in badge_columns:
            self.setItemDelegateForColumn(col, delegate)
        self.doubleClicked.connect(lambda _: self.rowActivated.emit(self.selected_key()))

    def set_rows(self, rows, keys=None):
        self.setSortingEnabled(False)
        self._model.setRowCount(0)
        for i, row in enumerate(rows):
            items = []
            for value in row:
                item = QStandardItem(fmt(value))
                item.setToolTip(fmt(value))
                if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
                    item.setData(float(value), Qt.ItemDataRole.UserRole)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                elif isinstance(value, date):
                    item.setData(value.isoformat(), Qt.ItemDataRole.UserRole)
                else:
                    item.setData(fmt(value), Qt.ItemDataRole.UserRole)
                items.append(item)
            items[0].setData(keys[i] if keys else row[0], KEY_ROLE)
            self._model.appendRow(items)
        # numbers are right-aligned, so their column titles are right-aligned too
        self._numeric = []
        for col in range(len(self._columns)):
            values = [row[col] for row in rows if row[col] is not None]
            numeric = bool(values) and all(isinstance(v, (int, float, Decimal)) and not isinstance(v, bool) for v in values)
            self._numeric.append(numeric)
            align = Qt.AlignmentFlag.AlignRight if numeric else Qt.AlignmentFlag.AlignLeft
            self._model.setHeaderData(col, Qt.Orientation.Horizontal, align | Qt.AlignmentFlag.AlignVCenter,
                                      Qt.ItemDataRole.TextAlignmentRole)
        self._proxy.setSortRole(Qt.ItemDataRole.UserRole)
        self.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)   # keep the database order
        self.setSortingEnabled(True)
        self.resizeColumnsToContents()
        self._natural = [min(max(self.columnWidth(c) + 26, 80), 320) for c in range(len(self._columns))]
        for col in self._badge_columns:                 # room for the pill around the text
            self._natural[col] = max(self._natural[col] + 24, 110)
        self._fit_columns()

    def _fit_columns(self):
        """Share the visible width between the columns so there is no sideways scrolling."""
        if not getattr(self, "_natural", None):
            return
        available = self.viewport().width() - 4
        total = sum(self._natural)
        widths = list(self._natural)
        if total < available:
            extra = available - total
            widths = [w + extra * w / total for w in widths]
        elif total > available:
            fixed = [w if (c in self._badge_columns or self._numeric[c]) else min(w, 100) for c, w in enumerate(widths)]           # short columns keep their size
            flexible = total - sum(fixed)
            room = max(available - sum(fixed), 0)
            widths = [f + (w - f) * (room / flexible if flexible else 0) for w, f in zip(widths, fixed)]
            if sum(fixed) > available:                  # still too wide: shrink every column a little
                widths = [w * available / sum(fixed) for w in fixed]
        for col, w in enumerate(widths):
            self.setColumnWidth(col, int(w))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_columns()

    def set_search(self, text):
        self._proxy.setFilterFixedString(text)

    def selected_key(self):
        indexes = self.selectionModel().selectedRows(0) if self.selectionModel() else []
        if not indexes:
            return None
        return indexes[0].data(KEY_ROLE)

    def visible_rows(self):
        """Rows currently shown (after search), used for CSV export."""
        rows = []
        for r in range(self._proxy.rowCount()):
            rows.append([self._proxy.index(r, c).data() for c in range(self._proxy.columnCount())])
        return rows

    @property
    def columns(self):
        return self._columns

    def row_count(self):
        return self._proxy.rowCount()


# ----------------------------------------------------------------------
# Horizontal bar chart
# ----------------------------------------------------------------------
class BarChart(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = []
        self.label_width = 90
        self.value_format = str
        self.setMinimumHeight(170)

    def set_data(self, data):
        """data: list of (label, value, colour)."""
        self._data = data
        self.setMinimumHeight(max(170, 34 * len(data)))
        self.update()

    def paintEvent(self, event):
        if not self._data:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        biggest = max(v for _, v, _ in self._data) or 1
        label_w, value_w, row_h = self.label_width, 70, 32
        bar_area = self.width() - label_w - value_w
        for i, (text, value, colour) in enumerate(self._data):
            y = i * row_h + 4
            painter.setPen(QColor(theme.INK))
            painter.setFont(theme.font(9.5))
            painter.drawText(QRectF(0, y, label_w, 22), Qt.AlignmentFlag.AlignVCenter, text)
            track = QPainterPath()
            track.addRoundedRect(QRectF(label_w, y + 5, bar_area, 12), 6, 6)
            painter.fillPath(track, QColor("#EEF0F4"))
            if value:
                bar = QPainterPath()
                bar.addRoundedRect(QRectF(label_w, y + 5, max(bar_area * value / biggest, 12), 12), 6, 6)
                painter.fillPath(bar, QColor(colour))
            painter.setFont(theme.font(9.5, QFont.Weight.DemiBold))
            painter.drawText(QRectF(label_w + bar_area, y, value_w, 22),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, self.value_format(value))


# ----------------------------------------------------------------------
# Statistic strip: several numbers in one surface, separated by rules
# ----------------------------------------------------------------------
class StatStrip(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("StatStrip")
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(6, 14, 6, 14)
        self._layout.setSpacing(0)

    def set_stats(self, stats):
        """stats: list of (value, label, note, colour or None)."""
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        for i, (value, text, note, colour) in enumerate(stats):
            if i:
                rule = QFrame()
                rule.setFixedWidth(1)
                rule.setStyleSheet(f"background:{theme.LINE};")
                self._layout.addWidget(rule)
            cell = QWidget()
            box = QVBoxLayout(cell)
            box.setContentsMargins(20, 0, 20, 0)
            box.setSpacing(2)
            v = label(str(value), "StatValue")
            if colour:
                v.setStyleSheet(f"color:{colour};")
            box.addWidget(v)
            box.addWidget(label(text, "SectionTitle"))
            box.addWidget(label(note, "Hint"))
            self._layout.addWidget(cell, 1)


class AlertRow(QWidget):
    """One line in the dashboard lists: coloured bar, title, note and a right-hand tag."""

    def __init__(self, title, note, right_text, colour, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 7, 0, 7)
        layout.setSpacing(12)
        bar = QFrame()
        bar.setFixedSize(4, 34)
        bar.setStyleSheet(f"background:{colour}; border-radius:2px;")
        layout.addWidget(bar)
        text = QVBoxLayout()
        text.setSpacing(1)
        t = label(title)
        t.setStyleSheet("font-weight:600;")
        text.addWidget(t)
        text.addWidget(label(note, "Hint"))
        layout.addLayout(text, 1)
        r = label(right_text)
        r.setStyleSheet(f"color:{colour}; font-weight:600;")
        layout.addWidget(r)


# ----------------------------------------------------------------------
# Lists you can type in
# ----------------------------------------------------------------------
class SearchCombo(QComboBox):
    """A list you can also type in. Typing shows the choices that contain the text,
    and when you leave the box it keeps the matching choice (fixed lists such as
    vehicle types only accept values the database allows)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        completer = self.completer()
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.lineEdit().editingFinished.connect(self._snap)
        self.currentIndexChanged.connect(lambda _: self.lineEdit().setCursorPosition(0))   # show the start of long names

    def setCurrentIndex(self, index):
        super().setCurrentIndex(index)
        self.lineEdit().setCursorPosition(0)

    def _snap(self):
        text = self.currentText().strip().lower()
        texts = [self.itemText(i).lower() for i in range(self.count())]
        if text in texts:
            self.setCurrentIndex(texts.index(text))
            return
        matches = [i for i, t in enumerate(texts) if text and text in t]
        if matches:
            self.setCurrentIndex(matches[0])
        else:                                   # nothing matches: go back to the last valid choice
            self.setEditText(self.itemText(self.currentIndex()) if self.currentIndex() >= 0 else "")


def place_box(placeholder, suggestions=()):
    """A text box for any place, with suggestions while typing."""
    box = QLineEdit()
    box.setPlaceholderText(placeholder)
    set_suggestions(box, suggestions)
    return box


def set_suggestions(box, suggestions):
    completer = QCompleter(list(dict.fromkeys(suggestions)), box)
    completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    completer.setFilterMode(Qt.MatchFlag.MatchContains)
    box.setCompleter(completer)
    return completer


# ----------------------------------------------------------------------
# Departure board: shared "board and go" rides leaving campus soon
# ----------------------------------------------------------------------
class DepartureBoard(QWidget):
    """Painted like the departure board at a bus station: time, destination,
    vehicle, seats taken (dots), what each passenger pays now, and the status."""

    HEADER_H, ROW_H = 74, 62
    COLUMNS = (("Time", 0.0), ("Destination", 0.11), ("Vehicle", 0.40), ("Seats", 0.58),
               ("Each pays now", 0.70), ("Status", 0.85))

    def __init__(self, title="Board and go departures", parent=None):
        super().__init__(parent)
        self._title = title
        self._rows = []
        self._subtitle = ""
        self.setMinimumHeight(self.HEADER_H + self.ROW_H + 20)

    def set_rows(self, rows, subtitle=""):
        self._rows = list(rows)
        self._subtitle = subtitle
        self.setMinimumHeight(self.HEADER_H + self.ROW_H * max(len(self._rows), 1) + 20)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(self.rect()), 12, 12)
        p.fillPath(bg, QColor(theme.NIGHT))
        pad = 22
        width = self.width() - 2 * pad

        p.setPen(QColor("white"))
        p.setFont(theme.font(12.5, QFont.Weight.Bold))
        p.drawText(QRectF(pad, 14, width, 24), Qt.AlignmentFlag.AlignVCenter, self._title)
        p.setPen(QColor(theme.SIDEBAR_TEXT))
        p.setFont(theme.font(9))
        p.drawText(QRectF(pad, 14, width, 24), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, self._subtitle)

        p.setFont(theme.font(8.5, QFont.Weight.DemiBold))
        p.setPen(QColor("#7783A0"))
        for text, x in self.COLUMNS:
            p.drawText(QRectF(pad + width * x, 46, 160, 20), Qt.AlignmentFlag.AlignVCenter, text)

        if not self._rows:
            p.setPen(QColor(theme.SIDEBAR_TEXT))
            p.setFont(theme.font(10))
            p.drawText(QRectF(pad, self.HEADER_H, width, self.ROW_H), Qt.AlignmentFlag.AlignVCenter,
                       "No shared departures are planned yet. A shared booking creates the first one.")
            return

        for i, row in enumerate(self._rows):
            y = self.HEADER_H + i * self.ROW_H
            p.setPen(QPen(QColor(theme.NIGHT_LINE), 1))
            p.drawLine(pad, int(y), pad + width, int(y))
            mid = y + self.ROW_H / 2
            # time
            p.setPen(QColor(theme.KEKEH))
            p.setFont(theme.font(17, QFont.Weight.Bold))
            p.drawText(QRectF(pad, y, width * 0.11, self.ROW_H), Qt.AlignmentFlag.AlignVCenter,
                       row["scheduled_for"].strftime("%H:%M"))
            # destination and pickup
            x = pad + width * 0.11
            p.setPen(QColor("white"))
            p.setFont(theme.font(11.5, QFont.Weight.DemiBold))
            p.drawText(QRectF(x, mid - 21, width * 0.28, 22), Qt.AlignmentFlag.AlignVCenter, row["destination"])
            p.setPen(QColor(theme.SIDEBAR_TEXT))
            p.setFont(theme.font(8.8))
            day = "today" if row["scheduled_for"].date() == date.today() else row["scheduled_for"].strftime("%a %d %b")
            p.drawText(QRectF(x, mid + 1, width * 0.29, 20), Qt.AlignmentFlag.AlignVCenter,
                       f"from {row['pickup']} ({row['campus_code']}), {day}")
            # vehicle
            x = pad + width * 0.40
            p.setPen(QColor("white"))
            p.setFont(theme.font(10, QFont.Weight.Medium))
            p.drawText(QRectF(x, mid - 21, width * 0.18, 22), Qt.AlignmentFlag.AlignVCenter, row["vehicle_type"])
            p.setPen(QColor(theme.SIDEBAR_TEXT))
            p.setFont(theme.font(8.8))
            who = row["driver_name"] if row["registration_no"] == "-" else f"{row['registration_no']}, {row['driver_name'].split()[0]}"
            p.drawText(QRectF(x, mid + 1, width * 0.18, 20), Qt.AlignmentFlag.AlignVCenter, who)
            # seats as dots
            x = pad + width * 0.58
            for s in range(int(row["capacity"])):
                rect = QRectF(x + s * 17, mid - 6, 12, 12)
                if s < int(row["seats_booked"]):
                    p.setBrush(QColor(theme.KEKEH))
                    p.setPen(Qt.PenStyle.NoPen)
                else:
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.setPen(QPen(QColor("#56658A"), 1.4))
                p.drawEllipse(rect)
            # fare share
            x = pad + width * 0.70
            p.setPen(QColor("white"))
            p.setFont(theme.font(11, QFont.Weight.DemiBold))
            p.drawText(QRectF(x, mid - 21, width * 0.15, 22), Qt.AlignmentFlag.AlignVCenter, f"SLE {float(row['share_now']):,.2f}")
            p.setPen(QColor(theme.SIDEBAR_TEXT))
            p.setFont(theme.font(8.8))
            p.drawText(QRectF(x, mid + 1, width * 0.15, 20), Qt.AlignmentFlag.AlignVCenter,
                       f"{float(row['share_if_full']):,.2f} if full")
            # status pill
            text = row["board_status"]
            strong, pale, dark = theme.STATUS_COLOURS.get(text, theme.STATUS_COLOURS["Requested"])
            p.setFont(theme.font(8.8, QFont.Weight.DemiBold))
            pill_w = p.fontMetrics().horizontalAdvance(text) + 26
            rect = QRectF(pad + width * 0.85, mid - 11, pill_w, 22)
            path = QPainterPath()
            path.addRoundedRect(rect, 11, 11)
            p.fillPath(path, QColor(pale))
            p.setBrush(QColor(strong))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(rect.x() + 9, mid - 3, 6, 6))
            p.setPen(QColor(dark))
            p.drawText(rect.adjusted(19, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, text)


# ----------------------------------------------------------------------
# Fare card: one vehicle type with its estimated fare (Book a ride page)
# ----------------------------------------------------------------------
class FareCard(QFrame):

    clicked = pyqtSignal(str)

    def __init__(self, type_name, parent=None):
        super().__init__(parent)
        self.type_name = type_name
        self.setObjectName("FareCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(132)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 14, 18, 14)
        v.setSpacing(2)
        top = QHBoxLayout()
        dot = QLabel()
        dot.setFixedSize(12, 12)
        dot.setStyleSheet(f"background:{theme.VEHICLE_COLOURS.get(type_name, theme.KEKEH)}; border-radius:6px;")
        top.addWidget(dot)
        name = label(type_name)
        name.setStyleSheet("font-weight:650; font-size:11pt;")
        top.addWidget(name, 1)
        self.seats = label("", "Hint")
        top.addWidget(self.seats)
        v.addLayout(top)
        v.addSpacing(6)
        self.price = label("", "BigNumber")
        v.addWidget(self.price)
        self.note = label("", "Hint", wrap=True)
        v.addWidget(self.note)
        self.set_selected(False)

    def set_quote(self, total, each, seats, rates_text, shared):
        self.seats.setText(f"up to {seats} seats")
        if shared:
            self.price.setText(f"SLE {each:,.2f}")
            self.note.setText(f"each if {seats} share, SLE {total:,.2f} in total\n{rates_text}")
        else:
            self.price.setText(f"SLE {total:,.2f}")
            self.note.setText(f"the whole vehicle for you\n{rates_text}")

    def set_selected(self, selected):
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event):
        self.clicked.emit(self.type_name)


# ----------------------------------------------------------------------
# Driver card: the details a passenger sees before boarding
# ----------------------------------------------------------------------
class DriverCard(QFrame):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("DriverCard")
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 18, 22, 18)
        v.setSpacing(3)
        self.heading = label("")
        self.heading.setStyleSheet(f"color:{theme.KEKEH}; font-weight:650;")
        v.addWidget(self.heading)
        self.name = label("")
        self.name.setStyleSheet("color:white; font-size:17pt; font-weight:700;")
        v.addWidget(self.name)
        self.details = label("", wrap=True)
        self.details.setStyleSheet(f"color:{theme.SIDEBAR_TEXT}; font-size:10pt;")
        v.addWidget(self.details)
        self.hide()

    def show_ride(self, ride):
        """ride: a row of v_ride_details."""
        if not ride or not ride.get("driver_name"):
            self.hide()
            return
        stars = "★" * round(float(ride["driver_rating"] or 0)) + "☆" * (5 - round(float(ride["driver_rating"] or 0)))
        self.heading.setText(f"{ride['ride_code']}: your driver is on the way")
        self.name.setText(ride["driver_name"])
        when = f" at {ride['scheduled_for']:%H:%M}" if ride.get("scheduled_for") else ""
        self.details.setText(
            f"Phone {ride['driver_phone']}\n"
            f"{ride['vehicle_type']} {ride['registration_no']}\n"
            f"Rating {stars}  {float(ride['driver_rating'] or 0):.2f}\n"
            f"Pickup at {ride['pickup']}{when}, going to {ride['destination']}")
        self.show()
