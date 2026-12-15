import sys
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import (
    Qt, QTimer, QDate, QRectF, QObject, QRegularExpression, pyqtSignal,
)
from PyQt6.QtGui import (
    QPixmap, QPainter, QPainterPath, QColor, QPalette,
    QRegularExpressionValidator,
)
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QLineEdit, QFrame, QComboBox, QDateEdit, QScrollArea,
    QMessageBox, QDialog, QTextEdit, QRadioButton, QButtonGroup,
)

# ----------------------------------------------------------------------
# Names and colours
# ----------------------------------------------------------------------
SYSTEM_NAME = "Maternal and Child Health Management System"
SHORT_NAME = "MCHMS"

NAVY = "#0b3d6e"
GREEN = "#2e9e5b"
GREEN_DARK = "#24804a"
BG = "#eef1f6"
GREY_TEXT = "#5b6573"

SIDEBAR = "#2160af"          # blue of the dashboard area
NAV_ACTIVE = "#4f8fe0"       # highlighted page in the sidebar
CARD_BORDER = "#dbe3ee"

# Book colours. Mother pages: white and mauve. Child pages: white and blue.
MAUVE = "#c2477f"
MAUVE_DARK = "#9d2f63"
MAUVE_LIGHT = "#fbe8f1"
BOOK_BLUE = "#2c7fb8"
BOOK_BLUE_DARK = "#1f5f8c"
BOOK_BLUE_LIGHT = "#e1eff9"

THEME_MOTHER = "m"
THEME_CHILD = "c"

RELATIONSHIPS = ["Select...", "Husband", "Wife", "Mother", "Father",
                 "Brother", "Sister", "Guardian", "Other"]
EDUCATION = ["Select...", "No formal education", "Primary", "Secondary",
             "Tertiary"]

# ----------------------------------------------------------------------
# Information panels copied from the book and the Child Health Card.
# Fixed text: nothing is stored in the database for these.
# ----------------------------------------------------------------------
TIPS = {
    "m1_welcome": (
        "Dear Future Mother",
        "Congratulations on receiving the best gift from God. You have to "
        "take maximum care to maintain this new life inside you.\n\n"
        "Visit the health centre as advised. Regular antenatal care (ANC) "
        "can reduce complications in pregnancy and delivery.\n\n"
        "Please remember, we health workers support you for your safe "
        "pregnancy and delivery. We are waiting for you at the health "
        "centre."),
    "special_care": (
        "Special care",
        "A child with any of the following needs special care. Please "
        "indicate with a tick in the box where applicable."),
    "breastfeeding": (
        "Exclusive breastfeeding: birth up to 6 months",
        "Breastfeed within 1 hour of birth.\n\n"
        "Give only breast milk for the first 6 months of life."),
    "complementary": (
        "Complementary feeding: 6 to 24 months",
        "Start giving your infant complementary foods at 6 months.\n\n"
        "Food (pap) should be soft, mashed, thick and freshly cooked.\n\n"
        "Feed 3 to 5 times a day, in line with the child's age.\n\n"
        "Continue breastfeeding up to 24 months and beyond."),
    "two_years": (
        "2 years and older",
        "Give family foods, 3 to 4 meals each day.\n\n"
        "Also give nutritious foods twice a day between meals, such as "
        "bread and groundnut paste, milk, eggs, meat, chicken, fish, benni, "
        "oleleh, beans, bean akara and fruits."),
    "family_planning": (
        "Family planning",
        "Family planning helps couples plan better for their family.\n\n"
        "Space your births at least 2 years apart.\n\n"
        "Talk to your health worker about family planning methods."),
    "hygiene": (
        "Good hygiene",
        "Wash your hands before preparing food, before feeding children, "
        "after using the toilet and after cleaning the baby's bottom.\n\n"
        "Use clean utensils to prepare and serve food to children."),
    "sick_child": (
        "Sick child: diarrhoea",
        "Breastfeed frequently and increase the fluids a child with "
        "diarrhoea takes in.\n\n"
        "If still breastfeeding, give frequent long breastfeeds day and "
        "night.\n\n"
        "Give Oral Rehydration Solution (ORS) with zinc, or food-based "
        "fluids such as coconut water, soup or rice water.\n\n"
        "Continue giving extra fluids until the diarrhoea stops."),
    "malaria": (
        "Malaria prevention",
        "Sleep under a treated bed net to prevent mosquito bites.\n\n"
        "Keep your environment clean and well drained."),
    "keep_card": (
        "Keep your book safe",
        "Keep this book safe from damage and bring it with you to every "
        "visit."),
}

# ----------------------------------------------------------------------
# Style sheet
# ----------------------------------------------------------------------
STYLE = f"""
QWidget {{
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 14px;
    color: #1d2733;
}}
QMainWindow, QStackedWidget, QScrollArea, #screen, #scrollInner {{
    background: {BG};
}}
QDialog {{
    background: white;
}}

/* ---------- Scrollbars: visible blue, not flashy ---------- */
QScrollBar:vertical {{
    background: #e3ebf6;
    width: 14px;
    margin: 0;
    border-radius: 7px;
}}
QScrollBar::handle:vertical {{
    background: #4a86c8;
    min-height: 36px;
    border-radius: 7px;
}}
QScrollBar::handle:vertical:hover {{
    background: {SIDEBAR};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    background: #e3ebf6;
    height: 14px;
    margin: 0;
    border-radius: 7px;
}}
QScrollBar::handle:horizontal {{
    background: #4a86c8;
    min-width: 36px;
    border-radius: 7px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {SIDEBAR};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

/* ---------- Header bar (before login) ---------- */
#header {{
    background: {NAVY};
}}
#header QLabel {{
    color: white;
    background: transparent;
}}
#headerName {{
    font-size: 16px;
    font-weight: bold;
}}
#headerPortal {{
    font-size: 22px;
    color: #a9cdf0;
}}
#headerClock {{
    font-size: 20px;
    color: #a9cdf0;
}}
#backBtn {{
    background: rgba(255,255,255,0.15);
    color: white;
    border: 1px solid rgba(255,255,255,0.5);
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: bold;
}}
#backBtn:hover {{
    background: rgba(255,255,255,0.3);
}}

/* ---------- Titles ---------- */
#bigTitle {{
    font-size: 40px;
    font-weight: bold;
    color: {NAVY};
}}
#welcomeSmall {{
    font-size: 22px;
    color: {GREY_TEXT};
}}
#subTitle {{
    font-size: 18px;
    font-weight: bold;
    color: {NAVY};
}}
#hint {{
    font-size: 14px;
    color: {GREY_TEXT};
}}
#sectionTitle {{
    font-size: 16px;
    font-weight: bold;
    color: {NAVY};
    padding-top: 12px;
}}
#fieldLabel {{
    font-weight: bold;
}}
#errorLabel {{
    color: #c0392b;
    font-size: 13px;
}}
#okLabel {{
    color: #1e8449;
    font-size: 13px;
}}
#divider {{
    background: #cfd6e0;
}}

/* ---------- Inputs ---------- */
QLineEdit, QComboBox, QDateEdit, QTimeEdit {{
    background: white;
    border: 1px solid #3a3a3a;
    border-radius: 3px;
    padding: 8px;
    min-height: 22px;
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QTimeEdit:focus {{
    border: 2px solid {NAVY};
}}
QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled,
QTimeEdit:disabled, QTextEdit:disabled {{
    background: #f1f4f9;
    color: #3b4654;
    border: 1px solid #b9c3d1;
}}
QTextEdit {{
    background: white;
    border: 1px solid #3a3a3a;
    border-radius: 3px;
    padding: 6px;
}}
QRadioButton:disabled {{
    color: #3b4654;
}}

/* ---------- Buttons ---------- */
#greenBtn {{
    background: {GREEN};
    color: white;
    border: none;
    border-radius: 10px;
    font-size: 22px;
    font-weight: bold;
    padding: 18px 60px;
}}
#greenBtn:hover {{
    background: {GREEN_DARK};
}}
#choiceBtn {{
    background: white;
    color: {NAVY};
    border: 2px solid {NAVY};
    border-radius: 32px;
    font-size: 22px;
    font-weight: bold;
}}
#choiceBtn:hover {{
    background: #e6effa;
}}
#primaryBtn {{
    background: {NAVY};
    color: white;
    border: none;
    border-radius: 6px;
    font-size: 16px;
    font-weight: bold;
    padding: 12px 40px;
}}
#primaryBtn:hover {{
    background: #0f4f8c;
}}
#smallBtn {{
    background: white;
    color: {SIDEBAR};
    border: 2px solid {SIDEBAR};
    border-radius: 6px;
    font-weight: bold;
    padding: 8px 20px;
}}
#smallBtn:hover {{
    background: #e6effa;
}}
#smallBtn:disabled {{
    color: #8b95a3;
    border-color: #b9c3d1;
    background: #f1f4f9;
}}
#dangerBtn {{
    background: white;
    color: #c0392b;
    border: 2px solid #c0392b;
    border-radius: 6px;
    font-weight: bold;
    padding: 6px 14px;
}}
#dangerBtn:hover {{
    background: #fdecea;
}}
#linkBtn {{
    background: transparent;
    border: none;
    color: #1f6fb5;
    font-size: 13px;
    text-decoration: underline;
}}
#linkBtn:hover {{
    color: {NAVY};
}}

/* Update button: grey until something changes, then blue */
#updateBtn {{
    background: {SIDEBAR};
    color: white;
    border: none;
    border-radius: 6px;
    font-size: 15px;
    font-weight: bold;
    padding: 10px 30px;
}}
#updateBtn:hover {{
    background: #1a4f90;
}}
#updateBtn:disabled {{
    background: #c9d1dc;
    color: #7b8696;
}}

/* Save-changes pop-up: green tick for Yes, red X for No */
#yesBtn {{
    background: #2e9e5b;
    color: white;
    border: none;
    border-radius: 8px;
    font-size: 17px;
    font-weight: bold;
    padding: 12px 34px;
}}
#yesBtn:hover {{
    background: #24804a;
}}
#noBtn {{
    background: #d64545;
    color: white;
    border: none;
    border-radius: 8px;
    font-size: 17px;
    font-weight: bold;
    padding: 12px 34px;
}}
#noBtn:hover {{
    background: #b53636;
}}

/* ---------- Sidebar ---------- */
#sidebar {{
    background: {SIDEBAR};
}}
#sidebar QLabel {{
    color: white;
    background: transparent;
}}
#sidebar #sideBrandName {{
    font-size: 20px;
    font-weight: bold;
}}
#sidebar #sideBrandSub {{
    font-size: 11px;
    color: #d6e6fa;
}}
#sidebar #sideUserName {{
    font-size: 14px;
    font-weight: bold;
}}
#sidebar #sideUserId {{
    font-size: 12px;
    color: #d6e6fa;
}}
#sideUser {{
    background: rgba(255,255,255,0.12);
    border-radius: 10px;
}}
#sideBack {{
    background: rgba(255,255,255,0.15);
    color: white;
    border: 1px solid rgba(255,255,255,0.5);
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: bold;
}}
#sideBack:hover {{
    background: rgba(255,255,255,0.3);
}}
#navBtn {{
    background: transparent;
    color: white;
    border: none;
    border-radius: 8px;
    padding: 11px 14px;
    text-align: left;
    font-size: 15px;
}}
#navBtn:hover {{
    background: rgba(255,255,255,0.15);
}}
#navBtn:checked {{
    background: {NAV_ACTIVE};
    font-weight: bold;
}}
#logoutBtn {{
    background: transparent;
    color: white;
    border: 1px solid rgba(255,255,255,0.5);
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-size: 15px;
}}
#logoutBtn:hover {{
    background: rgba(255,255,255,0.18);
}}

/* ---------- Top bar and pages (white main area) ---------- */
#topBar {{
    background: white;
    border-bottom: 1px solid {CARD_BORDER};
}}
#pageTitle {{
    font-size: 24px;
    font-weight: bold;
    color: {NAVY};
}}
#bellBtn {{
    background: #f1f5fb;
    border: none;
    border-radius: 20px;
    padding: 8px 14px;
    font-size: 16px;
}}
#bellBtn:hover {{
    background: #e1ebf8;
}}
#userBtn {{
    background: #f1f5fb;
    border: 2px solid {SIDEBAR};
    border-radius: 20px;
    font-size: 18px;
}}
#userBtn:hover {{
    background: #e1ebf8;
}}
#pageStack, #pageScroll, #pageInner {{
    background: white;
}}
#card {{
    background: white;
    border: 1px solid {CARD_BORDER};
    border-radius: 12px;
}}
#cardTitle {{
    font-size: 17px;
    font-weight: bold;
    color: {NAVY};
}}
#statValue {{
    font-size: 34px;
    font-weight: bold;
    color: {SIDEBAR};
}}
#statLabel {{
    color: {GREY_TEXT};
}}
#pageHello {{
    font-size: 28px;
    font-weight: bold;
    color: {NAVY};
}}
#emptyNote {{
    color: {GREY_TEXT};
    padding: 14px;
}}
#notice {{
    background: #fff7e0;
    border: 1px solid #f0d98a;
    border-radius: 8px;
    padding: 10px;
}}

/* ---------- Reminders ---------- */
#reminderRow {{
    background: #f7f9fc;
    border: 1px solid #e1e8f2;
    border-radius: 10px;
}}
#reminderTitle {{
    font-size: 15px;
    font-weight: bold;
}}
#reminderTitleDone {{
    font-size: 15px;
    font-weight: bold;
    color: #8b95a3;
    text-decoration: line-through;
}}
#reminderSub {{
    color: {GREY_TEXT};
    font-size: 13px;
}}
#statusOverdue {{
    color: #c0392b;
    font-weight: bold;
}}
#statusDone {{
    color: #1e8449;
    font-weight: bold;
}}
#statusUpcoming {{
    color: {SIDEBAR};
    font-weight: bold;
}}
#statusNow {{
    color: #d68910;
    font-weight: bold;
}}

/* ---------- Tables ---------- */
QTableWidget {{
    background: white;
    border: 1px solid {CARD_BORDER};
    gridline-color: #e6ecf5;
}}
QHeaderView::section {{
    background: #e8f0fb;
    color: {NAVY};
    font-weight: bold;
    border: none;
    padding: 6px;
}}
QTableWidget::item:selected {{
    background: #cfe0f7;
    color: #1d2733;
}}

/* ---------- Message boxes (pop-ups) ---------- */
QMessageBox {{
    background: white;
}}
QMessageBox QLabel {{
    color: #1d2733;
    background: transparent;
}}
QMessageBox QPushButton {{
    background: {NAVY};
    color: white;
    border: none;
    border-radius: 6px;
    padding: 8px 24px;
    min-width: 70px;
    font-weight: bold;
}}
QMessageBox QPushButton:hover {{
    background: #0f4f8c;
}}

/* ---------- Calendar pop-up (date pickers) ---------- */
QCalendarWidget QWidget {{
    background: white;
    color: #1d2733;
}}
QCalendarWidget #qt_calendar_navigationbar {{
    background: #e8f0fb;
}}
QCalendarWidget QToolButton {{
    color: {NAVY};
    background: transparent;
    font-weight: bold;
    padding: 4px 8px;
}}
QCalendarWidget QToolButton:hover {{
    background: #cfe0f7;
}}
QCalendarWidget QAbstractItemView {{
    background: white;
    color: #1d2733;
    selection-background-color: {SIDEBAR};
    selection-color: white;
}}
QCalendarWidget QAbstractItemView:disabled {{
    color: #9aa5b4;
}}

/* ---------- Book pages: mother = mauve, child = blue ---------- */
#bookTitle {{
    font-size: 24px;
    font-weight: bold;
    color: {NAVY};
}}
QFrame#bookBox {{
    background: white;
    border-radius: 8px;
}}
QFrame#bookBox[theme="m"] {{
    border: 2px solid {MAUVE};
}}
QFrame#bookBox[theme="c"] {{
    border: 2px solid {BOOK_BLUE};
}}
QLabel#bookHeader {{
    color: white;
    font-size: 15px;
    font-weight: bold;
    padding: 9px 14px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}}
QLabel#bookHeader[theme="m"] {{
    background: {MAUVE};
}}
QLabel#bookHeader[theme="c"] {{
    background: {BOOK_BLUE};
}}
QLabel#bookLabel {{
    font-weight: bold;
}}
QLabel#bookSub {{
    font-weight: bold;
    font-size: 15px;
    padding-top: 6px;
}}
QLabel#bookSub[theme="m"] {{
    color: {MAUVE_DARK};
}}
QLabel#bookSub[theme="c"] {{
    color: {BOOK_BLUE_DARK};
}}
QLabel#tableHead {{
    color: white;
    font-weight: bold;
    padding: 6px;
}}
QLabel#tableHead[theme="m"] {{
    background: {MAUVE};
}}
QLabel#tableHead[theme="c"] {{
    background: {BOOK_BLUE};
}}
QLabel#rowLabel {{
    font-weight: bold;
    padding: 6px;
}}
QLabel#rowLabel[theme="m"] {{
    background: {MAUVE_LIGHT};
}}
QLabel#rowLabel[theme="c"] {{
    background: {BOOK_BLUE_LIGHT};
}}
QFrame#tipsPanel {{
    border-radius: 8px;
}}
QFrame#tipsPanel[theme="m"] {{
    background: {MAUVE_LIGHT};
    border: 1px solid {MAUVE};
}}
QFrame#tipsPanel[theme="c"] {{
    background: {BOOK_BLUE_LIGHT};
    border: 1px solid {BOOK_BLUE};
}}
QLabel#tipTitle {{
    font-weight: bold;
    font-size: 14px;
}}
QLabel#tipTitle[theme="m"] {{
    color: {MAUVE_DARK};
}}
QLabel#tipTitle[theme="c"] {{
    color: {BOOK_BLUE_DARK};
}}
QLabel#tipText {{
    color: #1d2733;
}}
QLabel#bookNote {{
    color: {GREY_TEXT};
    font-style: italic;
}}
"""


# ----------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------
def make_label(text, object_name=None, align=None):
    label = QLabel(text)
    if object_name:
        label.setObjectName(object_name)
    if align is not None:
        label.setAlignment(align)
    return label


def make_divider():
    line = QFrame()
    line.setObjectName("divider")
    line.setFixedHeight(1)
    return line


def make_card():
    card = QFrame()
    card.setObjectName("card")
    return card


def hand(button):
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


def show_message(label, text, ok=False):
    label.setObjectName("okLabel" if ok else "errorLabel")
    label.style().unpolish(label)
    label.style().polish(label)
    label.setText(text)


def set_combo(combo, text):
    index = combo.findText(text)
    combo.setCurrentIndex(index if index >= 0 else 0)


def pretty_date(iso_date):
    d = QDate.fromString(iso_date, "yyyy-MM-dd")
    return d.toString("ddd dd MMM yyyy") if d.isValid() else iso_date


def short_date(iso_date):
    d = QDate.fromString(iso_date, "yyyy-MM-dd")
    return d.toString("dd MMM yyyy") if d.isValid() else iso_date


def age_text(d):
    """Age from date of birth (age is never stored)."""
    today = QDate.currentDate()
    years = today.year() - d.year()
    if (today.month(), today.day()) < (d.month(), d.day()):
        years -= 1
    if years >= 2:
        return f"{years} years"
    months = (today.year() - d.year()) * 12 + today.month() - d.month()
    if today.day() < d.day():
        months -= 1
    return f"{max(months, 0)} months"


def find_logo():
    base = Path(__file__).resolve().parent
    for name in ("logo.png", "logo.jpg", "logo.jpeg", "logo.webp"):
        path = base / name
        if path.exists():
            return str(path)
    return None


def apply_light_theme(app):
    """Stops Windows dark mode from turning pop-ups dark."""
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor("#ffffff"))
    pal.setColor(QPalette.ColorRole.WindowText, QColor("#1d2733"))
    pal.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#f1f4f9"))
    pal.setColor(QPalette.ColorRole.Text, QColor("#1d2733"))
    pal.setColor(QPalette.ColorRole.Button, QColor("#f1f5fb"))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor("#1d2733"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#ffffff"))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#1d2733"))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor("#8b95a3"))
    pal.setColor(QPalette.ColorRole.Highlight, QColor("#2160af"))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    app.setPalette(pal)


def setup_app(app):
    """Call once in every program: light theme + the shared style sheet."""
    apply_light_theme(app)
    app.setStyleSheet(STYLE)


# ----------------------------------------------------------------------
# Dialogs
# ----------------------------------------------------------------------
def _box(parent, icon, title, text, buttons, default):
    box = QMessageBox(parent)
    box.setIcon(icon)
    box.setWindowTitle(title)
    box.setText(text)
    box.setStandardButtons(buttons)
    box.setDefaultButton(default)
    return box.exec()


def info_box(parent, text, title="Success"):
    """Success message. OK returns to the page the person was on."""
    _box(parent, QMessageBox.Icon.Information, title, text,
         QMessageBox.StandardButton.Ok, QMessageBox.StandardButton.Ok)


def error_box(parent, text, title="Error"):
    """Error message. The person stays on the same screen."""
    _box(parent, QMessageBox.Icon.Warning, title, text,
         QMessageBox.StandardButton.Ok, QMessageBox.StandardButton.Ok)


def confirm_box(parent, text, title="Please confirm"):
    """Yes / No question. Returns True for Yes."""
    answer = _box(
        parent, QMessageBox.Icon.Question, title, text,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes


class SaveChangesDialog(QDialog):
    """Blocks everything until the person presses Yes (green tick) or
    No (red X). No close button, and Esc / Alt+F4 are ignored."""

    def __init__(self, parent):
        super().__init__(
            parent,
            Qt.WindowType.Dialog | Qt.WindowType.CustomizeWindowHint
            | Qt.WindowType.WindowTitleHint)
        self.setWindowTitle("Unsaved changes")
        self.setModal(True)
        self.setMinimumWidth(420)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(10)
        title = make_label("Do you want to save data changes?", "subTitle",
                           Qt.AlignmentFlag.AlignCenter)
        title.setWordWrap(True)
        lay.addWidget(title)
        lay.addWidget(make_label(
            "Yes saves what you entered. No throws it away.", "hint",
            Qt.AlignmentFlag.AlignCenter))
        lay.addSpacing(10)

        row = QHBoxLayout()
        row.setSpacing(16)
        row.addStretch(1)
        yes = hand(QPushButton("✔   Yes"))
        yes.setObjectName("yesBtn")
        yes.clicked.connect(lambda: self.done(1))
        no = hand(QPushButton("✖   No"))
        no.setObjectName("noBtn")
        no.clicked.connect(lambda: self.done(0))
        row.addWidget(yes)
        row.addWidget(no)
        row.addStretch(1)
        lay.addLayout(row)

    def reject(self):          # Esc does nothing
        pass

    def closeEvent(self, event):
        event.ignore()


def ask_save_changes(parent):
    """True = save (Yes), False = discard (No)."""
    return SaveChangesDialog(parent).exec() == 1


class PromptDialog(QDialog):
    """Asks for one value (a password or a 4-digit code).
    check(text) may return an error message; the dialog then stays open."""

    def __init__(self, parent, title, message, secret=False, max_len=0,
                 digits_only=False, check=None, ok_text="OK"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(400)
        self.value = None
        self._check = check

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(10)
        text = make_label(message, None)
        text.setWordWrap(True)
        lay.addWidget(text)

        self.input = QLineEdit()
        if secret:
            self.input.setEchoMode(QLineEdit.EchoMode.Password)
        if max_len:
            self.input.setMaxLength(max_len)
        if digits_only:
            self.input.setValidator(QRegularExpressionValidator(
                QRegularExpression("[0-9]*")))
        lay.addWidget(self.input)

        self.msg = make_label("", "errorLabel")
        lay.addWidget(self.msg)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = hand(QPushButton("Cancel"))
        cancel.setObjectName("smallBtn")
        cancel.clicked.connect(self.reject)
        ok = hand(QPushButton(ok_text))
        ok.setObjectName("primaryBtn")
        ok.clicked.connect(self._ok)
        row.addWidget(cancel)
        row.addWidget(ok)
        lay.addLayout(row)
        self.input.returnPressed.connect(self._ok)

    def _ok(self):
        text = self.input.text()
        if not text:
            self.msg.setText("Please enter a value.")
            return
        if self._check is not None:
            error = self._check(text)
            if error:
                self.msg.setText(error)
                self.input.selectAll()
                self.input.setFocus()
                return
        self.value = text
        self.accept()


def prompt_text(parent, title, message, **options):
    """Returns the text entered, or None if cancelled."""
    dialog = PromptDialog(parent, title, message, **options)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return dialog.value
    return None


# ----------------------------------------------------------------------
# Round logo, header bar, page base, relationship box
# ----------------------------------------------------------------------
class LogoLabel(QWidget):
    """Round logo. Drawn by hand and clipped to a circle, so no
    rectangle can show underneath."""

    def __init__(self, size):
        super().__init__()
        self.setFixedSize(size, size)
        self._pix = None
        path = find_logo()
        if path:
            pix = QPixmap(path)
            if not pix.isNull():
                self._pix = pix

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        circle = QPainterPath()
        circle.addEllipse(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1))
        painter.setClipPath(circle)
        painter.fillRect(self.rect(), QColor("white"))

        if self._pix is not None:
            ratio = self.devicePixelRatioF()
            target = int(self.width() * ratio)
            scaled = self._pix.scaled(
                target, target, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            scaled.setDevicePixelRatio(ratio)
            x = (self.width() - scaled.width() / ratio) / 2
            y = (self.height() - scaled.height() / ratio) / 2
            painter.drawPixmap(int(x), int(y), scaled)
        else:
            painter.setPen(QColor(NAVY))
            font = painter.font()
            font.setBold(True)
            font.setPixelSize(max(12, self.width() // 4))
            painter.setFont(font)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "MCH")


class HeaderBar(QFrame):
    """Navy bar used before login: back, logo, name, portal, date and time."""
    back_clicked = pyqtSignal()

    def __init__(self, portal_name="Patient Portal"):
        super().__init__()
        self.setObjectName("header")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(14)

        self.back_btn = hand(QPushButton("←  Back"))
        self.back_btn.setObjectName("backBtn")
        self.back_btn.clicked.connect(self.back_clicked.emit)
        policy = self.back_btn.sizePolicy()
        policy.setRetainSizeWhenHidden(True)      # no jumping when hidden
        self.back_btn.setSizePolicy(policy)

        self.logo = LogoLabel(42)
        policy = self.logo.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.logo.setSizePolicy(policy)

        self.name_label = make_label(SHORT_NAME, "headerName")
        self.bar_label = make_label("|", "headerPortal")
        self.portal_label = make_label(portal_name, "headerPortal")
        self.clock_label = make_label("", "headerClock")

        layout.addWidget(self.back_btn)
        layout.addWidget(self.logo)
        layout.addWidget(self.name_label)
        layout.addWidget(self.bar_label)
        layout.addWidget(self.portal_label)
        layout.addStretch(1)
        layout.addWidget(self.clock_label)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def _tick(self):
        now = datetime.now()
        self.clock_label.setText(now.strftime("%A, %d %b %Y   %H:%M:%S"))

    def set_back_visible(self, visible):
        self.back_btn.setVisible(visible)

    def set_logo_visible(self, visible):
        self.logo.setVisible(visible)


class PageBase(QScrollArea):
    """Scrollable white page. Subclasses build into self.body."""

    def __init__(self):
        super().__init__()
        self.setObjectName("pageScroll")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        inner.setObjectName("pageInner")
        self.setWidget(inner)
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(28, 20, 28, 28)
        self.body.setSpacing(16)
        self.pid = None

    def refresh(self):
        pass

    def on_leave(self):
        """Called when the person leaves this page."""
        pass


class RelationshipField(QWidget):
    """Drop-down with an extra box that appears when 'Other' is chosen."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.combo = QComboBox()
        self.combo.addItems(RELATIONSHIPS)
        self.other = QLineEdit()
        self.other.setPlaceholderText("Type the relationship (e.g. Cousin)")
        self.other.setVisible(False)
        lay.addWidget(self.combo)
        lay.addWidget(self.other)
        self.combo.currentTextChanged.connect(self._changed)

    def _changed(self, text):
        self.other.setVisible(text == "Other")
        if text == "Other":
            if self.combo.hasFocus():
                self.other.setFocus()
        else:
            self.other.clear()

    def value(self):
        text = self.combo.currentText()
        if text == "Select...":
            return ""
        if text == "Other":
            return self.other.text().strip()
        return text

    def set_value(self, text):
        if text in RELATIONSHIPS and text not in ("Select...", "Other"):
            self.combo.setCurrentText(text)
        elif text:
            self.combo.setCurrentText("Other")
            self.other.setText(text)
        else:
            self.combo.setCurrentIndex(0)

    def reset(self):
        self.combo.setCurrentIndex(0)
        self.other.clear()


# ----------------------------------------------------------------------
# Book building blocks: input widgets
# ----------------------------------------------------------------------
class YesNo(QWidget):
    """The book's  N / Y  choice. value() is 'Y', 'N' or '' (not set)."""
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        self.no = QRadioButton("N")
        self.yes = QRadioButton("Y")
        self.group = QButtonGroup(self)
        self.group.addButton(self.no)
        self.group.addButton(self.yes)
        lay.addWidget(self.no)
        lay.addWidget(self.yes)
        lay.addStretch(1)
        self.no.toggled.connect(lambda _: self.changed.emit())
        self.yes.toggled.connect(lambda _: self.changed.emit())

    def value(self):
        if self.yes.isChecked():
            return "Y"
        if self.no.isChecked():
            return "N"
        return ""

    def set_value(self, text):
        self.group.setExclusive(False)
        self.no.setChecked(text == "N")
        self.yes.setChecked(text == "Y")
        self.group.setExclusive(True)


class OptionalDate(QDateEdit):
    """A date that can be empty. value() is 'yyyy-MM-dd' or ''.
    Click it to start at today; Delete or Backspace clears it."""
    MIN = QDate(1900, 1, 1)

    def __init__(self):
        super().__init__()
        self.setCalendarPopup(True)
        self.setDisplayFormat("dd MMM yyyy")
        self.setMinimumDate(self.MIN)
        self.setMaximumDate(QDate.currentDate().addYears(5))
        self.setSpecialValueText(" ")
        self.setDate(self.MIN)

    def value(self):
        return "" if self.date() == self.MIN else self.date().toString(
            "yyyy-MM-dd")

    def set_value(self, text):
        d = QDate.fromString(text, "yyyy-MM-dd") if text else self.MIN
        self.setDate(d if d.isValid() else self.MIN)

    def mousePressEvent(self, event):
        if self.date() == self.MIN:
            self.setDate(QDate.currentDate())
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.setDate(self.MIN)
            return
        super().keyPressEvent(event)


def make_text(placeholder=""):
    box = QLineEdit()
    if placeholder:
        box.setPlaceholderText(placeholder)
    return box


def make_combo(options):
    """Drop-down whose first entry is blank (= not recorded)."""
    combo = QComboBox()
    combo.addItem("")
    combo.addItems(list(options))
    return combo


def make_date():
    return OptionalDate()


def make_yesno():
    return YesNo()


def make_note(height=76):
    box = QTextEdit()
    box.setFixedHeight(height)
    box.setTabChangesFocus(True)
    return box


# ----------------------------------------------------------------------
# FieldSet: remembers every field of the book and notices changes
# ----------------------------------------------------------------------
def widget_value(widget):
    if isinstance(widget, (YesNo, OptionalDate)):
        return widget.value()
    if isinstance(widget, QLineEdit):
        return widget.text()
    if isinstance(widget, QTextEdit):
        return widget.toPlainText()
    if isinstance(widget, QComboBox):
        return widget.currentText()
    return ""


def set_widget_value(widget, value):
    value = "" if value is None else str(value)
    if isinstance(widget, (YesNo, OptionalDate)):
        widget.set_value(value)
    elif isinstance(widget, QLineEdit):
        widget.setText(value)
    elif isinstance(widget, QTextEdit):
        widget.setPlainText(value)
    elif isinstance(widget, QComboBox):
        index = widget.findText(value)
        widget.setCurrentIndex(index if index >= 0 else 0)


class FieldSet(QObject):
    """One per book. Every input is registered under a key.

    changed(bool)   fires on every edit; True = something differs from the
                    last load / save. Undoing a change gives False again,
                    so the Update button can go back to grey.
    """
    changed = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self.widgets = {}
        self._baseline = {}
        self._loading = False

    def register(self, key, widget):
        self.widgets[key] = widget
        if isinstance(widget, YesNo):
            widget.changed.connect(self._touched)
        elif isinstance(widget, OptionalDate):
            widget.dateChanged.connect(self._touched)
        elif isinstance(widget, (QLineEdit, QTextEdit)):
            widget.textChanged.connect(self._touched)
        elif isinstance(widget, QComboBox):
            widget.currentTextChanged.connect(self._touched)
        return widget

    def _touched(self, *args):
        if self._loading:
            return
        self.changed.emit(self.is_dirty())

    def values(self):
        return {key: widget_value(w) for key, w in self.widgets.items()}

    def load(self, data=None):
        """Fill every field from a dict (missing keys become empty)."""
        data = data or {}
        self._loading = True
        for key, widget in self.widgets.items():
            set_widget_value(widget, data.get(key, ""))
        self._loading = False
        self._baseline = self.values()
        self.changed.emit(False)

    def is_dirty(self):
        return self.values() != self._baseline

    def changed_keys(self):
        now = self.values()
        return [k for k, v in now.items() if v != self._baseline.get(k, "")]

    def mark_clean(self):
        self._baseline = self.values()
        self.changed.emit(False)

    def set_editable(self, editable):
        for widget in self.widgets.values():
            widget.setEnabled(editable)


# ----------------------------------------------------------------------
# Book building blocks: layout
# ----------------------------------------------------------------------
class BookBox(QFrame):
    """A framed section with a coloured title bar, like the book's pages."""

    def __init__(self, title, theme):
        super().__init__()
        self.setObjectName("bookBox")
        self.setProperty("theme", theme)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QLabel(title)
        header.setObjectName("bookHeader")
        header.setProperty("theme", theme)
        outer.addWidget(header)

        inner = QWidget()
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(14, 12, 14, 14)
        self.body.setSpacing(10)
        outer.addWidget(inner)
        self.theme = theme


class FieldGrid(QWidget):
    """Label + input pairs, in 1 or more columns, all registered in a
    FieldSet under the key you give."""

    def __init__(self, fieldset, columns=1, theme=THEME_MOTHER):
        super().__init__()
        self.fs = fieldset
        self.columns = max(1, columns)
        self.theme = theme
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(8)
        for c in range(self.columns):
            self.grid.setColumnStretch(c * 2 + 1, 1)
        self._n = 0

    def _start_new_row(self):
        remainder = self._n % self.columns
        if remainder:
            self._n += self.columns - remainder

    def add(self, key, label, widget, full_row=False):
        if full_row:
            self._start_new_row()
        row = self._n // self.columns
        col = (self._n % self.columns) * 2
        text = make_label(label, "bookLabel")
        text.setWordWrap(True)
        self.grid.addWidget(text, row, col)
        if full_row:
            span = self.columns * 2 - 1
            self.grid.addWidget(widget, row, col + 1, 1, span)
            self._n += self.columns
        else:
            self.grid.addWidget(widget, row, col + 1)
            self._n += 1
        self.fs.register(key, widget)
        return widget

    def add_title(self, text):
        """A sub-heading across the full width (e.g. 'Pregnancy 1')."""
        self._start_new_row()
        row = self._n // self.columns
        title = make_label(text, "bookSub")
        title.setProperty("theme", self.theme)
        self.grid.addWidget(title, row, 0, 1, self.columns * 2)
        self._n += self.columns


class RecordTable(QWidget):
    """A table made of input widgets, with a coloured header row.

    columns: list of (key, header text, factory) - factory() makes a widget.
    Keys are stored as  <prefix><row>_<key>  e.g. imm_3_batch.
    Give row_labels to print fixed row names (e.g. the vaccine doses).
    """

    def __init__(self, fieldset, prefix, columns, rows, theme,
                 row_labels=None, label_header=""):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(4)

        offset = 0
        if row_labels is not None:
            rows = len(row_labels)
            head = make_label(label_header, "tableHead")
            head.setProperty("theme", theme)
            grid.addWidget(head, 0, 0)
            offset = 1

        for c, (key, header, factory) in enumerate(columns):
            head = make_label(header, "tableHead",
                              Qt.AlignmentFlag.AlignCenter)
            head.setProperty("theme", theme)
            head.setWordWrap(True)
            grid.addWidget(head, 0, c + offset)
            grid.setColumnStretch(c + offset, 1)

        for r in range(rows):
            if row_labels is not None:
                label = make_label(row_labels[r], "rowLabel")
                label.setProperty("theme", theme)
                grid.addWidget(label, r + 1, 0)
            for c, (key, header, factory) in enumerate(columns):
                widget = factory()
                fieldset.register(f"{prefix}{r}_{key}", widget)
                grid.addWidget(widget, r + 1, c + offset)


class TipsPanel(QFrame):
    """Side panel with fixed information text from the book."""

    def __init__(self, keys, theme):
        super().__init__()
        self.setObjectName("tipsPanel")
        self.setProperty("theme", theme)
        self.setFixedWidth(290)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(6)
        for number, key in enumerate(keys):
            title, text = TIPS[key]
            if number:
                lay.addSpacing(8)
            heading = make_label(title, "tipTitle")
            heading.setProperty("theme", theme)
            heading.setWordWrap(True)
            body = make_label(text, "tipText")
            body.setWordWrap(True)
            lay.addWidget(heading)
            lay.addWidget(body)


def with_tips(content, tips):
    """Page content on the left, the tips panel on the right."""
    holder = QWidget()
    lay = QHBoxLayout(holder)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(16)
    lay.addWidget(content, 1)
    side = QVBoxLayout()
    side.addWidget(tips)
    side.addStretch(1)
    lay.addLayout(side)
    return holder


def note_label(text):
    label = make_label(text, "bookNote")
    label.setWordWrap(True)
    return label


# ----------------------------------------------------------------------
# Preview: python mchms_common.py   (checks the look, enters no data)
# ----------------------------------------------------------------------
def _preview():
    app = QApplication(sys.argv)
    setup_app(app)

    fs = FieldSet()
    page = PageBase()

    mother = BookBox("Family Identification", THEME_MOTHER)
    grid = FieldGrid(fs, columns=2, theme=THEME_MOTHER)
    grid.add("name", "Name", make_text())
    grid.add("dob", "Date of birth", make_date())
    grid.add("smoker", "Example N / Y", make_yesno())
    grid.add("status", "Marital status",
             make_combo(["Single", "Married", "Divorced", "Widowed"]))
    grid.add_title("Example sub-heading")
    grid.add("remarks", "Remarks", make_note(), full_row=True)
    mother.body.addWidget(grid)
    page.body.addWidget(with_tips(mother, TipsPanel(["m1_welcome"],
                                                    THEME_MOTHER)))

    child = BookBox("Immunization & Supplement", THEME_CHILD)
    columns = [("date", "Date Given", make_date),
               ("batch", "Batch No.", make_text),
               ("next", "Date of Next Visit", make_date)]
    child.body.addWidget(RecordTable(
        fs, "imm_", columns, 0, THEME_CHILD,
        row_labels=["BCG 1", "OPV 1", "OPV 2"], label_header="Vaccine"))
    page.body.addWidget(with_tips(child, TipsPanel(
        ["breastfeeding", "malaria"], THEME_CHILD)))
    page.body.addStretch(1)

    window = QWidget()
    window.setWindowTitle("mchms_common preview")
    window.resize(1100, 760)
    root = QVBoxLayout(window)
    root.addWidget(page, 1)

    bar = QHBoxLayout()
    update = hand(QPushButton("Update"))
    update.setObjectName("updateBtn")
    update.setEnabled(False)
    fs.changed.connect(update.setEnabled)          # grey -> blue on a change
    fs.load({})
    update.clicked.connect(
        lambda: (info_box(window, "Saved") if ask_save_changes(window)
                 else None) or fs.mark_clean())
    test_ok = hand(QPushButton("Test success pop-up"))
    test_ok.setObjectName("smallBtn")
    test_ok.clicked.connect(lambda: info_box(window, "Request Sent"))
    test_err = hand(QPushButton("Test error pop-up"))
    test_err.setObjectName("smallBtn")
    test_err.clicked.connect(lambda: error_box(window, "Wrong Password"))
    test_code = hand(QPushButton("Test code box"))
    test_code.setObjectName("smallBtn")
    test_code.clicked.connect(lambda: prompt_text(
        window, "Edit code", "Enter the 4-digit edit code.",
        max_len=4, digits_only=True,
        check=lambda t: "Wrong code" if t != "1234" else ""))
    for button in (update, test_ok, test_err, test_code):
        bar.addWidget(button)
    bar.addStretch(1)
    root.addLayout(bar)

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    _preview()