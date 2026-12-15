import copy
import secrets
from datetime import timedelta

from mchms_storage import (
    JsonStore, StorageError, SECRET_COLUMNS, CHANGE_FIELDS,
    _iso, _parse, _now, _split_name, _user, hash_password,
)


def _uid(d, user_id):
    return next((u for u in d["user_account"] if u["user_id"] == user_id),
                None)


def _name(d, user_id):
    user = _uid(d, user_id)
    return _split_name(user) if user else ""


def _rec(d, username):
    user = _user(d, username)
    if (user is None or user["role"] != "receptionist"
            or user["account_status"] != "active"):
        raise StorageError("Only an active receptionist can do this.")
    return user


def _patient(d, username):
    user = _user(d, username)
    if user is None or user["role"] != "patient":
        raise StorageError("Patient not found.")
    patient = next(p for p in d["patient"] if p["user_id"] == user["user_id"])
    return user, patient


def _appt(d, appointment_id):
    found = next((a for a in d["appointment"]
                  if a["appointment_id"] == appointment_id), None)
    if found is None:
        raise StorageError("Appointment not found.")
    return found


def _who(d, a):
    """(label, patient's user account) for an appointment."""
    if a.get("patient_id"):
        patient = next(p for p in d["patient"]
                       if p["patient_id"] == a["patient_id"])
        user = _uid(d, patient["user_id"])
        return _split_name(user), user
    child = next(c for c in d["child"] if c["child_id"] == a["child_id"])
    patient = next(p for p in d["patient"]
                   if p["patient_id"] == child["patient_id"])
    user = _uid(d, patient["user_id"])
    return f"{child['child_name']} (child of {_split_name(user)})", user


def _type(d, a):
    return next(t["type_name"] for t in d["appointment_type"]
                if t["appointment_type_id"] == a["appointment_type_id"])


def _allowed(d, type_id, giver):
    """Same rule as trigger trg_validate_caregiver_type."""
    return any(m["appointment_type_id"] == type_id
               and m["provider_type_id"] == giver.get("provider_type_id")
               for m in d["appointment_type_provider"])


def _both_in(a):
    return bool(a["appointment_status"] in ("Scheduled", "Reassigned")
                and a.get("patient_arrived_at") and a.get("provider_arrived_at")
                and not a.get("consultation_ended_at"))


def _nice(text):
    return _parse(text).strftime("%d %b %Y at %H:%M")


def _for_text(a, label):
    return "" if a.get("patient_id") else f" for {label.split(' (')[0]}"


class _RecMethods:
    # ------------------------------------------------------------------
    # The receptionist account and sign-in
    # ------------------------------------------------------------------
    def ensure_receptionist(self):
        """Creates the receptionist from your SQL script if none exists:
        REC-000001, password pass123."""
        with self.tx() as d:
            if any(u["role"] == "receptionist" for u in d["user_account"]):
                return
            stamp = _iso(_now(d))
            cp = self._insert(d, "contact_person", {
                "full_name": "Abu Koroma", "relationship": "Husband",
                "date_of_birth": "1988-07-19", "phone_number": "+23278000011",
                "occupation": "Driver", "educational_status": "SSS",
                "address": "Lumley", "created_at": stamp})
            self._insert(d, "user_account", {
                "facility_id": 4, "provider_type_id": None,
                "contact_person_id": cp["contact_person_id"],
                "username": "REC-000001",
                "password_hash": hash_password("pass123"),
                "role": "receptionist", "first_name": "Mariama",
                "last_name": "Koroma", "date_of_birth": "1990-12-04",
                "gender": "Female", "marital_status": "Single",
                "address": "Lumley", "phone_number": "+23270000004",
                "email": "mariama@mchms.sl", "licence_number": None,
                "default_room": None, "on_duty": False,
                "portal_code_hash": None, "account_status": "active",
                "failed_attempts": 0, "locked_until": None,
                "blocked_reason": None, "blocked_date": None,
                "blocked_by": None, "created_by": None, "last_login": None,
                "created_at": stamp})

    def login_staff(self, username, password, role, wrong_text):
        user = self.check_password(username, password, wrong_text=wrong_text,
                                   role=role, record_login=True)
        self.actor = user["user_id"]
        return user

    def get_staff(self, username):
        d = self._read()
        user = _user(d, username)
        if user is None:
            raise StorageError("User not found.")
        contact = next(c for c in d["contact_person"]
                       if c["contact_person_id"] == user["contact_person_id"])
        facility = next((f for f in d["facility"]
                         if f["facility_id"] == user.get("facility_id")), None)
        clean = {k: v for k, v in user.items() if k not in SECRET_COLUMNS}
        return copy.deepcopy({
            "user": clean, "contact": contact,
            "facility_name": facility["facility_name"] if facility else ""})

    # ------------------------------------------------------------------
    # Patient accounts
    # ------------------------------------------------------------------
    def list_patients(self, search=""):
        d = self._read()
        search = (search or "").strip().lower()
        rows = []
        for p in d["patient"]:
            u = _uid(d, p["user_id"])
            name = _split_name(u)
            if search and not any(search in (t or "").lower() for t in
                                  (name, u["username"], u.get("phone_number"))):
                continue
            rows.append({
                "username": u["username"], "name": name,
                "phone": u.get("phone_number") or "",
                "address": u.get("address") or "",
                "dob": u["date_of_birth"], "patient_id": p["patient_id"],
                "status": u["account_status"].title()})
        return sorted(rows, key=lambda r: r["username"])

    def mark_created_by(self, rec_username, patient_username):
        """A patient registered at the receptionist's desk."""
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            user, patient = _patient(d, patient_username)
            self._update(d, "user_account", user, created_by=rec["user_id"])
            self._update(d, "patient", patient, created_by=rec["user_id"])
            self._log(d, rec["user_id"], "Register Patient",
                      f"Registered {_split_name(user)} ({patient_username})")

    def staff_update_direct(self, rec_username, patient_username,
                            phone_number, email, address):
        """Phone, email and address change at once."""
        phone = (phone_number or "").strip() or None
        email = (email or "").strip() or None
        if not phone:
            raise StorageError("Please enter the phone number.")
        if not (address or "").strip():
            raise StorageError("Please enter the address.")
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            user, _ = _patient(d, patient_username)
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

    def staff_request_change(self, rec_username, patient_username, field_name,
                             new_value, reason):
        """Name, date of birth, gender, marital status and contact person
        need the admin: the receptionist sends a request for the patient."""
        if field_name not in CHANGE_FIELDS:
            raise StorageError("That field cannot be changed by request.")
        new_value = (new_value or "").strip()
        reason = (reason or "").strip()
        if not new_value:
            raise StorageError("Please enter the new value.")
        if not reason:
            raise StorageError("Please give a reason for the change.")
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            user, _ = _patient(d, patient_username)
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
                "user_id": user["user_id"], "submitted_by": rec["user_id"],
                "field_name": field_name, "old_value": old,
                "new_value": new_value, "reason": reason,
                "request_status": "Pending", "reviewed_by": None,
                "decline_reason": None, "created_at": _iso(_now(d)),
                "reviewed_at": None})
            self._log(d, rec["user_id"], "Request Profile Change",
                      f"Asked to change {field_name} of {patient_username}")

    def book_for_patient(self, rec_username, patient_username,
                         appointment_type_id, issue, urgency="Routine",
                         child_id=None):
        """The receptionist books a request for a patient. It then waits
        to be assigned, like any other request."""
        d = self._read()
        rec = _rec(d, rec_username)
        new_id = self.request_appointment(
            patient_username, appointment_type_id, issue, urgency=urgency,
            child_id=child_id)
        self.actor = rec["user_id"]
        self.log_activity(rec_username, "Book Appointment",
                          f"Booked appointment {new_id} for {patient_username}")
        return new_id

    # ------------------------------------------------------------------
    # Appointments
    # ------------------------------------------------------------------
    def rec_appointments(self):
        """Every appointment with what the receptionist needs to act.
        group: pending (needs a care giver or is still ahead), current
        (arrival window open, late, arrived, in consultation) or past."""
        d = self._read()
        now = _now(d)
        st = d["system_settings"][0]
        window = timedelta(minutes=st["arrival_code_minutes_before"])
        rows = []
        for a in d["appointment"]:
            deco = self._decorate(d, a, now)
            label, owner = _who(d, a)
            raw = a["appointment_status"]
            effective = deco["effective_status"]
            when = (_parse(a["appointment_date"])
                    if a.get("appointment_date") else None)
            if raw in ("Requested", "Awaiting Reassignment"):
                group = "pending"
            elif raw in ("Scheduled", "Reassigned"):
                if a.get("consultation_ended_at") or effective == "Missed":
                    group = "past"
                elif (a.get("patient_arrived_at") or a.get("provider_arrived_at")
                      or (when and when - window <= now)):
                    group = "current"
                else:
                    group = "pending"
            else:
                group = "past"
            rows.append({
                "appointment_id": a["appointment_id"], "group": group,
                "raw_status": raw, "status": effective,
                "is_emergency": a["is_emergency"], "urgency": a["urgency"],
                "type_name": deco["type_name"],
                "type_id": a["appointment_type_id"], "patient": label,
                "username": owner["username"],
                "phone": owner.get("phone_number") or "",
                "date": a.get("appointment_date") or "",
                "caregiver_id": a.get("caregiver_id"),
                "caregiver_name": deco["caregiver_name"],
                "caregiver_type": deco["caregiver_type"],
                "room": a.get("room") or "",
                "facility_name": deco["facility_name"],
                "issue": a.get("issue_description") or "",
                "patient_in": bool(a.get("patient_arrived_at")),
                "provider_in": bool(a.get("provider_arrived_at")),
                "in_consultation": _both_in(a),
                "created_at": a["created_at"], "notes": a.get("notes") or ""})
        rows.sort(key=lambda r: (not r["is_emergency"], r["date"] or "9999",
                                 r["created_at"]))
        return copy.deepcopy(rows)

    def caregivers_for(self, appointment_id):
        """Active health givers whose type may handle this appointment."""
        d = self._read()
        a = _appt(d, appointment_id)
        types = {p["provider_type_id"]: p["type_name"]
                 for p in d["provider_type"]}
        rows = []
        for u in d["user_account"]:
            if (u["role"] == "caregiver" and u["account_status"] == "active"
                    and _allowed(d, a["appointment_type_id"], u)):
                rows.append({
                    "user_id": u["user_id"], "name": _split_name(u),
                    "type": types.get(u.get("provider_type_id"), ""),
                    "on_duty": u["on_duty"],
                    "room": u.get("default_room") or "",
                    "facility_id": u.get("facility_id")})
        return sorted(rows, key=lambda r: (not r["on_duty"], r["name"]))

    def assign_appointment(self, rec_username, appointment_id, caregiver_id,
                           when_text, room, facility_id):
        """A request becomes a real appointment: care giver, date, room."""
        when = _parse(when_text)
        room = (room or "").strip()
        if not room:
            raise StorageError("Please enter the room.")
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            a = _appt(d, appointment_id)
            if a["appointment_status"] != "Requested":
                raise StorageError("This request was already handled.")
            giver = _uid(d, caregiver_id)
            if (giver is None or giver["role"] != "caregiver"
                    or giver["account_status"] != "active"):
                raise StorageError("Please choose an active health giver.")
            if not _allowed(d, a["appointment_type_id"], giver):
                ptype = next(p["type_name"] for p in d["provider_type"]
                             if p["provider_type_id"]
                             == giver["provider_type_id"])
                raise StorageError(
                    f"A {ptype} cannot handle a {_type(d, a)} appointment.")
            now = _now(d)
            if not a["is_emergency"] and when < now - timedelta(minutes=5):
                raise StorageError("Please choose a time in the future.")
            self._update(d, "appointment", a, caregiver_id=caregiver_id,
                         facility_id=facility_id or giver.get("facility_id"),
                         appointment_date=_iso(when), room=room,
                         appointment_status="Scheduled",
                         assigned_by=rec["user_id"])
            label, owner = _who(d, a)
            kind = _type(d, a)
            extra = _for_text(a, label)
            if a["is_emergency"]:
                self._send_reminder(
                    d, giver["user_id"],
                    f"Emergency: {label} needs you at the {room}. "
                    "Please come immediately.", "Emergency Call",
                    appointment_id, rec["user_id"])
                self._send_reminder(
                    d, owner["user_id"],
                    "An emergency care giver has been called and care is "
                    "being arranged.", "Assigned", appointment_id,
                    rec["user_id"])
            else:
                self._send_reminder(
                    d, owner["user_id"],
                    f"Your {kind}{extra} is booked for {_nice(_iso(when))} in "
                    f"{room} with {_split_name(giver)}.", "Assigned",
                    appointment_id, rec["user_id"])
                self._send_reminder(
                    d, giver["user_id"],
                    f"{kind} for {label} on {_nice(_iso(when))} in {room}.",
                    "Assigned", appointment_id, rec["user_id"])

    def assign_emergency(self, rec_username, appointment_id, caregiver_id):
        d = self._read()
        giver = _uid(d, caregiver_id)
        if giver is None:
            raise StorageError("Please choose a health giver.")
        self.assign_appointment(
            rec_username, appointment_id, caregiver_id, _iso(_now(d)),
            "Emergency Room", giver.get("facility_id"))

    def decline_request(self, rec_username, appointment_id, reason):
        reason = (reason or "").strip()
        if not reason:
            raise StorageError("Please give a reason.")
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            a = _appt(d, appointment_id)
            if a["appointment_status"] != "Requested":
                raise StorageError("This request was already handled.")
            self._update(d, "appointment", a, appointment_status="Declined",
                         assigned_by=rec["user_id"],
                         notes=f"Declined: {reason}")
            label, owner = _who(d, a)
            self._send_reminder(
                d, owner["user_id"],
                f"Your {_type(d, a)} request{_for_text(a, label)} was "
                f"declined. Reason: {reason}", "General", appointment_id,
                rec["user_id"])

    def reschedule_appointment(self, rec_username, appointment_id, when_text,
                               change_id=None):
        """Same steps as transaction 6 (reschedule): a new appointment is
        made, the old one becomes Rescheduled, both people are told."""
        when = _parse(when_text)
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            a = _appt(d, appointment_id)
            if a["appointment_status"] not in ("Scheduled", "Reassigned"):
                raise StorageError("Only a scheduled appointment can be "
                                   "rescheduled.")
            if a.get("patient_arrived_at") or a.get("provider_arrived_at"):
                raise StorageError("Someone has already arrived, so this "
                                   "appointment cannot be rescheduled.")
            if when < _now(d) - timedelta(minutes=5):
                raise StorageError("Please choose a time in the future.")
            change = None
            if change_id is not None:
                change = next((c for c in d["appointment_change"]
                               if c["change_id"] == change_id), None)
                if (change is None or change["change_status"] != "Pending"
                        or change["change_type"] != "Reschedule"):
                    raise StorageError("This reschedule request is not "
                                       "waiting any more.")
            old_when = a["appointment_date"]
            new = self._insert(d, "appointment", {
                "patient_id": a["patient_id"], "child_id": a["child_id"],
                "caregiver_id": a["caregiver_id"],
                "facility_id": a["facility_id"],
                "appointment_type_id": a["appointment_type_id"],
                "appointment_date": _iso(when), "room": a["room"],
                "appointment_status": "Scheduled", "urgency": a["urgency"],
                "issue_description": a["issue_description"],
                "is_emergency": False, "assigned_by": rec["user_id"],
                "patient_arrived_at": None, "patient_arrival_method": None,
                "patient_confirmed_by": None, "provider_arrived_at": None,
                "provider_arrival_method": None, "provider_confirmed_by": None,
                "consultation_ended_at": None, "cancelled_by": None,
                "cancel_reason": None, "cancelled_at": None,
                "rescheduled_from": a["appointment_id"],
                "notes": f"Moved from {_nice(old_when)}",
                "created_at": _iso(_now(d))})
            self._update(d, "appointment", a, appointment_status="Rescheduled")
            if change is not None:
                change.update(new_date=_iso(when),
                              new_appointment_id=new["appointment_id"],
                              handled_by=rec["user_id"],
                              handled_at=_iso(_now(d)),
                              change_status="Completed")
            label, owner = _who(d, a)
            self._send_reminder(
                d, owner["user_id"],
                f"Your appointment{_for_text(a, label)} has moved from "
                f"{_nice(old_when)} to {_nice(_iso(when))}.", "Rescheduled",
                new["appointment_id"], rec["user_id"])
            if a["caregiver_id"]:
                self._send_reminder(
                    d, a["caregiver_id"],
                    f"The appointment with {label} has moved to "
                    f"{_nice(_iso(when))}.", "Rescheduled",
                    new["appointment_id"], rec["user_id"])
            return new["appointment_id"]

    def send_reminder_for(self, rec_username, appointment_id, to, message):
        """to: 'patient', 'caregiver' or 'both'."""
        message = (message or "").strip()
        if not message:
            raise StorageError("Please write the reminder.")
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            a = _appt(d, appointment_id)
            _, owner = _who(d, a)
            sent = 0
            if to in ("patient", "both"):
                self._send_reminder(d, owner["user_id"], message, "General",
                                    appointment_id, rec["user_id"])
                sent += 1
            if to in ("caregiver", "both") and a.get("caregiver_id"):
                self._send_reminder(d, a["caregiver_id"], message, "General",
                                    appointment_id, rec["user_id"])
                sent += 1
            if not sent:
                raise StorageError("There is nobody to send it to.")
            self._log(d, rec["user_id"], "Send Reminder",
                      f"Sent a reminder for appointment {appointment_id}")

    def confirm_arrival(self, rec_username, appointment_id, who):
        """Fallback when the code cannot be used (dead battery, no phone):
        the receptionist confirms that 'patient' or 'caregiver' is here."""
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            a = _appt(d, appointment_id)
            if a["appointment_status"] not in ("Scheduled", "Reassigned"):
                raise StorageError("Arrival can only be recorded for a "
                                   "scheduled appointment.")
            now = _iso(_now(d))
            if who == "patient":
                if a.get("patient_arrived_at"):
                    raise StorageError("The patient is already checked in.")
                self._update(d, "appointment", a, patient_arrived_at=now,
                             patient_arrival_method="receptionist",
                             patient_confirmed_by=rec["user_id"])
            else:
                if a.get("provider_arrived_at"):
                    raise StorageError("The care giver is already checked in.")
                self._update(d, "appointment", a, provider_arrived_at=now,
                             provider_arrival_method="receptionist",
                             provider_confirmed_by=rec["user_id"])
            self._log(d, rec["user_id"], "Confirm Arrival",
                      f"Confirmed the {who} for appointment {appointment_id}")
            return _both_in(a)

    # ------------------------------------------------------------------
    # Arrival code requests (sp_generate_arrival_code)
    # ------------------------------------------------------------------
    def list_arrival_requests(self):
        d = self._read()
        rows = []
        for c in d["arrival_code"]:
            if c["code_status"] != "Requested":
                continue
            a = _appt(d, c["appointment_id"])
            if a["appointment_status"] not in ("Scheduled", "Reassigned"):
                continue
            label, _ = _who(d, a)
            rows.append({
                "arrival_code_id": c["arrival_code_id"],
                "appointment_id": a["appointment_id"],
                "for_role": c["for_role"],
                "requested_by": _name(d, c["requested_by"]),
                "patient": label, "type": _type(d, a),
                "date": a.get("appointment_date") or "",
                "caregiver": _name(d, a.get("caregiver_id")),
                "created_at": c["created_at"]})
        return sorted(rows, key=lambda r: r["created_at"])

    def generate_arrival_code(self, rec_username, arrival_code_id):
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            row = next((c for c in d["arrival_code"]
                        if c["arrival_code_id"] == arrival_code_id), None)
            if row is None:
                raise StorageError("Code request not found.")
            if row["code_status"] != "Requested":
                raise StorageError(
                    f"This request is already {row['code_status']}.")
            a = _appt(d, row["appointment_id"])
            if a["appointment_status"] not in ("Scheduled", "Reassigned"):
                raise StorageError("A code cannot be generated for an "
                                   f"appointment that is "
                                   f"{a['appointment_status']}.")
            code = f"{secrets.randbelow(10000):04d}"
            row.update(code=code, code_status="Generated",
                       generated_by=rec["user_id"],
                       generated_at=_iso(_now(d)))
            self._log(d, rec["user_id"], "Generate Arrival Code",
                      f"Code made for appointment {a['appointment_id']}")
            return code

    # ------------------------------------------------------------------
    # Reschedule and reassignment requests (appointment_change)
    # ------------------------------------------------------------------
    def list_changes(self, kind):
        """kind: 'Reschedule' or 'Reassign'. Pending ones only."""
        d = self._read()
        rows = []
        for c in d["appointment_change"]:
            if c["change_type"] != kind or c["change_status"] != "Pending":
                continue
            a = _appt(d, c["appointment_id"])
            label, _ = _who(d, a)
            rows.append({
                "change_id": c["change_id"],
                "appointment_id": a["appointment_id"], "patient": label,
                "type": _type(d, a), "date": a.get("appointment_date") or "",
                "caregiver": _name(d, c.get("from_caregiver_id")
                                   or a.get("caregiver_id")),
                "from_id": c.get("from_caregiver_id") or a.get("caregiver_id"),
                "requested_by": _name(d, c["requested_by"]),
                "source": c["source"], "reason": c.get("reason") or "",
                "proposed": c.get("proposed_date") or "",
                "created_at": c["created_at"]})
        return sorted(rows, key=lambda r: r["created_at"])

    def complete_reassign(self, rec_username, change_id, new_caregiver_id):
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            c = next((x for x in d["appointment_change"]
                      if x["change_id"] == change_id), None)
            if (c is None or c["change_status"] != "Pending"
                    or c["change_type"] != "Reassign"):
                raise StorageError("This reassignment is not waiting any more.")
            a = _appt(d, c["appointment_id"])
            giver = _uid(d, new_caregiver_id)
            if (giver is None or giver["role"] != "caregiver"
                    or giver["account_status"] != "active"):
                raise StorageError("Please choose an active health giver.")
            if not _allowed(d, a["appointment_type_id"], giver):
                raise StorageError(f"That health giver cannot handle a "
                                   f"{_type(d, a)} appointment.")
            old = c.get("from_caregiver_id") or a.get("caregiver_id")
            if old == new_caregiver_id:
                raise StorageError("Please choose a different health giver.")
            c.update(to_caregiver_id=new_caregiver_id,
                     handled_by=rec["user_id"], handled_at=_iso(_now(d)),
                     change_status="Completed")
            self._update(d, "appointment", a, caregiver_id=new_caregiver_id,
                         appointment_status="Reassigned")
            label, owner = _who(d, a)
            when = a.get("appointment_date")
            nice = _nice(when) if when else "the arranged time"
            self._send_reminder(
                d, owner["user_id"],
                f"Your appointment on {nice} is now with "
                f"{_split_name(giver)}.", "Reassigned",
                a["appointment_id"], rec["user_id"])
            self._send_reminder(
                d, new_caregiver_id,
                f"You have been assigned the appointment with {label} "
                f"on {nice}.", "Reassigned", a["appointment_id"],
                rec["user_id"])

    def decline_change(self, rec_username, change_id, reason):
        reason = (reason or "").strip()
        if not reason:
            raise StorageError("Please give a reason.")
        with self.tx() as d:
            rec = _rec(d, rec_username)
            c = next((x for x in d["appointment_change"]
                      if x["change_id"] == change_id), None)
            if c is None or c["change_status"] != "Pending":
                raise StorageError("This request is not waiting any more.")
            c.update(handled_by=rec["user_id"], handled_at=_iso(_now(d)),
                     change_status="Declined",
                     reason=f"{c.get('reason') or ''}  [Declined: {reason}]")
            self._send_reminder(
                d, c["requested_by"],
                f"Your {c['change_type'].lower()} request was declined. "
                f"Reason: {reason}", "General", c["appointment_id"],
                rec["user_id"])

    # ------------------------------------------------------------------
    # Emergencies
    # ------------------------------------------------------------------
    def create_emergency_case(self, rec_username, patient_username, issue):
        issue = (issue or "").strip() or "Emergency case created by the " \
                                         "receptionist"
        kind = next(t for t in self.appointment_types()
                    if t["type_name"] == "Emergency")
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            user, patient = _patient(d, patient_username)
            row = self._insert(d, "appointment", {
                "patient_id": patient["patient_id"], "child_id": None,
                "caregiver_id": None, "facility_id": None,
                "appointment_type_id": kind["appointment_type_id"],
                "appointment_date": None, "room": None,
                "appointment_status": "Requested", "urgency": "Urgent",
                "issue_description": issue, "is_emergency": True,
                "assigned_by": None, "patient_arrived_at": None,
                "patient_arrival_method": None, "patient_confirmed_by": None,
                "provider_arrived_at": None, "provider_arrival_method": None,
                "provider_confirmed_by": None, "consultation_ended_at": None,
                "cancelled_by": None, "cancel_reason": None,
                "cancelled_at": None, "rescheduled_from": None,
                "notes": "Emergency case created by the receptionist",
                "created_at": _iso(_now(d))})
            self._log(d, rec["user_id"], "Create Emergency Case",
                      f"Emergency {row['appointment_id']} for "
                      f"{patient_username}")
            return row["appointment_id"]

    # ------------------------------------------------------------------
    # View codes (the receptionist may read a book only with the admin's
    # approval, and never edit it)
    # ------------------------------------------------------------------
    def request_view_code(self, rec_username, patient_username):
        with self.tx() as d:
            rec = _rec(d, rec_username)
            self.actor = rec["user_id"]
            user, patient = _patient(d, patient_username)
            same = [c for c in d["edit_code"]
                    if c["patient_id"] == patient["patient_id"]
                    and c["requested_by"] == rec["user_id"]
                    and c["purpose"] == "view"
                    and c["code_status"] in ("Requested", "Approved")]
            if same:
                return same[-1]["code_status"]
            self._insert(d, "edit_code", {
                "patient_id": patient["patient_id"],
                "requested_by": rec["user_id"], "appointment_id": None,
                "purpose": "view", "code": None, "code_status": "Requested",
                "auto_approved": False, "approved_by": None,
                "failed_attempts": 0, "created_at": _iso(_now(d)),
                "decided_at": None, "used_at": None})
            self._log(d, rec["user_id"], "Request View Code",
                      f"Asked the admin for a view code for {patient_username}")
            return "Requested"

    def view_code_state(self, rec_username, patient_username):
        d = self._read()
        rec = _rec(d, rec_username)
        _, patient = _patient(d, patient_username)
        mine = [c for c in d["edit_code"]
                if c["patient_id"] == patient["patient_id"]
                and c["requested_by"] == rec["user_id"]
                and c["purpose"] == "view"]
        return mine[-1]["code_status"] if mine else ""

    def use_view_code(self, rec_username, patient_username, code):
        error = None
        with self.tx() as d:
            rec = _rec(d, rec_username)
            _, patient = _patient(d, patient_username)
            approved = [c for c in d["edit_code"]
                        if c["patient_id"] == patient["patient_id"]
                        and c["requested_by"] == rec["user_id"]
                        and c["purpose"] == "view"
                        and c["code_status"] == "Approved"]
            row = approved[-1] if approved else None
            if row is None:
                error = "There is no approved view code. Please request one."
            elif (code or "").strip() != row["code"]:
                row["failed_attempts"] += 1
                if row["failed_attempts"] >= 4:
                    row["code_status"] = "Declined"
                    error = "Too many wrong codes. Please request a new code."
                else:
                    error = "Wrong Code"
            else:
                row["code_status"] = "Used"
                row["used_at"] = _iso(_now(d))
                self._log(d, rec["user_id"], "View Book",
                          f"Opened the book of {patient_username} (view only)")
        if error:
            raise StorageError(error)

    # ------------------------------------------------------------------
    # Dashboard numbers
    # ------------------------------------------------------------------
    def rec_counts(self, username):
        d = self._read()
        user = _user(d, username)
        return {
            "booking": sum(1 for a in d["appointment"]
                           if a["appointment_status"] == "Requested"
                           and not a["is_emergency"]),
            "arrival": len(self.list_arrival_requests()),
            "reschedule": len(self.list_changes("Reschedule")),
            "reassign": len(self.list_changes("Reassign")),
            "emergency": sum(1 for a in d["appointment"]
                             if a["is_emergency"] and a["appointment_status"]
                             in ("Requested", "Scheduled", "Reassigned",
                                 "Awaiting Reassignment")),
            "consult": sum(1 for a in d["appointment"] if _both_in(a)),
            "unread": sum(1 for r in d["reminder"]
                          if user and r["recipient_user_id"] == user["user_id"]
                          and not r["is_read"]),
        }


# Attach every method above to the store the programs use
for _name_, _fn in list(vars(_RecMethods).items()):
    if callable(_fn) and not _name_.startswith("__"):
        setattr(JsonStore, _name_, _fn)