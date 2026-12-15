import copy
from datetime import date, timedelta

from mchms_storage import (
    JsonStore, StorageError, SECRET_COLUMNS, MARITAL,
    _iso, _parse, _now, _split_name, _user, hash_password,
)

ACTIVE = ("Scheduled", "Reassigned")
OPEN_STATUSES = ("Scheduled", "Reassigned", "Awaiting Reassignment")
GIVER_FIELDS = ("name", "date_of_birth", "gender", "marital_status",
                "caregiver_type", "licence_number", "contact_person")


def _uid(d, user_id):
    return next((u for u in d["user_account"] if u["user_id"] == user_id),
                None)


def _giver(d, username):
    user = _user(d, username)
    if (user is None or user["role"] != "caregiver"
            or user["account_status"] != "active"):
        raise StorageError("Only an active health giver can do this.")
    return user


def _appt_of(d, giver, appointment_id):
    found = next((a for a in d["appointment"]
                  if a["appointment_id"] == appointment_id
                  and a.get("caregiver_id") == giver["user_id"]), None)
    if found is None:
        raise StorageError("Appointment not found.")
    return found


def _who(d, a):
    """(label, the patient's user account) for an appointment."""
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


def _nice(text):
    return _parse(text).strftime("%d %b %Y at %H:%M")


class _GiverMethods:
    # ------------------------------------------------------------------
    # Sign-up (account is Pending until the admin approves) and sign-in
    # ------------------------------------------------------------------
    def register_caregiver(self, first_name, last_name, date_of_birth, gender,
                           marital_status, address, phone_number, email,
                           password, contact, facility_id, provider_type_id,
                           licence_number):
        """Creates contact person + user account (pending) + the admin's
        review request. Returns the new HGV- ID."""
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
        phone = (phone_number or "").strip()
        if not phone:
            raise StorageError("Please enter your phone number.")
        email = (email or "").strip() or None
        if not (address or "").strip():
            raise StorageError("Please enter your address.")
        licence = (licence_number or "").strip()
        if not licence:
            raise StorageError("Please enter your licence number.")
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

        self.actor = None
        with self.tx() as d:
            users = d["user_account"]
            if any(u.get("phone_number") == phone for u in users):
                raise StorageError("That phone number is already registered.")
            if email and any((u.get("email") or "").lower() == email.lower()
                             for u in users):
                raise StorageError("That email is already registered.")
            if not any(f["facility_id"] == facility_id and f["is_active"]
                       for f in d["facility"]):
                raise StorageError("Please choose your health facility.")
            if not any(p["provider_type_id"] == provider_type_id
                       and p["is_active"] for p in d["provider_type"]):
                raise StorageError("Please choose your care giver type.")

            numbers = [int(u["username"][4:]) for u in users
                       if u["role"] == "caregiver"]
            username = f"HGV-{(max(numbers) if numbers else 0) + 1:06d}"
            stamp = _iso(_now(d))

            cp = self._insert(d, "contact_person", {
                "full_name": cp_name, "relationship": cp_rel,
                "date_of_birth": cp_dob, "phone_number": cp_phone,
                "occupation": (contact.get("occupation") or "").strip() or None,
                "educational_status": contact.get("educational_status") or None,
                "address": (contact.get("address") or "").strip() or None,
                "created_at": stamp})
            user = self._insert(d, "user_account", {
                "facility_id": facility_id, "provider_type_id": provider_type_id,
                "contact_person_id": cp["contact_person_id"],
                "username": username, "password_hash": hash_password(password),
                "role": "caregiver", "first_name": first, "last_name": last,
                "date_of_birth": date_of_birth, "gender": gender,
                "marital_status": marital_status, "address": address.strip(),
                "phone_number": phone, "email": email,
                "licence_number": licence, "default_room": None,
                "on_duty": False, "portal_code_hash": None,
                "account_status": "pending", "failed_attempts": 0,
                "locked_until": None, "blocked_reason": None,
                "blocked_date": None, "blocked_by": None, "created_by": None,
                "last_login": None, "created_at": stamp})
            self._insert(d, "staff_registration_request", {
                "user_id": user["user_id"], "request_status": "Pending",
                "request_date": stamp, "reviewed_by": None,
                "review_date": None, "decline_reason": None})
            self._log(d, user["user_id"], "Register Health Giver",
                      f"{first} {last} asked for approval ({username})")
        return username

    def login_giver(self, username, password):
        """Pending, declined and suspended accounts are refused with their
        own message (see check_password)."""
        user = self.check_password(
            username, password,
            wrong_text="Wrong Health Giver ID or password.",
            role="caregiver", record_login=True)
        self.actor = user["user_id"]
        return user

    def giver_info(self, username):
        d = self._read()
        user = _user(d, username)
        if user is None or user["role"] != "caregiver":
            raise StorageError("Health giver not found.")
        contact = next(c for c in d["contact_person"]
                       if c["contact_person_id"] == user["contact_person_id"])
        facility = next((f for f in d["facility"]
                         if f["facility_id"] == user.get("facility_id")), None)
        ptype = next((p for p in d["provider_type"]
                      if p["provider_type_id"] == user.get("provider_type_id")),
                     None)
        clean = {k: v for k, v in user.items() if k not in SECRET_COLUMNS}
        return copy.deepcopy({
            "user": clean, "contact": contact,
            "facility_name": facility["facility_name"] if facility else "",
            "type_name": ptype["type_name"] if ptype else ""})

    def set_on_duty(self, username, on_duty):
        with self.tx() as d:
            user = _giver(d, username)
            self.actor = user["user_id"]
            self._update(d, "user_account", user, on_duty=bool(on_duty))
            self._log(d, user["user_id"],
                      "On Duty" if on_duty else "Off Duty",
                      "Health giver is now "
                      + ("on duty" if on_duty else "off duty"))

    def request_giver_change(self, username, field_name, new_value, reason):
        """Every change to name, date of birth, gender, marital status,
        care giver type, licence number or contact person needs the admin."""
        if field_name not in GIVER_FIELDS:
            raise StorageError("That field cannot be changed by request.")
        new_value = (new_value or "").strip()
        reason = (reason or "").strip()
        if not new_value:
            raise StorageError("Please enter the new value.")
        if not reason:
            raise StorageError("Please give a reason for the change.")
        with self.tx() as d:
            user = _giver(d, username)
            self.actor = user["user_id"]
            cp = next(c for c in d["contact_person"]
                      if c["contact_person_id"] == user["contact_person_id"])
            ptype = next((p["type_name"] for p in d["provider_type"]
                          if p["provider_type_id"]
                          == user.get("provider_type_id")), "")
            old = {
                "name": _split_name(user),
                "date_of_birth": user["date_of_birth"],
                "gender": user["gender"],
                "marital_status": user.get("marital_status") or "Not set",
                "caregiver_type": ptype,
                "licence_number": user.get("licence_number") or "",
                "contact_person": f"{cp['full_name']} ({cp['relationship']})",
            }[field_name]
            if old == new_value:
                raise StorageError("That is the same as the current value.")
            if field_name == "caregiver_type" and not any(
                    p["type_name"].lower() == new_value.lower()
                    for p in d["provider_type"]):
                raise StorageError("That care giver type does not exist.")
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

    # ------------------------------------------------------------------
    # Appointments
    # ------------------------------------------------------------------
    def giver_appointments(self, username):
        d = self._read()
        giver = _user(d, username)
        if giver is None or giver["role"] != "caregiver":
            raise StorageError("Health giver not found.")
        now = _now(d)
        st = d["system_settings"][0]
        window = timedelta(minutes=st["arrival_code_minutes_before"])
        rows = []
        for a in d["appointment"]:
            if a.get("caregiver_id") != giver["user_id"]:
                continue
            if a["appointment_status"] in ("Requested", "Declined"):
                continue
            deco = self._decorate(d, a, now)
            label, owner = _who(d, a)
            raw = a["appointment_status"]
            eff = deco["effective_status"]
            when = (_parse(a["appointment_date"])
                    if a.get("appointment_date") else None)
            active = raw in ACTIVE
            ended = bool(a.get("consultation_ended_at"))
            p_in = bool(a.get("patient_arrived_at"))
            g_in = bool(a.get("provider_arrived_at"))
            both = active and p_in and g_in and not ended
            codes = [c for c in d["arrival_code"]
                     if c["appointment_id"] == a["appointment_id"]
                     and c["for_role"] == "caregiver"]
            code_status = codes[-1]["code_status"] if codes else ""

            if raw == "Awaiting Reassignment":
                status = "Awaiting reassignment"
            elif both:
                status = "In consultation"
            elif ended:
                status = raw
            elif active and eff == "Late":
                status = "Patient late"
            elif active and eff == "Missed":
                status = "Missed"
            elif p_in and not g_in:
                status = "Patient here"
            elif g_in and not p_in:
                status = "You are here"
            else:
                status = "Scheduled"

            upcoming = (raw in OPEN_STATUSES and not ended
                        and eff != "Missed")
            rows.append({
                "appointment_id": a["appointment_id"],
                "tab": "Upcoming" if upcoming else "Past",
                "raw_status": raw, "status": status,
                "type_name": deco["type_name"], "patient": label,
                "username": owner["username"],
                "phone": owner.get("phone_number") or "",
                "date": a.get("appointment_date") or "",
                "room": a.get("room") or "",
                "facility_name": deco["facility_name"],
                "issue": a.get("issue_description") or "",
                "urgency": a["urgency"], "is_emergency": a["is_emergency"],
                "patient_in": p_in, "provider_in": g_in,
                "in_consultation": both, "code_status": code_status,
                "notes": a.get("notes") or "",
                "can_request_code": bool(
                    active and not g_in and not ended and when
                    and when - window <= now <= when
                    and code_status in ("", "Expired", "Used")),
                "can_enter_code": bool(active and not g_in
                                       and code_status == "Generated"),
                "can_cant_attend": bool(active and not g_in and not ended),
                "can_reschedule": bool(active and not p_in and not g_in
                                       and not ended),
                "can_end": bool(both and when and when <= now),
                "can_refer": bool(both),
            })
        rows.sort(key=lambda r: (not r["is_emergency"], r["date"] or "9999"))
        return rows

    def giver_request_code(self, username, appointment_id):
        with self.tx() as d:
            giver = _giver(d, username)
            self.actor = giver["user_id"]
            a = _appt_of(d, giver, appointment_id)
            st = d["system_settings"][0]
            now = _now(d)
            minutes = st["arrival_code_minutes_before"]
            if (a["appointment_status"] not in ACTIVE
                    or a.get("provider_arrived_at")
                    or a.get("consultation_ended_at")
                    or not a.get("appointment_date")):
                raise StorageError(
                    "A code cannot be requested for this appointment.")
            when = _parse(a["appointment_date"])
            if not (when - timedelta(minutes=minutes) <= now <= when):
                raise StorageError(
                    f"A code can only be requested from {minutes} minutes "
                    "before the appointment until it starts.")
            if any(c["appointment_id"] == appointment_id
                   and c["for_role"] == "caregiver"
                   and c["code_status"] in ("Requested", "Generated")
                   for c in d["arrival_code"]):
                raise StorageError("A code was already requested.")
            self._insert(d, "arrival_code", {
                "appointment_id": appointment_id, "for_role": "caregiver",
                "requested_by": giver["user_id"], "generated_by": None,
                "code": None, "code_status": "Requested",
                "failed_attempts": 0, "created_at": _iso(now),
                "generated_at": None, "used_at": None})
            self._log(d, giver["user_id"], "Request Arrival Code",
                      f"Requested an arrival code for appointment "
                      f"{appointment_id}")

    def giver_submit_code(self, username, appointment_id, code):
        """The receptionist tells him the code; entering it records his
        arrival."""
        error = None
        with self.tx() as d:
            giver = _giver(d, username)
            self.actor = giver["user_id"]
            a = _appt_of(d, giver, appointment_id)
            st = d["system_settings"][0]
            now = _now(d)
            row = next((c for c in reversed(d["arrival_code"])
                        if c["appointment_id"] == appointment_id
                        and c["for_role"] == "caregiver"
                        and c["code_status"] == "Generated"), None)
            if row is None:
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
                self._update(d, "appointment", a,
                             provider_arrived_at=_iso(now),
                             provider_arrival_method="code")
        if error:
            raise StorageError(error)

    def giver_cant_attend(self, username, appointment_id, reason):
        """Creates a reassignment request; the receptionist finds another
        care giver."""
        reason = (reason or "").strip()
        if not reason:
            raise StorageError("Please give a reason.")
        with self.tx() as d:
            giver = _giver(d, username)
            self.actor = giver["user_id"]
            a = _appt_of(d, giver, appointment_id)
            if (a["appointment_status"] not in ACTIVE
                    or a.get("provider_arrived_at")
                    or a.get("consultation_ended_at")):
                raise StorageError("This appointment cannot be handed over "
                                   "any more.")
            if any(c["appointment_id"] == appointment_id
                   and c["change_status"] == "Pending"
                   for c in d["appointment_change"]):
                raise StorageError("A request for this appointment is "
                                   "already waiting.")
            now = _iso(_now(d))
            self._insert(d, "appointment_change", {
                "appointment_id": appointment_id, "change_type": "Reassign",
                "source": "Caregiver Cancelled",
                "requested_by": giver["user_id"], "handled_by": None,
                "from_caregiver_id": giver["user_id"], "to_caregiver_id": None,
                "proposed_date": None, "new_date": None,
                "new_appointment_id": None, "reason": reason,
                "change_status": "Pending", "created_at": now,
                "handled_at": None})
            self._update(d, "appointment", a,
                         appointment_status="Awaiting Reassignment")
            label, owner = _who(d, a)
            self._send_reminder(
                d, owner["user_id"],
                f"The care giver for your {_type(d, a)} on "
                f"{_nice(a['appointment_date'])} cannot attend. We will "
                "assign another care giver.", "Provider Unavailable",
                appointment_id, giver["user_id"])
            self._log(d, giver["user_id"], "Cannot Attend",
                      f"Asked to reassign appointment {appointment_id}")

    def giver_request_reschedule(self, username, appointment_id,
                                 proposed_text, reason):
        """proposed_text: 'yyyy-MM-dd HH:mm:ss' or None."""
        reason = (reason or "").strip()
        if not reason:
            raise StorageError("Please give a reason.")
        with self.tx() as d:
            giver = _giver(d, username)
            self.actor = giver["user_id"]
            a = _appt_of(d, giver, appointment_id)
            if (a["appointment_status"] not in ACTIVE
                    or a.get("patient_arrived_at")
                    or a.get("provider_arrived_at")
                    or a.get("consultation_ended_at")):
                raise StorageError("This appointment cannot be rescheduled "
                                   "any more.")
            proposed = None
            if proposed_text:
                when = _parse(proposed_text)
                if when < _now(d):
                    raise StorageError("Please suggest a time in the future.")
                proposed = _iso(when)
            if any(c["appointment_id"] == appointment_id
                   and c["change_status"] == "Pending"
                   for c in d["appointment_change"]):
                raise StorageError("A request for this appointment is "
                                   "already waiting.")
            self._insert(d, "appointment_change", {
                "appointment_id": appointment_id,
                "change_type": "Reschedule", "source": "Caregiver Request",
                "requested_by": giver["user_id"], "handled_by": None,
                "from_caregiver_id": giver["user_id"], "to_caregiver_id": None,
                "proposed_date": proposed, "new_date": None,
                "new_appointment_id": None, "reason": reason,
                "change_status": "Pending", "created_at": _iso(_now(d)),
                "handled_at": None})
            self._log(d, giver["user_id"], "Request Reschedule",
                      f"Asked to reschedule appointment {appointment_id}")

    def giver_end_consultation(self, username, appointment_id):
        """Only when the patient and the care giver are both in and the
        appointment time has passed."""
        with self.tx() as d:
            giver = _giver(d, username)
            self.actor = giver["user_id"]
            a = _appt_of(d, giver, appointment_id)
            now = _now(d)
            if (a["appointment_status"] not in ACTIVE
                    or a.get("consultation_ended_at")):
                raise StorageError("This consultation cannot be ended.")
            if not (a.get("patient_arrived_at")
                    and a.get("provider_arrived_at")):
                raise StorageError(
                    "The patient and the care giver must both be checked "
                    "in before the consultation can end.")
            if _parse(a["appointment_date"]) > now:
                raise StorageError("The appointment time has not come yet.")
            self._update(d, "appointment", a,
                         consultation_ended_at=_iso(now),
                         appointment_status="Completed")
            self._log(d, giver["user_id"], "End Consultation",
                      f"Ended consultation {appointment_id}")

    def giver_refer(self, username, appointment_id, facility_id, reason,
                    notes):
        """Records the referral and ends the consultation as Referred."""
        reason = (reason or "").strip()
        if not reason:
            raise StorageError("Please enter the reason for the referral.")
        with self.tx() as d:
            giver = _giver(d, username)
            self.actor = giver["user_id"]
            a = _appt_of(d, giver, appointment_id)
            now = _now(d)
            if (a["appointment_status"] not in ACTIVE
                    or a.get("consultation_ended_at")):
                raise StorageError("This appointment cannot be referred.")
            if not (a.get("patient_arrived_at")
                    and a.get("provider_arrived_at")):
                raise StorageError(
                    "The patient and the care giver must both be checked "
                    "in before a referral can be recorded.")
            target = next((f for f in d["facility"]
                           if f["facility_id"] == facility_id
                           and f["accepts_referrals"] and f["is_active"]),
                          None)
            if target is None:
                raise StorageError("Please choose a hospital that accepts "
                                   "referrals.")
            by = a.get("facility_id") or giver.get("facility_id")
            if by == facility_id:
                raise StorageError("The patient is already at this hospital. "
                                   "Please choose a different one.")
            text = reason + (f"\n\nNotes: {notes.strip()}"
                             if (notes or "").strip() else "")
            urgency = ("Emergency" if a["is_emergency"]
                       else "Urgent" if a["urgency"] == "Urgent" else "Normal")
            self._insert(d, "referral", {
                "appointment_id": appointment_id,
                "patient_id": a.get("patient_id"), "child_id": a.get("child_id"),
                "referred_by_facility": by, "referred_to_facility": facility_id,
                "caregiver_id": giver["user_id"], "referral_date": _iso(now),
                "urgency_level": urgency, "referral_reason": text,
                "referral_status": "Pending", "feedback_notes": None})
            self._update(d, "appointment", a, consultation_ended_at=_iso(now),
                         appointment_status="Referred")
            label, owner = _who(d, a)
            self._send_reminder(
                d, owner["user_id"],
                f"You have been referred to {target['facility_name']} for "
                "further care.", "Referral", appointment_id,
                giver["user_id"])
            self._log(d, giver["user_id"], "Refer Patient",
                      f"Referred {label} to {target['facility_name']}")

    # ------------------------------------------------------------------
    # Patients he has attended or is attending (nobody else)
    # ------------------------------------------------------------------
    def giver_patients(self, username):
        d = self._read()
        giver = _user(d, username)
        if giver is None or giver["role"] != "caregiver":
            raise StorageError("Health giver not found.")
        now_text = _iso(_now(d))
        people = {}
        for a in d["appointment"]:
            if a.get("caregiver_id") != giver["user_id"]:
                continue
            raw = a["appointment_status"]
            ended = bool(a.get("consultation_ended_at"))
            current = raw in OPEN_STATUSES and not ended
            attended = ended or raw in ("Completed", "Referred")
            if not current and not attended:
                continue
            label, owner = _who(d, a)
            p = people.setdefault(owner["user_id"], {
                "name": _split_name(owner), "username": owner["username"],
                "phone": owner.get("phone_number") or "", "seen": set(),
                "current": False, "last": "", "next": ""})
            p["seen"].add("Mother" if a.get("patient_id")
                          else label.split(" (")[0])
            when = a.get("appointment_date") or ""
            if current:
                p["current"] = True
                if when and when >= now_text and (not p["next"]
                                                  or when < p["next"]):
                    p["next"] = when
            if attended and when and when > p["last"]:
                p["last"] = when
        rows = []
        for p in people.values():
            p["seen"] = ", ".join(sorted(p["seen"]))
            p["status"] = "Current" if p["current"] else "Previous"
            rows.append(p)
        return sorted(rows, key=lambda r: r["name"])

    # ------------------------------------------------------------------
    # Reminders: the ones sent to him, plus the timed ones worked out now
    # ------------------------------------------------------------------
    def giver_reminders(self, username):
        d = self._read()
        giver = _user(d, username)
        if giver is None or giver["role"] != "caregiver":
            raise StorageError("Health giver not found.")
        now = _now(d)
        st = d["system_settings"][0]
        grace = st["late_grace_minutes"]
        rows = []
        for r in self.list_reminders(username):
            r["derived"] = False
            r["key"] = r["reminder_id"]
            rows.append(r)
        for a in d["appointment"]:
            if (a.get("caregiver_id") != giver["user_id"]
                    or a["appointment_status"] not in ACTIVE
                    or not a.get("appointment_date")
                    or a.get("provider_arrived_at")
                    or a.get("consultation_ended_at")):
                continue
            when = _parse(a["appointment_date"])
            minutes = (when - now).total_seconds() / 60
            label, _ = _who(d, a)
            kind = _type(d, a)
            lateness = next(t["applies_lateness_rules"]
                            for t in d["appointment_type"]
                            if t["appointment_type_id"]
                            == a["appointment_type_id"])
            at = f"{when:%H:%M}" + (f" in {a['room']}" if a.get("room") else "")
            if 0 < minutes <= 60:
                kind_r = "Upcoming"
                text = (f"{kind} with {label} starts in "
                        f"{int(minutes) + 1} minutes ({at}).")
            elif -grace <= minutes <= 0:
                kind_r = "Starting Now"
                text = f"{kind} with {label} is starting now ({at})."
            elif minutes < -grace and lateness:
                kind_r = "Late"
                text = (f"You are {int(-minutes)} minutes late for the "
                        f"{kind} with {label} ({at}).")
            else:
                continue
            rows.append({
                "reminder_id": None, "type": kind_r, "message": text,
                "title": text, "note": "", "when": _iso(when),
                "date": _iso(when)[:10], "time": _iso(when)[11:16],
                "is_read": False, "own": False,
                "appointment_id": a["appointment_id"], "derived": True,
                "key": f"d{a['appointment_id']}-{kind_r}"})
        return sorted(rows, key=lambda r: r["when"], reverse=True)

    def giver_counts(self, username):
        rows = self.giver_appointments(username)
        d = self._read()
        user = _user(d, username)
        today = _now(d).strftime("%Y-%m-%d")
        return {
            "upcoming": sum(1 for r in rows if r["tab"] == "Upcoming"),
            "today": sum(1 for r in rows if r["tab"] == "Upcoming"
                         and r["date"][:10] == today),
            "consult": sum(1 for r in rows if r["in_consultation"]),
            "patients": len(self.giver_patients(username)),
            "unread": sum(1 for r in d["reminder"]
                          if r["recipient_user_id"] == user["user_id"]
                          and not r["is_read"]),
        }


# Attach every method above to the store the programs use
for _name_, _fn in list(vars(_GiverMethods).items()):
    if callable(_fn) and not _name_.startswith("__"):
        setattr(JsonStore, _name_, _fn)

"""
MCHMS - Maternal and Child Health Management System
HEALTH GIVER PROGRAM: mchms_health_giver.py

Welcome -> Sign Up (admin approves) or Log In -> Dashboard, Profile,
Appointments, Patients, Reminders, On Duty / Off Duty, Logout.

Needs in the same folder: mchms_common.py, mchms_storage.py,
mchms_storage_admin.py, mchms_storage_healthgiver.py, mchms_admin.py,
mchms_patient.py and logo.png

Run:   python mchms_health_giver.py
"""

import sys

from PyQt6.QtCore import Qt, QTimer, QDate, QTime, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QPushButton, QLineEdit, QStackedWidget, QFrame, QComboBox, QDateEdit,
    QTimeEdit, QTextEdit, QDialog, QTabWidget, QButtonGroup, QFormLayout,
    QScrollArea, QSizePolicy, QCheckBox,
)

from mchms_common import (
    SYSTEM_NAME, SHORT_NAME, make_label, make_divider, hand, info_box,
    error_box, confirm_box, prompt_text, setup_app, LogoLabel, HeaderBar,
    RelationshipField, OptionalDate, short_date, pretty_date, age_text,
)
from mchms_storage import db, StorageError
import mchms_storage_healthgiver                   # adds the functions to db
from mchms_admin import TableCard, AdminPage as StaffPage
from mchms_patient import ChangeRequestDialog, EDU_LEVELS

CENTER = Qt.AlignmentFlag.AlignCenter
ACCEPTED = QDialog.DialogCode.Accepted


def when_text(value):
    return value[:16] if value else "Not scheduled"


def new_form():
    form = QFormLayout()
    form.setHorizontalSpacing(20)
    form.setVerticalSpacing(10)
    form.setFieldGrowthPolicy(
        QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
    return form


def buttons_row(dialog, ok_text, ok_slot):
    row = QHBoxLayout()
    row.addStretch(1)
    cancel = hand(QPushButton("Cancel"))
    cancel.setObjectName("smallBtn")
    cancel.clicked.connect(dialog.reject)
    ok = hand(QPushButton(ok_text))
    ok.setObjectName("primaryBtn")
    ok.clicked.connect(ok_slot)
    row.addWidget(cancel)
    row.addWidget(ok)
    return row


# ----------------------------------------------------------------------
# Dialogs
# ----------------------------------------------------------------------
class RescheduleDialog(QDialog):
    def __init__(self, parent, row):
        super().__init__(parent)
        self.setWindowTitle("Request reschedule")
        self.setModal(True)
        self.setMinimumWidth(500)
        self.proposed = None
        self.reason_text = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(10)
        lay.addWidget(make_label(f"{row['type_name']}  -  {row['patient']}",
                                 "cardTitle"))
        note = make_label(f"Now: {when_text(row['date'])}. The receptionist "
                          "chooses the new time.", "hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.suggest = QCheckBox("I would like to suggest a new time")
        lay.addWidget(self.suggest)
        form = new_form()
        self.date = QDateEdit()
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("dd MMM yyyy")
        self.date.setMinimumDate(QDate.currentDate())
        self.date.setDate(QDate.currentDate())
        self.time = QTimeEdit()
        self.time.setDisplayFormat("HH:mm")
        self.time.setTime(QTime.currentTime())
        self.date.setEnabled(False)
        self.time.setEnabled(False)
        self.suggest.toggled.connect(self.date.setEnabled)
        self.suggest.toggled.connect(self.time.setEnabled)
        self.reason = QLineEdit()
        form.addRow(make_label("Suggested date", "fieldLabel"), self.date)
        form.addRow(make_label("Suggested time", "fieldLabel"), self.time)
        form.addRow(make_label("Reason *", "fieldLabel"), self.reason)
        lay.addLayout(form)
        self.msg = make_label("", "errorLabel")
        lay.addWidget(self.msg)
        lay.addLayout(buttons_row(self, "Send request", self._ok))

    def _ok(self):
        if not self.reason.text().strip():
            self.msg.setText("Please give a reason.")
            return
        self.reason_text = self.reason.text().strip()
        if self.suggest.isChecked():
            self.proposed = (self.date.date().toString("yyyy-MM-dd") + " "
                             + self.time.time().toString("HH:mm") + ":00")
        self.accept()


class ReferralDialog(QDialog):
    """Referral screen: hospital, reason and notes."""

    def __init__(self, parent, row):
        super().__init__(parent)
        self.setWindowTitle("Emergency referral")
        self.setModal(True)
        self.setMinimumWidth(540)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(10)
        lay.addWidget(make_label(f"Refer {row['patient']}", "cardTitle"))
        form = new_form()
        self.facility = QComboBox()
        for f in db.list_facilities(referral_only=True):
            self.facility.addItem(f["facility_name"], f["facility_id"])
        self.reason = QLineEdit()
        self.notes = QTextEdit()
        self.notes.setFixedHeight(100)
        form.addRow(make_label("Hospital *", "fieldLabel"), self.facility)
        form.addRow(make_label("Reason *", "fieldLabel"), self.reason)
        form.addRow(make_label("Notes", "fieldLabel"), self.notes)
        lay.addLayout(form)
        self.msg = make_label("", "errorLabel")
        lay.addWidget(self.msg)
        lay.addLayout(buttons_row(self, "Save referral", self._ok))

    def _ok(self):
        if not self.reason.text().strip():
            self.msg.setText("Please enter the reason.")
            return
        self.accept()


# ----------------------------------------------------------------------
# Screens before login
# ----------------------------------------------------------------------
class WelcomeScreen(QWidget):
    get_started = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("screen")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.addStretch(2)
        layout.addWidget(LogoLabel(150), alignment=CENTER)
        layout.addSpacing(18)
        layout.addWidget(make_label("Welcome to", "welcomeSmall", CENTER))
        layout.addWidget(make_label("Maternal and Child Health\nManagement "
                                    "System", "bigTitle", CENTER))
        layout.addSpacing(10)
        layout.addWidget(make_label("Health Giver Portal", "hint", CENTER))
        layout.addSpacing(40)
        button = hand(QPushButton("Get Started"))
        button.setObjectName("greenBtn")
        button.clicked.connect(self.get_started.emit)
        layout.addWidget(button, alignment=CENTER)
        layout.addStretch(3)


class AuthChoiceScreen(QWidget):
    login_clicked = pyqtSignal()
    signup_clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setObjectName("screen")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.addStretch(2)
        layout.addWidget(make_label("Health Giver Portal", "bigTitle", CENTER))
        layout.addWidget(make_label("Choose an option to continue", "hint",
                                    CENTER))
        layout.addSpacing(30)
        for text, signal in (("Sign Up", self.signup_clicked),
                             ("Log In", self.login_clicked)):
            box = hand(QPushButton(text))
            box.setObjectName("choiceBtn")
            box.setFixedSize(300, 64)
            box.clicked.connect(signal.emit)
            layout.addWidget(box, alignment=CENTER)
            if text == "Sign Up":
                layout.addSpacing(18)
        layout.addStretch(3)


class LoginScreen(QWidget):
    login_success = pyqtSignal(str)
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
        col.addWidget(make_label(SHORT_NAME, "bigTitle", CENTER))
        col.addWidget(make_label(SYSTEM_NAME, "subTitle", CENTER))
        col.addWidget(make_label("Health Giver Login", "hint", CENTER))
        col.addSpacing(14)
        col.addWidget(make_divider())
        col.addSpacing(20)
        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(22)
        grid.setColumnStretch(1, 1)
        self.id_input = QLineEdit()
        self.id_input.setPlaceholderText("HGV-000001")
        self.pw_input = QLineEdit()
        self.pw_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw_input.setPlaceholderText("Password")
        grid.addWidget(make_label("Health Giver ID:", "fieldLabel"), 0, 0)
        grid.addWidget(self.id_input, 0, 1)
        grid.addWidget(make_label("Password:", "fieldLabel"), 1, 0)
        grid.addWidget(self.pw_input, 1, 1)
        col.addLayout(grid)
        col.addSpacing(16)
        go = hand(QPushButton("Login"))
        go.setObjectName("primaryBtn")
        go.clicked.connect(self._login)
        col.addWidget(go, alignment=CENTER)
        link_row = QHBoxLayout()
        link_row.addStretch(1)
        link_row.addWidget(make_label("Don't have an account?", "hint"))
        link = hand(QPushButton("Sign up"))
        link.setObjectName("linkBtn")
        link.clicked.connect(self.signup_link_clicked.emit)
        link_row.addWidget(link)
        link_row.addStretch(1)
        col.addSpacing(8)
        col.addLayout(link_row)
        outer.addWidget(column, alignment=CENTER)
        outer.addStretch(2)
        self.id_input.returnPressed.connect(self.pw_input.setFocus)
        self.pw_input.returnPressed.connect(self._login)

    def prefill(self, username):
        self.id_input.setText(username)
        self.pw_input.setFocus()

    def on_show(self):
        self.pw_input.clear()

    def _login(self):
        username = self.id_input.text().strip().upper()
        password = self.pw_input.text()
        if not username or not password:
            error_box(self.window(), "Enter your ID and password.")
            return
        try:
            db.login_giver(username, password)
        except StorageError as err:
            error_box(self.window(), str(err), "Login failed")
            self.pw_input.clear()
            return
        self.login_success.emit(username)


class SignUpScreen(QWidget):
    registered = pyqtSignal(str)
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

        col.addWidget(make_label("Create your account", "bigTitle", CENTER))
        col.addWidget(make_label("Health Giver registration", "subTitle",
                                 CENTER))
        col.addSpacing(8)
        col.addWidget(make_divider())

        col.addWidget(make_label("Personal information", "sectionTitle"))
        form = new_form()
        col.addLayout(form)
        self.first_name = QLineEdit()
        self.last_name = QLineEdit()
        self.dob = QDateEdit()
        self.dob.setCalendarPopup(True)
        self.dob.setDisplayFormat("dd MMM yyyy")
        self.dob.setMinimumDate(QDate(1900, 1, 1))
        self.dob.setMaximumDate(QDate.currentDate())
        self.dob.setDate(QDate(1990, 1, 1))
        self.gender = QComboBox()
        self.gender.addItems(["Female", "Male"])
        self.marital = QComboBox()
        self.marital.addItems(["Single", "Married", "Divorced", "Widowed"])
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("+23270000000")
        self.email = QLineEdit()
        self.email.setPlaceholderText("Optional")
        self.address = QLineEdit()
        form.addRow(make_label("First name *", "fieldLabel"), self.first_name)
        form.addRow(make_label("Last name *", "fieldLabel"), self.last_name)
        form.addRow(make_label("Date of birth *", "fieldLabel"), self.dob)
        form.addRow(make_label("Gender *", "fieldLabel"), self.gender)
        form.addRow(make_label("Marital status", "fieldLabel"), self.marital)
        form.addRow(make_label("Phone number *", "fieldLabel"), self.phone)
        form.addRow(make_label("Email", "fieldLabel"), self.email)
        form.addRow(make_label("Address *", "fieldLabel"), self.address)

        col.addWidget(make_label("Professional details", "sectionTitle"))
        form_p = new_form()
        col.addLayout(form_p)
        self.facility = QComboBox()
        self.facility.addItem("Select...", None)
        for f in db.list_facilities():
            self.facility.addItem(f["facility_name"], f["facility_id"])
        self.ptype = QComboBox()
        self.ptype.addItem("Select...", None)
        for p in db.select("provider_type", is_active=True):
            self.ptype.addItem(p["type_name"], p["provider_type_id"])
        self.licence = QLineEdit()
        form_p.addRow(make_label("Health facility *", "fieldLabel"),
                      self.facility)
        form_p.addRow(make_label("Care giver type *", "fieldLabel"),
                      self.ptype)
        form_p.addRow(make_label("Licence number *", "fieldLabel"),
                      self.licence)

        col.addWidget(make_label("Contact person (next of kin)",
                                 "sectionTitle"))
        form2 = new_form()
        col.addLayout(form2)
        self.cp_name = QLineEdit()
        self.cp_relationship = RelationshipField()
        self.cp_dob = OptionalDate()
        self.cp_phone = QLineEdit()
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

        col.addWidget(make_label("Password", "sectionTitle"))
        form3 = new_form()
        col.addLayout(form3)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.EchoMode.Password)
        form3.addRow(make_label("Password *", "fieldLabel"), self.password)
        form3.addRow(make_label("Confirm *", "fieldLabel"), self.confirm)

        self.message = make_label("", "errorLabel", CENTER)
        col.addSpacing(8)
        col.addWidget(self.message)
        create = hand(QPushButton("Send registration request"))
        create.setObjectName("primaryBtn")
        create.clicked.connect(self._create)
        col.addWidget(create, alignment=CENTER)
        link_row = QHBoxLayout()
        link_row.addStretch(1)
        link_row.addWidget(make_label("Already have an account?", "hint"))
        link = hand(QPushButton("Log in"))
        link.setObjectName("linkBtn")
        link.clicked.connect(self.login_link_clicked.emit)
        link_row.addWidget(link)
        link_row.addStretch(1)
        col.addSpacing(6)
        col.addLayout(link_row)
        col.addStretch(1)

    def on_show(self):
        self.message.clear()

    def _clear(self):
        for box in (self.first_name, self.last_name, self.phone, self.email,
                    self.address, self.licence, self.cp_name, self.cp_phone,
                    self.cp_occupation, self.cp_address, self.password,
                    self.confirm):
            box.clear()
        self.dob.setDate(QDate(1990, 1, 1))
        self.cp_dob.set_value("")
        for combo in (self.gender, self.marital, self.facility, self.ptype,
                      self.cp_education):
            combo.setCurrentIndex(0)
        self.cp_relationship.reset()
        self.message.clear()

    def _create(self):
        for box, label in ((self.first_name, "first name"),
                           (self.last_name, "last name"),
                           (self.phone, "phone number"),
                           (self.address, "address"),
                           (self.licence, "licence number"),
                           (self.cp_name, "contact person name"),
                           (self.cp_phone, "contact person phone"),
                           (self.cp_address, "contact person address")):
            if not box.text().strip():
                self.message.setText(f"Please enter your {label}.")
                box.setFocus()
                return
        if self.facility.currentData() is None:
            self.message.setText("Please choose your health facility.")
            return
        if self.ptype.currentData() is None:
            self.message.setText("Please choose your care giver type.")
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
        education = ("" if self.cp_education.currentIndex() == 0
                     else self.cp_education.currentText())
        contact = {
            "full_name": self.cp_name.text().strip(),
            "relationship": relationship,
            "date_of_birth": self.cp_dob.value() or None,
            "phone_number": self.cp_phone.text().strip(),
            "occupation": self.cp_occupation.text().strip(),
            "educational_status": education,
            "address": self.cp_address.text().strip(),
        }
        try:
            username = db.register_caregiver(
                first_name=self.first_name.text(),
                last_name=self.last_name.text(),
                date_of_birth=self.dob.date().toString("yyyy-MM-dd"),
                gender=self.gender.currentText(),
                marital_status=self.marital.currentText(),
                address=self.address.text(), phone_number=self.phone.text(),
                email=self.email.text(), password=self.password.text(),
                contact=contact, facility_id=self.facility.currentData(),
                provider_type_id=self.ptype.currentData(),
                licence_number=self.licence.text())
        except StorageError as err:
            error_box(self.window(), str(err))
            return
        self._clear()
        self.registered.emit(username)


# ----------------------------------------------------------------------
# Dashboard
# ----------------------------------------------------------------------
class DashboardPage(StaffPage):
    navigate = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.hello = make_label("", "pageHello")
        self.today = make_label("", "hint")
        self.duty = make_label("", "hint")
        self.body.addWidget(self.hello)
        self.body.addWidget(self.today)
        self.body.addWidget(self.duty)

        stats = QHBoxLayout()
        stats.setSpacing(16)
        self.values = {}
        for key, caption in (("upcoming", "Upcoming appointments"),
                             ("today", "Appointments today"),
                             ("consult", "In consultation now"),
                             ("patients", "My patients"),
                             ("unread", "Unread reminders")):
            card = QFrame()
            card.setObjectName("card")
            lay = QVBoxLayout(card)
            lay.setContentsMargins(20, 16, 20, 16)
            value = make_label("0", "statValue")
            lay.addWidget(value)
            lay.addWidget(make_label(caption, "statLabel"))
            stats.addWidget(card)
            self.values[key] = value
        self.body.addLayout(stats)

        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(make_label("Quick actions", "cardTitle"))
        row = QHBoxLayout()
        for text, key in (("Appointments", "appointments"),
                          ("My patients", "patients"),
                          ("Reminders", "reminders"),
                          ("Profile", "profile")):
            button = hand(QPushButton(text))
            button.setObjectName("smallBtn")
            button.clicked.connect(lambda _, k=key: self.navigate.emit(k))
            row.addWidget(button)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(make_label(
            "A patient's book is opened on the patient's own device, during "
            "the consultation.", "hint"))
        self.body.addWidget(card)
        self.body.addStretch(1)

    def refresh(self):
        if self.pid is None:
            return
        info = db.giver_info(self.pid)
        user = info["user"]
        self.hello.setText(f"Hello, {user['first_name']}")
        self.today.setText(QDate.currentDate().toString("dddd, dd MMMM yyyy")
                           + f"   -   {info['type_name']}, "
                           f"{info['facility_name']}")
        self.duty.setText("You are ON DUTY. Receptionists can assign "
                          "appointments to you." if user["on_duty"]
                          else "You are OFF DUTY. Use the switch at the top "
                          "to go on duty.")
        counts = db.giver_counts(self.pid)
        for key, label in self.values.items():
            label.setText(str(counts.get(key, 0)))


# ----------------------------------------------------------------------
# Profile
# ----------------------------------------------------------------------
class ProfilePage(StaffPage):
    profile_changed = pyqtSignal()
    DIRECT = [("phone", "Phone number"), ("email", "Email"),
              ("address", "Address")]
    LABELS = {"name": "Name", "date_of_birth": "Date of birth",
              "gender": "Gender", "marital_status": "Marital status",
              "caregiver_type": "Care giver type",
              "licence_number": "Licence number",
              "contact_person": "Contact person"}

    def __init__(self):
        super().__init__()
        self.edits = {}
        self.req_buttons = {}
        self.editing = False
        types = [p["type_name"] for p in db.select("provider_type")]
        req_rows = [
            ("name", "Name", "name", None),
            ("date_of_birth", "Date of birth", "date", None),
            ("gender", "Gender", "combo", ["Female", "Male"]),
            ("marital_status", "Marital status", "combo",
             ["Single", "Married", "Divorced", "Widowed"]),
            ("caregiver_type", "Care giver type", "combo", types),
            ("licence_number", "Licence number", "text", None),
        ]

        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(make_label("Personal information", "cardTitle"))
        note = make_label(
            "You can edit your phone number, email and address yourself. "
            "Everything else, including your care giver type and licence "
            "number, needs a change request that the admin approves.",
            "hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)
        row = 0
        for key, label in (("id", "ID"), ("age", "Age"),
                           ("facility", "Facility")):
            grid.addWidget(make_label(label, "fieldLabel"), row, 0)
            edit = QLineEdit()
            edit.setEnabled(False)
            self.edits[key] = edit
            grid.addWidget(edit, row, 1)
            grid.addWidget(make_label("Cannot be changed", "hint"), row, 2)
            row += 1
        for key, label, kind, options in req_rows:
            row = self._request_row(grid, row, key, label, kind, options)
        for key, label in self.DIRECT:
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
                           ("cp_address", "Address")):
            grid2.addWidget(make_label(label, "fieldLabel"), r2, 0)
            edit = QLineEdit()
            edit.setEnabled(False)
            self.edits[key] = edit
            grid2.addWidget(edit, r2, 1)
            r2 += 1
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
        for button in (self.edit_btn, self.save_btn, self.cancel_btn):
            buttons.addWidget(button)
        buttons.addStretch(1)
        lay.addLayout(buttons)
        self.body.addWidget(card)

        self.requests = TableCard(
            "My change requests", ["Field", "Requested value", "Status",
                                   "Sent"], "", "No change requests sent.",
            150)
        self.body.addWidget(self.requests)

        card3 = QFrame()
        card3.setObjectName("card")
        lay3 = QVBoxLayout(card3)
        lay3.setContentsMargins(20, 16, 20, 16)
        lay3.addWidget(make_label("Change password", "cardTitle"))
        form3 = new_form()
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

    def _request_row(self, grid, row, key, label, kind, options):
        grid.addWidget(make_label(label, "fieldLabel"), row, 0)
        edit = QLineEdit()
        edit.setEnabled(False)
        self.edits[key] = edit
        grid.addWidget(edit, row, 1)
        button = hand(QPushButton("Request change"))
        button.setObjectName("smallBtn")
        button.clicked.connect(
            lambda _, k=key, l=label, kd=kind, o=options:
            self._request(k, l, kd, o))
        self.req_buttons[key] = button
        grid.addWidget(button, row, 2)
        return row + 1

    def on_data_changed(self):
        if not self.editing:
            self.refresh()

    def refresh(self):
        if self.pid is not None:
            self._load()

    def _load(self):
        info = db.giver_info(self.pid)
        u, c = info["user"], info["contact"]
        dob = QDate.fromString(u["date_of_birth"], "yyyy-MM-dd")
        self.edits["id"].setText(self.pid)
        self.edits["age"].setText(age_text(dob))
        self.edits["facility"].setText(info["facility_name"])
        self.edits["name"].setText(f"{u['first_name']} {u['last_name']}")
        self.edits["date_of_birth"].setText(short_date(u["date_of_birth"]))
        self.edits["gender"].setText(u["gender"])
        self.edits["marital_status"].setText(
            u.get("marital_status") or "Not set")
        self.edits["caregiver_type"].setText(info["type_name"])
        self.edits["licence_number"].setText(u.get("licence_number") or "")
        self.edits["phone"].setText(u.get("phone_number") or "")
        self.edits["email"].setText(u.get("email") or "")
        self.edits["address"].setText(u.get("address") or "")
        self.edits["contact_person"].setText(
            f"{c['full_name']} ({c['relationship']})")
        self.edits["cp_phone"].setText(c.get("phone_number") or "")
        self.edits["cp_address"].setText(c.get("address") or "")

        requests = db.list_profile_requests(self.pid)
        waiting = {r["field_name"] for r in requests
                   if r["request_status"] == "Pending"}
        for key, button in self.req_buttons.items():
            pending = key in waiting
            button.setText("Pending approval" if pending
                           else "Request change")
            button.setEnabled(not pending)
        self.requests.fill([[self.LABELS.get(r["field_name"], r["field_name"]),
                             short_date(r["new_value"])
                             if r["field_name"] == "date_of_birth"
                             else r["new_value"], r["request_status"],
                             r["created_at"][:16]] for r in requests])
        self.set_editing(False)

    def set_editing(self, editing):
        self.editing = editing
        for key, _ in self.DIRECT:
            self.edits[key].setEnabled(editing)
        self.edit_btn.setVisible(not editing)
        self.save_btn.setVisible(editing)
        self.cancel_btn.setVisible(editing)

    def _save(self):
        try:
            db.update_direct_fields(self.pid, self.edits["phone"].text(),
                                    self.edits["email"].text(),
                                    self.edits["address"].text())
        except StorageError as err:
            error_box(self.window(), str(err))
            return
        info_box(self.window(), "Profile Updated")
        self._load()
        self.profile_changed.emit()

    def _request(self, key, label, kind, options):
        dialog = ChangeRequestDialog(self.window(), label, kind,
                                     self.edits[key].text(), options)
        if dialog.exec() != ACCEPTED:
            return
        try:
            db.request_giver_change(self.pid, key, dialog.result_value,
                                    dialog.result_reason)
        except StorageError as err:
            error_box(self.window(), str(err))
            return
        info_box(self.window(),
                 "Request Sent\n\nYour request was sent to the admin.")
        self._load()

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
# Appointments: Upcoming and Past
# ----------------------------------------------------------------------
class AppointmentsPage(StaffPage):
    def __init__(self):
        super().__init__()
        self.rows = {}
        self.tabs = QTabWidget()

        up = QWidget()
        up.setObjectName("pageInner")
        lay = QVBoxLayout(up)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(12)
        self.upcoming = TableCard(
            "Upcoming",
            ["Type", "Patient", "ID", "When", "Room", "Status", "Issue"],
            "Select an appointment to see what you can do with it.",
            "No upcoming appointments.", 230)
        lay.addWidget(self.upcoming)

        self.details = QFrame()
        self.details.setObjectName("card")
        dl = QVBoxLayout(self.details)
        dl.setContentsMargins(20, 16, 20, 16)
        dl.setSpacing(8)
        dl.addWidget(make_label("Appointment details", "cardTitle"))
        self.detail_text = make_label("Select an appointment above.")
        self.detail_text.setWordWrap(True)
        dl.addWidget(self.detail_text)
        self.detail_note = make_label("", "hint")
        self.detail_note.setWordWrap(True)
        dl.addWidget(self.detail_note)
        row = QHBoxLayout()
        self.b_code = self._button(row, "Request Code", self._request_code)
        self.b_enter = self._button(row, "Enter arrival code",
                                    self._enter_code, "primaryBtn")
        self.b_cant = self._button(row, "Can't Attend", self._cant_attend,
                                   "dangerBtn")
        self.b_resched = self._button(row, "Request Reschedule",
                                      self._reschedule)
        self.b_end = self._button(row, "End Consultation", self._end,
                                  "primaryBtn")
        self.b_refer = self._button(row, "Emergency Referral", self._refer,
                                    "dangerBtn")
        row.addStretch(1)
        dl.addLayout(row)
        lay.addWidget(self.details)
        lay.addStretch(1)
        self.upcoming.table.itemSelectionChanged.connect(self._show_details)

        self.past = TableCard(
            "Past", ["Type", "Patient", "ID", "When", "Status", "Notes"], "",
            "No past appointments.", 320)

        self.tabs.addTab(up, "Upcoming")
        self.tabs.addTab(self.past, "Past")
        self.body.addWidget(self.tabs)
        self.body.addStretch(1)
        self._show_details()

    def _button(self, row, text, slot, style="smallBtn"):
        button = hand(QPushButton(text))
        button.setObjectName(style)
        button.clicked.connect(slot)
        button.setVisible(False)
        row.addWidget(button)
        return button

    def _current(self):
        aid = self.upcoming.selected()
        return self.rows.get(aid) if aid is not None else None

    def _show_details(self):
        row = self._current()
        buttons = (self.b_code, self.b_enter, self.b_cant, self.b_resched,
                   self.b_end, self.b_refer)
        if row is None:
            self.detail_text.setText("Select an appointment above.")
            self.detail_note.setText("")
            for button in buttons:
                button.setVisible(False)
            return
        lines = [f"{row['type_name']}  -  {row['patient']}  ({row['username']})",
                 f"{when_text(row['date'])}   |   Room: "
                 f"{row['room'] or 'not set'}   |   {row['facility_name']}",
                 f"Status: {row['status']}   |   Patient here: "
                 f"{'Yes' if row['patient_in'] else 'No'}   |   You here: "
                 f"{'Yes' if row['provider_in'] else 'No'}"]
        if row["issue"]:
            lines.append(f"Issue: {row['issue']}")
        self.detail_text.setText("\n".join(lines))
        self.b_code.setVisible(row["can_request_code"])
        self.b_enter.setVisible(row["can_enter_code"])
        self.b_cant.setVisible(row["can_cant_attend"])
        self.b_resched.setVisible(row["can_reschedule"])
        self.b_end.setVisible(row["can_end"])
        self.b_refer.setVisible(row["can_refer"])
        note = ""
        if row["code_status"] == "Requested":
            note = "Code requested. Waiting for the receptionist."
        elif row["in_consultation"] and not row["can_end"]:
            note = ("Both of you are here. End Consultation appears once "
                    "the appointment time has passed.")
        elif row["raw_status"] == "Awaiting Reassignment":
            note = "The receptionist is finding another care giver."
        self.detail_note.setText(note)

    def refresh(self):
        if self.pid is None:
            return
        rows = db.giver_appointments(self.pid)
        self.rows = {r["appointment_id"]: r for r in rows}
        upcoming = [r for r in rows if r["tab"] == "Upcoming"]
        past = sorted((r for r in rows if r["tab"] == "Past"),
                      key=lambda r: r["date"] or "", reverse=True)
        self.upcoming.fill(
            [[("EMERGENCY  " if r["is_emergency"] else "") + r["type_name"],
              r["patient"], r["username"], when_text(r["date"]), r["room"],
              r["status"], r["issue"]] for r in upcoming],
            [r["appointment_id"] for r in upcoming])
        self.past.fill(
            [[r["type_name"], r["patient"], r["username"],
              when_text(r["date"]), r["status"], r["notes"]] for r in past],
            [r["appointment_id"] for r in past])
        self.tabs.setTabText(0, f"Upcoming ({len(upcoming)})")
        self._show_details()

    # -- actions -------------------------------------------------------------
    def _request_code(self):
        row = self._current()
        if row is None:
            return
        try:
            db.giver_request_code(self.pid, row["appointment_id"])
        except StorageError as err:
            error_box(self.window(), str(err))
            self.refresh()
            return
        self.done("Request Sent\n\nThe receptionist will give you a 4-digit "
                  "code.")

    def _enter_code(self):
        row = self._current()
        if row is None:
            return

        def check(text):
            try:
                db.giver_submit_code(self.pid, row["appointment_id"], text)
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
        self.done("Arrival Recorded")

    def _cant_attend(self):
        row = self._current()
        if row is None:
            return
        if not confirm_box(self.window(), "You cannot attend this "
                           "appointment? The receptionist will find another "
                           "care giver."):
            return
        reason = prompt_text(self.window(), "Can't attend",
                             "Why can you not attend? (the receptionist "
                             "sees this)")
        if reason is None:
            return
        try:
            db.giver_cant_attend(self.pid, row["appointment_id"], reason)
        except StorageError as err:
            error_box(self.window(), str(err))
            self.refresh()
            return
        self.done("Request Sent\n\nThe receptionist will assign another care "
                  "giver and the patient has been told.")

    def _reschedule(self):
        row = self._current()
        if row is None:
            return
        dialog = RescheduleDialog(self.window(), row)
        if dialog.exec() != ACCEPTED:
            return
        try:
            db.giver_request_reschedule(self.pid, row["appointment_id"],
                                        dialog.proposed, dialog.reason_text)
        except StorageError as err:
            error_box(self.window(), str(err))
            self.refresh()
            return
        self.done("Request Sent\n\nThe receptionist will choose the new "
                  "time.")

    def _end(self):
        row = self._current()
        if row is None:
            return
        if not confirm_box(self.window(), "End Consultation?"):
            return
        try:
            db.giver_end_consultation(self.pid, row["appointment_id"])
        except StorageError as err:
            error_box(self.window(), str(err))
            self.refresh()
            return
        self.done("Consultation Ended")

    def _refer(self):
        row = self._current()
        if row is None:
            return
        dialog = ReferralDialog(self.window(), row)
        if dialog.exec() != ACCEPTED:
            return
        try:
            db.giver_refer(self.pid, row["appointment_id"],
                           dialog.facility.currentData(),
                           dialog.reason.text(),
                           dialog.notes.toPlainText())
        except StorageError as err:
            error_box(self.window(), str(err))
            self.refresh()
            return
        self.done("Referral Recorded\n\nThe patient was told and the "
                  "consultation has ended.")


# ----------------------------------------------------------------------
# Patients: only the ones he has attended or is attending
# ----------------------------------------------------------------------
class PatientsPage(StaffPage):
    def __init__(self):
        super().__init__()
        self.current = TableCard(
            "Current patients",
            ["Name", "ID", "Phone", "Seen for", "Next visit"],
            "Patients with an appointment waiting for you. Their book is "
            "opened on the patient's own device during the consultation.",
            "You have no current patients.", 200)
        self.previous = TableCard(
            "Previously attended patients",
            ["Name", "ID", "Phone", "Seen for", "Last visit"], "",
            "You have not attended any patients yet.", 220)
        self.body.addWidget(self.current)
        self.body.addWidget(self.previous)
        self.body.addStretch(1)

    def refresh(self):
        if self.pid is None:
            return
        rows = db.giver_patients(self.pid)
        cur = [r for r in rows if r["status"] == "Current"]
        prev = [r for r in rows if r["status"] == "Previous"]
        self.current.fill([[r["name"], r["username"], r["phone"], r["seen"],
                            when_text(r["next"])] for r in cur])
        self.previous.fill([[r["name"], r["username"], r["phone"], r["seen"],
                             when_text(r["last"])] for r in prev])


# ----------------------------------------------------------------------
# Reminders: list, then the full message (only a Back button)
# ----------------------------------------------------------------------
class RemindersPage(StaffPage):
    LISTED = ["Assigned", "Rescheduled", "Emergency Call", "Referral",
              "Upcoming", "Late"]
    FILTERS = ["All"] + LISTED + ["Others"]

    def __init__(self):
        super().__init__()
        self.items = {}
        self.stack = QStackedWidget()
        self.stack.setObjectName("pageStack")

        list_page = QWidget()
        list_page.setObjectName("pageInner")
        a = QVBoxLayout(list_page)
        a.setContentsMargins(0, 0, 0, 0)
        a.setSpacing(12)
        bar = QHBoxLayout()
        bar.addWidget(make_label("Show", "fieldLabel"))
        self.filter = QComboBox()
        self.filter.addItems(self.FILTERS)
        self.filter.setFixedWidth(180)
        self.filter.currentIndexChanged.connect(lambda *_: self.refresh())
        bar.addWidget(self.filter)
        bar.addStretch(1)
        a.addLayout(bar)
        self.table = TableCard(
            "Reminders", ["When", "Type", "Message", "Status"],
            "Assigned, rescheduled, emergency calls and referrals arrive "
            "here. Upcoming and late reminders are worked out from your "
            "appointments.", "No reminders yet.", 340)
        self.table.add_button("Open full message", self._open)
        self.table.add_button("Mark all read", self._read_all)
        a.addWidget(self.table)
        a.addStretch(1)
        self.stack.addWidget(list_page)

        detail_page = QWidget()
        detail_page.setObjectName("pageInner")
        b = QVBoxLayout(detail_page)
        b.setContentsMargins(0, 0, 0, 0)
        b.setSpacing(16)
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(8)
        self.d_type = make_label("", "statusUpcoming")
        self.d_when = make_label("", "hint")
        self.d_message = make_label("")
        self.d_message.setWordWrap(True)
        self.d_message.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.d_type)
        lay.addWidget(self.d_when)
        lay.addSpacing(6)
        lay.addWidget(make_divider())
        lay.addSpacing(6)
        lay.addWidget(self.d_message)
        b.addWidget(card)
        back = hand(QPushButton("Back"))             # the only button here
        back.setObjectName("smallBtn")
        back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        b.addWidget(back, alignment=Qt.AlignmentFlag.AlignLeft)
        b.addStretch(1)
        self.stack.addWidget(detail_page)

        self.body.addWidget(self.stack)
        self.body.addStretch(1)

    def on_leave(self):
        self.stack.setCurrentIndex(0)

    def refresh(self):
        if self.pid is None:
            return
        mode = self.filter.currentText()
        rows = db.giver_reminders(self.pid)
        if mode == "Others":
            rows = [r for r in rows if r["type"] not in self.LISTED]
        elif mode != "All":
            rows = [r for r in rows if r["type"] == mode]
        self.items = {r["key"]: r for r in rows}
        self.table.fill([[r["when"][:16], r["type"], r["message"],
                          "New" if not r["is_read"] else "Read"]
                         for r in rows], [r["key"] for r in rows])

    def _open(self):
        key = self.need(self.table, "reminder")
        if key is None:
            return
        row = self.items[key]
        self.d_type.setText(row["type"])
        self.d_when.setText(f"{pretty_date(row['date'])} at {row['time']}")
        self.d_message.setText(row["message"])
        self.stack.setCurrentIndex(1)
        if row["reminder_id"] is not None and not row["is_read"]:
            try:
                db.mark_reminder(self.pid, row["reminder_id"], True)
            except StorageError:
                pass
            self.changed.emit()

    def _read_all(self):
        for row in self.items.values():
            if row["reminder_id"] is not None and not row["is_read"]:
                db.mark_reminder(self.pid, row["reminder_id"], True)
        self.refresh()
        self.changed.emit()


# ----------------------------------------------------------------------
# The portal: blue sidebar + top bar (with the On Duty switch) + pages
# ----------------------------------------------------------------------
class GiverShell(QWidget):
    logout_clicked = pyqtSignal()

    NAV = [
        ("dashboard",    "🏠", "Dashboard"),
        ("profile",      "👤", "Profile"),
        ("appointments", "📅", "Appointments"),
        ("patients",     "🧑", "Patients"),
        ("reminders",    "🔔", "Reminders"),
    ]
    TITLES = {key: text for key, _, text in NAV}

    def __init__(self):
        super().__init__()
        self.setObjectName("screen")
        self.pid = None
        self.current = None
        self._version = 0
        self._ticks = 0

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(260)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(14, 14, 14, 14)
        sb.setSpacing(6)
        brand = QHBoxLayout()
        brand.setSpacing(10)
        brand.addWidget(LogoLabel(50))
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand_text.addWidget(make_label(SHORT_NAME, "sideBrandName"))
        brand_text.addWidget(make_label("Health Giver", "sideBrandSub"))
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
        self.user_id.setWordWrap(True)
        ub.addWidget(self.user_name)
        ub.addWidget(self.user_id)
        sb.addWidget(user_box)
        sb.addSpacing(10)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = {}
        for key, icon, text in self.NAV:
            button = hand(QPushButton(f"{icon}   {text}"))
            button.setObjectName("navBtn")
            button.setCheckable(True)
            button.clicked.connect(lambda _, k=key: self.show_page(k))
            self.nav_group.addButton(button)
            self.nav_buttons[key] = button
            sb.addWidget(button)
        sb.addStretch(1)
        logout = hand(QPushButton("🚪   Logout"))
        logout.setObjectName("logoutBtn")
        logout.clicked.connect(self._logout)
        sb.addWidget(logout)
        root.addWidget(sidebar)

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

        self.duty = hand(QPushButton("○  Off Duty"))
        self.duty.setCheckable(True)
        self.duty.setToolTip("Switch between On Duty and Off Duty")
        self.duty.toggled.connect(self._duty_toggled)
        tb.addWidget(self.duty)

        self.bell = hand(QPushButton("🔔"))
        self.bell.setObjectName("bellBtn")
        self.bell.setToolTip("Reminders")
        self.bell.clicked.connect(lambda: self.show_page("reminders"))
        tb.addWidget(self.bell)
        top_logout = hand(QPushButton("🚪  Logout"))
        top_logout.setObjectName("smallBtn")
        top_logout.clicked.connect(self._logout)
        tb.addWidget(top_logout)
        right.addWidget(top)

        self.pages = QStackedWidget()
        self.pages.setObjectName("pageStack")
        right.addWidget(self.pages, 1)
        root.addLayout(right, 1)

        self.dashboard = DashboardPage()
        self.page_map = {
            "dashboard": self.dashboard,
            "profile": ProfilePage(),
            "appointments": AppointmentsPage(),
            "patients": PatientsPage(),
            "reminders": RemindersPage(),
        }
        for page in self.page_map.values():
            self.pages.addWidget(page)
            if hasattr(page, "changed"):
                page.changed.connect(self._refresh_badges)
        self.dashboard.navigate.connect(self.show_page)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(3000)

    # -- login / logout -----------------------------------------------------------
    def set_user(self, username):
        self.pid = username
        for page in self.page_map.values():
            page.pid = username
        info = db.giver_info(username)
        user = info["user"]
        self.user_name.setText(f"{user['first_name']} {user['last_name']}")
        self.user_id.setText(f"{username}  -  {info['type_name']}")
        self._version = db.data_version()
        self.current = None
        self._refresh_badges()
        self.show_page("dashboard")

    def _logout(self):
        if self.pid is not None:
            db.log_activity(self.pid, "Logout", "Health giver logged out")
        db.set_actor(None)
        self.pid = None
        self.current = None
        self.logout_clicked.emit()

    # -- on duty switch -----------------------------------------------------------
    def _style_duty(self, on):
        self.duty.blockSignals(True)
        self.duty.setChecked(on)
        self.duty.blockSignals(False)
        self.duty.setText("●  On Duty" if on else "○  Off Duty")
        color = "#2e9e5b" if on else "#8b95a3"
        self.duty.setStyleSheet(
            f"QPushButton {{background: {color}; color: white; border: none;"
            " border-radius: 16px; padding: 8px 18px; font-weight: bold;}")

    def _duty_toggled(self, checked):
        if self.pid is None:
            return
        try:
            db.set_on_duty(self.pid, checked)
        except StorageError as err:
            error_box(self.window(), str(err))
            self._style_duty(not checked)
            return
        self._style_duty(checked)
        if self.current == "dashboard":
            self.page_map["dashboard"].refresh()

    # -- live updates ------------------------------------------------------------------
    def _refresh_badges(self):
        if self.pid is None:
            return
        counts = db.giver_counts(self.pid)
        unread = counts["unread"]
        shown = {"appointments": counts["upcoming"], "reminders": unread}
        for key, icon, text in self.NAV:
            number = shown.get(key, 0)
            self.nav_buttons[key].setText(
                f"{icon}   {text}" + (f"   ({number})" if number else ""))
        self.bell.setText(f"🔔  {unread}" if unread else "🔔")
        self._style_duty(bool(db.giver_info(self.pid)["user"]["on_duty"]))

    def _poll(self):
        if self.pid is None or self.current is None:
            return
        try:
            version = db.data_version()
            page = self.page_map[self.current]
            if version != self._version:
                self._version = version
                self._refresh_badges()
                page.on_data_changed()
            else:
                self._ticks += 1
                if self._ticks % 5 == 0 and self.current in (
                        "dashboard", "appointments", "reminders"):
                    page.refresh()            # time moves on: windows, late
                    self._refresh_badges()
        except StorageError:
            pass

    # -- navigation --------------------------------------------------------------------
    def show_page(self, key):
        if self.current is not None and self.current != key:
            self.page_map[self.current].on_leave()
        page = self.page_map[key]
        self.current = key
        if self.pid is not None:
            page.refresh()
        self.pages.setCurrentWidget(page)
        self.nav_buttons[key].setChecked(True)
        self.page_title.setText(self.TITLES[key])


# ----------------------------------------------------------------------
# Main window
# ----------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{SHORT_NAME}  Health Giver")
        area = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1320, area.width() - 40),
                    min(820, area.height() - 60))
        self.setMinimumSize(1000, 600)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.header = HeaderBar("Health Giver Portal")
        self.header.back_clicked.connect(self.go_back)
        layout.addWidget(self.header)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        self.welcome = WelcomeScreen()
        self.choice = AuthChoiceScreen()
        self.login = LoginScreen()
        self.signup = SignUpScreen()
        self.shell = GiverShell()
        self.screens = {"welcome": self.welcome, "choice": self.choice,
                        "login": self.login, "signup": self.signup,
                        "shell": self.shell}
        for screen in self.screens.values():
            self.stack.addWidget(screen)

        self.welcome.get_started.connect(lambda: self.navigate("choice"))
        self.choice.login_clicked.connect(lambda: self.navigate("login"))
        self.choice.signup_clicked.connect(lambda: self.navigate("signup"))
        self.login.signup_link_clicked.connect(
            lambda: self.navigate("signup", history=["welcome", "choice"]))
        self.signup.login_link_clicked.connect(
            lambda: self.navigate("login", history=["welcome", "choice"]))
        self.login.login_success.connect(self._on_login)
        self.signup.registered.connect(self._on_registered)
        self.shell.logout_clicked.connect(
            lambda: self.navigate("choice", history=["welcome"]))

        self.history = []
        self.current = None
        self.navigate("welcome")

    def navigate(self, key, history=None):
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
        self.header.setVisible(key != "shell")
        self.header.set_back_visible(bool(self.history))
        self.header.set_logo_visible(key != "welcome")

    def _on_login(self, username):
        self.shell.set_user(username)
        self.navigate("shell", history=[])

    def _on_registered(self, username):
        info_box(self, f"Registration Request Sent\n\nYour Health Giver ID is "
                       f"{username}. Keep it.\n\nWaiting For Admin Approval. "
                       "You can log in once the admin approves your request.")
        self.login.prefill(username)
        self.navigate("choice", history=["welcome"])


def main():
    app = QApplication(sys.argv)
    setup_app(app)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()