"""
MCHMS - Maternal and Child Health Management System
PATIENT PROGRAM: mchms_patient.py

PART 1 of 3: screens before login, the portal shell (sidebar + top bar),
             Dashboard, Profile, Appointments, Reminders, Emergency
PART 2 of 3: My Book - password gate, edit code, Update button,
             Pages 1 to 9 (M)
PART 3 of 3: My Book - Pages 10 to 16 (C), main window and main()

Paste Part 1, then Part 2, then Part 3 into ONE file, in order.
Needs mchms_common.py and mchms_storage.py in the same folder.

Run:   python mchms_patient.py
"""

import sys
from datetime import datetime

from PyQt6.QtCore import Qt, QTimer, QDate, QTime, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QLineEdit, QStackedWidget, QFrame, QComboBox,
    QDateEdit, QTimeEdit, QScrollArea, QFormLayout, QSizePolicy, QCheckBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QButtonGroup, QDialog, QTabWidget, QTextEdit, QSpinBox,
)

from mchms_common import (
    SYSTEM_NAME, SHORT_NAME, THEME_MOTHER, THEME_CHILD,
    make_label, make_divider, make_card, hand, clear_layout, show_message,
    set_combo, pretty_date, short_date, age_text,
    info_box, error_box, confirm_box, ask_save_changes, prompt_text,
    setup_app, LogoLabel, HeaderBar, PageBase, RelationshipField,
    OptionalDate, YesNo, FieldSet, BookBox, FieldGrid, RecordTable,
    TipsPanel, with_tips, note_label,
    make_text, make_combo, make_date, make_yesno, make_note,
)
from mchms_common import PillButton as QPushButton, set_nav_icon   # modern buttons + icons
from mchms_common import (                      # pill fields, modern dropdowns, themed calendar
    ModernComboBox as QComboBox, ModernDateEdit as QDateEdit,
    ModernTimeEdit as QTimeEdit, ModernSpinBox as QSpinBox,
    tc,
)
from mchms_storage import db, StorageError

EDU_LEVELS = ["Select...", "None", "Primary", "JSS", "SSS", "Tertiary"]


def when_text(value):
    """'2026-12-03 10:00:00' -> 'Thu 03 Dec 2026 at 10:00'."""
    if not value:
        return "Not scheduled yet"
    return f"{pretty_date(value[:10])} at {value[11:16]}"


# ----------------------------------------------------------------------
# SCREEN 1: Welcome (unchanged)
# ----------------------------------------------------------------------
class WelcomeScreen(QWidget):
    get_started = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("screen")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.addStretch(2)

        layout.addWidget(LogoLabel(150), alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(18)

        layout.addWidget(make_label("Welcome to", "welcomeSmall",
                                    Qt.AlignmentFlag.AlignCenter))
        title = make_label("Maternal and Child Health\nManagement System",
                           "bigTitle", Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        layout.addSpacing(10)
        layout.addWidget(make_label(
            "Your health is our priority. Book appointments, view your health book\n"
            "and receive quality care with ease.",
            "hint", Qt.AlignmentFlag.AlignCenter))
        layout.addSpacing(40)

        button = hand(QPushButton("Get Started"))
        button.setObjectName("greenBtn")
        button.clicked.connect(self.get_started.emit)
        layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignCenter)

        layout.addStretch(3)


# ----------------------------------------------------------------------
# SCREEN 2: Sign Up (top) and Log In (below)
# ----------------------------------------------------------------------
class AuthChoiceScreen(QWidget):
    login_clicked = pyqtSignal()
    signup_clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("screen")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.addStretch(2)

        layout.addWidget(make_label("Patient Portal", "bigTitle",
                                    Qt.AlignmentFlag.AlignCenter))
        layout.addWidget(make_label("Choose an option to continue", "hint",
                                    Qt.AlignmentFlag.AlignCenter))
        layout.addSpacing(30)

        for text, signal in (("Sign Up", self.signup_clicked),
                             ("Log In", self.login_clicked)):
            box = hand(QPushButton(text))
            box.setObjectName("choiceBtn")
            box.setFixedSize(300, 64)
            box.clicked.connect(signal.emit)
            layout.addWidget(box, alignment=Qt.AlignmentFlag.AlignCenter)
            if text == "Sign Up":
                layout.addSpacing(18)

        layout.addStretch(3)


# ----------------------------------------------------------------------
# SCREEN 3: Patient login
# ----------------------------------------------------------------------
class PatientLoginScreen(QWidget):
    login_success = pyqtSignal(str)       # patient ID (MCH-000001)
    signup_link_clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("screen")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 20, 40, 20)
        outer.addStretch(1)

        column = QWidget()
        column.setObjectName("screen")
        column.setFixedWidth(640)
        col = QVBoxLayout(column)
        col.setSpacing(6)

        col.addWidget(make_label(SHORT_NAME, "bigTitle",
                                 Qt.AlignmentFlag.AlignCenter))
        col.addWidget(make_label(SYSTEM_NAME, "subTitle",
                                 Qt.AlignmentFlag.AlignCenter))
        col.addWidget(make_label("Patient Login", "hint",
                                 Qt.AlignmentFlag.AlignCenter))
        col.addSpacing(14)
        col.addWidget(make_divider())
        col.addSpacing(20)

        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(22)
        grid.setColumnStretch(1, 1)

        self.id_input = QLineEdit()
        self.id_input.setPlaceholderText("MCH-000001")
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("Password")

        grid.addWidget(make_label("Patient ID:", "fieldLabel"), 0, 0)
        grid.addWidget(self.id_input, 0, 1)
        grid.addWidget(make_label("Password:", "fieldLabel"), 1, 0)
        grid.addWidget(self.password_input, 1, 1)
        col.addLayout(grid)

        self.message = make_label("", "errorLabel", Qt.AlignmentFlag.AlignCenter)
        col.addSpacing(6)
        col.addWidget(self.message)
        col.addSpacing(10)

        login_btn = hand(QPushButton("Login"))
        login_btn.setObjectName("primaryBtn")
        login_btn.clicked.connect(self._try_login)
        col.addWidget(login_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        link_row = QHBoxLayout()
        link_row.addStretch(1)
        link_row.addWidget(make_label("Don't have an account?", "hint"))
        signup_link = hand(QPushButton("Sign up"))
        signup_link.setObjectName("linkBtn")
        signup_link.clicked.connect(self.signup_link_clicked.emit)
        link_row.addWidget(signup_link)
        link_row.addStretch(1)
        col.addSpacing(8)
        col.addLayout(link_row)

        outer.addWidget(column, alignment=Qt.AlignmentFlag.AlignCenter)
        outer.addStretch(2)

        self.id_input.returnPressed.connect(self.password_input.setFocus)
        self.password_input.returnPressed.connect(self._try_login)

    def prefill(self, patient_id):
        self.id_input.setText(patient_id)
        self.password_input.setFocus()

    def on_show(self):
        self.password_input.clear()
        self.message.clear()

    def _try_login(self):
        username = self.id_input.text().strip().upper()
        password = self.password_input.text()
        if not username or not password:
            self.message.setText("Enter your Patient ID and password.")
            return
        try:
            db.login_patient(username, password)
        except StorageError as err:
            error_box(self.window(), str(err), "Login failed")
            self.password_input.clear()
            return
        self.message.clear()
        self.login_success.emit(username)


# ----------------------------------------------------------------------
# SCREEN 4: Patient sign up (the account is approved straight away)
# ----------------------------------------------------------------------
class PatientSignUpScreen(QWidget):
    registered = pyqtSignal(str)          # new patient ID
    login_link_clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("screen")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        root.addWidget(scroll)

        inner = QWidget()
        inner.setObjectName("scrollInner")
        scroll.setWidget(inner)
        inner_layout = QHBoxLayout(inner)
        inner_layout.setContentsMargins(20, 20, 20, 30)

        column = QWidget()
        column.setObjectName("scrollInner")
        column.setMaximumWidth(680)
        column.setSizePolicy(QSizePolicy.Policy.Expanding,
                             QSizePolicy.Policy.Preferred)
        col = QVBoxLayout(column)
        col.setSpacing(4)

        inner_layout.addStretch(1)
        inner_layout.addWidget(column, 10)
        inner_layout.addStretch(1)

        col.addWidget(make_label("Create your account", "bigTitle",
                                 Qt.AlignmentFlag.AlignCenter))
        col.addWidget(make_label(SYSTEM_NAME, "subTitle",
                                 Qt.AlignmentFlag.AlignCenter))
        col.addSpacing(8)
        col.addWidget(make_divider())

        # --- Personal information ---------------------------------
        col.addWidget(make_label("Personal information", "sectionTitle"))
        form = self._new_form()
        col.addLayout(form)

        self.first_name = QLineEdit()
        self.last_name = QLineEdit()
        self.dob = QDateEdit()
        self.dob.setCalendarPopup(True)
        self.dob.setDisplayFormat("dd MMM yyyy")
        self.dob.setMinimumDate(QDate(1900, 1, 1))
        self.dob.setMaximumDate(QDate.currentDate())
        self.dob.setDate(QDate(2000, 1, 1))
        self.gender = QComboBox()
        self.gender.addItems(["Female", "Male"])
        self.marital = QComboBox()
        self.marital.addItems(["Single", "Married", "Divorced", "Widowed"])
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("+23279000000")
        self.email = QLineEdit()
        self.email.setPlaceholderText("Optional")
        self.address = QLineEdit()
        self.address.setPlaceholderText("Where you live")

        form.addRow(make_label("First name *", "fieldLabel"), self.first_name)
        form.addRow(make_label("Last name *", "fieldLabel"), self.last_name)
        form.addRow(make_label("Date of birth *", "fieldLabel"), self.dob)
        form.addRow(make_label("Gender *", "fieldLabel"), self.gender)
        form.addRow(make_label("Marital status", "fieldLabel"), self.marital)
        form.addRow(make_label("Phone number *", "fieldLabel"), self.phone)
        form.addRow(make_label("Email", "fieldLabel"), self.email)
        form.addRow(make_label("Address *", "fieldLabel"), self.address)

        # --- About you (patient table) ----------------------------
        col.addWidget(make_label("About you", "sectionTitle"))
        form_a = self._new_form()
        col.addLayout(form_a)

        self.facility = QComboBox()
        self.facility.addItem("Select...", None)
        for row in db.list_facilities():
            self.facility.addItem(row["facility_name"], row["facility_id"])
        self.religion = QLineEdit()
        self.education = QComboBox()
        self.education.addItems(EDU_LEVELS)
        self.occupation = QLineEdit()
        self.children_declared = QSpinBox()
        self.children_declared.setRange(0, 30)
        self.pregnant = QComboBox()
        self.pregnant.addItems(["No", "Yes", "Not sure"])

        form_a.addRow(make_label("Health facility *", "fieldLabel"),
                      self.facility)
        form_a.addRow(make_label("Religion", "fieldLabel"), self.religion)
        form_a.addRow(make_label("Education status", "fieldLabel"),
                      self.education)
        form_a.addRow(make_label("Occupation", "fieldLabel"), self.occupation)
        form_a.addRow(make_label("Children you already have", "fieldLabel"),
                      self.children_declared)
        form_a.addRow(make_label("Are you pregnant now?", "fieldLabel"),
                      self.pregnant)

        # --- Contact person ---------------------------------------
        col.addWidget(make_label("Contact person (next of kin)", "sectionTitle"))
        form2 = self._new_form()
        col.addLayout(form2)

        self.cp_name = QLineEdit()
        self.cp_relationship = RelationshipField()
        self.cp_dob = OptionalDate()
        self.cp_phone = QLineEdit()
        self.cp_phone.setPlaceholderText("+23278000000")
        self.cp_occupation = QLineEdit()
        self.cp_education = QComboBox()
        self.cp_education.addItems(EDU_LEVELS)
        self.cp_address = QLineEdit()

        form2.addRow(make_label("Contact name *", "fieldLabel"), self.cp_name)
        form2.addRow(make_label("Relationship *", "fieldLabel"),
                     self.cp_relationship)
        form2.addRow(make_label("Date of birth", "fieldLabel"), self.cp_dob)
        form2.addRow(make_label("Phone number *", "fieldLabel"), self.cp_phone)
        form2.addRow(make_label("Occupation", "fieldLabel"),
                     self.cp_occupation)
        form2.addRow(make_label("Education status", "fieldLabel"),
                     self.cp_education)
        form2.addRow(make_label("Address *", "fieldLabel"), self.cp_address)

        # --- Password ---------------------------------------------
        col.addWidget(make_label("Password", "sectionTitle"))
        form3 = self._new_form()
        col.addLayout(form3)

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.EchoMode.Password)
        form3.addRow(make_label("Password *", "fieldLabel"), self.password)
        form3.addRow(make_label("Confirm *", "fieldLabel"), self.confirm)

        self.message = make_label("", "errorLabel", Qt.AlignmentFlag.AlignCenter)
        col.addSpacing(8)
        col.addWidget(self.message)

        create_btn = hand(QPushButton("Create Account"))
        create_btn.setObjectName("primaryBtn")
        create_btn.clicked.connect(self._create_account)
        col.addWidget(create_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        link_row = QHBoxLayout()
        link_row.addStretch(1)
        link_row.addWidget(make_label("Already have an account?", "hint"))
        login_link = hand(QPushButton("Log in"))
        login_link.setObjectName("linkBtn")
        login_link.clicked.connect(self.login_link_clicked.emit)
        link_row.addWidget(login_link)
        link_row.addStretch(1)
        col.addSpacing(6)
        col.addLayout(link_row)
        col.addStretch(1)

    @staticmethod
    def _new_form():
        form = QFormLayout()
        form.setHorizontalSpacing(20)
        form.setVerticalSpacing(12)
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        return form

    def on_show(self):
        self.message.clear()

    def _clear_form(self):
        for box in (self.first_name, self.last_name, self.phone, self.email,
                    self.address, self.religion, self.occupation,
                    self.cp_name, self.cp_phone, self.cp_occupation,
                    self.cp_address, self.password, self.confirm):
            box.clear()
        self.dob.setDate(QDate(2000, 1, 1))
        self.cp_dob.set_value("")
        for combo in (self.gender, self.marital, self.facility,
                      self.education, self.cp_education, self.pregnant):
            combo.setCurrentIndex(0)
        self.children_declared.setValue(0)
        self.cp_relationship.reset()
        self.message.clear()

    def _create_account(self):
        required = [
            (self.first_name, "first name"),
            (self.last_name, "last name"),
            (self.phone, "phone number"),
            (self.address, "address"),
            (self.cp_name, "contact person name"),
            (self.cp_phone, "contact person phone"),
            (self.cp_address, "contact person address"),
        ]
        for box, label in required:
            if not box.text().strip():
                self.message.setText(f"Please enter your {label}.")
                box.setFocus()
                return
        if self.facility.currentData() is None:
            self.message.setText("Please choose your health facility.")
            return

        relationship = self.cp_relationship.value()
        if not relationship:
            if self.cp_relationship.combo.currentText() == "Other":
                self.message.setText("Please type the relationship.")
                self.cp_relationship.other.setFocus()
            else:
                self.message.setText("Please choose the relationship.")
            return
        if self.password.text() != self.confirm.text():
            self.message.setText("Passwords do not match.")
            return

        def pick(combo):
            return "" if combo.currentIndex() == 0 and combo.itemText(0) \
                == "Select..." else combo.currentText()

        contact = {
            "full_name": self.cp_name.text().strip(),
            "relationship": relationship,
            "date_of_birth": self.cp_dob.value() or None,
            "phone_number": self.cp_phone.text().strip(),
            "occupation": self.cp_occupation.text().strip(),
            "educational_status": pick(self.cp_education),
            "address": self.cp_address.text().strip(),
        }
        try:
            result = db.register_patient(
                first_name=self.first_name.text(),
                last_name=self.last_name.text(),
                date_of_birth=self.dob.date().toString("yyyy-MM-dd"),
                gender=self.gender.currentText(),
                marital_status=self.marital.currentText(),
                address=self.address.text(),
                phone_number=self.phone.text(),
                email=self.email.text(),
                password=self.password.text(),
                contact=contact,
                facility_id=self.facility.currentData(),
                religion=self.religion.text().strip(),
                educational_status=pick(self.education),
                occupation=self.occupation.text().strip(),
                children_declared=self.children_declared.value(),
                pregnancy_answer=self.pregnant.currentText(),
            )
        except StorageError as err:
            error_box(self.window(), str(err))
            return
        self._clear_form()
        self.registered.emit(result["username"])


# ----------------------------------------------------------------------
# Dashboard
# ----------------------------------------------------------------------
class DashboardPage(PageBase):
    navigate = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.hello = make_label("", "pageHello")
        self.today = make_label("", "hint")
        self.body.addWidget(self.hello)
        self.body.addWidget(self.today)

        stats = QHBoxLayout()
        stats.setSpacing(16)
        self.stat_reminders = self._stat_card(stats, "Unread reminders")
        self.stat_children = self._stat_card(stats, "Children registered")
        self.stat_appointments = self._stat_card(stats, "Upcoming appointments")
        self.body.addLayout(stats)

        card = make_card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(make_label("Upcoming reminders", "cardTitle"))
        self.upcoming_layout = QVBoxLayout()
        self.upcoming_layout.setSpacing(6)
        lay.addLayout(self.upcoming_layout)
        self.body.addWidget(card)

        card2 = make_card()
        lay2 = QVBoxLayout(card2)
        lay2.setContentsMargins(20, 16, 20, 16)
        lay2.addWidget(make_label("Quick actions", "cardTitle"))
        row = QHBoxLayout()
        for text, key in (("Request appointment", "appointments"),
                          ("Add a reminder", "reminders"),
                          ("Open my book", "book"),
                          ("Update my profile", "profile")):
            btn = hand(QPushButton(text))
            btn.setObjectName("smallBtn")
            btn.clicked.connect(lambda _, k=key: self.navigate.emit(k))
            row.addWidget(btn)
        row.addStretch(1)
        lay2.addLayout(row)
        lay2.addWidget(make_label(
            "In an emergency, use the Emergency page in the menu.", "hint"))
        self.body.addWidget(card2)
        self.body.addStretch(1)

    def _stat_card(self, parent_layout, caption):
        card = make_card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 16)
        value = make_label("0", "statValue")
        lay.addWidget(value)
        lay.addWidget(make_label(caption, "statLabel"))
        parent_layout.addWidget(card)
        return value

    def refresh(self):
        if self.pid is None:
            return
        info = db.get_patient(self.pid)
        self.hello.setText(f"Hello, {info['user']['first_name']}")
        self.today.setText(QDate.currentDate().toString("dddd, dd MMMM yyyy"))

        unread = [r for r in db.list_reminders(self.pid) if not r["is_read"]]
        self.stat_reminders.setText(str(len(unread)))
        self.stat_children.setText(str(len(db.list_children(self.pid))))
        upcoming = [a for a in db.list_appointments(self.pid)
                    if a["tab"] == "Upcoming"]
        self.stat_appointments.setText(str(len(upcoming)))

        clear_layout(self.upcoming_layout)
        if not unread:
            self.upcoming_layout.addWidget(
                make_label("No unread reminders.", "hint"))
        for rem in unread[:4]:
            self.upcoming_layout.addWidget(make_label(
                f"{rem['title']}   -   {pretty_date(rem['date'])} "
                f"at {rem['time']}"))


# ----------------------------------------------------------------------
# Profile
# ----------------------------------------------------------------------
REQ_LABELS = {
    "name": "Name", "date_of_birth": "Date of birth", "gender": "Gender",
    "marital_status": "Marital status", "contact_person": "Contact person",
}
# key, label, kind of change box, options
REQUEST_ROWS = [
    ("name", "Name", "name", None),
    ("date_of_birth", "Date of birth", "date", None),
    ("gender", "Gender", "combo", ["Female", "Male"]),
    ("marital_status", "Marital status", "combo",
     ["Single", "Married", "Divorced", "Widowed"]),
]
DIRECT_ROWS = [("phone", "Phone number"), ("email", "Email"),
               ("address", "Address")]


class ChangeRequestDialog(QDialog):
    """Asks for the new value and a reason. The admin approves it."""

    def __init__(self, parent, label, kind, current_text, options=None):
        super().__init__(parent)
        self.setWindowTitle("Request Change")
        self.setModal(True)
        self.setMinimumWidth(470)
        self.kind = kind
        self.result_value = ""
        self.result_reason = ""

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(10)
        lay.addWidget(make_label(label, "cardTitle"))
        note = make_label(
            "This change must be approved by the admin before it applies.",
            "hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addWidget(make_label(f"Current value:  {current_text or 'Not set'}"))

        lay.addWidget(make_label("New value *", "fieldLabel"))
        if kind == "text":
            self.input = QLineEdit()
            lay.addWidget(self.input)
        elif kind == "name":
            self.first = QLineEdit()
            self.first.setPlaceholderText("First name")
            self.last = QLineEdit()
            self.last.setPlaceholderText("Last name")
            lay.addWidget(self.first)
            lay.addWidget(self.last)
        elif kind == "date":
            self.input = QDateEdit()
            self.input.setCalendarPopup(True)
            self.input.setDisplayFormat("dd MMM yyyy")
            self.input.setMinimumDate(QDate(1900, 1, 1))
            self.input.setMaximumDate(QDate.currentDate())
            self.input.setDate(QDate(2000, 1, 1))
            lay.addWidget(self.input)
        elif kind == "combo":
            self.input = QComboBox()
            self.input.addItems(options)
            lay.addWidget(self.input)
        else:                                   # contact person
            self.cp_name = QLineEdit()
            self.cp_name.setPlaceholderText("Contact person's full name")
            self.cp_rel = RelationshipField()
            lay.addWidget(self.cp_name)
            lay.addWidget(self.cp_rel)

        lay.addWidget(make_label("Reason *", "fieldLabel"))
        self.reason = QLineEdit()
        lay.addWidget(self.reason)

        self.msg = make_label("", "errorLabel")
        lay.addWidget(self.msg)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = hand(QPushButton("Cancel"))
        cancel.setObjectName("smallBtn")
        cancel.clicked.connect(self.reject)
        send = hand(QPushButton("Send request"))
        send.setObjectName("primaryBtn")
        send.clicked.connect(self._send)
        row.addWidget(cancel)
        row.addWidget(send)
        lay.addLayout(row)

    def _send(self):
        if self.kind == "text":
            value = self.input.text().strip()
        elif self.kind == "name":
            first = self.first.text().strip()
            last = self.last.text().strip()
            value = f"{first} {last}" if first and last else ""
        elif self.kind == "date":
            value = self.input.date().toString("yyyy-MM-dd")
        elif self.kind == "combo":
            value = self.input.currentText()
        else:
            name = self.cp_name.text().strip()
            rel = self.cp_rel.value()
            value = f"{name} ({rel})" if name and rel else ""

        if not value:
            self.msg.setText("Please fill in the new value.")
            return
        if not self.reason.text().strip():
            self.msg.setText("Please give a reason for the change.")
            return
        self.result_value = value
        self.result_reason = self.reason.text().strip()
        self.accept()


class ChildDetailsDialog(QDialog):
    """Read-only details of one child."""

    def __init__(self, parent, child):
        super().__init__(parent)
        self.setWindowTitle("Child Details")
        self.setMinimumWidth(430)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(8)
        lay.addWidget(make_label(child["child_name"], "cardTitle"))
        d = QDate.fromString(child["date_of_birth"], "yyyy-MM-dd")
        lines = [("Registration number", child["registration_number"]),
                 ("Date of birth", d.toString("dd MMM yyyy")),
                 ("Age", age_text(d)), ("Sex", child["sex"]),
                 ("Place of birth", child.get("place_of_birth") or "")]
        for caption, value in lines:
            lay.addWidget(make_label(f"{caption}:  {value or 'Not recorded'}"))
        note = make_label(
            "This page is read-only. The full record of this child is in "
            "My Book.", "hint")
        note.setWordWrap(True)
        lay.addSpacing(6)
        lay.addWidget(note)
        close = hand(QPushButton("Close"))
        close.setObjectName("primaryBtn")
        close.clicked.connect(self.accept)
        lay.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)


class ProfilePage(PageBase):
    profile_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.edits = {}
        self.req_buttons = {}
        self.editing = False
        self.children = []

        # ===== Personal information ================================
        card = make_card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(make_label("Personal information", "cardTitle"))
        note = make_label(
            "You can edit your phone number, email and address yourself. "
            "Everything else needs a change request, which the admin "
            "approves.", "hint")
        note.setWordWrap(True)
        lay.addWidget(note)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)
        row = 0

        self.id_edit = QLineEdit()
        self.id_edit.setEnabled(False)
        self.age_edit = QLineEdit()
        self.age_edit.setEnabled(False)
        grid.addWidget(make_label("Patient ID", "fieldLabel"), row, 0)
        grid.addWidget(self.id_edit, row, 1)
        grid.addWidget(make_label("Cannot be changed", "hint"), row, 2)
        row += 1
        grid.addWidget(make_label("Age", "fieldLabel"), row, 0)
        grid.addWidget(self.age_edit, row, 1)
        grid.addWidget(make_label("Worked out from date of birth", "hint"),
                       row, 2)
        row += 1

        for key, label, kind, options in REQUEST_ROWS:
            row = self._request_row(grid, row, key, label, kind, options)
        for key, label in DIRECT_ROWS:
            grid.addWidget(make_label(label, "fieldLabel"), row, 0)
            edit = QLineEdit()
            edit.setEnabled(False)
            self.edits[key] = edit
            grid.addWidget(edit, row, 1)
            grid.addWidget(make_label("You can edit this", "hint"), row, 2)
            row += 1
        lay.addLayout(grid)

        lay.addWidget(make_label("Contact person (next of kin)",
                                 "sectionTitle"))
        grid2 = QGridLayout()
        grid2.setHorizontalSpacing(14)
        grid2.setVerticalSpacing(10)
        grid2.setColumnStretch(1, 1)
        r2 = self._request_row(grid2, 0, "contact_person", "Contact person",
                               "contact", None)
        for key, label in (("cp_phone", "Phone number"),
                           ("cp_occupation", "Occupation"),
                           ("cp_education", "Education status"),
                           ("cp_address", "Address")):
            grid2.addWidget(make_label(label, "fieldLabel"), r2, 0)
            edit = QLineEdit()
            edit.setEnabled(False)
            self.edits[key] = edit
            grid2.addWidget(edit, r2, 1)
            r2 += 1
        grid2.addWidget(make_label(
            "To change any contact person detail, use Request change on "
            "the first line.", "hint"), r2, 0, 1, 3)
        lay.addLayout(grid2)

        buttons = QHBoxLayout()
        self.edit_btn = hand(QPushButton("Edit phone, email, address"))
        self.edit_btn.setObjectName("smallBtn")
        self.edit_btn.clicked.connect(lambda: self.set_editing(True))
        self.save_btn = hand(QPushButton("Save changes"))
        self.save_btn.setObjectName("primaryBtn")
        self.save_btn.clicked.connect(self._save)
        self.cancel_btn = hand(QPushButton("Cancel"))
        self.cancel_btn.setObjectName("smallBtn")
        self.cancel_btn.clicked.connect(self._load)
        buttons.addWidget(self.edit_btn)
        buttons.addWidget(self.save_btn)
        buttons.addWidget(self.cancel_btn)
        buttons.addStretch(1)
        lay.addLayout(buttons)
        self.body.addWidget(card)

        # ===== Change requests =====================================
        card_r = make_card()
        lay_r = QVBoxLayout(card_r)
        lay_r.setContentsMargins(20, 16, 20, 16)
        lay_r.addWidget(make_label("My change requests", "cardTitle"))
        self.req_empty = make_label("No change requests sent.", "hint")
        lay_r.addWidget(self.req_empty)
        self.req_table = QTableWidget(0, 4)
        self.req_table.setHorizontalHeaderLabels(
            ["Field", "Requested value", "Status", "Sent"])
        self.req_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.req_table.verticalHeader().setVisible(False)
        self.req_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.req_table.setMinimumHeight(150)
        lay_r.addWidget(self.req_table)
        self.body.addWidget(card_r)

        # ===== Children (read-only) ================================
        card2 = make_card()
        lay2 = QVBoxLayout(card2)
        lay2.setContentsMargins(20, 16, 20, 16)
        lay2.addWidget(make_label("My children", "cardTitle"))
        note2 = make_label(
            "Children are registered by your health giver after delivery. "
            "You can view them here but not add or remove them.", "hint")
        note2.setWordWrap(True)
        lay2.addWidget(note2)
        self.child_empty = make_label("No children registered yet.", "hint")
        lay2.addWidget(self.child_empty)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Name", "Date of birth", "Age", "Sex"])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(150)
        self.table.cellDoubleClicked.connect(lambda r, c: self._view_child())
        lay2.addWidget(self.table)
        view_child = hand(QPushButton("View child details"))
        view_child.setObjectName("smallBtn")
        view_child.clicked.connect(self._view_child)
        lay2.addWidget(view_child, alignment=Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(card2)

        # ===== Change password =====================================
        card3 = make_card()
        lay3 = QVBoxLayout(card3)
        lay3.setContentsMargins(20, 16, 20, 16)
        lay3.addWidget(make_label("Change password", "cardTitle"))
        form3 = QFormLayout()
        form3.setHorizontalSpacing(20)
        form3.setVerticalSpacing(12)
        form3.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form3.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.old_pw = QLineEdit()
        self.new_pw = QLineEdit()
        self.confirm_pw = QLineEdit()
        for box in (self.old_pw, self.new_pw, self.confirm_pw):
            box.setEchoMode(QLineEdit.EchoMode.Password)
        form3.addRow(make_label("Current password", "fieldLabel"), self.old_pw)
        form3.addRow(make_label("New password", "fieldLabel"), self.new_pw)
        form3.addRow(make_label("Confirm new", "fieldLabel"), self.confirm_pw)
        lay3.addLayout(form3)
        pw_btn = hand(QPushButton("Change password"))
        pw_btn.setObjectName("primaryBtn")
        pw_btn.clicked.connect(self._change_password)
        lay3.addWidget(pw_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(card3)
        self.body.addStretch(1)

    # -- building -------------------------------------------------------------
    def _request_row(self, grid, row, key, label, kind, options):
        grid.addWidget(make_label(label, "fieldLabel"), row, 0)
        edit = QLineEdit()
        edit.setEnabled(False)
        self.edits[key] = edit
        grid.addWidget(edit, row, 1)
        btn = hand(QPushButton("Request change"))
        btn.setObjectName("smallBtn")
        btn.clicked.connect(
            lambda _, k=key, l=label, kd=kind, o=options:
            self._request(k, l, kd, o))
        self.req_buttons[key] = btn
        grid.addWidget(btn, row, 2)
        return row + 1

    # -- loading ----------------------------------------------------------------
    def refresh(self):
        if self.pid is not None:
            self._load()

    def on_data_changed(self):
        if not self.editing:           # never wipe what she is typing
            self.refresh()

    def _load(self):
        info = db.get_patient(self.pid)
        u, c = info["user"], info["contact"]
        self.id_edit.setText(self.pid)
        d = QDate.fromString(u["date_of_birth"], "yyyy-MM-dd")
        self.age_edit.setText(age_text(d))
        self.edits["name"].setText(f"{u['first_name']} {u['last_name']}")
        self.edits["date_of_birth"].setText(short_date(u["date_of_birth"]))
        self.edits["gender"].setText(u["gender"])
        self.edits["marital_status"].setText(u.get("marital_status") or "Not set")
        self.edits["phone"].setText(u.get("phone_number") or "")
        self.edits["email"].setText(u.get("email") or "")
        self.edits["address"].setText(u.get("address") or "")
        self.edits["contact_person"].setText(
            f"{c['full_name']} ({c['relationship']})")
        self.edits["cp_phone"].setText(c.get("phone_number") or "")
        self.edits["cp_occupation"].setText(c.get("occupation") or "")
        self.edits["cp_education"].setText(c.get("educational_status") or "")
        self.edits["cp_address"].setText(c.get("address") or "")

        requests = db.list_profile_requests(self.pid)
        waiting = {r["field_name"] for r in requests
                   if r["request_status"] == "Pending"}
        for key, btn in self.req_buttons.items():
            pending = key in waiting
            btn.setText("Pending approval" if pending else "Request change")
            btn.setEnabled(not pending)
        self._fill_requests(requests)

        self.children = db.list_children(self.pid)
        self._fill_children()
        self.set_editing(False)

    def set_editing(self, editing):
        self.editing = editing
        for key, _ in DIRECT_ROWS:
            self.edits[key].setEnabled(editing)
        self.edit_btn.setVisible(not editing)
        self.save_btn.setVisible(editing)
        self.cancel_btn.setVisible(editing)

    def _save(self):
        try:
            db.update_direct_fields(
                self.pid, self.edits["phone"].text(),
                self.edits["email"].text(), self.edits["address"].text())
        except StorageError as err:
            error_box(self.window(), str(err))
            return
        info_box(self.window(), "Profile Updated")
        self._load()
        self.profile_changed.emit()

    # -- change requests -------------------------------------------------------
    def _request(self, key, label, kind, options):
        current = self.edits[key].text()
        dialog = ChangeRequestDialog(self.window(), label, kind, current,
                                     options)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            db.request_profile_change(self.pid, key, dialog.result_value,
                                      dialog.result_reason)
        except StorageError as err:
            error_box(self.window(), str(err))
            return
        info_box(self.window(),
                 "Request Sent\n\nYour request was sent to the admin.")
        self._load()
        self.profile_changed.emit()

    def _fill_requests(self, requests):
        self.req_empty.setVisible(not requests)
        self.req_table.setVisible(bool(requests))
        self.req_table.setRowCount(0)
        for req in requests:
            row = self.req_table.rowCount()
            self.req_table.insertRow(row)
            value = req["new_value"]
            if req["field_name"] == "date_of_birth":
                value = short_date(value)
            values = [REQ_LABELS.get(req["field_name"], req["field_name"]),
                      value, req["request_status"], req["created_at"][:16]]
            for col, text in enumerate(values):
                self.req_table.setItem(row, col, QTableWidgetItem(text))

    # -- children (read-only) --------------------------------------------------
    def _fill_children(self):
        self.child_empty.setVisible(not self.children)
        self.table.setVisible(bool(self.children))
        self.table.setRowCount(0)
        for child in self.children:
            d = QDate.fromString(child["date_of_birth"], "yyyy-MM-dd")
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [child["child_name"], d.toString("dd MMM yyyy"),
                      age_text(d), child["sex"]]
            for col, text in enumerate(values):
                self.table.setItem(row, col, QTableWidgetItem(text))

    def _view_child(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.children):
            error_box(self.window(), "Select a child in the table first.")
            return
        ChildDetailsDialog(self.window(), self.children[row]).exec()

    # -- password ------------------------------------------------------------------
    def _change_password(self):
        if self.new_pw.text() != self.confirm_pw.text():
            error_box(self.window(), "New passwords do not match.")
            return
        try:
            db.change_password(self.pid, self.old_pw.text(),
                               self.new_pw.text())
        except StorageError as err:
            error_box(self.window(), str(err))
            return
        for box in (self.old_pw, self.new_pw, self.confirm_pw):
            box.clear()
        info_box(self.window(), "Password Changed Successfully")


# ----------------------------------------------------------------------
# Appointments: Upcoming, Past, Request appointment
# ----------------------------------------------------------------------
STATUS_STYLE = {
    "Completed": "statusDone",
    "Late": "statusOverdue", "Missed": "statusOverdue",
    "Cancelled": "statusOverdue", "Declined": "statusOverdue",
    "Referred": "statusNow", "Rescheduled": "statusNow",
}


class AppointmentsPage(PageBase):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._form_key = None

        self.tabs = QTabWidget()
        self.up_layout = QVBoxLayout()
        self.past_layout = QVBoxLayout()
        for layout, title in ((self.up_layout, "Upcoming"),
                              (self.past_layout, "Past")):
            page = QWidget()
            page.setObjectName("pageInner")
            layout.setSpacing(10)
            outer = QVBoxLayout(page)
            outer.setContentsMargins(0, 12, 0, 0)
            outer.addLayout(layout)
            outer.addStretch(1)
            self.tabs.addTab(page, title)

        # --- Request appointment tab -------------------------------
        form_page = QWidget()
        form_page.setObjectName("pageInner")
        fp = QVBoxLayout(form_page)
        fp.setContentsMargins(0, 12, 0, 0)
        card = make_card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(make_label("Request an appointment", "cardTitle"))
        note = make_label(
            "The receptionist chooses the date, time and care giver, and "
            "your request then appears under Upcoming.", "hint")
        note.setWordWrap(True)
        lay.addWidget(note)

        form = QFormLayout()
        form.setHorizontalSpacing(20)
        form.setVerticalSpacing(12)
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.for_combo = QComboBox()
        self.type_combo = QComboBox()
        for kind in db.appointment_types():
            if kind["type_name"] != "Emergency":     # has its own page
                self.type_combo.addItem(kind["type_name"],
                                        kind["appointment_type_id"])
        self.urgency_combo = QComboBox()
        self.urgency_combo.addItems(["Routine", "Soon", "Urgent"])
        self.issue_in = QLineEdit()
        self.issue_in.setPlaceholderText("What is the visit for?")
        form.addRow(make_label("Who is it for? *", "fieldLabel"),
                    self.for_combo)
        form.addRow(make_label("Type of visit *", "fieldLabel"),
                    self.type_combo)
        form.addRow(make_label("How urgent? *", "fieldLabel"),
                    self.urgency_combo)
        form.addRow(make_label("Issue", "fieldLabel"), self.issue_in)
        lay.addLayout(form)
        send = hand(QPushButton("Send request"))
        send.setObjectName("primaryBtn")
        send.clicked.connect(self._send_request)
        lay.addWidget(send, alignment=Qt.AlignmentFlag.AlignLeft)
        fp.addWidget(card)
        fp.addStretch(1)
        self.tabs.addTab(form_page, "Request appointment")

        self.body.addWidget(self.tabs)

    # -- loading ---------------------------------------------------------------
    def refresh(self):
        if self.pid is None:
            return
        self._fill_form_options()
        rows = db.list_appointments(self.pid)
        upcoming = [a for a in rows if a["tab"] == "Upcoming"]
        past = [a for a in rows if a["tab"] == "Past"]
        upcoming.sort(key=lambda a: a.get("appointment_date") or "9999")
        self._fill(self.up_layout, upcoming, "No upcoming appointments.")
        self._fill(self.past_layout, past, "No past appointments.")
        self.tabs.setTabText(0, f"Upcoming ({len(upcoming)})")
        self.tabs.setTabText(1, f"Past ({len(past)})")

    def _fill_form_options(self):
        children = db.list_children(self.pid)
        key = tuple(c["child_id"] for c in children)
        if key == self._form_key:
            return
        self._form_key = key
        self.for_combo.clear()
        self.for_combo.addItem("Myself", None)
        for child in children:
            self.for_combo.addItem(child["child_name"], child["child_id"])

    def _fill(self, layout, rows, empty_text):
        clear_layout(layout)
        if not rows:
            layout.addWidget(make_label(empty_text, "emptyNote"))
        for a in rows:
            layout.addWidget(self._row(a))

    def _row(self, a):
        card = make_card()
        lay = QHBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(14)

        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(make_label(
            f"{a['type_name']}   -   {a['for_name']}", "reminderTitle"))
        text.addWidget(make_label(when_text(a.get("appointment_date")),
                                  "reminderSub"))
        details = []
        if a["caregiver_name"]:
            details.append(f"{a['caregiver_name']} ({a['caregiver_type']})")
        if a.get("room"):
            details.append(a["room"])
        if a["facility_name"]:
            details.append(a["facility_name"])
        if details:
            text.addWidget(make_label("   |   ".join(details), "reminderSub"))
        if a.get("issue_description"):
            text.addWidget(make_label(a["issue_description"], "reminderSub"))
        lay.addLayout(text, 1)

        status = a["effective_status"]
        if a["in_consultation"]:
            status_text, style = "In consultation", "statusNow"
        elif a.get("patient_arrived_at") and a["tab"] == "Upcoming":
            status_text, style = "Arrived", "statusDone"
        else:
            status_text = status
            style = STATUS_STYLE.get(status, "statusUpcoming")
        lay.addWidget(make_label(status_text, style))

        if a["tab"] == "Upcoming":
            if a["can_request_code"]:
                btn = hand(QPushButton("Request Code"))
                btn.setObjectName("smallBtn")
                btn.clicked.connect(lambda _, x=a: self._request_code(x))
                lay.addWidget(btn)
            elif (a["code_status"] == "Requested"
                  and not a.get("patient_arrived_at")):
                lay.addWidget(make_label("Code requested, waiting",
                                         "reminderSub"))
            elif (a["code_status"] == "Generated"
                  and not a.get("patient_arrived_at")):
                btn = hand(QPushButton("Enter arrival code"))
                btn.setObjectName("smallBtn")
                btn.clicked.connect(lambda _, x=a: self._enter_code(x))
                lay.addWidget(btn)
            if a["can_cancel"]:
                btn = hand(QPushButton("Cancel"))
                btn.setObjectName("dangerBtn")
                btn.clicked.connect(lambda _, x=a: self._cancel(x))
                lay.addWidget(btn)
        return card

    # -- actions -------------------------------------------------------------------
    def _request_code(self, a):
        try:
            db.request_arrival_code(self.pid, a["appointment_id"])
        except StorageError as err:
            error_box(self.window(), str(err))
            self.refresh()
            return
        info_box(self.window(), "Request Sent\n\nThe receptionist will "
                 "give you a 4-digit code.")
        self.refresh()
        self.changed.emit()

    def _enter_code(self, a):
        def check(text):
            try:
                db.submit_arrival_code(self.pid, a["appointment_id"], text)
            except StorageError as err:
                return str(err)
            return ""
        value = prompt_text(
            self.window(), "Arrival code",
            "Enter the 4-digit code the receptionist gave you.",
            max_len=4, digits_only=True, check=check)
        if value is None:
            self.refresh()
            return
        info_box(self.window(), "Arrival Recorded")
        self.refresh()
        self.changed.emit()

    def _cancel(self, a):
        if not confirm_box(self.window(), "Cancel Appointment?"):
            return
        reason = prompt_text(self.window(), "Cancel appointment",
                             "Please tell us why you are cancelling.")
        if reason is None:
            return
        try:
            db.cancel_appointment(self.pid, a["appointment_id"], reason)
        except StorageError as err:
            error_box(self.window(), str(err))
            self.refresh()
            return
        info_box(self.window(), "Appointment Cancelled")
        self.refresh()
        self.changed.emit()

    def _send_request(self):
        if self.type_combo.currentData() is None:
            error_box(self.window(), "Please choose the type of visit.")
            return
        try:
            db.request_appointment(
                self.pid, self.type_combo.currentData(),
                self.issue_in.text(), urgency=self.urgency_combo.currentText(),
                child_id=self.for_combo.currentData())
        except StorageError as err:
            error_box(self.window(), str(err))
            return
        self.issue_in.clear()
        self.urgency_combo.setCurrentIndex(0)
        info_box(self.window(), "Request Sent")
        self.tabs.setCurrentIndex(0)
        self.refresh()
        self.changed.emit()


# ----------------------------------------------------------------------
# Reminders
# ----------------------------------------------------------------------
def reminder_status(rem, now):
    """Upcoming / Starting Now / Late for her own timed reminders; New or
    Read for reminders sent to her by others."""
    if rem["is_read"]:
        return "Done" if rem["own"] else "Read"
    if not rem["own"]:
        return "New"
    when = datetime.strptime(rem["when"][:16], "%Y-%m-%d %H:%M")
    seconds = (when - now).total_seconds()
    if seconds < 0:
        return "Late"
    if seconds <= 30 * 60:
        return "Starting Now"
    return "Upcoming"


STATUS_NAMES = {"Done": "statusDone", "Read": "statusDone",
                "New": "statusNow", "Late": "statusOverdue",
                "Starting Now": "statusNow", "Upcoming": "statusUpcoming"}


class RemindersPage(PageBase):
    changed = pyqtSignal()
    FILTERS = ["All", "Unread", "Upcoming", "Starting Now", "Late",
               "Rescheduled", "Cancelled", "Referral", "General"]

    def __init__(self):
        super().__init__()
        self.stack = QStackedWidget()
        self.stack.setObjectName("pageStack")
        self.body.addWidget(self.stack)

        # ------------- Page A: add form and list --------------------
        list_page = QWidget()
        list_page.setObjectName("pageInner")
        a = QVBoxLayout(list_page)
        a.setContentsMargins(0, 0, 0, 0)
        a.setSpacing(16)

        card = make_card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(make_label("Add a reminder", "cardTitle"))
        form = QFormLayout()
        form.setHorizontalSpacing(20)
        form.setVerticalSpacing(10)
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.title_in = QLineEdit()
        self.title_in.setPlaceholderText("e.g. Antenatal visit, vaccine for baby")
        self.date_in = QDateEdit()
        self.date_in.setCalendarPopup(True)
        self.date_in.setDisplayFormat("dd MMM yyyy")
        self.date_in.setDate(QDate.currentDate())
        self.time_in = QTimeEdit()
        self.time_in.setDisplayFormat("HH:mm")
        self.time_in.setTime(QTime.currentTime())
        self.note_in = QLineEdit()
        self.note_in.setPlaceholderText("Optional note")
        form.addRow(make_label("Title *", "fieldLabel"), self.title_in)
        form.addRow(make_label("Date *", "fieldLabel"), self.date_in)
        form.addRow(make_label("Time *", "fieldLabel"), self.time_in)
        form.addRow(make_label("Note", "fieldLabel"), self.note_in)
        lay.addLayout(form)
        add_btn = hand(QPushButton("Add reminder"))
        add_btn.setObjectName("primaryBtn")
        add_btn.clicked.connect(self._add)
        lay.addWidget(add_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        a.addWidget(card)

        card2 = make_card()
        lay2 = QVBoxLayout(card2)
        lay2.setContentsMargins(20, 16, 20, 16)
        head = QHBoxLayout()
        head.addWidget(make_label("Your reminders", "cardTitle"))
        head.addStretch(1)
        self.filter = QComboBox()
        self.filter.addItems(self.FILTERS)
        self.filter.setFixedWidth(170)
        self.filter.currentIndexChanged.connect(lambda *_: self.refresh())
        head.addWidget(self.filter)
        lay2.addLayout(head)
        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(8)
        lay2.addLayout(self.list_layout)
        a.addWidget(card2)
        a.addStretch(1)
        self.stack.addWidget(list_page)

        # ------------- Page B: the full message ----------------------
        detail_page = QWidget()
        detail_page.setObjectName("pageInner")
        b = QVBoxLayout(detail_page)
        b.setContentsMargins(0, 0, 0, 0)
        b.setSpacing(16)
        card3 = make_card()
        lay3 = QVBoxLayout(card3)
        lay3.setContentsMargins(24, 20, 24, 20)
        lay3.setSpacing(8)
        self.d_category = make_label("", "statusUpcoming")
        self.d_title = make_label("", "pageHello")
        self.d_title.setWordWrap(True)
        self.d_when = make_label("", "hint")
        self.d_message = make_label("")
        self.d_message.setWordWrap(True)
        self.d_message.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        lay3.addWidget(self.d_category)
        lay3.addWidget(self.d_title)
        lay3.addWidget(self.d_when)
        lay3.addSpacing(8)
        lay3.addWidget(make_divider())
        lay3.addSpacing(8)
        lay3.addWidget(self.d_message)
        b.addWidget(card3)
        back = hand(QPushButton("Back"))        # the only button here
        back.setObjectName("smallBtn")
        back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        b.addWidget(back, alignment=Qt.AlignmentFlag.AlignLeft)
        b.addStretch(1)
        self.stack.addWidget(detail_page)

        self.body.addStretch(1)

    def on_leave(self):
        self.stack.setCurrentIndex(0)

    # -- actions -------------------------------------------------------------------
    def _add(self):
        try:
            db.add_reminder(self.pid, self.title_in.text(),
                            self.date_in.date().toString("yyyy-MM-dd"),
                            self.time_in.time().toString("HH:mm"),
                            self.note_in.text())
        except StorageError as err:
            error_box(self.window(), str(err))
            self.title_in.setFocus()
            return
        self.title_in.clear()
        self.note_in.clear()
        info_box(self.window(), "Reminder Added")
        self.refresh()
        self.changed.emit()

    def _toggle(self, rem, checked):
        try:
            db.mark_reminder(self.pid, rem["reminder_id"], checked)
        except StorageError as err:
            error_box(self.window(), str(err))
        self.refresh()
        self.changed.emit()

    def _delete(self, rem):
        if not confirm_box(self.window(), "Delete this reminder?"):
            return
        try:
            db.delete_reminder(self.pid, rem["reminder_id"])
        except StorageError as err:
            error_box(self.window(), str(err))
            return
        self.refresh()
        self.changed.emit()

    def _open(self, rem):
        now = db.now()
        self.d_category.setText(rem["type"])
        self.d_title.setText(rem["title"])
        self.d_when.setText(f"{pretty_date(rem['date'])} at {rem['time']}   -   "
                            f"{reminder_status(rem, now)}")
        self.d_message.setText(rem["note"] or
                               ("No additional message." if rem["own"]
                                else rem["message"]))
        self.stack.setCurrentIndex(1)
        if not rem["own"] and not rem["is_read"]:     # reading it counts
            try:
                db.mark_reminder(self.pid, rem["reminder_id"], True)
            except StorageError:
                pass
            self.changed.emit()

    @staticmethod
    def _matches(rem, mode, now):
        if mode == "All":
            return True
        if mode == "Unread":
            return not rem["is_read"]
        if mode in ("Upcoming", "Starting Now", "Late"):
            return (rem["type"] == mode
                    or (rem["own"] and reminder_status(rem, now) == mode))
        return rem["type"] == mode

    def refresh(self):
        clear_layout(self.list_layout)
        if self.pid is None:
            return
        now = db.now()
        everything = db.list_reminders(self.pid)
        mode = self.filter.currentText()
        items = [r for r in everything if self._matches(r, mode, now)]
        if not items:
            text = ("No reminders yet. Add your first reminder above."
                    if not everything else "No reminders in this view.")
            self.list_layout.addWidget(make_label(text, "emptyNote"))
            return
        for rem in items:
            self.list_layout.addWidget(self._row(rem, now))

    def _row(self, rem, now):
        row = QFrame()
        row.setObjectName("reminderRow")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(14)

        check = QCheckBox()
        check.setChecked(rem["is_read"])
        check.setToolTip("Mark as done / read")
        check.toggled.connect(lambda state, r=rem: self._toggle(r, state))
        lay.addWidget(check)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        title_name = "reminderTitleDone" if (rem["is_read"] and rem["own"]) \
            else "reminderTitle"
        title = make_label(rem["title"], title_name)
        title.setWordWrap(True)
        text_col.addWidget(title)
        sub = f"{rem['type']}   -   {pretty_date(rem['date'])} at {rem['time']}"
        if rem["own"] and rem["note"]:
            sub += f"   -   {rem['note']}"
        text_col.addWidget(make_label(sub, "reminderSub"))
        lay.addLayout(text_col, 1)

        status = reminder_status(rem, now)
        lay.addWidget(make_label(status, STATUS_NAMES[status]))

        open_btn = hand(QPushButton("Open"))
        open_btn.setObjectName("smallBtn")
        open_btn.clicked.connect(lambda _, r=rem: self._open(r))
        lay.addWidget(open_btn)

        if rem["own"]:
            delete = hand(QPushButton("Delete"))
            delete.setObjectName("dangerBtn")
            delete.clicked.connect(lambda _, r=rem: self._delete(r))
            lay.addWidget(delete)
        return row


# ----------------------------------------------------------------------
# Emergency
# ----------------------------------------------------------------------
EMERGENCY_TEXT = {
    "Requested": "Sent, waiting for the receptionist",
    "Scheduled": "The receptionist is arranging care",
    "Reassigned": "The receptionist is arranging care",
    "Referred": "Referred to a hospital",
    "Completed": "Completed",
    "Cancelled": "Cancelled",
}


class EmergencyPage(PageBase):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        card = make_card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(12)
        lay.addWidget(make_label("Emergency", "cardTitle"))
        note = make_label(
            "Press the red button only in an emergency. The receptionist "
            "is alerted at once and will arrange a care giver.", "hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addSpacing(8)

        button = hand(QPushButton("EMERGENCY"))
        button.setFixedSize(200, 200)
        button.setStyleSheet(
            "QPushButton {background: #b42318; color: white; border: none;"
            " border-radius: 100px; font-size: 24px; font-weight: bold;}"
            "QPushButton:hover {background: #8f1d14;}")
        button.clicked.connect(self._send)
        lay.addWidget(button, alignment=Qt.AlignmentFlag.AlignCenter)
        self.body.addWidget(card)

        card2 = make_card()
        lay2 = QVBoxLayout(card2)
        lay2.setContentsMargins(20, 16, 20, 16)
        lay2.addWidget(make_label("Alerts I have sent", "cardTitle"))
        self.empty = make_label("No alerts sent.", "hint")
        lay2.addWidget(self.empty)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Sent", "Status"])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setMinimumHeight(150)
        lay2.addWidget(self.table)
        self.body.addWidget(card2)
        self.body.addStretch(1)

    def refresh(self):
        if self.pid is None:
            return
        alerts = db.list_emergencies(self.pid)
        self.empty.setVisible(not alerts)
        self.table.setVisible(bool(alerts))
        self.table.setRowCount(0)
        for a in alerts:
            row = self.table.rowCount()
            self.table.insertRow(row)
            status = EMERGENCY_TEXT.get(a["effective_status"],
                                        a["effective_status"])
            for col, text in enumerate([a["created_at"][:16], status]):
                self.table.setItem(row, col, QTableWidgetItem(text))

    def _send(self):
        if not confirm_box(self.window(),
                           "Send an emergency alert to the receptionist?"):
            return
        try:
            db.send_emergency(self.pid)
        except StorageError as err:
            error_box(self.window(), str(err))
            return
        info_box(self.window(), "Emergency Alert Sent")
        self.refresh()
        self.changed.emit()


# ----------------------------------------------------------------------
# The portal: blue sidebar + top bar + pages
# ----------------------------------------------------------------------
class PatientShell(QWidget):
    logout_clicked = pyqtSignal()

    NAV = [
        ("dashboard",    "home", "Dashboard"),
        ("profile",      "user", "Profile"),
        ("appointments", "calendar", "Appointments"),
        ("reminders",    "bell", "Reminders"),
        ("book",         "book", "My Book"),
        ("emergency",    "alert", "Emergency"),
    ]
    TITLES = {key: text for key, _, text in NAV}

    def __init__(self):
        super().__init__()
        self.setObjectName("screen")
        self.pid = None
        self.current = None
        self.history = []
        self._version = 0
        self._ticks = 0

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---------------- Sidebar ----------------
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(250)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(14, 14, 14, 14)
        sb.setSpacing(6)

        self.back_btn = hand(QPushButton("Back"))
        self.back_btn.setObjectName("sideBack")
        set_nav_icon(self.back_btn, "arrow_left", "light", 18)
        self.back_btn.clicked.connect(self.go_back)
        policy = self.back_btn.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.back_btn.setSizePolicy(policy)
        sb.addWidget(self.back_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        sb.addSpacing(8)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        brand.addWidget(LogoLabel(50))
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand_text.addWidget(make_label(SHORT_NAME, "sideBrandName"))
        brand_text.addWidget(make_label("Maternal and Child\nHealth",
                                        "sideBrandSub"))
        brand.addLayout(brand_text, 1)
        sb.addLayout(brand)
        sb.addSpacing(10)

        user_box = QFrame()
        user_box.setObjectName("sideUser")
        ub = QVBoxLayout(user_box)
        ub.setContentsMargins(12, 8, 12, 8)
        ub.setSpacing(0)
        self.user_name = make_label("", "sideUserName")
        self.user_name.setWordWrap(True)
        self.user_id = make_label("", "sideUserId")
        ub.addWidget(self.user_name)
        ub.addWidget(self.user_id)
        sb.addWidget(user_box)
        sb.addSpacing(10)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = {}
        for key, icon, text in self.NAV:
            btn = hand(QPushButton(text))
            btn.setObjectName("navBtn")
            set_nav_icon(btn, icon)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _, k=key: self.show_page(k))
            self.nav_group.addButton(btn)
            self.nav_buttons[key] = btn
            sb.addWidget(btn)

        sb.addStretch(1)
        logout = hand(QPushButton("Logout"))
        logout.setObjectName("logoutBtn")
        set_nav_icon(logout, "logout")
        logout.clicked.connect(self._logout)
        sb.addWidget(logout)
        root.addWidget(sidebar)

        # ---------------- Right side ----------------
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        top = QFrame()
        top.setObjectName("topBar")
        top.setFixedHeight(66)
        tb = QHBoxLayout(top)
        tb.setContentsMargins(28, 0, 20, 0)
        tb.setSpacing(12)
        self.page_title = make_label("Dashboard", "pageTitle")
        tb.addWidget(self.page_title)
        tb.addStretch(1)

        self.bell_btn = hand(QPushButton("Reminders"))
        self.bell_btn.setObjectName("bellBtn")
        set_nav_icon(self.bell_btn, "bell", "dark", 18)
        self.bell_btn.setToolTip("Reminders")
        self.bell_btn.clicked.connect(lambda: self.show_page("reminders"))
        tb.addWidget(self.bell_btn)

        self.user_btn = hand(QPushButton("ME"))
        self.user_btn.setObjectName("userBtn")
        self.user_btn.setFixedSize(40, 40)
        self.user_btn.setToolTip("My profile")
        self.user_btn.clicked.connect(lambda: self.show_page("profile"))
        tb.addWidget(self.user_btn)
        right.addWidget(top)

        self.pages = QStackedWidget()
        self.pages.setObjectName("pageStack")
        right.addWidget(self.pages, 1)
        root.addLayout(right, 1)

        # ---------------- Pages ----------------
        self.dashboard = DashboardPage()
        self.profile = ProfilePage()
        self.appointments = AppointmentsPage()
        self.reminders = RemindersPage()
        self.book = BookPage()                 # written in Part 2
        self.emergency = EmergencyPage()
        self.page_map = {
            "dashboard": self.dashboard, "profile": self.profile,
            "appointments": self.appointments, "reminders": self.reminders,
            "book": self.book, "emergency": self.emergency,
        }
        for page in self.page_map.values():
            self.pages.addWidget(page)

        self.dashboard.navigate.connect(self.show_page)
        for page in (self.reminders, self.appointments, self.emergency):
            page.changed.connect(self._refresh_header)
        self.profile.profile_changed.connect(self._refresh_header)

        # Looks at the shared data file every 3 seconds, so something the
        # receptionist or admin does appears here by itself.
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(3000)

    # -- login / logout ----------------------------------------------------------
    def set_patient(self, username):
        self.pid = username
        for page in self.page_map.values():
            page.pid = username
        self.history = []
        self.current = None
        self._version = db.data_version()
        self._refresh_header()
        self.show_page("dashboard", remember=False)

    def leave_current(self):
        """Lets the open page finish (the book asks to save changes)."""
        if self.current is not None:
            self.page_map[self.current].on_leave()

    def _logout(self):
        self.leave_current()
        self.pid = None
        self.current = None
        self.logout_clicked.emit()

    # -- live updates --------------------------------------------------------------
    def _poll(self):
        if self.pid is None or self.current is None:
            return
        try:
            version = db.data_version()
            page = self.page_map[self.current]
            if version != self._version:
                self._version = version
                self._refresh_header()
                getattr(page, "on_data_changed", page.refresh)()
            else:
                self._ticks += 1
                if (self._ticks % 5 == 0 and self.current in
                        ("dashboard", "appointments", "reminders",
                         "emergency")):
                    page.refresh()          # times move on: Late, Starting Now
                    self._refresh_header()
        except StorageError:
            pass

    def _refresh_header(self):
        if self.pid is None:
            return
        info = db.get_patient(self.pid)
        user = info["user"]
        self.user_name.setText(f"{user['first_name']} {user['last_name']}")
        self.user_id.setText(self.pid)
        self.user_btn.setText(
            (user['first_name'][:1] + user['last_name'][:1]).upper())
        unread = sum(1 for r in db.list_reminders(self.pid)
                     if not r["is_read"])
        self.bell_btn.setText(f"Reminders  ·  {unread}" if unread else "Reminders")

    # -- navigation --------------------------------------------------------------
    def show_page(self, key, remember=True):
        if key == self.current:
            self.page_map[key].refresh()
            return
        if self.current is not None:
            self.page_map[self.current].on_leave()   # book: save? then lock
            if remember:
                self.history.append(self.current)
        self.current = key
        page = self.page_map[key]
        if self.pid is not None:
            page.refresh()
        self.pages.setCurrentWidget(page)
        self.nav_buttons[key].setChecked(True)
        self.page_title.setText(self.TITLES[key])
        self.back_btn.setVisible(bool(self.history))

    def go_back(self):
        if self.history:
            self.show_page(self.history.pop(), remember=False)


# ======================================================================
# PART 2 of 3: MY BOOK - password gate, edit code, Update button,
#              cover (Mother) and Pages 1 to 9 (M)
# ======================================================================
import math
from datetime import date

from mchms_storage import PKS


class BookError(Exception):
    """A problem with what was typed in the book. The text is shown."""


NOW = lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S")
TODAY = lambda: date.today().isoformat()

# ----------------------------------------------------------------------
# Lists used by the book fields (free text in the database, so these are
# only suggestions)
# ----------------------------------------------------------------------
BOOK_EDU = ["None", "Primary", "JSS", "SSS", "Tertiary"]
OUTCOMES = ["Live Birth", "Miscarriage", "Stillbirth", "Other"]
DELIVERY_TYPES = ["Normal Delivery", "Caesarean Section", "Vacuum", "Others"]
UTERUS = ["Contracted", "Slow to contract", "Not contracted"]
LOCHIA = ["Normal", "Heavy", "Offensive", "Scanty"]
BREAST = ["Normal", "Engorged", "Cracked nipple", "Mastitis"]
FP_METHODS = ["Implant", "Injectable", "Pills", "Condoms", "IUD", "Natural",
              "Other"]
URGENCY = ["Normal", "Urgent", "Emergency"]
REF_STATUS = ["Pending", "Accepted", "Completed", "Cancelled"]
JAUNDICE = ["None", "Mild", "Moderate", "Severe"]
NORMAL_ABN = ["Normal", "Abnormal"]
CORD = ["Clean and dry", "Cord separated", "Healed", "Infected"]

# Lookups (facility names, staff names), refreshed each time the book loads
FAC_BY_ID = {}
FAC_BY_NAME = {}
FAC_NAMES = []
FAC_REF_NAMES = []
STAFF = {}


def refresh_lookups():
    FAC_BY_ID.clear()
    FAC_BY_NAME.clear()
    STAFF.clear()
    rows = db.list_facilities()
    for row in rows:
        FAC_BY_ID[row["facility_id"]] = row["facility_name"]
        FAC_BY_NAME[row["facility_name"]] = row["facility_id"]
    FAC_NAMES[:] = [r["facility_name"] for r in rows]
    FAC_REF_NAMES[:] = [r["facility_name"] for r in rows
                        if r["accepts_referrals"]]


def staff_name(user_id):
    if not user_id:
        return ""
    if user_id not in STAFF:
        row = db.get("user_account", user_id)
        STAFF[user_id] = (f"{row['first_name']} {row['last_name']}"
                          if row else "")
    return STAFF[user_id]


def gest_weeks(edd, when):
    """Gestational age is never stored: worked out from the expected
    delivery date and the date of the visit (same rule as the SQL view)."""
    try:
        due = date.fromisoformat(str(edd)[:10])
        day = date.fromisoformat(str(when)[:10])
    except ValueError:
        return ""
    weeks = 40 - math.ceil((due - day).days / 7)
    return str(max(0, min(42, weeks)))


# ----------------------------------------------------------------------
# Col: one book field <-> one database column
# ----------------------------------------------------------------------
class Col:
    """kind: text, int, dec, bool (Y/N), date, tsdate (timestamp shown as a
    date), fac (facility name <-> id), staff (care giver, display only),
    calc (worked out, display only)."""

    def __init__(self, key, column, kind="text", label="", lo=None, hi=None,
                 required=False, options=None, note=False):
        self.key = key
        self.column = column
        self.kind = kind
        self.label = label or key
        self.lo = lo
        self.hi = hi
        self.required = required
        self.options = options
        self.note = note


def to_text(col, value):
    if value is None:
        return ""
    if col.kind == "bool":
        return "Y" if value else "N"
    if col.kind in ("date", "tsdate"):
        return str(value)[:10]
    if col.kind == "fac":
        return FAC_BY_ID.get(value, "")
    if col.kind == "staff":
        return staff_name(value)
    return str(value)


def from_text(col, text):
    text = (text or "").strip()
    if col.kind == "bool":
        return text == "Y"
    if text == "":
        return None
    try:
        if col.kind == "int":
            value = int(text)
        elif col.kind == "dec":
            value = float(text)
        elif col.kind == "tsdate":
            value = text + " 00:00:00"
        elif col.kind == "fac":
            value = FAC_BY_NAME.get(text)
        else:
            value = text
    except ValueError:
        raise BookError(f"{col.label}: please enter a number.")
    if col.kind in ("int", "dec") and value is not None:
        if ((col.lo is not None and value < col.lo)
                or (col.hi is not None and value > col.hi)):
            raise BookError(
                f"{col.label} must be between {col.lo} and {col.hi}.")
    return value


def widget_for(col, compact=False):
    if col.kind in ("staff", "calc"):
        box = QLineEdit()
        box.setEnabled(False)
        return box
    if col.kind == "bool":
        return make_yesno()
    if col.kind in ("date", "tsdate"):
        return make_date()
    if col.kind == "fac":
        return make_combo(FAC_REF_NAMES if col.options == "ref"
                          else FAC_NAMES)
    if col.options:
        return make_combo(col.options)
    if col.note and not compact:
        return make_note(64)
    return make_text()


# ----------------------------------------------------------------------
# Sect: a group of fields <-> rows of one table
# ----------------------------------------------------------------------
class Sect:
    """Keys in the FieldSet are  <prefix><slot>_<col key>.
    plan() checks what was typed and returns the database changes; nothing
    is written until every section has passed its checks."""

    def __init__(self, prefix, table, title, cols, slots=1, rows=None,
                 number_col=None, number_start=1, can_insert=True,
                 defaults=None, base=None, available=None, pack=None,
                 unpack=None, after_load=None, check=None, extra=None,
                 packed_required=None, needs_pregnancy=False):
        self.prefix = prefix
        self.table = table
        self.title = title
        self.cols = cols
        self.slots = slots
        self.rows = rows
        self.number_col = number_col
        self.number_start = number_start
        self.can_insert = can_insert
        self.defaults = defaults or {}
        self.base = base
        self.available = available
        self.pack = pack
        self.unpack = unpack
        self.after_load = after_load
        self.check = check
        self.extra = extra or []
        self.packed_required = packed_required or []
        self.needs_pregnancy = needs_pregnancy
        self.caregiver_col = next(
            (c.column for c in cols if c.kind == "staff"), None)

    def k(self, slot, key):
        return f"{self.prefix}{slot}_{key}"

    def col(self, key):
        return next(c for c in self.cols if c.key == key)

    def names(self):
        return [c.key for c in self.cols
                if c.kind not in ("staff", "calc")] + self.extra

    def touched(self, dirty):
        return any(self.k(slot, n) in dirty
                   for slot in range(self.slots) for n in self.names())

    def find(self, ctx, slot):
        rows = self.rows(ctx) if self.rows else []
        if self.number_col:
            want = slot + self.number_start
            return next((r for r in rows
                         if r.get(self.number_col) == want), None)
        return rows[slot] if slot < len(rows) else None

    def is_available(self, ctx):
        return self.available(ctx) if self.available else True

    def load(self, ctx, values):
        for slot in range(self.slots):
            row = self.find(ctx, slot)
            for col in self.cols:
                raw = row.get(col.column) if (row and col.column) else None
                values[self.k(slot, col.key)] = to_text(col, raw)
            if self.unpack:
                self.unpack(ctx, slot, row, values)
            if self.after_load:
                self.after_load(ctx, slot, row, values)

    def fixed_keys(self, ctx):
        """Keys that can never be typed in (display only, or the section
        cannot take records right now)."""
        keys = set()
        usable = self.is_available(ctx)
        for slot in range(self.slots):
            for col in self.cols:
                if col.kind in ("staff", "calc") or not usable:
                    keys.add(self.k(slot, col.key))
            if not usable:
                for name in self.extra:
                    keys.add(self.k(slot, name))
        return keys

    def plan(self, ctx, values, dirty, caregiver_id):
        ops = []
        pk = PKS[self.table]
        for slot in range(self.slots):
            if not any(self.k(slot, n) in dirty for n in self.names()):
                continue
            where = (f"{self.title} {slot + self.number_start}: "
                     if self.slots > 1 else "")
            try:
                cols = {}
                for col in self.cols:
                    if col.kind in ("staff", "calc"):
                        continue
                    cols[col.column] = from_text(
                        col, values.get(self.k(slot, col.key), ""))
                if self.check:
                    self.check(ctx, slot, cols, values)
                packed = (self.pack(ctx, slot, values, dirty)
                          if self.pack else {})
                row = self.find(ctx, slot)

                if row is not None:
                    changed = {}
                    for col in self.cols:
                        if col.kind in ("staff", "calc"):
                            continue
                        if self.k(slot, col.key) in dirty:
                            if col.required and cols[col.column] is None:
                                raise BookError(f"{col.label} cannot be empty.")
                            changed[col.column] = cols[col.column]
                    changed.update(packed)
                    if (self.caregiver_col and caregiver_id
                            and row.get(self.caregiver_col) is None):
                        changed[self.caregiver_col] = caregiver_id
                    if changed:
                        ops.append(("update", self.table, row[pk], changed))
                else:
                    entered = (any(v not in (None, False)
                                   for v in cols.values()) or bool(packed))
                    if not entered:
                        continue
                    if not self.can_insert:
                        raise BookError(
                            "there is no record to update yet. It is "
                            "created by the health giver at registration.")
                    new = {k: (v() if callable(v) else v)
                           for k, v in self.defaults.items()}
                    if self.base:
                        new.update(self.base(ctx, slot))
                    for column, v in list(cols.items()) + list(packed.items()):
                        if v is None and column in new:
                            continue
                        new[column] = v
                    for col in self.cols:
                        if col.required and new.get(col.column) is None:
                            raise BookError(f"{col.label} is required.")
                    for column, label in self.packed_required:
                        if new.get(column) is None:
                            raise BookError(f"{label} is required.")
                    if self.caregiver_col and caregiver_id:
                        new[self.caregiver_col] = caregiver_id
                    ops.append(("insert", self.table, None, new))
            except BookError as err:
                raise BookError(where + str(err))
        return ops


# ----------------------------------------------------------------------
# What the book loads for one patient (and her chosen child)
# ----------------------------------------------------------------------
def _first(rows):
    return rows[0] if rows else None


class BookContext:
    def __init__(self, username, child_id=None):
        self.username = username
        info = db.get_patient(username)
        self.info = info
        self.user = info["user"]
        self.patient = info["patient"]
        self.contact = info["contact"]
        pid = self.patient["patient_id"]
        self.patient_id = pid

        self.pregnancies = sorted(db.select("pregnancy", patient_id=pid),
                                  key=lambda r: r["pregnancy_number"])
        active = [p for p in self.pregnancies
                  if p["pregnancy_status"] == "active"]
        self.pregnancy = (active or self.pregnancies or [None])[-1]
        self.pregnancy_id = (self.pregnancy["pregnancy_id"]
                             if self.pregnancy else None)
        self.history = db.select("pregnancy_history", patient_id=pid)
        self.med = _first(db.select("medical_history", patient_id=pid))

        pg = self.pregnancy_id

        def by_preg(table):
            return db.select(table, pregnancy_id=pg) if pg is not None else []

        self.anc = by_preg("anc_visit")
        self.prev = sorted(by_preg("preventive_service"),
                           key=lambda r: (r["service_date"],
                                          r["preventive_service_id"]))
        self.delivery = _first(by_preg("delivery"))
        self.pnc_m = by_preg("postnatal_visit_mother")
        self.treat_m = sorted(db.select("treatment_record", patient_id=pid),
                              key=lambda r: (r["treatment_date"],
                                             r["treatment_id"]))
        self.ref_m = sorted(db.select("referral", patient_id=pid),
                            key=lambda r: r["referral_id"])

        self.children = db.list_children(username)
        self.child = next((c for c in self.children
                           if c["child_id"] == child_id),
                          self.children[0] if self.children else None)
        cid = self.child["child_id"] if self.child else None

        def by_child(table):
            return db.select(table, child_id=cid) if cid is not None else []

        self.newborn = _first(by_child("newborn_assessment"))
        self.baby_pnc = by_child("postnatal_visit_baby")
        self.flags = _first(by_child("child_risk_flag"))
        self.hiv = _first(by_child("hiv_exposed_followup"))
        self.growth = sorted(by_child("growth_record"),
                             key=lambda r: r["record_date"])
        self.breast = by_child("breastfeeding_record")
        self.vacc = by_child("vaccination_record")
        self.treat_c = sorted(by_child("treatment_record"),
                              key=lambda r: (r["treatment_date"],
                                             r["treatment_id"]))
        self.ref_c = sorted(by_child("referral"),
                            key=lambda r: r["referral_id"])
        self.doses = db.vaccine_doses()


def identity_values(ctx):
    """Read-only text for the identification fields (keys start with id_).
    These come from the account, never typed in the book."""
    u, c = ctx.user, ctx.contact
    dob = QDate.fromString(u["date_of_birth"], "yyyy-MM-dd")
    provider = ""
    for appt in db.list_appointments(ctx.username):
        if appt["caregiver_name"]:
            giver = db.get("user_account", appt["caregiver_id"]) or {}
            phone = giver.get("phone_number") or ""
            provider = (f"{appt['caregiver_name']} ({appt['caregiver_type']})"
                        + (f"   {phone}" if phone else ""))
            break
    values = {
        "id_name": f"{u['first_name']} {u['last_name']}",
        "id_dob": short_date(u["date_of_birth"]),
        "id_age": age_text(dob),
        "id_address": u.get("address") or "",
        "id_phone": u.get("phone_number") or "",
        "id_marital": u.get("marital_status") or "",
        "id_facility": ctx.info["facility_name"],
        "id_children_declared": str(ctx.patient.get("children_declared", 0)),
        "id_cp_name": c["full_name"],
        "id_cp_rel": c["relationship"],
        "id_cp_phone": c.get("phone_number") or "",
        "id_cp_occupation": c.get("occupation") or "",
        "id_cp_education": c.get("educational_status") or "",
        "id_cp_address": c.get("address") or "",
        "id_provider": provider,
    }
    ch = ctx.child
    place = ""
    if ch:
        place = ", ".join(x for x in (ch.get("town"), ch.get("chiefdom"),
                                      ch.get("district")) if x)
    cdob = (QDate.fromString(ch["date_of_birth"], "yyyy-MM-dd")
            if ch else QDate())
    values.update({
        "id_c_name": ch["child_name"] if ch else "",
        "id_c_sex": ch["sex"] if ch else "",
        "id_c_dob": short_date(ch["date_of_birth"]) if ch else "",
        "id_c_age": age_text(cdob) if ch else "",
        "id_c_address": (place or u.get("address") or "") if ch else "",
        "id_c_facility": ctx.info["facility_name"] if ch else "",
        "id_c_regno": ch["registration_number"] if ch else "",
        "id_c_cert": (ch.get("birth_certificate_number") or "") if ch else "",
        "id_c_birthplace": (ch.get("place_of_birth") or "") if ch else "",
        "id_c_district": (ch.get("district") or "") if ch else "",
        "id_c_chiefdom": (ch.get("chiefdom") or "") if ch else "",
        "id_c_town": (ch.get("town") or "") if ch else "",
        "id_c_first_seen": short_date(ch["date_first_seen"])
        if (ch and ch.get("date_first_seen")) else "",
    })
    return values


def p2_summary_text(ctx):
    outcomes = [h["pregnancy_outcome"] for h in ctx.history]
    gravidity = len(ctx.history) + len(ctx.pregnancies)
    parity = (sum(1 for o in outcomes if o in ("Live Birth", "Stillbirth"))
              + sum(1 for p in ctx.pregnancies
                    if p["pregnancy_status"] == "delivered"))
    miscarriages = outcomes.count("Miscarriage")
    stillbirths = outcomes.count("Stillbirth")
    last = ""
    if ctx.history:
        last = sorted(ctx.history,
                      key=lambda h: h["pregnancy_number"])[-1][
            "pregnancy_outcome"]
    return (f"Worked out from the records below:   Gravidity: {gravidity}   "
            f"Parity: {parity}   Spontaneous abortion: "
            f"{'Y, ' + str(miscarriages) if miscarriages else 'N'}   "
            f"Still birth: {'Y, ' + str(stillbirths) if stillbirths else 'N'}"
            f"   Outcome of the last delivery: {last or 'Not recorded'}")


# ----------------------------------------------------------------------
# Hooks for the sections
# ----------------------------------------------------------------------
def check_preg(ctx, slot, cols, values):
    if (cols["estimated_delivery_date"] and cols["first_visit_date"]
            and cols["estimated_delivery_date"] < cols["first_visit_date"]):
        raise BookError("the expected delivery date cannot be before the "
                        "first visit date.")


def check_med(ctx, slot, cols, values):
    for flag, detail, label in (
            ("diabetes", "diabetes_type", "Diabetes type"),
            ("blood_transfusion", "blood_transfusion_reason",
             "Transfusion reason"),
            ("previous_surgery", "surgery_details", "Surgery details"),
            ("regular_medication", "medication_details", "Medicine")):
        if cols.get(detail) and not cols.get(flag):
            raise BookError(f"{label} needs the answer above it to be Y.")


def check_ref(ctx, slot, cols, values):
    if (cols["referred_by_facility"]
            and cols["referred_by_facility"] == cols["referred_to_facility"]):
        raise BookError("referred by and referred to must be different "
                        "facilities.")


def check_delivery(ctx, slot, cols, values):
    if cols["number_of_babies"] and cols["number_of_babies"] > 1 \
            and cols["baby_sex"]:
        raise BookError("leave the sex blank when there is more than one "
                        "baby.")


def check_pnc(ctx, slot, cols, values):
    if cols.get("family_planning_method") and not cols.get(
            "family_planning_counselling"):
        raise BookError("a family planning method needs counselling = Y.")


def check_newborn(ctx, slot, cols, values):
    if cols.get("abnormality_details") and not cols.get(
            "congenital_abnormality"):
        raise BookError("abnormality details need the malformation answer "
                        "to be Y.")


def base_preg(ctx, slot):
    numbers = ([p["pregnancy_number"] for p in ctx.pregnancies]
               + [h["pregnancy_number"] for h in ctx.history] + [0])
    return {"patient_id": ctx.patient_id,
            "pregnancy_number": max(numbers) + 1}


def anc_after_load(ctx, slot, row, values):
    edd = ctx.pregnancy.get("estimated_delivery_date") if ctx.pregnancy else None
    values[S_ANC.k(slot, "weeks")] = gest_weeks(
        edd, row.get("visit_date") if row else None)


def del_after_load(ctx, slot, row, values):
    edd = ctx.pregnancy.get("estimated_delivery_date") if ctx.pregnancy else None
    values[S_DEL.k(0, "weeks")] = gest_weeks(
        edd, row.get("delivery_date") if row else None)


def del_unpack(ctx, slot, row, values):
    stamp = row.get("delivery_date") if row else None
    values[S_DEL.k(0, "date")] = stamp[:10] if stamp else ""
    values[S_DEL.k(0, "time")] = stamp[11:16] if stamp else ""


def del_pack(ctx, slot, values, dirty):
    kd, kt = S_DEL.k(0, "date"), S_DEL.k(0, "time")
    packed = {}
    kf = S_DEL.k(0, "facility")
    if kf in dirty and values.get(kf):
        packed["place_of_delivery"] = values[kf]
    if kd in dirty or kt in dirty:
        day = values.get(kd, "").strip()
        clock = values.get(kt, "").strip() or "00:00"
        if not day:
            raise BookError("please enter the date of delivery.")
        try:
            datetime.strptime(clock, "%H:%M")
        except ValueError:
            raise BookError("the time of delivery must look like 14:30.")
        packed["delivery_date"] = f"{day} {clock}:00"
    return packed


# ----------------------------------------------------------------------
# The sections (only fields that have a database column)
# ----------------------------------------------------------------------
STAFF_COL = Col("staff", "caregiver_id", "staff", "Staff name")

S_PT = Sect("pt", "patient", "Patient", [
    Col("religion", "religion", label="Religion"),
    Col("education", "educational_status", options=BOOK_EDU,
        label="Education status"),
    Col("occupation", "occupation", label="Occupation"),
], rows=lambda c: [c.patient], can_insert=False)

S_PREG = Sect("pg", "pregnancy", "Pregnancy", [
    Col("edd", "estimated_delivery_date", "date",
        "Expected date of delivery"),
    Col("first", "first_visit_date", "date", "First visit date"),
    Col("plan", "birth_preparedness_plan", label="Birth preparedness plan",
        note=True),
    Col("donor", "blood_donor_name", label="Blood donor name"),
    Col("donor_phone", "blood_donor_phone", label="Blood donor phone"),
    Col("remarks", "remarks", label="Remarks", note=True),
], rows=lambda c: [c.pregnancy] if c.pregnancy else [],
    defaults={"pregnancy_status": "active", "created_at": NOW},
    base=base_preg, check=check_preg)

S_MED = Sect("md", "medical_history", "Medical history", [
    Col("diabetes", "diabetes", "bool", "Diabetes (N/Y)"),
    Col("diabetes_type", "diabetes_type", label="Diabetes type"),
    Col("transfusion", "blood_transfusion", "bool",
        "Blood transfusion (N/Y)"),
    Col("transfusion_reason", "blood_transfusion_reason",
        label="Transfusion reason"),
    Col("sickle", "sickle_cell", "bool", "Sickle cell (N/Y)"),
    Col("cardiac", "cardiac_disease", "bool", "Cardiac disease (N/Y)"),
    Col("surgery", "previous_surgery", "bool", "Other previous surgery (N/Y)"),
    Col("surgery_details", "surgery_details", label="Surgery details"),
    Col("other", "other_medical_conditions", label="Other medical conditions",
        note=True),
    Col("meds", "regular_medication", "bool", "Regular medication (N/Y)"),
    Col("meds_details", "medication_details", label="Medicine"),
], rows=lambda c: [c.med] if c.med else [],
    defaults={"created_at": NOW},
    base=lambda c, s: {"patient_id": c.patient_id}, check=check_med)

S_HIST = Sect("hs", "pregnancy_history", "Pregnancy", [
    Col("year", "pregnancy_year", "int", "Year", 1950, 2100),
    Col("outcome", "pregnancy_outcome", label="Outcome", options=OUTCOMES,
        required=True),
    Col("dtype", "delivery_type", label="Delivery type",
        options=DELIVERY_TYPES),
    Col("weight", "baby_weight", "dec", "Baby weight (kg)", 0, 9),
    Col("weeks", "gestational_age_weeks", "int", "Gestational age (wks)",
        0, 45),
    Col("preterm", "preterm_birth", "bool", "Preterm birth (N/Y)"),
    Col("retained", "retained_placenta", "bool", "Retained placenta (N/Y)"),
    Col("pre_ecl", "pre_eclampsia", "bool", "Pre-eclampsia / Eclampsia (N/Y)"),
    Col("aph", "antepartum_haemorrhage", "bool",
        "Antepartum haemorrhage (N/Y)"),
    Col("pph", "postpartum_haemorrhage", "bool",
        "Postpartum haemorrhage (N/Y)"),
    Col("other", "other_complications", label="Other complications"),
], slots=6, rows=lambda c: c.history, number_col="pregnancy_number",
    defaults={"created_at": NOW},
    base=lambda c, s: {"patient_id": c.patient_id,
                       "pregnancy_number": s + 1})

S_ANC = Sect("an", "anc_visit", "ANC visit", [
    Col("date", "visit_date", "date", "Date of visit", required=True),
    Col("weeks", None, "calc", "Gestational age (wks)"),
    Col("weight", "weight_kg", "dec", "Weight (kg)", 0.1, 400),
    Col("bp", "blood_pressure", label="BP (mmHg)"),
    Col("pulse", "pulse_rate", "int", "Pulse (b/min)", 30, 220),
    Col("temp", "temperature", "dec", "Temp (°C)", 30, 45),
    Col("fhr", "foetal_heart_rate", "int", "Foetal heart rate", 60, 220),
    Col("fundal", "fundal_height_cm", "dec", "Fundal height (cm)", 0.1, 60),
    Col("protein", "urine_protein", label="Urine protein"),
    Col("sugar", "urine_sugar", label="Urine sugar"),
    Col("remarks", "remarks", label="Remarks"),
    STAFF_COL,
], slots=8, rows=lambda c: c.anc, number_col="visit_number",
    needs_pregnancy=True, after_load=anc_after_load,
    base=lambda c, s: {"pregnancy_id": c.pregnancy_id,
                       "visit_number": s + 1})

S_PREV = Sect("pv", "preventive_service", "Preventive service", [
    Col("name", "service_name", label="Service", required=True),
    Col("date", "service_date", "date", "Date given", required=True),
    Col("dose", "dose_number", "int", "Dose number", 1, 20),
    Col("remarks", "remarks", label="Remarks"),
    STAFF_COL,
], slots=6, rows=lambda c: c.prev, needs_pregnancy=True,
    base=lambda c, s: {"pregnancy_id": c.pregnancy_id})

S_TM = Sect("tm", "treatment_record", "Treatment record", [
    Col("date", "treatment_date", "date", "Date", required=True),
    Col("facility", "facility_id", "fac", "Facility name"),
    Col("signs", "signs_and_symptoms", label="Signs / symptoms"),
    Col("bp", "blood_pressure", label="BP (mmHg)"),
    Col("pulse", "pulse_rate", "int", "Pulse (b/min)", 30, 220),
    Col("resp", "respiration_rate", "int", "Respiration (b/min)", 5, 80),
    Col("temp", "temperature", "dec", "Temp (°C)", 30, 45),
    Col("diagnosis", "diagnosis", label="Diagnosis / classification"),
    Col("treatment", "treatment_given", label="Treatment"),
    STAFF_COL,
], slots=6, rows=lambda c: c.treat_m,
    base=lambda c, s: {"patient_id": c.patient_id})

S_RM = Sect("rm", "referral", "Referral", [
    Col("date", "referral_date", "tsdate", "Date"),
    Col("by", "referred_by_facility", "fac", "Referred from (facility)"),
    Col("to", "referred_to_facility", "fac", "Referred to (facility)",
        required=True, options="ref"),
    Col("urgency", "urgency_level", label="Urgency", options=URGENCY),
    Col("reason", "referral_reason", label="Reason / diagnosis",
        required=True),
    Col("status", "referral_status", label="Status", options=REF_STATUS),
    Col("feedback", "feedback_notes", label="Feed back note"),
    Col("staff", "caregiver_id", "staff", "Referred by (care giver)"),
], slots=3, rows=lambda c: c.ref_m, check=check_ref,
    defaults={"referral_date": NOW, "urgency_level": "Normal",
              "referral_status": "Pending"},
    base=lambda c, s: {"patient_id": c.patient_id})

S_DEL = Sect("dl", "delivery", "Delivery", [
    Col("facility", "facility_id", "fac", "Name of facility"),
    Col("staff", "caregiver_id", "staff", "Birth attendant"),
    Col("weeks", None, "calc", "Weeks of pregnancy"),
    Col("labour", "duration_of_labour_hours", "dec",
        "Duration of labour (hours)", 0, 72),
    Col("type", "type_of_delivery", label="Type of delivery",
        options=DELIVERY_TYPES),
    Col("babies", "number_of_babies", "int", "Number of babies", 1, 5,
        required=True),
    Col("sex", "baby_sex", label="Sex of baby", options=["Male", "Female"]),
    Col("pph", "postpartum_haemorrhage", "bool",
        "Postpartum haemorrhage (N/Y)"),
    Col("retained", "retained_placenta", "bool", "Retained placenta (N/Y)"),
    Col("tear", "perineal_tear", "bool", "Perineal tear (N/Y)"),
    Col("infection", "infection", "bool", "Infection (N/Y)"),
    Col("other", "other_complications", label="Delivery complications",
        note=True),
    Col("remarks", "remarks", label="Remarks", note=True),
], rows=lambda c: [c.delivery] if c.delivery else [], needs_pregnancy=True,
    defaults={"number_of_babies": 1},
    base=lambda c, s: {"pregnancy_id": c.pregnancy_id},
    extra=["date", "time"], pack=del_pack, unpack=del_unpack,
    after_load=del_after_load, check=check_delivery,
    packed_required=[("delivery_date", "The date of delivery")])

PNC_COLS = [
    Col("date", "visit_date", "date", "Date of visit", required=True),
    Col("weight", "weight_kg", "dec", "Weight (kg)", 0.1, 400),
    Col("bp", "blood_pressure", label="BP (mmHg)"),
    Col("pulse", "pulse_rate", "int", "Pulse (b/min)", 30, 220),
    Col("protein", "urine_protein", label="Urine protein"),
    Col("sugar", "urine_sugar", label="Urine sugar"),
    Col("lochia", "lochia_status", label="Lochia", options=LOCHIA),
    Col("uterus", "uterus_status", label="Condition of uterus",
        options=UTERUS),
    Col("breast", "breast_condition", label="Condition of breast",
        options=BREAST),
    Col("iron", "iron_folic_acid_given", "bool", "Iron & folic acid (N/Y)"),
    Col("fpc", "family_planning_counselling", "bool",
        "Family planning counselling (N/Y)"),
    Col("fpm", "family_planning_method", label="Method of family planning",
        options=FP_METHODS),
    Col("remarks", "remarks", label="Remarks / observation note", note=True),
    STAFF_COL,
]

S_P1 = Sect("p1", "postnatal_visit_mother", "Postnatal visit", PNC_COLS,
            slots=1, rows=lambda c: c.pnc_m, number_col="visit_number",
            number_start=1, needs_pregnancy=True, check=check_pnc,
            base=lambda c, s: {"pregnancy_id": c.pregnancy_id,
                               "visit_number": 1})

S_PM = Sect("pm", "postnatal_visit_mother", "Postnatal visit", PNC_COLS,
            slots=2, rows=lambda c: c.pnc_m, number_col="visit_number",
            number_start=2, needs_pregnancy=True, check=check_pnc,
            base=lambda c, s: {"pregnancy_id": c.pregnancy_id,
                               "visit_number": s + 2})

S_NB = Sect("nb", "newborn_assessment", "Newborn", [
    Col("weight", "birth_weight", "dec", "Weight (kg)", 0.3, 9),
    Col("length", "birth_length_cm", "dec", "Length (cm)", 10, 80),
    Col("head", "head_circumference_cm", "dec", "Head circumference (cm)",
        10, 60),
    Col("apgar1", "apgar_score_1min", "int", "APGAR score at 1 min (/10)",
        0, 10),
    Col("apgar5", "apgar_score_5min", "int", "APGAR score at 5 min (/10)",
        0, 10),
    Col("malf", "congenital_abnormality", "bool",
        "Congenital malformation (N/Y)"),
    Col("malf_details", "abnormality_details", label="Specify"),
    Col("vitk", "vitamin_k_given", "bool", "Vitamin K (N/Y)"),
    Col("eye", "eye_care_given", "bool", "Eye care (N/Y)"),
    Col("cord", "cord_care_given", "bool", "Cord care (N/Y)"),
    Col("skin", "skin_to_skin_care", "bool", "Skin to skin care (N/Y)"),
    Col("discharge", "discharge_date", "date", "Date of discharge"),
    Col("bf", "breastfeeding_established", "bool",
        "Breastfeeding established (N/Y)"),
    Col("remarks", "remarks", label="Observation note for baby", note=True),
], rows=lambda c: [c.newborn] if c.newborn else [], can_insert=False,
    available=lambda c: c.newborn is not None, check=check_newborn)


def base_baby(ctx, slot):
    if ctx.child is None:
        raise BookError("no child is registered yet.")
    return {"child_id": ctx.child["child_id"]}


S_BP = Sect("bp", "postnatal_visit_baby", "Baby visit", [
    Col("date", "visit_date", "date", "Date of visit", required=True),
    Col("hr", "heart_rate", "int", "Heart rate (b/min)", 60, 220),
    Col("rr", "respiratory_rate", "int", "Respiratory rate (b/min)", 10, 90),
    Col("temp", "temperature", "dec", "Temp (°C)", 30, 45),
    Col("bf", "breastfeeding_established", "bool",
        "Breastfeeding established (N/Y)"),
    Col("jaundice", "jaundice_status", label="Jaundice", options=JAUNDICE),
    Col("head", "head_status", label="Head", options=NORMAL_ABN),
    Col("eye", "eye_status", label="Eyes", options=NORMAL_ABN),
    Col("abdomen", "abdomen_status", label="Abdomen", options=NORMAL_ABN),
    Col("hip", "hip_status", label="Hips", options=NORMAL_ABN),
    Col("back", "back_status", label="Back", options=NORMAL_ABN),
    Col("cord", "cord_status", label="Condition of umbilical cord",
        options=CORD),
    Col("skin", "skin_status", label="Skin", options=NORMAL_ABN),
    Col("dbs", "dbs_test_done", "bool", "EID (DBS) test done (N/Y)"),
    Col("remarks", "remarks", label="Remarks"),
    Col("next", "next_visit_date", "date", "Date of next visit"),
    STAFF_COL,
], slots=4, rows=lambda c: c.baby_pnc, number_col="visit_number",
    number_start=2, available=lambda c: c.child is not None,
    base=lambda c, s: dict(base_baby(c, s), visit_number=s + 2))


# ----------------------------------------------------------------------
# FieldSet that never lets display-only fields be typed in
# ----------------------------------------------------------------------
class BookFieldSet(FieldSet):
    def __init__(self):
        super().__init__()
        self.fixed = set()

    def set_editable(self, editable):
        for key, widget in self.widgets.items():
            locked = key in self.fixed or key.startswith("id_")
            widget.setEnabled(bool(editable) and not locked)


# ----------------------------------------------------------------------
# Page-building helpers
# ----------------------------------------------------------------------
def display_box():
    box = QLineEdit()
    box.setEnabled(False)
    return box


def sub_title(text, theme):
    label = make_label(text, "bookSub")
    label.setProperty("theme", theme)
    return label


def grid_for(book, sect, keys, theme, columns=2):
    book.use(sect)
    grid = FieldGrid(book.fs, columns, theme)
    for key in keys:
        col = sect.col(key)
        grid.add(sect.k(0, key), col.label, widget_for(col),
                 full_row=col.note)
    return grid


def table_for(book, sect, keys, theme, row_labels=None, label_header=""):
    book.use(sect)
    columns = []
    for key in keys:
        col = sect.col(key)
        columns.append((key, col.label,
                        lambda c=col: widget_for(c, compact=True)))
    return RecordTable(book.fs, sect.prefix, columns, sect.slots, theme,
                       row_labels=row_labels, label_header=label_header)


class TransposedTable(QWidget):
    """Fields down the side, visits across the top (like the book)."""

    def __init__(self, fs, sect, keys, headers, theme):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(4)
        corner = make_label("", "tableHead")
        corner.setProperty("theme", theme)
        grid.addWidget(corner, 0, 0)
        for slot, text in enumerate(headers):
            head = make_label(text, "tableHead", Qt.AlignmentFlag.AlignCenter)
            head.setProperty("theme", theme)
            head.setWordWrap(True)
            grid.addWidget(head, 0, slot + 1)
            grid.setColumnStretch(slot + 1, 1)
        for r, key in enumerate(keys):
            col = sect.col(key)
            label = make_label(col.label, "rowLabel")
            label.setProperty("theme", theme)
            label.setWordWrap(True)
            grid.addWidget(label, r + 1, 0)
            for slot in range(len(headers)):
                widget = widget_for(col, compact=True)
                fs.register(sect.k(slot, key), widget)
                grid.addWidget(widget, r + 1, slot + 1)


# ----------------------------------------------------------------------
# Mother pages
# ----------------------------------------------------------------------
M = THEME_MOTHER
C = THEME_CHILD


def page_cover_m(book, sheet, title):
    book.use(S_PREG)
    box = BookBox("Ministry of Health and Sanitation  -  Maternal Health "
                  "Handbook", M)
    grid = FieldGrid(book.fs, 1, M)
    grid.add("id_name", "Name", display_box())
    grid.add("id_address", "Address", display_box())
    grid.add("id_facility", "Name of Facility", display_box())
    col = S_PREG.col("edd")
    grid.add(S_PREG.k(0, "edd"), "Expected Date of Delivery", widget_for(col))
    box.body.addWidget(grid)
    box.body.addWidget(note_label(
        "Name, address and facility come from your account. The expected "
        "date of delivery is filled in by your health giver."))
    sheet.body.addWidget(box)


def page_family_id(book, sheet, title):
    book.use(S_PT)
    box = BookBox(title, M)
    box.body.addWidget(sub_title("Woman's information", M))
    g = FieldGrid(book.fs, 2, M)
    for key, label in (("id_name", "Name"), ("id_dob", "Date of birth"),
                       ("id_age", "Age"), ("id_phone", "Mobile number"),
                       ("id_marital", "Marital status"),
                       ("id_children_declared", "No. of births in the past")):
        g.add(key, label, display_box())
    for key in ("religion", "education", "occupation"):
        col = S_PT.col(key)
        g.add(S_PT.k(0, key), col.label, widget_for(col))
    box.body.addWidget(g)

    box.body.addWidget(sub_title("Responsible person", M))
    g2 = FieldGrid(book.fs, 2, M)
    for key, label in (("id_cp_name", "Name"), ("id_cp_rel", "Relationship"),
                       ("id_cp_address", "Address"),
                       ("id_cp_phone", "Mobile number"),
                       ("id_cp_occupation", "Occupation"),
                       ("id_cp_education", "Education status")):
        g2.add(key, label, display_box())
    box.body.addWidget(g2)

    box.body.addWidget(sub_title("Service provider", M))
    g3 = FieldGrid(book.fs, 1, M)
    g3.add("id_provider", "Service provider / mobile number", display_box())
    box.body.addWidget(g3)
    box.body.addWidget(note_label(
        "Name, date of birth, marital status and the responsible person "
        "can only be changed through a change request in Profile."))
    sheet.body.addWidget(with_tips(box, TipsPanel(["m1_welcome"], M)))


def page_pregnancy_record(book, sheet, title):
    book.use(S_HIST, S_MED)
    box = BookBox(title, M)
    book.p2_summary = make_label("", "bookNote")
    book.p2_summary.setWordWrap(True)
    box.body.addWidget(book.p2_summary)
    box.body.addWidget(sub_title("Obstetric history", M))
    keys = ["year", "outcome", "dtype", "weight", "weeks", "preterm",
            "retained", "pre_ecl", "aph", "pph", "other"]
    headers = [f"Pregnancy {n}" for n in range(1, 7)]
    box.body.addWidget(TransposedTable(book.fs, S_HIST, keys, headers, M))

    box.body.addWidget(sub_title("Medical history", M))
    box.body.addWidget(grid_for(
        book, S_MED, ["diabetes", "diabetes_type", "transfusion",
                      "transfusion_reason", "sickle", "cardiac", "surgery",
                      "surgery_details", "meds", "meds_details", "other"],
        M))
    sheet.body.addWidget(box)


def page_anc(book, sheet, title):
    book.use(S_PREG, S_ANC, S_PREV)
    box = BookBox(title, M)
    box.body.addWidget(sub_title("Current pregnancy and birth preparedness",
                                 M))
    box.body.addWidget(grid_for(
        book, S_PREG, ["first", "donor", "donor_phone", "plan", "remarks"],
        M))
    box.body.addWidget(sub_title("ANC visits", M))
    keys = ["date", "weeks", "weight", "bp", "pulse", "temp", "fhr",
            "fundal", "protein", "sugar", "remarks", "staff"]
    headers = [f"ANC {n}" for n in range(1, 9)]
    box.body.addWidget(TransposedTable(book.fs, S_ANC, keys, headers, M))
    box.body.addWidget(sub_title("Preventive services at ANC", M))
    box.body.addWidget(table_for(
        book, S_PREV, ["name", "date", "dose", "remarks", "staff"], M))
    sheet.body.addWidget(box)


def page_treatment_m(book, sheet, title):
    box = BookBox(title, M)
    box.body.addWidget(table_for(
        book, S_TM, ["date", "facility", "signs", "bp", "pulse", "resp",
                     "temp", "diagnosis", "treatment", "staff"], M))
    sheet.body.addWidget(box)


def page_referral_m(book, sheet, title):
    book.use(S_RM)
    box = BookBox(title, M)
    box.body.addWidget(sub_title("Patient", M))
    g = FieldGrid(book.fs, 2, M)
    for key, label in (("id_facility", "Facility"), ("id_name", "Patient's name"),
                       ("id_age", "Age"), ("id_address", "Address"),
                       ("id_phone", "Mobile"), ("id_cp_name", "Next of kin")):
        g.add(key, label, display_box())
    box.body.addWidget(g)
    box.body.addWidget(sub_title("Referral note and feed back note", M))
    box.body.addWidget(table_for(
        book, S_RM, ["date", "by", "to", "urgency", "reason", "status",
                     "feedback", "staff"], M))
    box.body.addWidget(note_label(
        "Blood pressure, pulse, respiration, temperature and the "
        "treatment given are in the treatment records (Page 4)."))
    sheet.body.addWidget(box)


def page_delivery_mother(book, sheet, title):
    book.use(S_DEL, S_P1)
    box = BookBox(title, M)
    box.body.addWidget(sub_title("Delivery outcome", M))
    g = FieldGrid(book.fs, 2, M)
    g.add(S_DEL.k(0, "facility"), "Name of facility",
          widget_for(S_DEL.col("facility")))
    g.add(S_DEL.k(0, "staff"), "Birth attendant",
          widget_for(S_DEL.col("staff")))
    g.add(S_DEL.k(0, "date"), "Date of delivery", make_date())
    g.add(S_DEL.k(0, "time"), "Time of delivery", make_text("HH:MM"))
    g.add(S_DEL.k(0, "weeks"), "Weeks of pregnancy",
          widget_for(S_DEL.col("weeks")))
    for key in ("labour", "type", "pph", "retained", "tear", "infection",
                "other", "remarks"):
        col = S_DEL.col(key)
        g.add(S_DEL.k(0, key), col.label, widget_for(col),
              full_row=col.note)
    box.body.addWidget(g)

    box.body.addWidget(sub_title("Mother's condition at discharge (PNC1)", M))
    box.body.addWidget(grid_for(
        book, S_P1, ["date", "bp", "pulse", "uterus", "lochia", "breast",
                     "iron", "fpc", "fpm", "staff", "remarks"], M))
    sheet.body.addWidget(box)


def page_delivery_baby(book, sheet, title):
    book.use(S_DEL, S_NB)
    box = BookBox(title, C)
    box.body.addWidget(sub_title("Delivery outcome", C))
    box.body.addWidget(grid_for(book, S_DEL, ["babies", "sex"], C))
    box.body.addWidget(sub_title("Baby's condition at birth", C))
    box.body.addWidget(grid_for(
        book, S_NB, ["weight", "length", "head", "apgar1", "apgar5", "malf",
                     "malf_details", "vitk", "eye", "cord", "skin"], C))
    box.body.addWidget(sub_title("Baby's condition at discharge (PNC1)", C))
    box.body.addWidget(grid_for(
        book, S_NB, ["discharge", "bf", "remarks"], C))
    box.body.addWidget(note_label(
        "A baby's record is created by the health giver when the birth "
        "is registered, so these fields stay locked until then."))
    sheet.body.addWidget(box)


def page_pnc_mother(book, sheet, title):
    book.use(S_PM)
    box = BookBox(title, M)
    keys = ["date", "weight", "bp", "pulse", "protein", "sugar", "lochia",
            "uterus", "breast", "iron", "fpc", "fpm", "remarks", "staff"]
    box.body.addWidget(TransposedTable(
        book.fs, S_PM, keys, ["PNC2  (3-7 days)", "PNC3  (6 weeks)"], M))
    sheet.body.addWidget(with_tips(box, TipsPanel(["family_planning"], M)))


def page_pnc_baby(book, sheet, title):
    book.use(S_BP)
    box = BookBox(title, C)
    keys = ["date", "hr", "rr", "temp", "bf", "jaundice", "head", "eye",
            "abdomen", "hip", "back", "cord", "skin", "dbs", "remarks",
            "next", "staff"]
    box.body.addWidget(TransposedTable(
        book.fs, S_BP, keys,
        ["PNC2  (3 days)", "PNC3  (7 days)", "PNC4  (4 weeks)",
         "PNC5  (6 weeks)"], C))
    sheet.body.addWidget(box)


def build_mother_pages(book):
    book.add_page("Cover  -  Maternal Health Handbook", "M", page_cover_m,
                  numbered=False)
    book.add_page("Family Identification", "M", page_family_id)
    book.add_page("Pregnancy Record, Obstetric and Medical History", "M",
                  page_pregnancy_record)
    book.add_page("ANC Visits and Preventive Services", "M", page_anc)
    book.add_page("Medical Treatment Records in Pregnancy", "M",
                  page_treatment_m)
    book.add_page("Referral Note and Feed Back Note (Maternal)", "M",
                  page_referral_m)
    book.add_page("Delivery and PNC1: Mother", "M", page_delivery_mother)
    book.add_page("Delivery and PNC1: Baby", "M", page_delivery_baby,
                  needs_child=True)
    book.add_page("Postnatal Care Records: Mother", "M", page_pnc_mother)
    book.add_page("Postnatal Care Records: Baby", "M", page_pnc_baby,
                  needs_child=True)


# ----------------------------------------------------------------------
# MY BOOK: password gate, edit code, Update button
# ----------------------------------------------------------------------
class BookPage(QWidget):
    def __init__(self):
        super().__init__()
        self.pid = None
        self.unlocked = False
        self.editing = False
        self.edit_ctx = None          # set when a correct edit code is entered
        self.ctx = None
        self.child_id = None
        self.counter = 0
        self.sects = []
        self.entries = []
        self.p2_summary = None
        self.fs = BookFieldSet()

        refresh_lookups()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.stack.setObjectName("pageStack")
        root.addWidget(self.stack)
        self.stack.addWidget(self._build_gate())
        self.stack.addWidget(self._build_book())
        self.fs.changed.connect(self._dirty_changed)
        self.fs.load({})

    # -- building ---------------------------------------------------------------
    def _build_gate(self):
        page = PageBase()
        card = make_card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(10)
        lay.addWidget(make_label("My Book is locked", "cardTitle"))
        note = make_label(
            "Enter your password to open your health book. This keeps your "
            "record private if someone else is holding your device. The "
            "book locks again every time you leave this section.", "hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.gate_pw = QLineEdit()
        self.gate_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.gate_pw.setPlaceholderText("Your password")
        self.gate_pw.setMaximumWidth(360)
        self.gate_pw.returnPressed.connect(self._open_book)
        lay.addWidget(self.gate_pw)
        open_btn = hand(QPushButton("Open My Book"))
        open_btn.setObjectName("primaryBtn")
        open_btn.clicked.connect(self._open_book)
        lay.addWidget(open_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        page.body.addWidget(card)
        page.body.addStretch(1)
        return page

    def _build_book(self):
        holder = QWidget()
        holder.setObjectName("pageInner")
        v = QVBoxLayout(holder)
        v.setContentsMargins(20, 12, 20, 8)
        v.setSpacing(8)

        nav = QHBoxLayout()
        nav.setSpacing(8)
        self.prev_btn = hand(QPushButton("Previous"))
        self.prev_btn.setObjectName("smallBtn")
        self.page_combo = QComboBox()
        self.page_combo.setMinimumWidth(460)
        self.next_btn = hand(QPushButton("Next"))
        self.next_btn.setObjectName("smallBtn")
        nav.addWidget(self.prev_btn)
        nav.addWidget(self.page_combo)
        nav.addWidget(self.next_btn)
        nav.addStretch(1)
        v.addLayout(nav)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.state_label = make_label("", "hint")
        self.state_label.setWordWrap(True)
        row.addWidget(self.state_label, 1)
        self.request_btn = hand(QPushButton("Request edit code"))
        self.request_btn.setObjectName("smallBtn")
        self.enter_btn = hand(QPushButton("Enter edit code"))
        self.enter_btn.setObjectName("primaryBtn")
        self.update_btn = hand(QPushButton("Update"))
        self.update_btn.setObjectName("updateBtn")
        for button in (self.request_btn, self.enter_btn, self.update_btn):
            row.addWidget(button)
        v.addLayout(row)

        self.child_bar = QWidget()
        cb = QHBoxLayout(self.child_bar)
        cb.setContentsMargins(0, 0, 0, 0)
        cb.addWidget(make_label("Baby / child:", "fieldLabel"))
        self.child_combo = QComboBox()
        self.child_combo.setMinimumWidth(260)
        cb.addWidget(self.child_combo)
        self.child_note = make_label("", "hint")
        cb.addWidget(self.child_note)
        cb.addStretch(1)
        v.addWidget(self.child_bar)

        self.sheets = QStackedWidget()
        self.sheets.setObjectName("pageStack")
        v.addWidget(self.sheets, 1)

        build_mother_pages(self)
        build_child_pages(self)           # written in Part 3

        self.page_combo.currentIndexChanged.connect(self._goto)
        self.prev_btn.clicked.connect(
            lambda: self.page_combo.setCurrentIndex(
                self.page_combo.currentIndex() - 1))
        self.next_btn.clicked.connect(
            lambda: self.page_combo.setCurrentIndex(
                self.page_combo.currentIndex() + 1))
        self.child_combo.currentIndexChanged.connect(self._child_picked)
        self.request_btn.clicked.connect(self._request_code)
        self.enter_btn.clicked.connect(self._enter_code)
        self.update_btn.clicked.connect(self._update)
        self.page_combo.setCurrentIndex(0)
        self._goto(0)
        return holder

    def add_page(self, title, letter, builder, needs_child=False,
                 numbered=True):
        """Pages are numbered 1, 2, 3 ... through the whole book, with the
        section letter: Page 1 (M), Page 10 (C). Covers are not numbered."""
        if numbered:
            self.counter += 1
            full = f"Page {self.counter} ({letter})  -  {title}"
        else:
            full = title
        sheet = PageBase()
        builder(self, sheet, full)
        sheet.body.addStretch(1)
        self.sheets.addWidget(sheet)
        self.entries.append({"title": full, "child": needs_child})
        self.page_combo.addItem(full)

    def use(self, *sects):
        for sect in sects:
            if sect not in self.sects:
                self.sects.append(sect)

    # -- navigation ---------------------------------------------------------------
    def _goto(self, index):
        if index < 0 or index >= len(self.entries):
            return
        self.sheets.setCurrentIndex(index)
        self.child_bar.setVisible(self.entries[index]["child"])
        self.prev_btn.setEnabled(index > 0)
        self.next_btn.setEnabled(index < len(self.entries) - 1)

    def _child_picked(self, index):
        self.child_id = self.child_combo.currentData()
        if self.unlocked and not self.editing:
            self._load()

    def _fill_child_combo(self):
        self.child_combo.blockSignals(True)
        self.child_combo.clear()
        for child in self.ctx.children:
            self.child_combo.addItem(child["child_name"], child["child_id"])
        if self.ctx.child:
            self.child_combo.setCurrentIndex(
                self.child_combo.findData(self.ctx.child["child_id"]))
            self.child_note.setText("")
        else:
            self.child_combo.addItem("No child registered", None)
            self.child_note.setText(
                "Children are registered by your health giver after "
                "delivery.")
        self.child_combo.blockSignals(False)
        self.child_id = self.ctx.child["child_id"] if self.ctx.child else None

    # -- password gate ------------------------------------------------------------
    def _open_book(self):
        text = self.gate_pw.text()
        if not text:
            error_box(self.window(), "Please enter your password.")
            return
        try:
            db.check_password(self.pid, text, wrong_text="Wrong Password")
        except StorageError as err:
            error_box(self.window(), str(err))
            self.gate_pw.clear()
            return
        self.gate_pw.clear()
        self.unlocked = True
        self.refresh()

    # -- loading --------------------------------------------------------------------
    def refresh(self):
        if self.pid is None:
            return
        if not self.unlocked:
            self.stack.setCurrentIndex(0)
            return
        self.stack.setCurrentIndex(1)
        if not self.editing:
            self._load()
        self._update_edit_ui()

    def on_data_changed(self):
        """Another program saved something (e.g. the admin approved a code)."""
        if self.pid is None or not self.unlocked:
            return
        if not self.editing:
            self._load()
        self._update_edit_ui()

    def _load(self):
        refresh_lookups()
        self.ctx = BookContext(self.pid, self.child_id)
        self._fill_child_combo()
        values = identity_values(self.ctx)
        fixed = set()
        for sect in self.sects:
            sect.load(self.ctx, values)
            fixed |= sect.fixed_keys(self.ctx)
        self.fs.fixed = fixed
        self.fs.load(values)
        self.fs.set_editable(self.editing)
        if self.p2_summary is not None:
            self.p2_summary.setText(p2_summary_text(self.ctx))
        self.child_combo.setEnabled(not self.editing)

    # -- edit code and Update button -----------------------------------------------
    def _dirty_changed(self, dirty):
        self.update_btn.setEnabled(bool(dirty) and self.editing)

    def _update_edit_ui(self):
        self.child_combo.setEnabled(not self.editing)
        if self.editing:
            self.state_label.setText(
                "Editing is open. Change what you need, then press Update.")
            self.request_btn.setVisible(False)
            self.enter_btn.setVisible(False)
            self.update_btn.setVisible(True)
            self.update_btn.setEnabled(self.fs.is_dirty())
            return
        self.update_btn.setVisible(False)
        self.enter_btn.setVisible(False)
        self.request_btn.setVisible(True)
        self.request_btn.setEnabled(True)
        try:
            state = db.edit_state(self.pid)
        except StorageError:
            return
        status = state["status"]
        if not state["in_consultation"]:
            text = ("Read-only. Updating needs an appointment in "
                    "consultation: the patient and the care giver must both "
                    "be checked in by the receptionist.")
        elif status == "Requested":
            text = "Waiting for the admin to approve the edit code..."
            self.request_btn.setEnabled(False)
        elif status == "Approved":
            text = "The edit code is ready. Enter it to start updating."
            self.request_btn.setVisible(False)
            self.enter_btn.setVisible(True)
        else:
            text = (f"Read-only. In consultation with "
                    f"{state['caregiver_name']}. Request an edit code to "
                    "update the book.")
        self.state_label.setText(text)

    def _request_code(self):
        try:
            status = db.request_edit_code(self.pid)
        except StorageError as err:
            error_box(self.window(), str(err))
            self._update_edit_ui()
            return
        if status == "Approved":
            info_box(self.window(), "Code Generated\n\nThe edit code was sent "
                     "to your reminders.")
        else:
            info_box(self.window(), "Request Sent\n\nThe admin will approve "
                     "the code once both of you are checked in.")
        self._update_edit_ui()

    def _enter_code(self):
        found = {}

        def check(text):
            try:
                found["result"] = db.use_edit_code(self.pid, text)
            except StorageError as err:
                return str(err)
            return ""

        value = prompt_text(self.window(), "Edit code",
                            "Enter the 4-digit edit code.", max_len=4,
                            digits_only=True, check=check)
        if value is None:
            self._update_edit_ui()
            return
        self.edit_ctx = found["result"]
        self.editing = True
        self.fs.set_editable(True)
        self._update_edit_ui()

    # -- saving ------------------------------------------------------------------------
    def _update(self):
        if not self.fs.is_dirty():
            return
        try:
            self._save()
        except (BookError, StorageError) as err:
            error_box(self.window(), str(err))
            return
        info_box(self.window(), "Record Updated")

    def _create_pregnancy(self):
        numbers = [h["pregnancy_number"] for h in self.ctx.history] + [0]
        db.insert("pregnancy", {
            "patient_id": self.ctx.patient_id,
            "pregnancy_number": max(numbers) + 1,
            "first_visit_date": None, "estimated_delivery_date": None,
            "pregnancy_status": "active", "birth_preparedness_plan": None,
            "blood_donor_name": None, "blood_donor_phone": None,
            "remarks": None, "created_at": NOW()})
        self.ctx = BookContext(self.pid, self.child_id)

    def _save(self):
        values = self.fs.values()
        dirty = set(self.fs.changed_keys())
        caregiver = self.edit_ctx["caregiver_id"] if self.edit_ctx else None
        user_id = self.ctx.user["user_id"]
        # The audit trail names the care giver of this consultation
        db.set_actor(caregiver or user_id)
        try:
            if self.ctx.pregnancy is None and any(
                    s.needs_pregnancy and s.touched(dirty)
                    for s in self.sects):
                self.ctx.pregnancy_id = 0       # dry run: check typing first
                for sect in self.sects:
                    sect.plan(self.ctx, values, dirty, caregiver)
                self._create_pregnancy()
            ops = []
            for sect in self.sects:
                ops.extend(sect.plan(self.ctx, values, dirty, caregiver))
            for op, table, row_id, data in ops:
                if op == "update":
                    db.update(table, row_id, **data)
                else:
                    db.insert(table, data)
        finally:
            db.set_actor(user_id)
        self._load()

    # -- leaving the book ----------------------------------------------------------------
    def allow_leave(self):
        """False = stay. Asks to save when something was changed."""
        if not (self.unlocked and self.editing and self.fs.is_dirty()):
            return True
        if ask_save_changes(self.window()):
            try:
                self._save()
            except (BookError, StorageError) as err:
                error_box(self.window(), str(err))
                return False
            info_box(self.window(), "Record Updated")
        return True

    def on_leave(self):
        """The book locks. Next time the password and a new code are needed."""
        self.unlocked = False
        self.editing = False
        self.edit_ctx = None
        self.fs.set_editable(False)
        self.fs.load({})
        self.gate_pw.clear()
        self.page_combo.setCurrentIndex(0)
        self.stack.setCurrentIndex(0)
# ======================================================================
# PART 3 of 3: MY BOOK - child pages (Pages 10 to 16 (C)),
#              main window and main()
# ======================================================================
from PyQt6.QtCore import QPointF, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor

from mchms_common import (
    BOOK_BLUE, BOOK_BLUE_LIGHT, NAVY, GREY_TEXT, set_widget_value,
)


# ----------------------------------------------------------------------
# Fix for Part 2: the same display field can sit on several pages
# (cover, Page 1, referral). This class fills every copy.
# It is defined later in the file, so BookPage uses this one.
# ----------------------------------------------------------------------
class BookFieldSet(FieldSet):
    def __init__(self):
        super().__init__()
        self.fixed = set()
        self.mirrors = {}

    def register(self, key, widget):
        if key in self.widgets:
            self.mirrors.setdefault(key, []).append(widget)
            return widget
        return super().register(key, widget)

    def load(self, data=None):
        super().load(data)
        data = data or {}
        for key, widgets in self.mirrors.items():
            for widget in widgets:
                set_widget_value(widget, data.get(key, ""))

    def set_editable(self, editable):
        for key, widget in self.widgets.items():
            locked = key in self.fixed or key.startswith("id_")
            widget.setEnabled(bool(editable) and not locked)


# ----------------------------------------------------------------------
# Small helpers for the child pages
# ----------------------------------------------------------------------
DOSES = db.vaccine_doses()          # the 13 rows of the Immunization page
CHARTS = []                         # (chart widget, sub-title) pairs
FLAG_OPTIONS = ["Negative", "Positive", "Indeterminate"]


def age_label(days):
    if days == 0:
        return "At birth"
    if days < 90:
        return f"{days // 7} weeks"
    return f"{round(days / 30.4375)} months"


def age_between(dob_iso, day_iso):
    try:
        a = date.fromisoformat(str(dob_iso)[:10])
        b = date.fromisoformat(str(day_iso)[:10])
    except ValueError:
        return ""
    months = (b.year - a.year) * 12 + b.month - a.month
    if b.day < a.day:
        months -= 1
    if months < 0:
        return ""
    return f"{months} months" if months < 24 else f"{months // 12} years"


def add_cols(grid, sect, keys):
    for key in keys:
        col = sect.col(key)
        grid.add(sect.k(0, key), col.label, widget_for(col),
                 full_row=col.note)


def tips_strip(keys, theme):
    """Information panels in a row under a wide table."""
    holder = QWidget()
    lay = QHBoxLayout(holder)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(16)
    for key in keys:
        lay.addWidget(TipsPanel([key], theme), 0, Qt.AlignmentFlag.AlignTop)
    lay.addStretch(1)
    return holder


# ----------------------------------------------------------------------
# Child sections (only fields that have a database column)
# ----------------------------------------------------------------------
def has_child(ctx):
    return ctx.child is not None


def chid_after_load(ctx, slot, row, values):
    nb = ctx.newborn or {}
    weight, head = nb.get("birth_weight"), nb.get("head_circumference_cm")
    values[S_CHID.k(0, "bweight")] = "" if weight is None else str(weight)
    values[S_CHID.k(0, "bhead")] = "" if head is None else str(head)


S_CHID = Sect("ch", "child", "Child", [
    Col("first", "date_first_seen", "date", "Date first seen"),
    Col("cert", "birth_certificate_number", label="Birth certificate number"),
    Col("bweight", None, "calc", "Weight at birth (kg)"),
    Col("bhead", None, "calc", "Head circumference (cm)"),
    Col("place", "place_of_birth", label="Place of birth"),
    Col("town", "town", label="Village / Town"),
    Col("chiefdom", "chiefdom", label="Chiefdom"),
    Col("district", "district", label="District"),
], rows=lambda c: [c.child] if c.child else [], can_insert=False,
    available=has_child, after_load=chid_after_load)

S_FLAG = Sect("fl", "child_risk_flag", "Special attention", [
    Col("low", "low_birth_weight", "bool", "Birth weight less than 2.5 kg"),
    Col("interval", "birth_interval_less_than_2_years", "bool",
        "Birth interval less than 2 years"),
    Col("multiple", "multiple_birth", "bool", "Multiple birth (twins)"),
    Col("teen", "teen_parent", "bool", "Teenage parent"),
    Col("single", "single_parent", "bool", "Single parent"),
    Col("sibling_mal", "malnourished_sibling", "bool", "Malnourished sibling"),
    Col("maternal", "maternal_death", "bool", "Maternal death"),
    Col("sibling_death", "sibling_death", "bool", "Any sibling death"),
    Col("other", "other_risk_factor", label="Other"),
], rows=lambda c: [c.flags] if c.flags else [], available=has_child,
    defaults={"created_at": NOW}, base=lambda c, s: base_baby(c, s))


def check_hiv(ctx, slot, cols, values):
    if (cols["art_start_date"] and cols["art_referral_date"]
            and cols["art_start_date"] < cols["art_referral_date"]):
        raise BookError("the ART start date cannot be before the referral "
                        "date.")


def hiv_after_load(ctx, slot, row, values):
    age = ""
    if ctx.child and row and row.get("art_start_date"):
        age = age_between(ctx.child["date_of_birth"], row["art_start_date"])
    values[S_HIV.k(0, "art_age")] = age


S_HIV = Sect("hv", "hiv_exposed_followup", "Exposed child", [
    Col("pcr_date", "pcr_test_date", "date", "PCR test date (6 weeks)"),
    Col("pcr_result", "pcr_result", label="PCR result",
        options=FLAG_OPTIONS),
    Col("r9_date", "rapid_test_9_months_date", "date",
        "Rapid test date (9 months)"),
    Col("r9_result", "rapid_test_9_months_result",
        label="Rapid test result (9 months)", options=FLAG_OPTIONS),
    Col("r18_date", "rapid_test_18_months_date", "date",
        "Rapid test date (18 months)"),
    Col("r18_result", "rapid_test_18_months_result",
        label="Rapid test result (18 months)", options=FLAG_OPTIONS),
    Col("cotri", "cotrimoxazole_given", "bool", "Cotrimoxazole given (N/Y)"),
    Col("art_ref", "art_referral_date", "date", "Date baby referred for ART"),
    Col("art_start", "art_start_date", "date", "Date of initiation of ART"),
    Col("art_age", None, "calc", "Age at initiation of ART"),
    Col("remarks", "remarks", label="Remarks", note=True),
], rows=lambda c: [c.hiv] if c.hiv else [], available=has_child,
    base=lambda c, s: base_baby(c, s), check=check_hiv,
    after_load=hiv_after_load)


# ---- Immunization and supplement: one row per dose of the schedule ----
class SchedSect(Sect):
    """Slot n is the n-th dose of vaccine_schedule."""

    def find(self, ctx, slot):
        sid = DOSES[slot]["schedule_id"]
        mine = [r for r in ctx.vacc if r["schedule_id"] == sid]
        for status in ("Administered", "Approved", "Requested"):
            for row in mine:
                if row["administration_status"] == status:
                    return row
        return None


def imm_base(ctx, slot):
    base = dict(base_baby(ctx, slot))
    base["vaccine_id"] = DOSES[slot]["vaccine_id"]
    base["schedule_id"] = DOSES[slot]["schedule_id"]
    return base


def imm_pack(ctx, slot, values, dirty):
    key = S_IMM.k(slot, "date")
    if key in dirty and values.get(key, "").strip():
        return {"administration_status": "Administered",
                "dose_number_given": DOSES[slot]["dose_number"]}
    return {}


def imm_check(ctx, slot, cols, values):
    given, nxt = cols["administered_date"], cols["next_visit_date"]
    if given and nxt and nxt < given:
        raise BookError("the next visit cannot be before the date given.")


S_IMM = SchedSect("im", "vaccination_record", "Immunization row", [
    Col("date", "administered_date", "date", "Date given", required=True),
    Col("batch", "batch_number", label="Batch no."),
    Col("facility", "facility_id", "fac", "Place given"),
    Col("staff", "administered_by", "staff", "Vaccinator name"),
    Col("next", "next_visit_date", "date", "Date of next visit"),
    Col("notes", "observation_notes", label="Observation note (after "
        "vaccination)"),
], slots=len(DOSES), available=has_child, base=imm_base, pack=imm_pack,
    check=imm_check, defaults={"patient_id": None, "created_at": NOW})


# ---- Growth records and the weight-for-age chart ----------------------
def check_gr(ctx, slot, cols, values):
    day = cols["record_date"]
    if cols["next_visit_date"] and day and cols["next_visit_date"] < day:
        raise BookError("the next visit cannot be before the record date.")
    if day:
        for other in range(S_GR.slots):
            if other != slot and values.get(S_GR.k(other, "date")) == day:
                raise BookError("there is already a record for this date.")


def growth_after_load(ctx, slot, row, values):
    if slot != 0:
        return
    child = ctx.child
    sex = ""
    if child:
        sex = "BOYS" if child["sex"] == "Male" else "GIRLS"
    for chart, sub in CHARTS:
        points = []
        if child:
            dob = date.fromisoformat(child["date_of_birth"][:10])
            for rec in ctx.growth:
                if rec.get("weight_kg") is None:
                    continue
                day = date.fromisoformat(str(rec["record_date"])[:10])
                points.append(((day - dob).days / 30.4375,
                               float(rec["weight_kg"])))
        chart.set_data(points, f"Weight-for-age {sex}".strip() + f"   -   {sub}")


S_GR = Sect("gr", "growth_record", "Growth record", [
    Col("date", "record_date", "date", "Date", required=True),
    Col("weight", "weight_kg", "dec", "Weight (kg)", 0.1, 60),
    Col("height", "height_cm", "dec", "Height (cm)", 20, 140),
    Col("wfh", "weight_for_height_zscore", "dec", "Weight-for-height z", -10,
        10),
    Col("wfa", "weight_for_age_zscore", "dec", "Weight-for-age z", -10, 10),
    Col("muac", "muac_status", label="MUAC", options=["Green", "Yellow",
                                                      "Red"]),
    Col("oedema", "oedema", "bool", "Oedema (N/Y)"),
    Col("remarks", "remarks", label="Remarks"),
    Col("next", "next_visit_date", "date", "Date of next visit"),
    STAFF_COL,
], slots=8, rows=lambda c: c.growth, available=has_child,
    base=lambda c, s: base_baby(c, s), check=check_gr,
    after_load=growth_after_load)

# ---- Child treatment, referral, breastfeeding -------------------------
S_TC = Sect("tc", "treatment_record", "Treatment record", [
    Col("date", "treatment_date", "date", "Date", required=True),
    Col("facility", "facility_id", "fac", "Facility name"),
    Col("signs", "signs_and_symptoms", label="Signs / symptoms"),
    Col("bp", "blood_pressure", label="BP (mmHg)"),
    Col("pulse", "pulse_rate", "int", "Pulse (b/min)", 30, 220),
    Col("resp", "respiration_rate", "int", "Respiration (b/min)", 5, 80),
    Col("temp", "temperature", "dec", "Temp (°C)", 30, 45),
    Col("dehyd", "dehydration_status", label="Dehydration",
        options=["None", "Some", "Severe"]),
    Col("diagnosis", "diagnosis", label="Diagnosis / classification"),
    Col("treatment", "treatment_given", label="Treatment"),
    STAFF_COL,
], slots=6, rows=lambda c: c.treat_c, available=has_child,
    base=lambda c, s: base_baby(c, s))

S_RC = Sect("rc", "referral", "Referral", [
    Col("date", "referral_date", "tsdate", "Date"),
    Col("by", "referred_by_facility", "fac", "Referred from (facility)"),
    Col("to", "referred_to_facility", "fac", "Referred to (facility)",
        required=True, options="ref"),
    Col("urgency", "urgency_level", label="Urgency", options=URGENCY),
    Col("reason", "referral_reason", label="Reason / diagnosis",
        required=True),
    Col("status", "referral_status", label="Status", options=REF_STATUS),
    Col("feedback", "feedback_notes", label="Feed back note"),
    Col("staff", "caregiver_id", "staff", "Referred by (care giver)"),
], slots=3, rows=lambda c: c.ref_c, available=has_child, check=check_ref,
    defaults={"referral_date": NOW, "urgency_level": "Normal",
              "referral_status": "Pending"},
    base=lambda c, s: base_baby(c, s))


def check_bf(ctx, slot, cols, values):
    if (cols["exclusive_breastfeeding"]
            and cols["complementary_feeding_started"]):
        raise BookError("a baby cannot be exclusively breastfed and on "
                        "complementary feeding in the same month.")


S_BF = Sect("bf", "breastfeeding_record", "Month", [
    Col("excl", "exclusive_breastfeeding", "bool",
        "Exclusive breastfeeding (N/Y)"),
    Col("comp", "complementary_feeding_started", "bool",
        "Complementary feeding started (N/Y)"),
    Col("remarks", "feeding_remarks", label="Remarks"),
    Col("date", "recorded_date", "date", "Date recorded"),
], slots=25, rows=lambda c: c.breast, number_col="month_number",
    number_start=0, available=has_child, check=check_bf,
    defaults={"recorded_date": TODAY},
    base=lambda c, s: dict(base_baby(c, s), month_number=s))


# ----------------------------------------------------------------------
# Weight-for-age chart (the child's own recorded weights)
# ----------------------------------------------------------------------
def month_text(m):
    if m == 0:
        return "Birth"
    if m < 12:
        return f"{m} m"
    if m % 12 == 0:
        return f"{m // 12} yr" + ("s" if m > 12 else "")
    return f"{m // 12}y {m % 12}m"


class WeightChart(QWidget):
    """Grid like the book's chart. Only recorded weights are drawn: the
    standard reference lines are not stored in the database."""

    def __init__(self, months_lo, months_hi, kg_lo, kg_hi):
        super().__init__()
        self.mlo, self.mhi = months_lo, months_hi
        self.klo, self.khi = kg_lo, kg_hi
        self.points = []
        self.title = ""
        self.setMinimumHeight(340)

    def set_data(self, points, title):
        self.points = [(m, kg) for m, kg in sorted(points)
                       if self.mlo <= m <= self.mhi
                       and self.klo <= kg <= self.khi]
        self.title = title
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(tc("plot_bg")))
        left, right, top, bottom = 58, 18, 40, 54
        plot = QRectF(left, top, max(10, self.width() - left - right),
                      max(10, self.height() - top - bottom))

        font = p.font()
        font.setBold(True)
        font.setPixelSize(15)
        p.setFont(font)
        p.setPen(QColor(tc("title")))
        p.drawText(QRectF(left, 6, plot.width(), 28),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   self.title)

        font.setBold(False)
        font.setPixelSize(11)
        p.setFont(font)
        p.fillRect(plot, QColor(tc("book_blue_light")))

        def x_of(m):
            return plot.left() + (m - self.mlo) / (self.mhi - self.mlo) \
                * plot.width()

        def y_of(kg):
            return plot.bottom() - (kg - self.klo) / (self.khi - self.klo) \
                * plot.height()

        p.setPen(QPen(QColor(tc("plot_grid")), 1))
        for m in range(self.mlo, self.mhi + 1):
            p.drawLine(QPointF(x_of(m), plot.top()),
                       QPointF(x_of(m), plot.bottom()))
        for kg in range(self.klo, self.khi + 1):
            p.drawLine(QPointF(plot.left(), y_of(kg)),
                       QPointF(plot.right(), y_of(kg)))

        p.setPen(QPen(QColor(tc("plot_axis")), 1.5))
        for m in range(self.mlo, self.mhi + 1, 6):
            p.drawLine(QPointF(x_of(m), plot.top()),
                       QPointF(x_of(m), plot.bottom()))
        for kg in range(self.klo, self.khi + 1, 2):
            p.drawLine(QPointF(plot.left(), y_of(kg)),
                       QPointF(plot.right(), y_of(kg)))

        p.setPen(QColor(tc("plot_text")))
        for m in range(self.mlo, self.mhi + 1, 6):
            p.drawText(QRectF(x_of(m) - 40, plot.bottom() + 4, 80, 18),
                       Qt.AlignmentFlag.AlignHCenter
                       | Qt.AlignmentFlag.AlignTop, month_text(m))
        for kg in range(self.klo, self.khi + 1, 2):
            p.drawText(QRectF(20, y_of(kg) - 9, left - 26, 18),
                       Qt.AlignmentFlag.AlignRight
                       | Qt.AlignmentFlag.AlignVCenter, str(kg))
        p.drawText(QRectF(left, self.height() - 24, plot.width(), 20),
                   Qt.AlignmentFlag.AlignCenter,
                   "Age (completed months and years)")
        p.save()
        p.translate(12, plot.center().y())
        p.rotate(-90)
        p.drawText(QRectF(-60, -10, 120, 20), Qt.AlignmentFlag.AlignCenter,
                   "Weight (kg)")
        p.restore()

        p.setPen(QPen(QColor(BOOK_BLUE), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(plot)

        if not self.points:
            p.setPen(QColor(tc("grey")))
            p.drawText(plot, Qt.AlignmentFlag.AlignCenter,
                       "No weights recorded yet")
            return

        coords = [QPointF(x_of(m), y_of(kg)) for m, kg in self.points]
        p.setPen(QPen(QColor(tc("title")), 2))
        for a, b in zip(coords, coords[1:]):
            p.drawLine(a, b)
        p.setBrush(QColor(tc("title")))
        for (m, kg), pt in zip(self.points, coords):
            p.drawEllipse(pt, 4.5, 4.5)
            p.drawText(QRectF(pt.x() - 26, pt.y() - 24, 52, 16),
                       Qt.AlignmentFlag.AlignCenter, f"{kg:g}")


class DoseTable(QWidget):
    """Age | Vaccine | Date given | Batch no. | Place | Vaccinator |
    Next visit | Observation note, one row per dose of the schedule."""

    def __init__(self, fs, sect, keys, theme):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(4)
        heads = ["Age", "Vaccine"] + [sect.col(k).label for k in keys]
        for c, text in enumerate(heads):
            head = make_label(text, "tableHead", Qt.AlignmentFlag.AlignCenter)
            head.setProperty("theme", theme)
            head.setWordWrap(True)
            grid.addWidget(head, 0, c)
            if c >= 2:
                grid.setColumnStretch(c, 1)
        for slot, dose in enumerate(DOSES):
            age = make_label(age_label(dose["recommended_age_days"]),
                             "rowLabel")
            vaccine = make_label(
                f"{dose['vaccine_name']} {dose['dose_number']}", "rowLabel")
            for label in (age, vaccine):
                label.setProperty("theme", theme)
            grid.addWidget(age, slot + 1, 0)
            grid.addWidget(vaccine, slot + 1, 1)
            for c, key in enumerate(keys):
                widget = widget_for(sect.col(key), compact=True)
                fs.register(sect.k(slot, key), widget)
                grid.addWidget(widget, slot + 1, c + 2)


# ----------------------------------------------------------------------
# Child pages
# ----------------------------------------------------------------------
def page_cover_c(book, sheet, title):
    box = BookBox("Ministry of Health and Sanitation  -  Child Health "
                  "Handbook", C)
    grid = FieldGrid(book.fs, 1, C)
    for key, label in (("id_c_name", "Name"), ("id_c_sex", "Sex"),
                       ("id_c_dob", "Date of Birth"),
                       ("id_c_address", "Address"),
                       ("id_c_facility", "Name of Health Facility")):
        grid.add(key, label, display_box())
    box.body.addWidget(grid)
    box.body.addWidget(note_label(
        "The facility shown is the one on the mother's account. Use the "
        "Baby / child box above to see another child."))
    sheet.body.addWidget(box)


def page_child_id(book, sheet, title):
    book.use(S_CHID, S_FLAG)
    box = BookBox(title, C)
    box.body.addWidget(sub_title("Child identification", C))
    g = FieldGrid(book.fs, 2, C)
    add_cols(g, S_CHID, ["first"])
    g.add("id_c_regno", "Birth registration number", display_box())
    add_cols(g, S_CHID, ["cert"])
    g.add("id_c_name", "Name of child", display_box())
    add_cols(g, S_CHID, ["bweight", "bhead", "place", "town", "chiefdom",
                         "district"])
    box.body.addWidget(g)
    box.body.addWidget(note_label(
        "Weight at birth and head circumference come from the newborn "
        "assessment (Page 7)."))
    sheet.body.addWidget(box)

    box2 = BookBox("Special attention required", C)
    box2.body.addWidget(grid_for(
        book, S_FLAG, ["low", "interval", "multiple", "teen", "single",
                       "sibling_mal", "maternal", "sibling_death", "other"],
        C, columns=1))
    sheet.body.addWidget(with_tips(box2, TipsPanel(["special_care"], C)))


def page_exposed(book, sheet, title):
    box = BookBox(title, C)
    box.body.addWidget(grid_for(
        book, S_HIV, ["pcr_date", "pcr_result", "r9_date", "r9_result",
                      "r18_date", "r18_result", "cotri", "art_ref",
                      "art_start", "art_age", "remarks"], C, columns=2))
    box.body.addWidget(note_label(
        "You can read this page after entering your password. Only a "
        "health giver can update it."))
    sheet.body.addWidget(box)


def page_immunization(book, sheet, title):
    book.use(S_IMM)
    box = BookBox(title, C)
    box.body.addWidget(DoseTable(
        book.fs, S_IMM, ["date", "batch", "facility", "staff", "next",
                         "notes"], C))
    box.body.addWidget(note_label(
        "Each row is one dose of the vaccination schedule stored in the "
        "system. A dose is recorded by the health giver who gives it."))
    sheet.body.addWidget(box)
    sheet.body.addWidget(tips_strip(["malaria", "keep_card"], C))


def page_growth(book, sheet, title):
    book.use(S_GR)
    box = BookBox(title, C)
    CHARTS.clear()
    first = WeightChart(0, 24, 2, 18)
    second = WeightChart(24, 60, 8, 30)
    CHARTS.append((first, "Birth to 2 years"))
    CHARTS.append((second, "2 years to 5 years"))
    box.body.addWidget(first)
    box.body.addWidget(second)
    box.body.addWidget(note_label(
        "The chart shows the weights recorded for this child. The "
        "standard reference lines are not stored in the system."))
    box.body.addWidget(sub_title("Growth records", C))
    box.body.addWidget(table_for(
        book, S_GR, ["date", "weight", "height", "wfh", "wfa", "muac",
                     "oedema", "remarks", "next", "staff"], C))
    sheet.body.addWidget(box)
    sheet.body.addWidget(tips_strip(["sick_child", "hygiene"], C))


def page_treatment_c(book, sheet, title):
    box = BookBox(title, C)
    box.body.addWidget(table_for(
        book, S_TC, ["date", "facility", "signs", "bp", "pulse", "resp",
                     "temp", "dehyd", "diagnosis", "treatment", "staff"], C))
    sheet.body.addWidget(box)


def page_referral_c(book, sheet, title):
    book.use(S_RC)
    box = BookBox(title, C)
    box.body.addWidget(sub_title("Patient", C))
    g = FieldGrid(book.fs, 2, C)
    for key, label in (("id_c_facility", "Facility"),
                       ("id_c_name", "Patient's name"),
                       ("id_c_age", "Age"), ("id_c_sex", "Sex"),
                       ("id_c_chiefdom", "Chiefdom"),
                       ("id_c_address", "Address"),
                       ("id_name", "Responsible person"),
                       ("id_phone", "Mobile")):
        g.add(key, label, display_box())
    box.body.addWidget(g)
    box.body.addWidget(sub_title("Referral note and feed back note", C))
    box.body.addWidget(table_for(
        book, S_RC, ["date", "by", "to", "urgency", "reason", "status",
                     "feedback", "staff"], C))
    box.body.addWidget(note_label(
        "Blood pressure, pulse, respiration, temperature and the treatment "
        "given are in the child's treatment records (Page 14)."))
    sheet.body.addWidget(box)


def page_breastfeeding(book, sheet, title):
    book.use(S_BF)
    box = BookBox(title, C)
    labels = ["Immediately after birth"] + [f"Month {n}" for n in range(1, 25)]
    box.body.addWidget(table_for(
        book, S_BF, ["excl", "comp", "remarks", "date"], C,
        row_labels=labels, label_header="Month"))
    box.body.addWidget(note_label(
        "Immediately after birth means the baby was breastfed within 1 "
        "hour of birth."))
    sheet.body.addWidget(with_tips(box, TipsPanel(
        ["breastfeeding", "complementary", "two_years"], C)))


def build_child_pages(book):
    book.add_page("Cover  -  Child Health Handbook", "C", page_cover_c,
                  needs_child=True, numbered=False)
    book.add_page("Child Identification and Special Attention", "C",
                  page_child_id, needs_child=True)
    book.add_page("Exposed Child  (PCR, rapid tests, ART)", "C",
                  page_exposed, needs_child=True)
    book.add_page("Immunization and Supplement", "C", page_immunization,
                  needs_child=True)
    book.add_page("Weight-for-age Chart and Growth Records", "C",
                  page_growth, needs_child=True)
    book.add_page("Child Medical Treatment Records", "C", page_treatment_c,
                  needs_child=True)
    book.add_page("Referral Note and Feed Back Note (Baby/Child)", "C",
                  page_referral_c, needs_child=True)
    book.add_page("Breastfeeding Record", "C", page_breastfeeding,
                  needs_child=True)


# ----------------------------------------------------------------------
# The portal with the "save changes?" guard on My Book
# ----------------------------------------------------------------------
class GuardedShell(PatientShell):
    """Leaving My Book with unsaved changes (another page, Back, Logout,
    closing the window) shows the Yes / No pop-up first."""

    def __init__(self):
        super().__init__()
        self._guard_off = False

    def _leaving_book(self, target):
        return (self.current == "book" and target != "book"
                and not self._guard_off)

    def show_page(self, key, remember=True):
        if self._leaving_book(key) and not self.book.allow_leave():
            self.nav_buttons["book"].setChecked(True)
            return
        super().show_page(key, remember)

    def go_back(self):
        if not self.history:
            return
        if self._leaving_book(self.history[-1]) and not self.book.allow_leave():
            return
        self._guard_off = True
        try:
            super().go_back()
        finally:
            self._guard_off = False

    def _logout(self):
        if self._leaving_book(None) and not self.book.allow_leave():
            return
        super()._logout()

    def can_close(self):
        return self.current != "book" or self.book.allow_leave()


# ----------------------------------------------------------------------
# Main window: header + screen switching
# ----------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{SHORT_NAME}  {SYSTEM_NAME}")
        self.resize(1280, 800)
        self.setMinimumSize(1000, 680)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.header = HeaderBar("Patient Portal")
        self.header.back_clicked.connect(self.go_back)
        layout.addWidget(self.header)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)

        self.welcome = WelcomeScreen()
        self.choice = AuthChoiceScreen()
        self.login = PatientLoginScreen()
        self.signup = PatientSignUpScreen()
        self.portal = GuardedShell()

        self.screens = {
            "welcome": self.welcome,
            "choice": self.choice,
            "login": self.login,
            "signup": self.signup,
            "dashboard": self.portal,
        }
        for screen in self.screens.values():
            self.stack.addWidget(screen)

        self.welcome.get_started.connect(lambda: self.navigate("choice"))
        self.choice.login_clicked.connect(lambda: self.navigate("login"))
        self.choice.signup_clicked.connect(lambda: self.navigate("signup"))
        self.login.signup_link_clicked.connect(
            lambda: self.navigate("signup", history=["welcome", "choice"]))
        self.signup.login_link_clicked.connect(
            lambda: self.navigate("login", history=["welcome", "choice"]))
        self.login.login_success.connect(self._on_login_success)
        self.signup.registered.connect(self._on_registered)
        self.portal.logout_clicked.connect(
            lambda: self.navigate("choice", history=["welcome"]))

        self.history = []
        self.current = None
        self.navigate("welcome")

    # -- navigation ----------------------------------------------------
    def navigate(self, key, history=None):
        """Show a screen. history=None keeps the trail (so Back works);
        pass a list to replace the trail."""
        if history is not None:
            self.history = list(history)
        elif self.current is not None:
            self.history.append(self.current)
        self._show(key)

    def go_back(self):
        if self.history:
            self._show(self.history.pop())

    def _show(self, key):
        self.current = key
        screen = self.screens[key]
        if hasattr(screen, "on_show"):
            screen.on_show()
        self.stack.setCurrentWidget(screen)
        # The portal has its own sidebar and top bar, so the navy header goes.
        self.header.setVisible(key != "dashboard")
        self.header.set_back_visible(bool(self.history))
        self.header.set_logo_visible(key != "welcome")

    # -- screen events -------------------------------------------------
    def _on_login_success(self, username):
        self.portal.set_patient(username)
        self.navigate("dashboard", history=[])

    def _on_registered(self, username):
        info_box(self, f"Registration Successful\n\nYour Patient ID is "
                       f"{username}.\nUse it to log in.")
        self.login.prefill(username)
        self.navigate("login", history=["welcome", "choice"])

    def closeEvent(self, event):
        if self.current == "dashboard" and not self.portal.can_close():
            event.ignore()
            return
        event.accept()


def main():
    app = QApplication(sys.argv)
    setup_app(app)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()