from abc import ABC, abstractmethod
import copy
import hashlib
import json
import os
import secrets
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

BACKEND = os.environ.get("MCHMS_BACKEND", "postgres").lower()
DATA_FILE = Path(os.environ.get(
    "MCHMS_DATA", Path(__file__).resolve().parent / "mchms_data.json"))

# Used only when the PostgreSQL backend is switched on later
POSTGRES = {
    "dbname": "maternal_child_health_management_system",
    "user": "postgres",
    "password": "",
    "host": "localhost",
    "port": 5432,
}


class StorageError(Exception):
    """The message is written for the person using the app."""


# ----------------------------------------------------------------------
# The 39 tables and their primary keys (same names as the SQL script)
# ----------------------------------------------------------------------
PKS = {
    "facility": "facility_id", "provider_type": "provider_type_id",
    "contact_person": "contact_person_id", "user_account": "user_id",
    "patient": "patient_id", "child": "child_id",
    "health_card": "health_card_id",
    "appointment_type": "appointment_type_id",
    "appointment_type_provider": "_no_pk",
    "appointment": "appointment_id", "appointment_change": "change_id",
    "arrival_code": "arrival_code_id", "reminder": "reminder_id",
    "user_message": "message_id",
    "pregnancy": "pregnancy_id", "pregnancy_history": "history_id",
    "medical_history": "medical_history_id", "anc_visit": "anc_visit_id",
    "preventive_service": "preventive_service_id",
    "delivery": "delivery_id", "postnatal_visit_mother": "mother_pnc_id",
    "treatment_record": "treatment_id", "referral": "referral_id",
    "newborn_assessment": "newborn_assessment_id",
    "child_risk_flag": "risk_flag_id",
    "hiv_exposed_followup": "followup_id",
    "growth_record": "growth_record_id",
    "breastfeeding_record": "breastfeeding_record_id",
    "postnatal_visit_baby": "baby_pnc_id",
    "vaccine": "vaccine_id", "vaccine_schedule": "schedule_id",
    "vaccination_record": "vaccination_record_id",
    "audit_log": "audit_id", "activity_log": "activity_id",
    "staff_registration_request": "request_id", "edit_code": "edit_code_id",
    "profile_change_request": "request_id",
    "account_status_log": "log_id", "system_settings": "setting_id",
}

# Tables the audit triggers watch (insert and update both logged)
AUDITED = {
    "patient", "child", "health_card", "appointment", "pregnancy",
    "pregnancy_history", "medical_history", "anc_visit",
    "preventive_service", "delivery", "postnatal_visit_mother",
    "treatment_record", "referral", "newborn_assessment", "child_risk_flag",
    "hiv_exposed_followup", "growth_record", "breastfeeding_record",
    "postnatal_visit_baby", "vaccination_record", "user_account",
    "staff_registration_request",
}
SECRET_COLUMNS = {"password_hash", "portal_code_hash"}

MARITAL = ("Single", "Married", "Divorced", "Widowed")
CHANGE_FIELDS = ("name", "date_of_birth", "gender", "marital_status",
                 "contact_person")
OPEN_STATUSES = ("Requested", "Scheduled", "Reassigned",
                 "Awaiting Reassignment")


# ----------------------------------------------------------------------
# Reference data (rows from the SQL script that the screens need)
# No people, no appointments, no book data.
# ----------------------------------------------------------------------
FACILITIES = [
    ("Connaught Hospital", "Government Hospital", "Western Area Urban",
     "Central", "Freetown", "Wallace Johnson Street", "+23276000001",
     "connaught@mchms.sl", True),
    ("PCMH Hospital", "Maternity Hospital", "Western Area Urban", "Central",
     "Freetown", "PCMH Road", "+23276000002", "pcmh@mchms.sl", False),
    ("Kissy Community Health Centre", "Community Health Centre",
     "Western Area Urban", "Kissy", "Freetown", "Kissy Road",
     "+23276000003", "kissy@mchms.sl", False),
    ("Lumley Health Centre", "Health Centre", "Western Area Urban",
     "Lumley", "Freetown", "Lumley Beach Road", "+23276000004",
     "lumley@mchms.sl", False),
    ("Makeni Government Hospital", "Government Hospital", "Bombali",
     "Makeni", "Makeni", "Station Road", "+23276000005",
     "makeni@mchms.sl", False),
    ("Choithram Hospital", "Private Hospital", "Western Area Urban",
     "West III", "Freetown", "Wilkinson Road", "+23276000006",
     "choithram@mchms.sl", True),
    ("34 Military Hospital", "Military Hospital", "Western Area Urban",
     "West III", "Freetown", "Wilberforce Barracks", "+23276000007",
     "military34@mchms.sl", True),
    ("Lumley Government Hospital", "Government Hospital",
     "Western Area Urban", "Lumley", "Freetown", "Lumley Road",
     "+23276000008", "lumleygov@mchms.sl", True),
]
PROVIDER_TYPES = [
    ("Doctor", "Diagnoses and treats mothers and children, handles "
               "complications and emergencies"),
    ("Midwife", "Antenatal care, delivery and postnatal care for mothers "
                "and newborns"),
    ("Nurse", "Vaccinations, routine checks, treatment support and patient "
              "monitoring"),
    ("Paediatrician", "Specialist care for newborns, infants and children"),
    ("Community Health Worker", "Community follow-up, health education and "
                                "growth monitoring"),
]
APPOINTMENT_TYPES = [   # name, description, applies_lateness_rules
    ("Antenatal Check-up", "Routine visit during pregnancy", True),
    ("Postnatal Check-up", "Visit for the mother or baby after the birth",
     True),
    ("Consultation", "General consultation for a mother or a child", True),
    ("Treatment", "Treatment of an illness", True),
    ("Vaccination", "Routine vaccination of a child or mother", True),
    ("Delivery", "Labour and delivery", False),
    ("Growth Monitoring", "Weight, height and MUAC check for a child", True),
    ("Family Planning", "Family planning counselling and methods", True),
    ("Emergency", "Critical case attended to immediately", False),
]
APPOINTMENT_TYPE_PROVIDER = [
    (1, 1), (1, 2), (2, 1), (2, 2), (2, 3), (3, 1), (3, 4), (4, 1), (4, 3),
    (4, 4), (5, 3), (5, 5), (6, 1), (6, 2), (7, 3), (7, 4), (7, 5), (8, 2),
    (8, 3), (9, 1), (9, 2),
]
VACCINES = [   # name, alternative, category, maximum doses, description
    ("BCG", "Bacillus Calmette-Guerin", "Routine", 1,
     "Protects against severe forms of tuberculosis"),
    ("OPV", "Oral Polio Vaccine", "Routine", 4, "Protects against polio"),
    ("Pentavalent", "DPT-HepB-Hib", "Routine", 3,
     "Protects against diphtheria, pertussis, tetanus, hepatitis B and Hib"),
    ("PCV", "Pneumococcal Conjugate Vaccine", "Routine", 3,
     "Protects against pneumococcal disease"),
    ("Measles-Rubella", "MR", "Routine", 2,
     "Protects against measles and rubella"),
]
VACCINE_SCHEDULE = [   # vaccine_id, dose, age in days, minimum gap, text
    (1, 1, 0, None, "Given at birth"),
    (2, 1, 42, None, "Given at 6 weeks"),
    (3, 1, 42, None, "Given at 6 weeks"),
    (4, 1, 42, None, "Given at 6 weeks"),
    (5, 1, 270, None, "Given at 9 months"),
    (2, 2, 70, 28, "OPV dose 2 at 10 weeks"),
    (2, 3, 98, 28, "OPV dose 3 at 14 weeks"),
    (2, 4, 270, 28, "OPV dose 4 at 9 months"),
    (3, 2, 70, 28, "Pentavalent dose 2 at 10 weeks"),
    (3, 3, 98, 28, "Pentavalent dose 3 at 14 weeks"),
    (4, 2, 70, 28, "PCV dose 2 at 10 weeks"),
    (4, 3, 98, 28, "PCV dose 3 at 14 weeks"),
    (5, 2, 540, 180, "Measles-Rubella dose 2 at 18 months"),
]


# ----------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------
def _iso(moment):
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def _parse(text):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt)
        except (ValueError, TypeError):
            pass
    raise StorageError(f"Not a valid date: {text}")


def hash_password(password):
    salt = secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), 120_000).hex()
    return f"pbkdf2${salt}${digest}"


def check_hash(password, stored):
    try:
        _, salt, digest = stored.split("$")
    except (ValueError, AttributeError):
        return False
    test = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), 120_000).hex()
    return secrets.compare_digest(test, digest)


def _now(data):
    """System clock plus the demo clock offset (seconds) from settings."""
    offset = data["system_settings"][0].get("demo_clock_offset", 0)
    return datetime.now() + timedelta(seconds=offset)


def _next_id(data, table):
    pk = PKS[table]
    return max((row[pk] for row in data[table]), default=0) + 1


def _fmt(row, keys=None):
    keys = keys if keys is not None else sorted(row)
    return ", ".join(f"{k}={row[k]}" for k in keys
                     if row.get(k) is not None and k not in SECRET_COLUMNS)


def _user(data, username):
    username = (username or "").strip().upper()
    return next((u for u in data["user_account"]
                 if u["username"] == username), None)


def _split_name(user):
    return f"{user['first_name']} {user['last_name']}"


def _seed():
    data = {table: [] for table in PKS}
    stamp = _iso(datetime.now())
    for i, f in enumerate(FACILITIES, 1):
        data["facility"].append({
            "facility_id": i, "facility_name": f[0], "facility_type": f[1],
            "district": f[2], "chiefdom": f[3], "town": f[4],
            "address": f[5], "phone_number": f[6], "email": f[7],
            "accepts_referrals": f[8], "is_active": True,
            "created_at": stamp})
    for i, p in enumerate(PROVIDER_TYPES, 1):
        data["provider_type"].append({
            "provider_type_id": i, "type_name": p[0], "description": p[1],
            "is_active": True})
    for i, t in enumerate(APPOINTMENT_TYPES, 1):
        data["appointment_type"].append({
            "appointment_type_id": i, "type_name": t[0],
            "description": t[1], "applies_lateness_rules": t[2],
            "is_active": True})
    for a, p in APPOINTMENT_TYPE_PROVIDER:
        data["appointment_type_provider"].append({
            "appointment_type_id": a, "provider_type_id": p})
    for i, v in enumerate(VACCINES, 1):
        data["vaccine"].append({
            "vaccine_id": i, "vaccine_name": v[0], "alternative_name": v[1],
            "vaccine_category": v[2], "maximum_doses": v[3],
            "description": v[4], "is_active": True})
    for i, s in enumerate(VACCINE_SCHEDULE, 1):
        data["vaccine_schedule"].append({
            "schedule_id": i, "vaccine_id": s[0], "dose_number": s[1],
            "recommended_age_days": s[2], "minimum_gap_days": s[3],
            "description": s[4]})
    data["system_settings"].append({
        "setting_id": 1, "auto_approve_edit_codes": False,
        "hospital_phone": "+23276000001", "late_grace_minutes": 5,
        "missed_after_minutes": 120, "reassign_after_minutes": 60,
        "arrival_code_minutes_before": 30, "code_expiry_minutes": 10,
        "max_attempts": 4, "lockout_minutes": 5,
        "demo_clock_offset": 0,          # seconds (the SQL column is INTERVAL)
        "updated_by": None, "updated_at": stamp})
    return data


# ----------------------------------------------------------------------
# JSON backend
# ----------------------------------------------------------------------
class DataStore(ABC):
    """Abstract base class: what every storage backend must provide.
    The four programs only use this interface, so JsonStore and
    PostgresStore can replace each other."""

    @abstractmethod
    def _read(self):
        """Return all tables as {table: [row, ...]}."""

    @abstractmethod
    def tx(self):
        """Context manager: gives the tables, saves all or nothing."""

    @abstractmethod
    def data_version(self):
        """A number that changes whenever any program saves."""

    def describe(self):
        """A concrete method shared by every backend."""
        return f"{self.__class__.__name__} ({len(PKS)} tables)"
class JsonStore(DataStore):
    def __init__(self, path=DATA_FILE):
        self.path = Path(path)
        self.lock_path = self.path.with_suffix(".lock")
        self.actor = None            # like  mchms.user_id  in the database
        if not self.path.exists():
            with self._lock():
                if not self.path.exists():
                    self._write(_seed())

    # -- file handling ----------------------------------------------------
    @contextmanager
    def _lock(self):
        start = time.time()
        while True:
            try:
                fd = os.open(str(self.lock_path),
                             os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                break
            except FileExistsError:
                try:
                    if time.time() - self.lock_path.stat().st_mtime > 10:
                        self.lock_path.unlink()
                except OSError:
                    pass
                if time.time() - start > 15:
                    raise StorageError(
                        "The data file is busy. Please try again.")
                time.sleep(0.05)
        try:
            yield
        finally:
            try:
                os.remove(str(self.lock_path))
            except OSError:
                pass

    def _read(self):
        with open(self.path, encoding="utf-8") as handle:
            data = json.load(handle)
        for table in PKS:
            data.setdefault(table, [])
        return data

    def _write(self, data):
        temp = self.path.with_suffix(".tmp")
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=1, ensure_ascii=False)
        os.replace(str(temp), str(self.path))

    @contextmanager
    def tx(self):
        """All or nothing: nothing is saved if the block raises an error."""
        with self._lock():
            data = self._read()
            yield data
            self._write(data)

    def data_version(self):
        """Changes whenever any program saves. Screens poll this to refresh."""
        try:
            return self.path.stat().st_mtime_ns
        except OSError:
            return 0

    def reset_all(self):
        """Throws away everything and starts again with the reference data."""
        with self._lock():
            self._write(_seed())

    def set_actor(self, user_id):
        self.actor = user_id

    def now(self):
        return _now(self._read())

    # -- audit and activity logs --------------------------------------------
    def _audit(self, data, action, table, record_id, old, new):
        data["audit_log"].append({
            "audit_id": _next_id(data, "audit_log"), "user_id": self.actor,
            "action_performed": action, "table_affected": table,
            "record_id": record_id, "action_date": _iso(_now(data)),
            "old_value": old, "new_value": new})

    def _log(self, data, user_id, activity_type, description):
        data["activity_log"].append({
            "activity_id": _next_id(data, "activity_log"),
            "user_id": user_id, "activity_type": activity_type,
            "activity_description": description,
            "activity_time": _iso(_now(data)), "ip_address": None})

    def log_activity(self, username, activity_type, description):
        with self.tx() as d:
            user = _user(d, username)
            self._log(d, user["user_id"] if user else None,
                      activity_type, description)

    # -- generic table access (used by the book pages) --------------------------
    def _insert(self, data, table, row):
        row = dict(row)
        pk = PKS[table]
        if pk != "_no_pk":
            row[pk] = _next_id(data, table)
        data[table].append(row)
        if table in AUDITED:
            self._audit(data, "INSERT", table, row.get(pk), None, _fmt(row))
        return row

    def _update(self, data, table, row, **changes):
        keys = [k for k, v in changes.items() if row.get(k) != v]
        if not keys:
            return row
        old = _fmt(row, keys)
        row.update({k: changes[k] for k in keys})
        if table in AUDITED:
            self._audit(data, "UPDATE", table, row.get(PKS[table]), old,
                        _fmt(row, keys))
        return row

    def select(self, table, **where):
        data = self._read()
        rows = [r for r in data[table]
                if all(r.get(k) == v for k, v in where.items())]
        return copy.deepcopy(rows)

    def get(self, table, row_id):
        rows = self.select(table, **{PKS[table]: row_id})
        return rows[0] if rows else None

    def insert(self, table, row):
        with self.tx() as data:
            return copy.deepcopy(self._insert(data, table, row))

    def update(self, table, row_id, **changes):
        with self.tx() as data:
            row = next((r for r in data[table]
                        if r.get(PKS[table]) == row_id), None)
            if row is None:
                raise StorageError("That record was not found.")
            return copy.deepcopy(self._update(data, table, row, **changes))

    # -- settings and reference lists ---------------------------------------------
    def get_settings(self):
        return copy.deepcopy(self._read()["system_settings"][0])

    def update_settings(self, **changes):
        with self.tx() as d:
            self._update(d, "system_settings", d["system_settings"][0],
                         **changes)

    def list_facilities(self, referral_only=False):
        rows = self.select("facility", is_active=True)
        if referral_only:
            rows = [r for r in rows if r["accepts_referrals"]]
        return sorted(rows, key=lambda r: r["facility_name"])

    def appointment_types(self):
        return [t for t in self.select("appointment_type")
                if t["is_active"]]

    def vaccine_doses(self):
        """The 13 rows of the Immunization page, in schedule order."""
        data = self._read()
        vaccines = {v["vaccine_id"]: v for v in data["vaccine"]}
        rows = []
        for s in data["vaccine_schedule"]:
            v = vaccines[s["vaccine_id"]]
            rows.append({
                "schedule_id": s["schedule_id"], "vaccine_id": v["vaccine_id"],
                "vaccine_name": v["vaccine_name"],
                "dose_number": s["dose_number"],
                "recommended_age_days": s["recommended_age_days"]})
        return sorted(rows, key=lambda r: (r["recommended_age_days"],
                                           r["vaccine_id"], r["dose_number"]))

    # ======================================================================
    # ACCOUNTS
    # ======================================================================
    def register_patient(self, first_name, last_name, date_of_birth, gender,
                         marital_status, address, phone_number, email,
                         password, contact, facility_id=None, religion=None,
                         educational_status=None, occupation=None,
                         district=None, chiefdom=None, town=None,
                         children_declared=0, pregnancy_answer="No",
                         created_by=None):
        """Same job as sp_register_patient: contact person + user account +
        patient, all or nothing. Returns the new MCH- ID.
        contact = dict(full_name, relationship, date_of_birth, phone_number,
                       occupation, educational_status, address)"""
        first = (first_name or "").strip()
        last = (last_name or "").strip()
        if not first or not last:
            raise StorageError("Please enter the first name and last name.")
        try:
            dob = date.fromisoformat(date_of_birth)
        except (TypeError, ValueError):
            raise StorageError("Please enter a valid date of birth.")
        if dob > date.today():
            raise StorageError("The date of birth cannot be in the future.")
        if gender not in ("Male", "Female"):
            raise StorageError("Please choose the gender.")
        marital_status = marital_status or None
        if marital_status is not None and marital_status not in MARITAL:
            raise StorageError("Please choose a valid marital status.")
        if not (address or "").strip():
            raise StorageError("A patient must have an address.")
        if len(password or "") < 4:
            raise StorageError("Password must be at least 4 characters.")
        cp_name = (contact.get("full_name") or "").strip()
        cp_rel = (contact.get("relationship") or "").strip()
        cp_phone = (contact.get("phone_number") or "").strip()
        if not cp_name or not cp_rel or not cp_phone:
            raise StorageError(
                "The contact person needs a name, relationship and phone.")
        cp_dob = contact.get("date_of_birth") or None
        if cp_dob:
            try:
                if date.fromisoformat(cp_dob) > date.today():
                    raise StorageError(
                        "The contact person's date of birth is in the future.")
            except ValueError:
                raise StorageError(
                    "The contact person's date of birth is not valid.")
        phone = (phone_number or "").strip() or None
        email = (email or "").strip() or None

        self.actor = created_by
        with self.tx() as d:
            users = d["user_account"]
            if phone and any(u.get("phone_number") == phone for u in users):
                raise StorageError("That phone number is already registered.")
            if email and any((u.get("email") or "").lower() == email.lower()
                             for u in users):
                raise StorageError("That email is already registered.")
            if facility_id is not None and not any(
                    f["facility_id"] == facility_id for f in d["facility"]):
                raise StorageError("That facility does not exist.")
            if created_by is not None and not any(
                    u["user_id"] == created_by and u["role"] == "receptionist"
                    and u["account_status"] == "active" for u in users):
                raise StorageError("Only an active receptionist can register "
                                   "a patient for someone else.")

            numbers = [int(u["username"][4:]) for u in users
                       if u["role"] == "patient"]
            username = f"MCH-{(max(numbers) if numbers else 0) + 1:06d}"
            stamp = _iso(_now(d))

            cp = self._insert(d, "contact_person", {
                "full_name": cp_name, "relationship": cp_rel,
                "date_of_birth": cp_dob, "phone_number": cp_phone,
                "occupation": (contact.get("occupation") or "").strip() or None,
                "educational_status": contact.get("educational_status") or None,
                "address": (contact.get("address") or "").strip() or None,
                "created_at": stamp})
            user = self._insert(d, "user_account", {
                "facility_id": facility_id, "provider_type_id": None,
                "contact_person_id": cp["contact_person_id"],
                "username": username, "password_hash": hash_password(password),
                "role": "patient", "first_name": first, "last_name": last,
                "date_of_birth": date_of_birth, "gender": gender,
                "marital_status": marital_status, "address": address.strip(),
                "phone_number": phone, "email": email,
                "licence_number": None, "default_room": None,
                "on_duty": False, "portal_code_hash": None,
                "account_status": "active", "failed_attempts": 0,
                "locked_until": None, "blocked_reason": None,
                "blocked_date": None, "blocked_by": None,
                "created_by": created_by, "last_login": None,
                "created_at": stamp})
            patient = self._insert(d, "patient", {
                "user_id": user["user_id"], "created_by": created_by,
                "religion": religion or None,
                "educational_status": educational_status or None,
                "occupation": occupation or None, "district": district or None,
                "chiefdom": chiefdom or None, "town": town or None,
                "children_declared": int(children_declared or 0),
                "pregnancy_answer": pregnancy_answer or "No",
                "registration_date": stamp[:10], "is_active": True})
            self._log(d, created_by or user["user_id"], "Register Patient",
                      f"Registered {first} {last} ({username})")
        return {"username": username, "user_id": user["user_id"],
                "patient_id": patient["patient_id"]}

    def check_password(self, username, password, wrong_text="Wrong Password",
                       role=None, record_login=False):
        """Checks a password and counts wrong tries (max_attempts, then a
        lockout of lockout_minutes). Returns the user, or raises."""
        error = None
        result = None
        with self.tx() as d:
            user = _user(d, username)
            now = _now(d)
            st = d["system_settings"][0]
            if user is None or (role and user["role"] != role):
                error = wrong_text
            elif user["account_status"] in ("suspended", "deactivated"):
                error = "Account Suspended"
            elif user["account_status"] == "pending":
                error = "Waiting For Admin Approval"
            elif user["account_status"] == "declined":
                error = "Request Declined"
            elif user.get("locked_until") and _parse(user["locked_until"]) > now:
                left = (_parse(user["locked_until"]) - now).total_seconds()
                error = ("Too many wrong attempts. Try again in "
                         f"{int(left // 60) + 1} minute(s).")
            elif not check_hash(password or "", user["password_hash"]):
                user["failed_attempts"] += 1
                if user["failed_attempts"] >= st["max_attempts"]:
                    user["locked_until"] = _iso(
                        now + timedelta(minutes=st["lockout_minutes"]))
                    user["failed_attempts"] = 0
                    error = ("Too many wrong attempts. Try again in "
                             f"{st['lockout_minutes']} minutes.")
                else:
                    error = wrong_text
            else:
                user["failed_attempts"] = 0
                user["locked_until"] = None
                if record_login:
                    user["last_login"] = _iso(now)
                    self._log(d, user["user_id"], "Login",
                              f"{user['role']} logged in")
                result = copy.deepcopy(user)
        if error:
            raise StorageError(error)
        result.pop("password_hash", None)
        result.pop("portal_code_hash", None)
        return result

    def login_patient(self, username, password):
        user = self.check_password(
            username, password, wrong_text="Wrong Patient ID or password.",
            role="patient", record_login=True)
        self.actor = user["user_id"]
        return user

    def get_patient(self, username):
        """Everything the patient screens need about one patient."""
        d = self._read()
        user = _user(d, username)
        if user is None or user["role"] != "patient":
            raise StorageError("Patient not found.")
        patient = next(p for p in d["patient"]
                       if p["user_id"] == user["user_id"])
        contact = next(c for c in d["contact_person"]
                       if c["contact_person_id"] == user["contact_person_id"])
        facility = next((f for f in d["facility"]
                         if f["facility_id"] == user["facility_id"]), None)
        clean = {k: v for k, v in user.items() if k not in SECRET_COLUMNS}
        return copy.deepcopy({
            "username": user["username"], "user_id": user["user_id"],
            "patient_id": patient["patient_id"], "user": clean,
            "patient": patient, "contact": contact,
            "facility_name": facility["facility_name"] if facility else "",
        })

    def update_direct_fields(self, username, phone_number, email, address):
        """The three things a patient may change herself."""
        phone = (phone_number or "").strip() or None
        email = (email or "").strip() or None
        if not phone:
            raise StorageError("Please enter your phone number.")
        if not (address or "").strip():
            raise StorageError("Please enter your address.")
        with self.tx() as d:
            user = _user(d, username)
            self.actor = user["user_id"]
            for other in d["user_account"]:
                if other["user_id"] == user["user_id"]:
                    continue
                if other.get("phone_number") == phone:
                    raise StorageError(
                        "That phone number is already registered.")
                if email and (other.get("email") or "").lower() == email.lower():
                    raise StorageError("That email is already registered.")
            self._update(d, "user_account", user, phone_number=phone,
                         email=email, address=address.strip())

    def change_password(self, username, old_password, new_password):
        self.check_password(username, old_password, wrong_text="Wrong Password")
        if len(new_password or "") < 4:
            raise StorageError("New password must be at least 4 characters.")
        with self.tx() as d:
            user = _user(d, username)
            self.actor = user["user_id"]
            user["password_hash"] = hash_password(new_password)
            self._audit(d, "UPDATE", "user_account", user["user_id"],
                        "password changed", "password changed")

    # -- profile change requests (profile_change_request table) -----------------
    def request_profile_change(self, username, field_name, new_value, reason):
        """field_name: name, date_of_birth, gender, marital_status or
        contact_person. 'name' = 'First Last'; 'contact_person' =
        'Full Name (Relationship)'. A reason is required by the database."""
        if field_name not in CHANGE_FIELDS:
            raise StorageError("That field cannot be changed by request.")
        new_value = (new_value or "").strip()
        reason = (reason or "").strip()
        if not new_value:
            raise StorageError("Please enter the new value.")
        if not reason:
            raise StorageError("Please give a reason for the change.")
        with self.tx() as d:
            user = _user(d, username)
            self.actor = user["user_id"]
            cp = next(c for c in d["contact_person"]
                      if c["contact_person_id"] == user["contact_person_id"])
            old = {
                "name": _split_name(user),
                "date_of_birth": user["date_of_birth"],
                "gender": user["gender"],
                "marital_status": user.get("marital_status") or "Not set",
                "contact_person": f"{cp['full_name']} ({cp['relationship']})",
            }[field_name]
            if old == new_value:
                raise StorageError("That is the same as the current value.")
            if any(r["user_id"] == user["user_id"]
                   and r["field_name"] == field_name
                   and r["request_status"] == "Pending"
                   for r in d["profile_change_request"]):
                raise StorageError(
                    "A request for this field is already waiting.")
            self._insert(d, "profile_change_request", {
                "user_id": user["user_id"], "submitted_by": user["user_id"],
                "field_name": field_name, "old_value": old,
                "new_value": new_value, "reason": reason,
                "request_status": "Pending", "reviewed_by": None,
                "decline_reason": None, "created_at": _iso(_now(d)),
                "reviewed_at": None})
            self._log(d, user["user_id"], "Request Profile Change",
                      f"Asked to change {field_name}")

    def list_profile_requests(self, username):
        d = self._read()
        user = _user(d, username)
        rows = [r for r in d["profile_change_request"]
                if r["user_id"] == user["user_id"]]
        return copy.deepcopy(sorted(rows, key=lambda r: r["created_at"],
                                    reverse=True))

    def list_children(self, username):
        d = self._read()
        user = _user(d, username)
        patient = next(p for p in d["patient"]
                       if p["user_id"] == user["user_id"])
        rows = [c for c in d["child"]
                if c["patient_id"] == patient["patient_id"] and c["is_active"]]
        return copy.deepcopy(sorted(rows, key=lambda r: r["date_of_birth"]))

    # ======================================================================
    # REMINDERS (reminder table)
    # A patient's own reminder is stored as  title + newline + note.
    # ======================================================================
    @staticmethod
    def _reminder_view(row, own_id):
        message = row["reminder_message"]
        title, _, rest = message.partition("\n")
        when = row.get("reminder_date") or row["created_at"]
        return {
            "reminder_id": row["reminder_id"], "type": row["reminder_type"],
            "message": message, "title": title, "note": rest.strip(),
            "when": when, "date": when[:10], "time": when[11:16],
            "is_read": row["is_read"], "own": row.get("sent_by") == own_id,
            "appointment_id": row.get("appointment_id"),
        }

    def list_reminders(self, username):
        d = self._read()
        user = _user(d, username)
        rows = [r for r in d["reminder"]
                if r["recipient_user_id"] == user["user_id"]]
        views = [self._reminder_view(r, user["user_id"]) for r in rows]
        return sorted(views, key=lambda v: v["when"])

    def add_reminder(self, username, title, date_iso, time_hhmm, note=""):
        title = (title or "").strip()
        if not title:
            raise StorageError("Please enter a title for the reminder.")
        message = title + (f"\n{note.strip()}" if (note or "").strip() else "")
        with self.tx() as d:
            user = _user(d, username)
            self.actor = user["user_id"]
            self._insert(d, "reminder", {
                "recipient_user_id": user["user_id"], "appointment_id": None,
                "sent_by": user["user_id"], "reminder_type": "General",
                "reminder_message": message, "channel": "in_app",
                "sent_status": "Sent", "is_read": False, "read_at": None,
                "reminder_date": f"{date_iso} {time_hhmm}:00",
                "created_at": _iso(_now(d))})

    def mark_reminder(self, username, reminder_id, is_read):
        with self.tx() as d:
            user = _user(d, username)
            row = next((r for r in d["reminder"]
                        if r["reminder_id"] == reminder_id
                        and r["recipient_user_id"] == user["user_id"]), None)
            if row is None:
                raise StorageError("Reminder not found.")
            row["is_read"] = bool(is_read)
            row["read_at"] = _iso(_now(d)) if is_read else None

    def delete_reminder(self, username, reminder_id):
        with self.tx() as d:
            user = _user(d, username)
            row = next((r for r in d["reminder"]
                        if r["reminder_id"] == reminder_id
                        and r["recipient_user_id"] == user["user_id"]), None)
            if row is None:
                raise StorageError("Reminder not found.")
            if row.get("sent_by") != user["user_id"]:
                raise StorageError(
                    "Only reminders you created yourself can be deleted.")
            d["reminder"].remove(row)

    def _send_reminder(self, d, recipient_id, message, reminder_type="General",
                       appointment_id=None, sent_by=None):
        self._insert(d, "reminder", {
            "recipient_user_id": recipient_id,
            "appointment_id": appointment_id, "sent_by": sent_by,
            "reminder_type": reminder_type, "reminder_message": message,
            "channel": "in_app", "sent_status": "Sent", "is_read": False,
            "read_at": None, "reminder_date": _iso(_now(d)),
            "created_at": _iso(_now(d))})

    # ======================================================================
    # APPOINTMENTS (appointment, arrival_code)
    # ======================================================================
    def _patient_row(self, d, username):
        user = _user(d, username)
        if user is None or user["role"] != "patient":
            raise StorageError("Patient not found.")
        patient = next(p for p in d["patient"]
                       if p["user_id"] == user["user_id"])
        return user, patient

    def _patient_appointments(self, d, patient):
        child_ids = {c["child_id"] for c in d["child"]
                     if c["patient_id"] == patient["patient_id"]}
        return [a for a in d["appointment"]
                if a["patient_id"] == patient["patient_id"]
                or a["child_id"] in child_ids]

    @staticmethod
    def _effective_status(d, a, now):
        """Scheduled turns into Late, then Missed, when the patient has not
        arrived (not for Delivery or Emergency)."""
        status = a["appointment_status"]
        st = d["system_settings"][0]
        kind = next(t for t in d["appointment_type"]
                    if t["appointment_type_id"] == a["appointment_type_id"])
        if (status in ("Scheduled", "Reassigned") and a.get("appointment_date")
                and not a.get("patient_arrived_at")
                and kind["applies_lateness_rules"]):
            minutes = (now - _parse(a["appointment_date"])).total_seconds() / 60
            if minutes >= st["missed_after_minutes"]:
                return "Missed"
            if minutes >= st["late_grace_minutes"]:
                return "Late"
        return status

    def _decorate(self, d, a, now):
        st = d["system_settings"][0]
        out = dict(a)
        kind = next(t for t in d["appointment_type"]
                    if t["appointment_type_id"] == a["appointment_type_id"])
        out["type_name"] = kind["type_name"]
        if a["child_id"]:
            child = next(c for c in d["child"] if c["child_id"] == a["child_id"])
            out["for_name"] = child["child_name"]
        else:
            out["for_name"] = "Mother"
        giver = next((u for u in d["user_account"]
                      if u["user_id"] == a["caregiver_id"]), None)
        out["caregiver_name"] = _split_name(giver) if giver else ""
        ptype = next((p for p in d["provider_type"] if giver and
                      p["provider_type_id"] == giver["provider_type_id"]), None)
        out["caregiver_type"] = ptype["type_name"] if ptype else ""
        fac = next((f for f in d["facility"]
                    if f["facility_id"] == a["facility_id"]), None)
        out["facility_name"] = fac["facility_name"] if fac else ""

        effective = self._effective_status(d, a, now)
        out["effective_status"] = effective
        is_open = (a["appointment_status"] in OPEN_STATUSES
                   and effective not in ("Late", "Missed"))
        out["tab"] = "Upcoming" if is_open else "Past"

        codes = [c for c in d["arrival_code"]
                 if c["appointment_id"] == a["appointment_id"]
                 and c["for_role"] == "patient"]
        last = codes[-1] if codes else None
        out["code_status"] = last["code_status"] if last else ""

        when = _parse(a["appointment_date"]) if a.get("appointment_date") else None
        window = timedelta(minutes=st["arrival_code_minutes_before"])
        out["can_request_code"] = bool(
            a["appointment_status"] in ("Scheduled", "Reassigned")
            and when and not a.get("patient_arrived_at")
            and when - window <= now <= when and not last)
        out["can_cancel"] = bool(
            a["appointment_status"] in OPEN_STATUSES
            and not a.get("patient_arrived_at")
            and not a.get("consultation_ended_at"))
        out["in_consultation"] = bool(
            a["appointment_status"] in ("Scheduled", "Reassigned")
            and a.get("patient_arrived_at") and a.get("provider_arrived_at")
            and not a.get("consultation_ended_at"))
        return out

    def list_appointments(self, username):
        d = self._read()
        _, patient = self._patient_row(d, username)
        now = _now(d)
        rows = [self._decorate(d, a, now)
                for a in self._patient_appointments(d, patient)]
        return sorted(rows, key=lambda r: (r.get("appointment_date")
                                           or r["created_at"]), reverse=True)

    def request_appointment(self, username, appointment_type_id, issue,
                            urgency="Routine", child_id=None, emergency=False):
        """Same rules as sp_book_appointment: creates a 'Requested' row.
        The receptionist schedules it later."""
        issue = (issue or "").strip()
        if urgency not in ("Routine", "Soon", "Urgent"):
            raise StorageError("Please choose how urgent it is.")
        with self.tx() as d:
            user, patient = self._patient_row(d, username)
            self.actor = user["user_id"]
            if child_id is not None and not any(
                    c["child_id"] == child_id
                    and c["patient_id"] == patient["patient_id"]
                    and c["is_active"] for c in d["child"]):
                raise StorageError("That child is not on your profile.")
            if not any(t["appointment_type_id"] == appointment_type_id
                       and t["is_active"] for t in d["appointment_type"]):
                raise StorageError("Please choose the type of visit.")
            if emergency:
                urgency = "Urgent"
            row = self._insert(d, "appointment", {
                "patient_id": None if child_id else patient["patient_id"],
                "child_id": child_id, "caregiver_id": None,
                "facility_id": None, "appointment_type_id": appointment_type_id,
                "appointment_date": None, "room": None,
                "appointment_status": "Requested", "urgency": urgency,
                "issue_description": issue or None,
                "is_emergency": bool(emergency), "assigned_by": None,
                "patient_arrived_at": None, "patient_arrival_method": None,
                "patient_confirmed_by": None, "provider_arrived_at": None,
                "provider_arrival_method": None, "provider_confirmed_by": None,
                "consultation_ended_at": None, "cancelled_by": None,
                "cancel_reason": None, "cancelled_at": None,
                "rescheduled_from": None, "notes": None,
                "created_at": _iso(_now(d))})
            self._log(d, user["user_id"],
                      "Emergency Alert" if emergency else "Request Appointment",
                      f"Requested appointment {row['appointment_id']}")
        return row["appointment_id"]

    def send_emergency(self, username):
        """The red button: an Emergency request for the receptionist."""
        kind = next(t for t in self.appointment_types()
                    if t["type_name"] == "Emergency")
        return self.request_appointment(
            username, kind["appointment_type_id"],
            "Emergency alert sent from the patient dashboard",
            urgency="Urgent", emergency=True)

    def list_emergencies(self, username):
        return [a for a in self.list_appointments(username)
                if a["is_emergency"]]

    def cancel_appointment(self, username, appointment_id, reason):
        reason = (reason or "").strip()
        if not reason:
            raise StorageError("Please give a reason for cancelling.")
        with self.tx() as d:
            user, patient = self._patient_row(d, username)
            self.actor = user["user_id"]
            appt = next((a for a in self._patient_appointments(d, patient)
                         if a["appointment_id"] == appointment_id), None)
            if appt is None:
                raise StorageError("Appointment not found.")
            if (appt["appointment_status"] not in OPEN_STATUSES
                    or appt.get("patient_arrived_at")
                    or appt.get("consultation_ended_at")):
                raise StorageError(
                    "This appointment can no longer be cancelled.")
            now = _now(d)
            self._update(d, "appointment", appt,
                         appointment_status="Cancelled",
                         cancelled_by=user["user_id"], cancel_reason=reason,
                         cancelled_at=_iso(now))
            self._log(d, user["user_id"], "Cancel Appointment",
                      f"Cancelled appointment {appointment_id}")

    def request_arrival_code(self, username, appointment_id):
        with self.tx() as d:
            user, patient = self._patient_row(d, username)
            self.actor = user["user_id"]
            appt = next((a for a in self._patient_appointments(d, patient)
                         if a["appointment_id"] == appointment_id), None)
            if appt is None:
                raise StorageError("Appointment not found.")
            if not self._decorate(d, appt, _now(d))["can_request_code"]:
                raise StorageError(
                    "A code can only be requested from 30 minutes before "
                    "the appointment until it starts.")
            self._insert(d, "arrival_code", {
                "appointment_id": appointment_id, "for_role": "patient",
                "requested_by": user["user_id"], "generated_by": None,
                "code": None, "code_status": "Requested",
                "failed_attempts": 0, "created_at": _iso(_now(d)),
                "generated_at": None, "used_at": None})
            self._log(d, user["user_id"], "Request Arrival Code",
                      f"Requested an arrival code for appointment "
                      f"{appointment_id}")

    def submit_arrival_code(self, username, appointment_id, code):
        """The receptionist tells her the code; entering it records arrival."""
        error = None
        with self.tx() as d:
            user, patient = self._patient_row(d, username)
            self.actor = user["user_id"]
            st = d["system_settings"][0]
            now = _now(d)
            row = next((c for c in reversed(d["arrival_code"])
                        if c["appointment_id"] == appointment_id
                        and c["for_role"] == "patient"
                        and c["code_status"] == "Generated"), None)
            appt = next((a for a in self._patient_appointments(d, patient)
                         if a["appointment_id"] == appointment_id), None)
            if row is None or appt is None:
                error = "There is no code waiting for this appointment."
            elif (now - _parse(row["generated_at"])
                  > timedelta(minutes=st["code_expiry_minutes"])):
                row["code_status"] = "Expired"
                error = "That code has expired. Ask the receptionist."
            elif (code or "").strip() != row["code"]:
                row["failed_attempts"] += 1
                if row["failed_attempts"] >= st["max_attempts"]:
                    row["code_status"] = "Expired"
                    error = ("Too many wrong codes. Ask the receptionist to "
                             "confirm your arrival.")
                else:
                    error = "Wrong Code"
            else:
                row["code_status"] = "Used"
                row["used_at"] = _iso(now)
                self._update(d, "appointment", appt,
                             patient_arrived_at=_iso(now),
                             patient_arrival_method="code")
        if error:
            raise StorageError(error)

    # ======================================================================
    # EDIT CODES (edit_code table)
    # An edit code is only possible while an appointment is IN CONSULTATION:
    # patient arrived AND care giver arrived, consultation not ended.
    # ======================================================================
    def _consultation(self, d, patient):
        found = [a for a in self._patient_appointments(d, patient)
                 if a["appointment_status"] in ("Scheduled", "Reassigned")
                 and a.get("patient_arrived_at")
                 and a.get("provider_arrived_at")
                 and not a.get("consultation_ended_at")]
        return found[-1] if found else None

    def edit_state(self, username):
        d = self._read()
        user, patient = self._patient_row(d, username)
        appt = self._consultation(d, patient)
        if appt is None:
            return {"in_consultation": False, "status": "",
                    "appointment_id": None, "caregiver_name": ""}
        codes = [c for c in d["edit_code"]
                 if c["patient_id"] == patient["patient_id"]
                 and c["appointment_id"] == appt["appointment_id"]
                 and c["purpose"] == "edit"]
        giver = next((u for u in d["user_account"]
                      if u["user_id"] == appt["caregiver_id"]), None)
        return {"in_consultation": True,
                "status": codes[-1]["code_status"] if codes else "",
                "appointment_id": appt["appointment_id"],
                "caregiver_name": _split_name(giver) if giver else ""}

    def request_edit_code(self, username):
        """Anyone holding the device may press the button. Needs an
        appointment in consultation. The admin approves; if the 'admin away'
        switch is on, the code is generated at once."""
        with self.tx() as d:
            user, patient = self._patient_row(d, username)
            self.actor = user["user_id"]
            appt = self._consultation(d, patient)
            if appt is None:
                raise StorageError(
                    "No appointment is in consultation. The patient and the "
                    "care giver must both be checked in by the receptionist.")
            existing = [c for c in d["edit_code"]
                        if c["patient_id"] == patient["patient_id"]
                        and c["appointment_id"] == appt["appointment_id"]
                        and c["purpose"] == "edit"
                        and c["code_status"] in ("Requested", "Approved")]
            if existing:
                return existing[-1]["code_status"]
            now = _now(d)
            row = self._insert(d, "edit_code", {
                "patient_id": patient["patient_id"],
                "requested_by": user["user_id"],
                "appointment_id": appt["appointment_id"], "purpose": "edit",
                "code": None, "code_status": "Requested",
                "auto_approved": False, "approved_by": None,
                "failed_attempts": 0, "created_at": _iso(now),
                "decided_at": None, "used_at": None})
            self._log(d, user["user_id"], "Request Edit Code",
                      f"Edit code requested for appointment "
                      f"{appt['appointment_id']}")
            if d["system_settings"][0]["auto_approve_edit_codes"]:
                code = f"{secrets.randbelow(10000):04d}"
                row.update({"code": code, "code_status": "Approved",
                            "auto_approved": True, "decided_at": _iso(now)})
                self._send_reminder(
                    d, user["user_id"],
                    f"Your edit code is {code}. It is valid for this "
                    "consultation only.", "General",
                    appt["appointment_id"])
                return "Approved"
        return "Requested"

    def use_edit_code(self, username, code):
        """Enter the code. Right: the code is used up and editing opens.
        Returns the care giver of the consultation (for the audit trail)."""
        error = None
        result = None
        with self.tx() as d:
            user, patient = self._patient_row(d, username)
            appt = self._consultation(d, patient)
            row = None
            if appt is not None:
                approved = [c for c in d["edit_code"]
                            if c["patient_id"] == patient["patient_id"]
                            and c["appointment_id"] == appt["appointment_id"]
                            and c["purpose"] == "edit"
                            and c["code_status"] == "Approved"]
                row = approved[-1] if approved else None
            if row is None:
                error = "There is no approved edit code. Please request one."
            elif (code or "").strip() != row["code"]:
                row["failed_attempts"] += 1
                if row["failed_attempts"] >= 4:
                    row["code_status"] = "Declined"
                    error = ("Too many wrong codes. Please request a new "
                             "code.")
                else:
                    error = "Wrong Code"
            else:
                row["code_status"] = "Used"
                row["used_at"] = _iso(_now(d))
                result = {"appointment_id": appt["appointment_id"],
                          "caregiver_id": appt["caregiver_id"],
                          "edit_code_id": row["edit_code_id"]}
        if error:
            raise StorageError(error)
        return result


# ----------------------------------------------------------------------
# PostgreSQL backend (stub: filled in at the last step)
# ----------------------------------------------------------------------
class PostgresStore:
    """Same method names as JsonStore. Each one will call your stored
    procedures (sp_register_patient, sp_book_appointment, ...) and plain
    SQL on your 39 tables. Needs:  pip install psycopg2-binary"""

    def __init__(self, **config):
        self.config = {**POSTGRES, **config}

    def connect(self):
        try:
            import psycopg2 
        except ImportError:
            raise StorageError("PostgreSQL needs:  pip install psycopg2-binary")
        return psycopg2.connect(**self.config)

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        raise NotImplementedError(
            f"The PostgreSQL version of '{name}' is not written yet. "
            "Use MCHMS_BACKEND=json until the database step.")


def make_store():
    if BACKEND == "postgres":
        import mchms_postgres
        return mchms_postgres.PostgresStore()
    return JsonStore()


db = make_store()
print("MCHMS storage:", db.__class__.__name__)

# ----------------------------------------------------------------------
# Test on its own:  python mchms_storage.py
# ----------------------------------------------------------------------
if __name__ == "__main__":
    print(f"Backend:   {BACKEND}")
    print(f"Data file: {DATA_FILE}")
    if isinstance(db, JsonStore):
        data = db._read()
        for table in ("facility", "provider_type", "appointment_type",
                      "appointment_type_provider", "vaccine",
                      "vaccine_schedule", "system_settings", "user_account",
                      "patient", "appointment"):
            print(f"  {table:28s} {len(data[table])} rows")
        print("Vaccine doses for the Immunization page:")
        for dose in db.vaccine_doses():
            print(f"  {dose['vaccine_name']} dose {dose['dose_number']}"
                  f"  (day {dose['recommended_age_days']})")