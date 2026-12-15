import copy
import re
import secrets
from datetime import date

from mchms_storage import (
    JsonStore, StorageError, SECRET_COLUMNS, MARITAL,
    _iso, _parse, _now, _split_name, _user, hash_password, check_hash,
)

ROLE_NAMES = {"patient": "Patient", "caregiver": "Health Giver",
              "receptionist": "Receptionist", "admin": "Admin"}
FIELD_NAMES = {"name": "Name", "date_of_birth": "Date of birth",
               "gender": "Gender", "marital_status": "Marital status",
               "caregiver_type": "Care giver type",
               "licence_number": "Licence number",
               "contact_person": "Contact person"}
OPEN_APPT = ("Requested", "Scheduled", "Reassigned", "Awaiting Reassignment")


def _uid(d, user_id):
    return next((u for u in d["user_account"] if u["user_id"] == user_id),
                None)


def _name(d, user_id):
    user = _uid(d, user_id)
    return _split_name(user) if user else ""


def _admin(d, username):
    user = _user(d, username)
    if (user is None or user["role"] != "admin"
            or user["account_status"] != "active"):
        raise StorageError("Only an active admin can do this.")
    return user


def _in_consultation(a):
    return bool(a["appointment_status"] in ("Scheduled", "Reassigned")
                and a.get("patient_arrived_at")
                and a.get("provider_arrived_at")
                and not a.get("consultation_ended_at"))


def _who(d, a):
    """(name, patient ID, phone) of the person an appointment is for."""
    if a.get("patient_id"):
        patient = next(p for p in d["patient"]
                       if p["patient_id"] == a["patient_id"])
        user = _uid(d, patient["user_id"])
        return _split_name(user), user["username"], user.get("phone_number") or ""
    child = next(c for c in d["child"] if c["child_id"] == a["child_id"])
    patient = next(p for p in d["patient"]
                   if p["patient_id"] == child["patient_id"])
    user = _uid(d, patient["user_id"])
    return (f"{child['child_name']} (child of {_split_name(user)})",
            user["username"], user.get("phone_number") or "")


class _AdminMethods:
    # ------------------------------------------------------------------
    # The admin account and the two-step login
    # ------------------------------------------------------------------
    def ensure_admin(self):
        """Creates the admin from your SQL script if none exists yet:
        ADM-000001, password admin123, portal code 1234."""
        with self.tx() as d:
            if any(u["role"] == "admin" for u in d["user_account"]):
                return
            stamp = _iso(_now(d))
            cp = self._insert(d, "contact_person", {
                "full_name": "Mohamed Sankoh", "relationship": "Brother",
                "date_of_birth": "1980-06-15", "phone_number": "+23278000008",
                "occupation": "Accountant", "educational_status": "Tertiary",
                "address": "Freetown", "created_at": stamp})
            self._insert(d, "user_account", {
                "facility_id": 1, "provider_type_id": None,
                "contact_person_id": cp["contact_person_id"],
                "username": "ADM-000001",
                "password_hash": hash_password("admin123"), "role": "admin",
                "first_name": "System", "last_name": "Admin",
                "date_of_birth": "1982-05-10", "gender": "Male",
                "marital_status": "Married", "address": "Freetown",
                "phone_number": "+23270000001", "email": "admin@mchms.sl",
                "licence_number": None, "default_room": None,
                "on_duty": False, "portal_code_hash": hash_password("1234"),
                "account_status": "active", "failed_attempts": 0,
                "locked_until": None, "blocked_reason": None,
                "blocked_date": None, "blocked_by": None, "created_by": None,
                "last_login": None, "created_at": stamp})

    def login_admin(self, username, password):
        """Step 1: ID and password."""
        return self.check_password(
            username, password, wrong_text="Wrong Admin ID or password.",
            role="admin")

    def verify_portal_code(self, username, code):
        """Step 2: the 4-digit portal code. Wrong tries are counted and the
        account is locked for a while, like the password."""
        error = None
        result = None
        with self.tx() as d:
            user = _user(d, username)
            st = d["system_settings"][0]
            now = _now(d)
            if user is None or user["role"] != "admin":
                error = "Wrong Portal Code"
            elif user.get("locked_until") and _parse(user["locked_until"]) > now:
                error = "Too many wrong attempts. Try again later."
            elif not check_hash(code or "", user.get("portal_code_hash") or ""):
                user["failed_attempts"] += 1
                if user["failed_attempts"] >= st["max_attempts"]:
                    user["locked_until"] = _iso(
                        now + __import__("datetime").timedelta(
                            minutes=st["lockout_minutes"]))
                    user["failed_attempts"] = 0
                    error = ("Too many wrong attempts. Try again in "
                             f"{st['lockout_minutes']} minutes.")
                else:
                    error = "Wrong Portal Code"
            else:
                user["failed_attempts"] = 0
                user["last_login"] = _iso(now)
                self._log(d, user["user_id"], "Login",
                          "Admin logged in with the portal code")
                result = {k: v for k, v in user.items()
                          if k not in SECRET_COLUMNS}
        if error:
            raise StorageError(error)
        self.actor = result["user_id"]
        return copy.deepcopy(result)

    # ------------------------------------------------------------------
    # Dashboard numbers
    # ------------------------------------------------------------------
    def admin_counts(self):
        d = self._read()
        return {
            "staff": sum(1 for r in d["staff_registration_request"]
                         if r["request_status"] == "Pending"),
            "profile": sum(1 for r in d["profile_change_request"]
                           if r["request_status"] == "Pending"),
            "codes": sum(1 for c in d["edit_code"]
                         if c["code_status"] == "Requested"),
            "emergencies": sum(1 for a in d["appointment"]
                               if a["is_emergency"]
                               and a["appointment_status"] in OPEN_APPT),
            "consultations": sum(1 for a in d["appointment"]
                                 if _in_consultation(a)),
        }

    # ------------------------------------------------------------------
    # Staff approvals (staff_registration_request)
    # ------------------------------------------------------------------
    def list_staff_requests(self, status=None):
        d = self._read()
        rows = []
        for r in d["staff_registration_request"]:
            if status and r["request_status"] != status:
                continue
            user = _uid(d, r["user_id"])
            if user is None:
                continue
            cp = next((c for c in d["contact_person"]
                       if c["contact_person_id"] == user["contact_person_id"]),
                      {})
            rows.append({
                "request_id": r["request_id"], "name": _split_name(user),
                "username": user["username"],
                "role": ROLE_NAMES.get(user["role"], user["role"]),
                "type": next((p["type_name"] for p in d["provider_type"]
                              if p["provider_type_id"]
                              == user.get("provider_type_id")), ""),
                "licence": user.get("licence_number") or "",
                "facility": next((f["facility_name"] for f in d["facility"]
                                  if f["facility_id"]
                                  == user.get("facility_id")), ""),
                "contact": (f"{cp.get('full_name', '')} "
                            f"({cp.get('relationship', '')})"),
                "requested": r["request_date"], "status": r["request_status"],
                "reviewed": r.get("review_date") or "",
                "reviewed_by": _name(d, r.get("reviewed_by")),
                "decline_reason": r.get("decline_reason") or "",
            })
        return sorted(rows, key=lambda x: x["requested"], reverse=True)

    def review_staff(self, request_id, admin_username, decision, reason=None):
        """Same job as sp_approve_staff_registration."""
        decision = (decision or "").strip().title()
        if decision not in ("Approved", "Declined"):
            raise StorageError("The decision must be Approved or Declined.")
        reason = (reason or "").strip()
        if decision == "Declined" and not reason:
            raise StorageError("A decline reason is required.")
        with self.tx() as d:
            admin = _admin(d, admin_username)
            self.actor = admin["user_id"]
            req = next((r for r in d["staff_registration_request"]
                        if r["request_id"] == request_id), None)
            if req is None:
                raise StorageError("Request not found.")
            if req["request_status"] != "Pending":
                raise StorageError(
                    f"This request was already {req['request_status']}.")
            user = _uid(d, req["user_id"])
            now = _iso(_now(d))
            self._update(d, "staff_registration_request", req,
                         request_status=decision, reviewed_by=admin["user_id"],
                         review_date=now,
                         decline_reason=reason if decision == "Declined"
                         else None)
            self._update(d, "user_account", user,
                         account_status="active" if decision == "Approved"
                         else "declined")
            self._insert(d, "account_status_log", {
                "user_id": user["user_id"], "action": decision,
                "reason": reason or None, "done_by": admin["user_id"],
                "created_at": now})

    # ------------------------------------------------------------------
    # Profile changes (profile_change_request)
    # ------------------------------------------------------------------
    def list_profile_change_requests(self, status=None):
        d = self._read()
        rows = []
        for r in d["profile_change_request"]:
            if status and r["request_status"] != status:
                continue
            user = _uid(d, r["user_id"])
            rows.append({
                "request_id": r["request_id"],
                "name": _split_name(user) if user else "",
                "username": user["username"] if user else "",
                "field": FIELD_NAMES.get(r["field_name"], r["field_name"]),
                "field_name": r["field_name"], "old": r["old_value"],
                "new": r["new_value"], "reason": r["reason"],
                "status": r["request_status"],
                "sent_by": _name(d, r["submitted_by"]),
                "created_at": r["created_at"],
                "reviewed": r.get("reviewed_at") or "",
                "decline_reason": r.get("decline_reason") or "",
            })
        return sorted(rows, key=lambda x: x["created_at"], reverse=True)

    def review_profile_change(self, request_id, admin_username, decision,
                              reason=None):
        """Same job as sp_approve_profile_change."""
        decision = (decision or "").strip().title()
        if decision not in ("Approved", "Declined"):
            raise StorageError("The decision must be Approved or Declined.")
        reason = (reason or "").strip()
        if decision == "Declined" and not reason:
            raise StorageError("A decline reason is required.")
        with self.tx() as d:
            admin = _admin(d, admin_username)
            self.actor = admin["user_id"]
            req = next((r for r in d["profile_change_request"]
                        if r["request_id"] == request_id), None)
            if req is None:
                raise StorageError("Request not found.")
            if req["request_status"] != "Pending":
                raise StorageError(
                    f"This request was already {req['request_status']}.")
            user = _uid(d, req["user_id"])
            field, value = req["field_name"], req["new_value"].strip()

            if decision == "Approved":
                if field == "name":
                    first = value.split(" ", 1)[0]
                    last = value[len(first):].strip()
                    if not last:
                        raise StorageError("The new name needs a first name "
                                           "and a last name.")
                    self._update(d, "user_account", user,
                                 first_name=first, last_name=last)
                elif field == "date_of_birth":
                    try:
                        if date.fromisoformat(value) > date.today():
                            raise StorageError(
                                "The new date of birth is in the future.")
                    except ValueError:
                        raise StorageError("The new date of birth is not "
                                           "valid.")
                    self._update(d, "user_account", user, date_of_birth=value)
                elif field == "gender":
                    if value not in ("Male", "Female"):
                        raise StorageError("The gender must be Male or Female.")
                    self._update(d, "user_account", user, gender=value)
                elif field == "marital_status":
                    if value not in MARITAL:
                        raise StorageError("Not a valid marital status.")
                    self._update(d, "user_account", user, marital_status=value)
                elif field == "licence_number":
                    if not value:
                        raise StorageError("The licence number cannot be "
                                           "empty.")
                    self._update(d, "user_account", user,
                                 licence_number=value)
                elif field == "caregiver_type":
                    ptype = next((p for p in d["provider_type"]
                                  if p["type_name"].lower() == value.lower()),
                                 None)
                    if ptype is None:
                        raise StorageError(f'Care giver type "{value}" does '
                                           "not exist.")
                    self._update(d, "user_account", user,
                                 provider_type_id=ptype["provider_type_id"])
                elif field == "licence_number":
                    if not value:
                        raise StorageError("The licence number cannot be "
                                           "empty.")
                    self._update(d, "user_account", user,
                                 licence_number=value)
                elif field == "caregiver_type":
                    ptype = next((p for p in d["provider_type"]
                                  if p["type_name"].lower() == value.lower()),
                                 None)
                    if ptype is None:
                        raise StorageError(f'Care giver type "{value}" does '
                                           "not exist.")
                    self._update(d, "user_account", user,
                                 provider_type_id=ptype["provider_type_id"])
                elif field == "contact_person":
                    match = re.match(r"^(.*?)\s*\((.*)\)\s*$", value)
                    name = match.group(1).strip() if match else value
                    relation = match.group(2).strip() if match else None
                    cp = next(c for c in d["contact_person"]
                              if c["contact_person_id"]
                              == user["contact_person_id"])
                    old = f"{cp['full_name']} ({cp['relationship']})"
                    cp["full_name"] = name or cp["full_name"]
                    cp["relationship"] = relation or cp["relationship"]
                    self._audit(d, "UPDATE", "contact_person",
                                cp["contact_person_id"], old, value)
                else:
                    raise StorageError("That field cannot be changed here.")

            now = _iso(_now(d))
            req.update(request_status=decision, reviewed_by=admin["user_id"],
                       reviewed_at=now,
                       decline_reason=reason if decision == "Declined"
                       else None)
            label = FIELD_NAMES.get(field, field)
            if decision == "Approved":
                text = f"Your change request for {label} was approved."
            else:
                text = (f"Your change request for {label} was declined. "
                        f"Reason: {reason}")
            self._send_reminder(d, user["user_id"], text, "General",
                                None, admin["user_id"])

    # ------------------------------------------------------------------
    # Edit codes and view codes (edit_code)
    # ------------------------------------------------------------------
    def list_in_consultation(self):
        d = self._read()
        rows = []
        for a in d["appointment"]:
            if not _in_consultation(a):
                continue
            who, username, _ = _who(d, a)
            kind = next(t["type_name"] for t in d["appointment_type"]
                        if t["appointment_type_id"] == a["appointment_type_id"])
            rows.append({
                "appointment_id": a["appointment_id"], "patient": who,
                "username": username, "type": kind,
                "caregiver": _name(d, a["caregiver_id"]),
                "room": a.get("room") or "",
                "patient_in": a["patient_arrived_at"],
                "provider_in": a["provider_arrived_at"]})
        return rows

    def list_code_requests(self):
        d = self._read()
        rows = []
        for c in d["edit_code"]:
            patient = next((p for p in d["patient"]
                            if p["patient_id"] == c["patient_id"]), None)
            puser = _uid(d, patient["user_id"]) if patient else None
            req = _uid(d, c["requested_by"])
            appt = next((a for a in d["appointment"]
                         if a["appointment_id"] == c.get("appointment_id")),
                        None)
            rows.append({
                "edit_code_id": c["edit_code_id"], "purpose": c["purpose"],
                "patient": _split_name(puser) if puser else "",
                "username": puser["username"] if puser else "",
                "requested_by": _split_name(req) if req else "",
                "role": ROLE_NAMES.get(req["role"], "") if req else "",
                "appointment_id": c.get("appointment_id"),
                "caregiver": _name(d, appt["caregiver_id"]) if appt else "",
                "both_in": _in_consultation(appt) if appt else None,
                "status": c["code_status"], "auto": c["auto_approved"],
                "created_at": c["created_at"],
                "decided_at": c.get("decided_at") or ""})
        return sorted(rows, key=lambda x: x["created_at"], reverse=True)

    def approve_code_request(self, edit_code_id, admin_username):
        """Generates the 4-digit code and sends it to the person who asked.
        An EDIT code is only granted when the patient and the care giver
        are both in the consultation."""
        with self.tx() as d:
            admin = _admin(d, admin_username)
            self.actor = admin["user_id"]
            row = next((c for c in d["edit_code"]
                        if c["edit_code_id"] == edit_code_id), None)
            if row is None:
                raise StorageError("Request not found.")
            if row["code_status"] != "Requested":
                raise StorageError(
                    f"This request is already {row['code_status']}.")
            if row["purpose"] == "edit":
                appt = next((a for a in d["appointment"]
                             if a["appointment_id"] == row.get("appointment_id")),
                            None)
                if appt is None or not _in_consultation(appt):
                    raise StorageError(
                        "The patient and the care giver are not both checked "
                        "in for this appointment, so no code can be given.")
            code = f"{secrets.randbelow(10000):04d}"
            row.update(code=code, code_status="Approved",
                       approved_by=admin["user_id"],
                       decided_at=_iso(_now(d)))
            self._send_reminder(
                d, row["requested_by"],
                f"Your {row['purpose']} code is {code}. It works for this "
                "consultation only.", "General", row.get("appointment_id"),
                admin["user_id"])
            self._log(d, admin["user_id"], "Approve Edit Code"
                      if row["purpose"] == "edit" else "Approve View Code",
                      f"Code sent to {_name(d, row['requested_by'])}")
            return {"code": code, "sent_to": _name(d, row["requested_by"])}

    def decline_code_request(self, edit_code_id, admin_username):
        with self.tx() as d:
            admin = _admin(d, admin_username)
            row = next((c for c in d["edit_code"]
                        if c["edit_code_id"] == edit_code_id), None)
            if row is None:
                raise StorageError("Request not found.")
            if row["code_status"] != "Requested":
                raise StorageError(
                    f"This request is already {row['code_status']}.")
            row.update(code_status="Declined", approved_by=admin["user_id"],
                       decided_at=_iso(_now(d)))
            self._send_reminder(
                d, row["requested_by"],
                "Your code request was declined by the admin.", "General",
                row.get("appointment_id"), admin["user_id"])

    # ------------------------------------------------------------------
    # Account management (sp_change_account_status)
    # ------------------------------------------------------------------
    def list_users(self, search="", role=None):
        d = self._read()
        search = (search or "").strip().lower()
        rows = []
        for u in d["user_account"]:
            if role and u["role"] != role:
                continue
            name = _split_name(u)
            if search and not any(search in (text or "").lower() for text in
                                  (name, u["username"], u.get("phone_number"))):
                continue
            rows.append({
                "user_id": u["user_id"], "username": u["username"],
                "name": name, "role": ROLE_NAMES.get(u["role"], u["role"]),
                "type": next((p["type_name"] for p in d["provider_type"]
                              if p["provider_type_id"]
                              == u.get("provider_type_id")), ""),
                "phone": u.get("phone_number") or "",
                "status": u["account_status"].title(),
                "last_login": u.get("last_login") or "",
                "reason": u.get("blocked_reason") or ""})
        return sorted(rows, key=lambda x: x["username"])

    def change_account_status(self, user_id, action, reason, admin_username):
        action = (action or "").strip().lower()
        reason = (reason or "").strip()
        with self.tx() as d:
            admin = _admin(d, admin_username)
            self.actor = admin["user_id"]
            if user_id == admin["user_id"]:
                raise StorageError(
                    "An admin cannot change their own account status.")
            user = _uid(d, user_id)
            if user is None:
                raise StorageError("User not found.")
            current = user["account_status"]
            now = _iso(_now(d))
            if action == "suspend":
                if current != "active":
                    raise StorageError("Only an active account can be "
                                       f"suspended (now: {current}).")
                if not reason:
                    raise StorageError("A reason is required to suspend an "
                                       "account.")
                self._update(d, "user_account", user,
                             account_status="suspended", blocked_reason=reason,
                             blocked_date=now, blocked_by=admin["user_id"],
                             on_duty=False)
                logged = "Suspended"
            elif action == "reactivate":
                if current not in ("suspended", "deactivated"):
                    raise StorageError(
                        "Only a suspended or deactivated account can be "
                        f"reactivated (now: {current}).")
                self._update(d, "user_account", user, account_status="active",
                             blocked_reason=None, blocked_date=None,
                             blocked_by=None, failed_attempts=0,
                             locked_until=None)
                logged = "Reinstated"
            elif action == "deactivate":
                if current not in ("active", "suspended"):
                    raise StorageError(
                        "Only an active or suspended account can be "
                        f"deactivated (now: {current}).")
                if not reason:
                    raise StorageError("A reason is required to deactivate "
                                       "an account.")
                self._update(d, "user_account", user,
                             account_status="deactivated",
                             blocked_reason=reason, blocked_date=now,
                             blocked_by=admin["user_id"], on_duty=False)
                logged = "Deactivated"
            else:
                raise StorageError(
                    "The action must be Suspend, Reactivate or Deactivate.")
            self._insert(d, "account_status_log", {
                "user_id": user_id, "action": logged,
                "reason": reason or None, "done_by": admin["user_id"],
                "created_at": now})

    def list_status_log(self, limit=150):
        d = self._read()
        rows = []
        for r in reversed(d["account_status_log"]):
            user = _uid(d, r["user_id"])
            rows.append({
                "when": r["created_at"], "name": _split_name(user) if user
                else "", "username": user["username"] if user else "",
                "action": r["action"], "reason": r.get("reason") or "",
                "by": _name(d, r.get("done_by"))})
        return rows[:limit]

    # ------------------------------------------------------------------
    # Emergencies (read-only for the admin)
    # ------------------------------------------------------------------
    def list_all_emergencies(self):
        d = self._read()
        rows = []
        for a in d["appointment"]:
            if not a["is_emergency"]:
                continue
            who, username, phone = _who(d, a)
            rows.append({
                "appointment_id": a["appointment_id"],
                "sent": a["created_at"], "patient": who,
                "username": username, "phone": phone,
                "status": a["appointment_status"],
                "caregiver": _name(d, a["caregiver_id"]),
                "room": a.get("room") or "",
                "issue": a.get("issue_description") or "",
                "open": a["appointment_status"] in OPEN_APPT})
        return sorted(rows, key=lambda x: (not x["open"], x["sent"]),
                      reverse=False)[::1] if False else sorted(
            rows, key=lambda x: x["sent"], reverse=True)

    # ------------------------------------------------------------------
    # Settings (system_settings)
    # ------------------------------------------------------------------
    def save_settings(self, admin_username, **values):
        minimum = {"late_grace_minutes": 0, "missed_after_minutes": 1,
                   "reassign_after_minutes": 1,
                   "arrival_code_minutes_before": 0, "code_expiry_minutes": 1,
                   "max_attempts": 1, "lockout_minutes": 1}
        for key, low in minimum.items():
            if key in values:
                try:
                    values[key] = int(values[key])
                except (TypeError, ValueError):
                    raise StorageError(
                        f"{key.replace('_', ' ')} must be a number.")
                if values[key] < low:
                    raise StorageError(
                        f"{key.replace('_', ' ')} must be at least {low}.")
        if "demo_clock_offset" in values:
            values["demo_clock_offset"] = int(values["demo_clock_offset"])
        if "hospital_phone" in values:
            values["hospital_phone"] = (values["hospital_phone"] or "").strip()
            if len(values["hospital_phone"]) > 20:
                raise StorageError("The hospital phone is too long.")
        with self.tx() as d:
            admin = _admin(d, admin_username)
            self.actor = admin["user_id"]
            st = d["system_settings"][0]
            late = values.get("late_grace_minutes", st["late_grace_minutes"])
            missed = values.get("missed_after_minutes",
                                st["missed_after_minutes"])
            if missed <= late:
                raise StorageError("'Missed after' must be longer than "
                                   "'late after'.")
            self._update(d, "system_settings", st,
                         updated_by=admin["user_id"],
                         updated_at=_iso(_now(d)), **values)
            self._log(d, admin["user_id"], "Update Settings",
                      "System settings were changed")

    # ------------------------------------------------------------------
    # Reports and logs
    # ------------------------------------------------------------------
    def report_summary(self):
        d = self._read()
        users = d["user_account"]

        def active(role):
            return sum(1 for u in users
                       if u["role"] == role and u["account_status"] == "active")

        rows = [
            ("Active patients", active("patient")),
            ("Children registered", sum(1 for c in d["child"]
                                        if c["is_active"])),
            ("Active health givers", active("caregiver")),
            ("Active receptionists", active("receptionist")),
            ("Staff waiting for approval",
             sum(1 for r in d["staff_registration_request"]
                 if r["request_status"] == "Pending")),
            ("Appointments (all)", len(d["appointment"])),
            ("Emergencies", sum(1 for a in d["appointment"]
                                if a["is_emergency"])),
            ("Referrals", len(d["referral"])),
            ("Vaccinations given",
             sum(1 for v in d["vaccination_record"]
                 if v["administration_status"] == "Administered")),
            ("Reminders sent", len(d["reminder"])),
        ]
        by_status = {}
        for a in d["appointment"]:
            status = a["appointment_status"]
            by_status[status] = by_status.get(status, 0) + 1
        rows += [(f"Appointments: {s}", n) for s, n in sorted(by_status.items())]
        return rows

    def list_audit(self, limit=300):
        d = self._read()
        rows = []
        for r in reversed(d["audit_log"][-limit:]):
            rows.append({
                "when": r["action_date"], "user": _name(d, r.get("user_id")),
                "action": r["action_performed"],
                "table": r.get("table_affected") or "",
                "record": r.get("record_id") or "",
                "old": r.get("old_value") or "", "new": r.get("new_value") or ""})
        return rows

    def list_activity(self, limit=300):
        d = self._read()
        rows = []
        for r in reversed(d["activity_log"][-limit:]):
            rows.append({
                "when": r["activity_time"], "user": _name(d, r.get("user_id")),
                "type": r["activity_type"],
                "description": r.get("activity_description") or ""})
        return rows


# Attach every method above to the store the programs use
for _name_, _fn in list(vars(_AdminMethods).items()):
    if callable(_fn) and not _name_.startswith("__"):
        setattr(JsonStore, _name_, _fn)