import re
import sys
from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta


class ModelError(ValueError):
    """A value is not valid for the model. The text is meant to be shown."""


# Same list as the appointment_type table
APPOINTMENT_TYPES = (
    "Antenatal Check-up", "Postnatal Check-up", "Consultation", "Treatment",
    "Vaccination", "Delivery", "Growth Monitoring", "Family Planning",
    "Emergency",
)


# ----------------------------------------------------------------------
# A utility class that only has static methods
# ----------------------------------------------------------------------
class Age:
    """Age is never stored. It is worked out from the date of birth."""

    @staticmethod
    def years(dob, today=None):
        today = today or date.today()
        years = today.year - dob.year
        if (today.month, today.day) < (dob.month, dob.day):
            years -= 1
        return max(years, 0)

    @staticmethod
    def months(dob, today=None):
        today = today or date.today()
        months = (today.year - dob.year) * 12 + today.month - dob.month
        if today.day < dob.day:
            months -= 1
        return max(months, 0)

    @staticmethod
    def text(dob, today=None):
        months = Age.months(dob, today)
        return f"{months // 12} years" if months >= 24 else f"{months} months"


# ----------------------------------------------------------------------
# Mixin: a second parent class (multiple inheritance)
# ----------------------------------------------------------------------
class Auditable:
    """Keeps a log of the changes made to an object. The class that uses
    this mixin must have phone, email and address properties."""

    DIRECT_FIELDS = ("phone", "email", "address")     # editable without approval

    def __init__(self, **kwargs):
        super().__init__(**kwargs)             # cooperative: next class in the MRO
        self.__changes = []

    def record_change(self, field, old, new):
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.__changes.append((stamp, field, old, new))

    @property
    def change_log(self):
        return tuple(self.__changes)           # a copy: nobody can edit the log

    def update_contact(self, **fields):
        """Only phone, email and address change directly. Everything else
        needs a change request that the admin approves."""
        unknown = set(fields) - set(self.DIRECT_FIELDS)
        if unknown:
            raise ModelError("These details need a change request approved by "
                             "the admin: " + ", ".join(sorted(unknown)))
        for name, value in fields.items():
            old = getattr(self, name)
            setattr(self, name, value)         # goes through the validating setter
            self.record_change(name, old, getattr(self, name))


# ----------------------------------------------------------------------
# Abstract base class
# ----------------------------------------------------------------------
class Person(ABC):
    PREFIX = "USR"                             # class attribute, overridden below
    GENDERS = ("Male", "Female")
    PHONE_PATTERN = re.compile(r"^\+?[0-9 \-]{6,20}$")
    EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    def __init__(self, username, first_name, last_name, date_of_birth, gender,
                 phone=None, email=None, address=None, **kwargs):
        super().__init__(**kwargs)
        self.__username = self._clean_username(username)
        if not self.__username.startswith(self.PREFIX + "-"):
            raise ModelError(f"A {self.__class__.__name__} ID must start with "
                             f"{self.PREFIX}-.")
        self.first_name = first_name           # each line below runs a setter
        self.last_name = last_name
        self.date_of_birth = date_of_birth
        self.gender = gender
        self.phone = phone
        self.email = email
        self.address = address

    # -- read-only ID -----------------------------------------------------
    @property
    def username(self):
        return self.__username

    # -- validated properties ---------------------------------------------
    @property
    def first_name(self):
        return self.__first_name

    @first_name.setter
    def first_name(self, value):
        self.__first_name = self._clean_name(value, "First name")

    @property
    def last_name(self):
        return self.__last_name

    @last_name.setter
    def last_name(self, value):
        self.__last_name = self._clean_name(value, "Last name")

    @property
    def full_name(self):
        return f"{self.__first_name} {self.__last_name}"

    @property
    def date_of_birth(self):
        return self.__date_of_birth

    @date_of_birth.setter
    def date_of_birth(self, value):
        if isinstance(value, datetime):
            value = value.date()
        elif isinstance(value, str):
            try:
                value = date.fromisoformat(value.strip()[:10])
            except ValueError:
                raise ModelError("Date of birth is not a valid date.")
        if not isinstance(value, date):
            raise ModelError("Date of birth is not a valid date.")
        if value > date.today():
            raise ModelError("Date of birth cannot be in the future.")
        self.__date_of_birth = value

    @property
    def age(self):
        return Age.years(self.__date_of_birth)

    @property
    def gender(self):
        return self.__gender

    @gender.setter
    def gender(self, value):
        if value not in self.GENDERS:
            raise ModelError("Gender must be Male or Female.")
        self.__gender = value

    @property
    def phone(self):
        return self.__phone

    @phone.setter
    def phone(self, value):
        text = (value or "").strip()
        if text and not self.is_valid_phone(text):
            raise ModelError("The phone number is not valid.")
        self.__phone = text or None

    @property
    def email(self):
        return self.__email

    @email.setter
    def email(self, value):
        text = (value or "").strip()
        if text and not self.is_valid_email(text):
            raise ModelError("The email address is not valid.")
        self.__email = text or None

    @property
    def address(self):
        return self.__address

    @address.setter
    def address(self, value):
        self.__address = (value or "").strip() or None

    # -- static methods ------------------------------------------------------
    @staticmethod
    def is_valid_phone(text):
        return bool(Person.PHONE_PATTERN.match((text or "").strip()))

    @staticmethod
    def is_valid_email(text):
        return bool(Person.EMAIL_PATTERN.match((text or "").strip()))

    @staticmethod
    def _clean_name(value, label):
        text = (value or "").strip()
        if not text:
            raise ModelError(f"{label} cannot be empty.")
        return text

    @staticmethod
    def _clean_username(value):
        text = (value or "").strip().upper()
        if not re.match(r"^[A-Z]{3}-[0-9]{6}$", text):
            raise ModelError("An ID looks like MCH-000001.")
        return text

    @staticmethod
    def _common(row, strict=False):
        """Constructor arguments from a user_account row. When not strict, a
        phone or email that does not look valid is left out, so one bad
        value cannot stop a screen from opening."""
        phone, email = row.get("phone_number"), row.get("email")
        if not strict:
            if phone and not Person.is_valid_phone(phone):
                phone = None
            if email and not Person.is_valid_email(email):
                email = None
        return dict(username=row["username"], first_name=row["first_name"],
                    last_name=row["last_name"],
                    date_of_birth=row["date_of_birth"], gender=row["gender"],
                    phone=phone, email=email, address=row.get("address"))

    # -- class methods --------------------------------------------------------
    @classmethod
    def id_prefix(cls):
        return cls.PREFIX

    @classmethod
    def from_row(cls, row, strict=False, **extra):
        """Factory: the right subclass for the row's role."""
        kind = ROLE_CLASSES.get(row.get("role"))
        if kind is None:
            raise ModelError(f"Unknown role: {row.get('role')!r}")
        return kind._build(row, strict, **extra)

    # -- abstract methods: every subclass MUST implement these -------------------
    @classmethod
    @abstractmethod
    def _build(cls, row, strict, **extra):
        """Make one object of this class from a database row."""

    @abstractmethod
    def role_title(self):
        """The role as shown to people (Patient, Midwife, ...)."""

    @abstractmethod
    def portal_name(self):
        """The name of this person's portal."""

    @abstractmethod
    def permissions(self):
        """A tuple of what this role may do."""

    # -- shared behaviour (subclasses may override) --------------------------------
    def greeting(self):
        return f"Hello, {self.__first_name}"

    def describe(self):
        lines = [str(self), f"  Age: {self.age}   Gender: {self.gender}"]
        lines += [f"  - {item}" for item in self.permissions()]
        return "\n".join(lines)

    def __str__(self):
        return f"{self.username}  {self.full_name}  ({self.role_title()})"

    def __repr__(self):
        return f"{self.__class__.__name__}({self.username!r})"

    def __eq__(self, other):
        return isinstance(other, Person) and self.username == other.username

    def __hash__(self):
        return hash(self.username)


# ----------------------------------------------------------------------
# Children and appointments
# ----------------------------------------------------------------------
class Child:
    def __init__(self, name, sex, date_of_birth, registration_number=None):
        self.name = name
        if sex not in ("Male", "Female"):
            raise ModelError("Sex must be Male or Female.")
        self.__sex = sex
        if isinstance(date_of_birth, str):
            try:
                date_of_birth = date.fromisoformat(date_of_birth.strip()[:10])
            except ValueError:
                raise ModelError("The child's date of birth is not valid.")
        if date_of_birth > date.today():
            raise ModelError("A child cannot be born in the future.")
        self.__date_of_birth = date_of_birth
        self.__registration_number = registration_number

    @property
    def name(self):
        return self.__name

    @name.setter
    def name(self, value):
        self.__name = Person._clean_name(value, "The child's name")

    @property
    def sex(self):
        return self.__sex

    @property                                    # read-only: a change needs approval
    def date_of_birth(self):
        return self.__date_of_birth

    @property
    def registration_number(self):
        return self.__registration_number

    def age_text(self):
        return Age.text(self.__date_of_birth)

    @classmethod
    def from_row(cls, row):
        return cls(row["child_name"], row["sex"], row["date_of_birth"],
                   row.get("registration_number"))

    def __str__(self):
        return f"{self.name} ({self.sex}, {self.age_text()})"


class Appointment:
    STATUSES = ("Requested", "Declined", "Scheduled", "Completed", "Cancelled",
                "Missed", "Rescheduled", "Referred", "Awaiting Reassignment",
                "Reassigned")
    OPEN = ("Requested", "Scheduled", "Reassigned", "Awaiting Reassignment")
    __next_number = 0                            # shared by all appointments

    @classmethod
    def new_number(cls):
        Appointment.__next_number += 1
        return Appointment.__next_number

    def __init__(self, type_name, patient=None, child=None, appointment_id=None):
        if type_name not in APPOINTMENT_TYPES:
            raise ModelError(f"Unknown appointment type: {type_name!r}")
        self.__id = (appointment_id if appointment_id is not None
                     else Appointment.new_number())
        self.__type_name = type_name
        self.__patient = patient
        self.__child = child
        self.__status = "Requested"
        self.__when = None
        self.__caregiver = None
        self.__patient_in = False
        self.__caregiver_in = False
        self.__cancel_reason = None

    # -- read-only views ----------------------------------------------------
    @property
    def appointment_id(self):
        return self.__id

    @property
    def type_name(self):
        return self.__type_name

    @property
    def patient(self):
        return self.__patient

    @property
    def child(self):
        return self.__child

    @property
    def status(self):
        return self.__status

    @property
    def when(self):
        return self.__when

    @property
    def caregiver(self):
        return self.__caregiver

    @property
    def cancel_reason(self):
        return self.__cancel_reason

    @property
    def in_consultation(self):
        return (self.__status in ("Scheduled", "Reassigned")
                and self.__patient_in and self.__caregiver_in)

    @staticmethod
    def _parse_when(value):
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
                try:
                    return datetime.strptime(value.strip(), fmt)
                except ValueError:
                    pass
        raise ModelError("The appointment time is not valid.")

    # -- behaviour (the status only changes through these methods) ---------------
    def assign(self, caregiver, when):
        if self.__status != "Requested":
            raise ModelError("This request was already handled.")
        if not isinstance(caregiver, HealthGiver):
            raise ModelError("Only a health giver can be assigned.")
        if not caregiver.can_handle(self.__type_name):
            raise ModelError(f"A {caregiver.role_title()} cannot handle a "
                             f"{self.__type_name} appointment.")
        self.__when = self._parse_when(when)
        self.__caregiver = caregiver
        self.__status = "Scheduled"

    def check_in(self, person):
        if self.__status not in ("Scheduled", "Reassigned"):
            raise ModelError("Arrival can only be recorded for a scheduled "
                             "appointment.")
        if person == self.__patient:
            self.__patient_in = True
        elif person == self.__caregiver:
            self.__caregiver_in = True
        else:
            raise ModelError(f"{person.full_name} is not part of this "
                             "appointment.")

    def end_consultation(self):
        if not self.in_consultation:        # same rule as the database constraint
            raise ModelError("The patient and the care giver must both be "
                             "checked in first.")
        self.__status = "Completed"

    def cancel(self, reason):
        if self.__status not in Appointment.OPEN:
            raise ModelError("This appointment can no longer be cancelled.")
        if self.__patient_in:
            raise ModelError("The patient has already arrived.")
        text = (reason or "").strip()
        if not text:
            raise ModelError("Please give a reason for cancelling.")
        self.__cancel_reason = text
        self.__status = "Cancelled"

    def is_upcoming(self, now=None):
        now = now or datetime.now()
        return (self.__status in Appointment.OPEN
                and (self.__when is None or self.__when >= now))

    def __str__(self):
        text = f"{self.__type_name} #{self.__id}  [{self.__status}]"
        if self.__when:
            text += f"  {self.__when:%d %b %Y %H:%M}"
        if self.__caregiver:
            text += f"  with {self.__caregiver.full_name}"
        return text


# ----------------------------------------------------------------------
# The four roles (single inheritance from Person, plus the mixin)
# ----------------------------------------------------------------------
class Patient(Person, Auditable):
    PREFIX = "MCH"

    def __init__(self, patient_id=None, facility="", children_declared=0,
                 **kwargs):
        super().__init__(**kwargs)             # Person, then Auditable
        self.__patient_id = patient_id
        self.__facility = facility
        self.__children_declared = max(int(children_declared or 0), 0)
        self.__children = []
        self.__appointments = []

    @property
    def patient_id(self):
        return self.__patient_id

    @property
    def facility(self):
        return self.__facility

    @property
    def children_declared(self):
        return self.__children_declared

    @property
    def children(self):
        return tuple(self.__children)

    @property
    def appointments(self):
        return tuple(self.__appointments)

    def add_child(self, child):
        if not isinstance(child, Child):
            raise ModelError("Only a Child can be added.")
        self.__children.append(child)

    def book_appointment(self, type_name, caregiver=None, when=None, child=None):
        """Creates an Appointment object. With a care giver it is scheduled
        straight away (the care giver's type is checked)."""
        if child is not None and child not in self.__children:
            raise ModelError("That child is not on this patient's profile.")
        appointment = Appointment(type_name, patient=self, child=child)
        if caregiver is not None:
            appointment.assign(caregiver, when)
        self.__appointments.append(appointment)
        return appointment

    def upcoming_appointments(self):
        return [a for a in self.__appointments if a.is_upcoming()]

    # -- overridden abstract methods -------------------------------------------------
    @classmethod
    def _build(cls, row, strict, **extra):
        return cls(patient_id=extra.get("patient_id"),
                   facility=extra.get("facility", ""),
                   children_declared=extra.get("children_declared", 0),
                   **Person._common(row, strict))

    def role_title(self):
        return "Patient"

    def portal_name(self):
        return "Patient Portal"

    def permissions(self):
        return ("View her own book (read-only)", "Request appointments",
                "Request arrival codes", "Receive reminders",
                "Send emergency alerts",
                "Edit phone, email, address and password")


class HealthGiver(Person, Auditable):
    PREFIX = "HGV"
    # The same rule as the appointment_type_provider table
    HANDLES = {
        "Doctor": frozenset({"Antenatal Check-up", "Postnatal Check-up",
                             "Consultation", "Treatment", "Delivery",
                             "Emergency"}),
        "Midwife": frozenset({"Antenatal Check-up", "Postnatal Check-up",
                              "Delivery", "Family Planning", "Emergency"}),
        "Nurse": frozenset({"Postnatal Check-up", "Treatment", "Vaccination",
                            "Growth Monitoring", "Family Planning"}),
        "Paediatrician": frozenset({"Consultation", "Treatment",
                                    "Growth Monitoring"}),
        "Community Health Worker": frozenset({"Vaccination",
                                              "Growth Monitoring"}),
    }

    def __init__(self, care_giver_type=None, licence_number="", on_duty=False,
                 **kwargs):
        super().__init__(**kwargs)
        if care_giver_type is not None and care_giver_type not in self.HANDLES:
            raise ModelError(f"Unknown care giver type: {care_giver_type!r}")
        self.__care_giver_type = care_giver_type
        self.__licence_number = licence_number
        self.__on_duty = bool(on_duty)

    @property                                   # read-only: changes need approval
    def care_giver_type(self):
        return self.__care_giver_type

    @property
    def licence_number(self):
        return self.__licence_number

    @property
    def on_duty(self):
        return self.__on_duty

    @on_duty.setter
    def on_duty(self, value):
        self.__on_duty = bool(value)

    def can_handle(self, type_name):
        return type_name in self.HANDLES.get(self.__care_giver_type, frozenset())

    @classmethod
    def _build(cls, row, strict, **extra):
        kind = extra.get("care_giver_type")
        if kind not in cls.HANDLES and not strict:
            kind = None
        return cls(care_giver_type=kind,
                   licence_number=row.get("licence_number") or "",
                   on_duty=bool(row.get("on_duty")),
                   **Person._common(row, strict))

    def role_title(self):
        return self.__care_giver_type or "Health Giver"

    def portal_name(self):
        return "Health Giver Portal"

    def permissions(self):
        return ("View his appointments", "Request edit codes",
                "Update a patient's book with an edit code",
                "Refer patients", "Handle emergencies")

    def greeting(self):                         # overrides, and uses super()
        return f"{super().greeting()} ({self.role_title()})"


class Receptionist(Person, Auditable):
    PREFIX = "REC"

    @classmethod
    def _build(cls, row, strict, **extra):
        return cls(**Person._common(row, strict))

    def role_title(self):
        return "Receptionist"

    def portal_name(self):
        return "Receptionist Portal"

    def permissions(self):
        return ("Register patients", "Book and assign appointments",
                "Generate arrival codes", "Handle reschedules and reassignments",
                "Handle emergencies", "Open a book with an admin view code")


class Admin(Person, Auditable):
    PREFIX = "ADM"

    @classmethod
    def _build(cls, row, strict, **extra):
        return cls(**Person._common(row, strict))

    def role_title(self):
        return "Administrator"

    def portal_name(self):
        return "Admin Portal"

    def permissions(self):
        return ("Approve staff registrations", "Approve profile changes",
                "Approve edit and view codes",
                "Suspend, reactivate and deactivate accounts",
                "View the audit logs", "Manage the system settings")

    def greeting(self):
        return f"Welcome back, {self.first_name}"


# role in the user_account table -> the class that represents it
ROLE_CLASSES = {"patient": Patient, "caregiver": HealthGiver,
                "receptionist": Receptionist, "admin": Admin}


# ----------------------------------------------------------------------
# Many objects in memory: a dictionary with add / update / delete / display
# ----------------------------------------------------------------------
class Directory:
    def __init__(self):
        self.__people = {}                      # username -> Person
        self.skipped = 0

    def add(self, person):
        if not isinstance(person, Person):
            raise TypeError("Only a Person can be added.")
        if person.username in self.__people:
            raise ModelError(f"{person.username} is already in the directory.")
        self.__people[person.username] = person

    def get(self, username):
        try:
            return self.__people[username.strip().upper()]
        except KeyError:
            raise ModelError(f"{username} was not found.")

    def update_contact(self, username, **fields):
        self.get(username).update_contact(**fields)

    def remove(self, username):
        self.get(username)
        del self.__people[username.strip().upper()]

    def display(self):
        return [str(person) for person in self]

    def by_role(self, role_class):
        return [p for p in self if isinstance(p, role_class)]

    def __len__(self):
        return len(self.__people)

    def __iter__(self):
        return iter(sorted(self.__people.values(), key=lambda p: p.username))

    def __contains__(self, username):
        return username in self.__people

    @classmethod
    def from_store(cls, store):
        """Builds one object for every user_account row of the database."""
        directory = cls()
        for row in store.select("user_account"):
            try:
                directory.add(Person.from_row(row))
            except ModelError:
                directory.skipped += 1
        return directory


# ----------------------------------------------------------------------
# Demo:  python mchms_models.py        (add --db to load from the database)
# ----------------------------------------------------------------------
def _demo():
    print("=== 1. Objects and how they interact ===")
    mother = Patient(username="MCH-000010", first_name="Aminata",
                     last_name="Kamara", date_of_birth="1998-05-12",
                     gender="Female", phone="+23279000010",
                     address="Freetown", facility="Connaught Hospital")
    midwife = HealthGiver(username="HGV-000010", first_name="Fatmata",
                          last_name="Sesay", date_of_birth="1986-09-21",
                          gender="Female", phone="+23270000010",
                          care_giver_type="Midwife",
                          licence_number="MID-SL-0010", on_duty=True)
    nurse = HealthGiver(username="HGV-000011", first_name="Ibrahim",
                        last_name="Bangura", date_of_birth="1992-02-17",
                        gender="Male", care_giver_type="Nurse",
                        licence_number="NUR-SL-0010")
    baby = Child("Baby Kamara", "Female", date.today() - timedelta(days=60))
    mother.add_child(baby)
    print(mother, "| age", mother.age)
    print(baby)

    appt = mother.book_appointment("Antenatal Check-up", caregiver=midwife,
                                   when=datetime.now() + timedelta(hours=2))
    print(appt)
    try:
        mother.book_appointment("Antenatal Check-up", caregiver=nurse,
                                when=datetime.now() + timedelta(hours=3))
    except ModelError as err:
        print("Refused:", err)
    appt.check_in(mother)
    appt.check_in(midwife)
    print("In consultation:", appt.in_consultation)
    appt.end_consultation()
    print(appt)

    print("\n=== 2. Encapsulation ===")
    try:
        mother.phone = "abc"
    except ModelError as err:
        print("Setter refused:", err)
    try:
        mother.username = "MCH-999999"
    except AttributeError:
        print("The ID is read-only")
    print("hasattr(mother, '__first_name'):", hasattr(mother, "__first_name"))
    print("The real private name:", mother._Person__first_name)
    mother.update_contact(phone="+23279000011")
    try:
        mother.update_contact(first_name="Other")
    except ModelError as err:
        print("Refused:", err)
    print("Change log:", mother.change_log)

    print("\n=== 3. Polymorphism: the same call on every role ===")
    people = [mother, midwife,
              Receptionist(username="REC-000010", first_name="Mariama",
                           last_name="Koroma", date_of_birth="1990-12-04",
                           gender="Female"),
              Admin(username="ADM-000010", first_name="System",
                    last_name="Admin", date_of_birth="1982-05-10",
                    gender="Male")]
    for person in people:
        print(f"{person.portal_name():22s} {person.greeting():34s}"
              f" first right: {person.permissions()[0]}")

    print("\n=== 4. Abstract base class and inheritance ===")
    try:
        Person(username="USR-000001", first_name="A", last_name="B",
               date_of_birth="2000-01-01", gender="Male")
    except TypeError as err:
        print("Person cannot be created:", err)
    print("Patient MRO:", [c.__name__ for c in Patient.__mro__])

    print("\n=== 5. A dictionary of objects ===")
    directory = Directory()
    for person in people:
        directory.add(person)
    print(len(directory), "people:", directory.display())
    directory.update_contact("MCH-000010", address="Wilberforce")
    directory.remove("REC-000010")
    print("After removing one:", len(directory))

    if "--db" in sys.argv:
        print("\n=== 6. Objects loaded from the database ===")
        from mchms_storage import db
        loaded = Directory.from_store(db)
        print(len(loaded), "users loaded,", loaded.skipped, "skipped")
        for role in (Patient, HealthGiver, Receptionist, Admin):
            print(f"  {role.__name__:13s} {len(loaded.by_role(role))}")
        for person in list(loaded)[:3]:
            print(" ", person.greeting(), "-", person.portal_name())


if __name__ == "__main__":
    _demo()