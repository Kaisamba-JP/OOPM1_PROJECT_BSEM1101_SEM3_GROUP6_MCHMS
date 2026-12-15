

import copy
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path

import mchms_storage as _ms
from mchms_storage import JsonStore, StorageError, PKS

try:
    import psycopg2
    import psycopg2.errors as pgerr
except ImportError:
    psycopg2 = None
    pgerr = None

LOCK_ID = 702938401            # one write at a time across all programs
CACHE_SECONDS = 1.0
LIMIT_ROWS = 500               # the logs are loaded newest 500 only
LIMITED = {"audit_log", "activity_log", "account_status_log"}
NO_DB = "Cannot reach the database. Check your internet connection and try again."

# Tables the programs may write, parents first. audit_log and
# account_status_log are written by your triggers, not by Python.
WRITE_ORDER = [
    "contact_person", "user_account", "patient", "child", "health_card",
    "appointment", "appointment_change", "arrival_code", "reminder",
    "user_message", "pregnancy", "pregnancy_history", "medical_history",
    "anc_visit", "preventive_service", "delivery", "postnatal_visit_mother",
    "treatment_record", "referral", "newborn_assessment", "child_risk_flag",
    "hiv_exposed_followup", "growth_record", "breastfeeding_record",
    "postnatal_visit_baby", "vaccination_record",
    "staff_registration_request", "edit_code", "profile_change_request",
    "system_settings", "activity_log",
]
# Updates: the staff request first, so the user_account trigger can see
# who reviewed it.
UPDATE_ORDER = (["staff_registration_request"]
                + [t for t in WRITE_ORDER if t != "staff_registration_request"])

_STORE = None
_CRYPT = ""                    # "" or "extensions." (where pgcrypto lives)
_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


# ----------------------------------------------------------------------
# Connection string
# ----------------------------------------------------------------------
def load_dsn():
    url = os.environ.get("MCHMS_DATABASE_URL", "").strip()
    if not url:
        path = Path(__file__).resolve().parent / "db_url.txt"
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    url = line
                    break
    if not url:
        raise StorageError(
            "No database address found. Put the connection string on one "
            "line in db_url.txt, next to the programs.")
    local = "localhost" in url or "127.0.0.1" in url
    if "sslmode=" not in url and not local:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


# ----------------------------------------------------------------------
# Passwords: the database checks them (same crypt() your sample data used)
# ----------------------------------------------------------------------
def _detect_crypt(conn):
    global _CRYPT
    for prefix in ("", "extensions."):
        try:
            with conn.cursor() as cur:
                cur.execute(f"SELECT {prefix}crypt('x', {prefix}gen_salt('bf'))")
                cur.fetchone()
            _CRYPT = prefix
            return
        except Exception:
            continue
    raise StorageError("The database has no crypt() function. In the SQL "
                       "editor run:  CREATE EXTENSION IF NOT EXISTS pgcrypto;")


def pg_hash_password(password):
    cur = _STORE._cursor()
    try:
        cur.execute(f"SELECT {_CRYPT}crypt(%s, {_CRYPT}gen_salt('bf'))",
                    (password,))
        return cur.fetchone()[0]
    finally:
        cur.close()


def pg_check_hash(password, stored):
    if not stored or not str(stored).startswith("$2"):
        return False                       # not a pgcrypto (bcrypt) hash
    cur = _STORE._cursor()
    try:
        cur.execute(f"SELECT %s = {_CRYPT}crypt(%s, %s)",
                    (stored, password, stored))
        return bool(cur.fetchone()[0])
    except Exception:
        return False
    finally:
        cur.close()


# The programs call these two names inside mchms_storage
_ms.hash_password = pg_hash_password
_ms.check_hash = pg_check_hash


# ----------------------------------------------------------------------
# Reading: every table in ONE statement
# ----------------------------------------------------------------------
def _read_sql():
    parts = []
    for table, pk in PKS.items():
        if table == "system_settings":
            agg = ("(SELECT COALESCE(json_agg(to_jsonb(s) || jsonb_build_object("
                   "'demo_clock_offset', EXTRACT(EPOCH FROM s.demo_clock_offset)"
                   ")), '[]'::json) FROM system_settings s)")
        elif table in LIMITED:
            agg = (f"(SELECT COALESCE(json_agg(t ORDER BY t.{pk}), '[]'::json) "
                   f"FROM (SELECT * FROM {table} ORDER BY {pk} DESC "
                   f"LIMIT {LIMIT_ROWS}) t)")
        elif pk == "_no_pk":
            agg = (f"(SELECT COALESCE(json_agg(t), '[]'::json) "
                   f"FROM {table} t)")
        else:
            agg = (f"(SELECT COALESCE(json_agg(t ORDER BY t.{pk}), '[]'::json) "
                   f"FROM {table} t)")
        parts.append(f"'{table}', {agg}")
    return "SELECT json_build_object(" + ", ".join(parts) + ")"


_READ_SQL = _read_sql()


def _normalise(data):
    """Timestamps 2026-01-10T08:30:00.123 -> '2026-01-10 08:30:00', the
    shape the programs expect."""
    for rows in data.values():
        for row in rows:
            for key, value in row.items():
                if (isinstance(value, str) and len(value) >= 19
                        and _TS.match(value)):
                    row[key] = value[:10] + " " + value[11:19]
    for row in data["system_settings"]:
        row["demo_clock_offset"] = int(float(row.get("demo_clock_offset") or 0))
    return data


def _message(err):
    diag = getattr(err, "diag", None)
    constraint = (getattr(diag, "constraint_name", "") or "").lower()
    primary = (getattr(diag, "message_primary", "") or str(err)).strip()
    if isinstance(err, pgerr.UniqueViolation):
        if "phone" in constraint:
            return "That phone number is already registered."
        if "email" in constraint:
            return "That email is already registered."
        return "That record already exists."
    if isinstance(err, (pgerr.CheckViolation, pgerr.ForeignKeyViolation,
                        pgerr.NotNullViolation, pgerr.RaiseException)):
        return f"The database refused this change: {primary}"
    return f"Database error: {primary}"


# ----------------------------------------------------------------------
# The store
# ----------------------------------------------------------------------
class PostgresStore(JsonStore):
    """Same methods as JsonStore (all the programs' functions are inherited);
    only where the data lives is different."""

    def __init__(self):
        global _STORE
        if psycopg2 is None:
            raise StorageError("PostgreSQL needs:  pip install psycopg2-binary")
        self.dsn = load_dsn()
        self.actor = None
        self._conn = None
        self._cache = None
        self._cache_at = 0.0
        _STORE = self
        _detect_crypt(self._connection())

    # -- connection -----------------------------------------------------------
    def _connection(self):
        if self._conn is None or self._conn.closed:
            try:
                self._conn = psycopg2.connect(self.dsn, connect_timeout=8)
            except psycopg2.Error as err:
                first = (str(err).strip().splitlines() or [""])[0]
                raise StorageError(
                    "Cannot reach the database. Check your internet and the "
                    "address in db_url.txt.\n\n" + first)
            self._conn.autocommit = True
        return self._conn

    def _cursor(self):
        return self._connection().cursor()

    def _drop(self):
        try:
            if self._conn is not None:
                self._conn.close()
        except Exception:
            pass
        self._conn = None

    # -- reading --------------------------------------------------------------------
    def _load(self, cur):
        cur.execute(_READ_SQL)
        return _normalise(cur.fetchone()[0])

    def _read(self):
        if (self._cache is not None
                and time.time() - self._cache_at < CACHE_SECONDS):
            return self._cache
        data = None
        for attempt in (1, 2):
            try:
                cur = self._cursor()
                try:
                    data = self._load(cur)
                finally:
                    cur.close()
                break
            except (psycopg2.OperationalError, psycopg2.InterfaceError):
                self._drop()
                if attempt == 2:
                    raise StorageError(NO_DB)
            except psycopg2.Error as err:
                raise StorageError(_message(err))
        self._cache, self._cache_at = data, time.time()
        return data

    def data_version(self):
        """Changes whenever any program writes to the database. The screens
        poll this to refresh themselves."""
        try:
            cur = self._cursor()
            try:
                cur.execute(
                    "SELECT COALESCE(SUM(n_tup_ins + n_tup_upd + n_tup_del), 0) "
                    "FROM pg_stat_user_tables WHERE schemaname = 'public'")
                return int(cur.fetchone()[0])
            finally:
                cur.close()
        except Exception:
            self._drop()
            return 0

    # -- writing --------------------------------------------------------------------
    @contextmanager
    def tx(self):
        """All or nothing. Nothing is saved if the block raises an error."""
        cur = None
        started = False
        try:
            for attempt in (1, 2):
                try:
                    cur = self._cursor()
                    cur.execute("BEGIN")
                    break
                except (psycopg2.OperationalError, psycopg2.InterfaceError):
                    self._drop()
                    if attempt == 2:
                        raise
            started = True
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_ID,))
            data = self._load(cur)
            before = copy.deepcopy(data)
            yield data
            # who is acting: read by the audit triggers
            cur.execute("SELECT set_config('mchms.user_id', %s, true)",
                        (str(self.actor or ""),))
            self._save_changes(cur, before, data)
            cur.execute("COMMIT")
            self._cache = None
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            self._drop()
            self._cache = None
            raise StorageError(NO_DB)
        except psycopg2.Error as err:
            self._rollback(cur, started)
            raise StorageError(_message(err))
        except BaseException:
            self._rollback(cur, started)
            raise
        finally:
            if cur is not None:
                try:
                    cur.close()
                except Exception:
                    pass

    def _rollback(self, cur, started):
        self._cache = None
        if (started and cur is not None and self._conn is not None
                and not self._conn.closed):
            try:
                cur.execute("ROLLBACK")
            except Exception:
                self._drop()

    def _save_changes(self, cur, before, after):
        plan = {}
        for table in WRITE_ORDER:
            pk = PKS[table]
            plan[table] = (pk,
                           {r[pk]: r for r in before[table]},
                           {r[pk]: r for r in after[table]})
        touched = set()

        for table in WRITE_ORDER:                              # new rows
            pk, old, new = plan[table]
            for key in sorted(k for k in new if k not in old):
                row = new[key]
                cols = list(row)
                cur.execute(
                    f"INSERT INTO {table} ({', '.join(cols)}) "
                    f"VALUES ({', '.join(['%s'] * len(cols))})",
                    [row[c] for c in cols])
                touched.add(table)

        for table in UPDATE_ORDER:                             # changed rows
            pk, old, new = plan[table]
            for key, row in new.items():
                if key in old and row != old[key]:
                    sets, values = [], []
                    for col, value in row.items():
                        if old[key].get(col) == value:
                            continue
                        if table == "system_settings" and col == "demo_clock_offset":
                            sets.append("demo_clock_offset = make_interval(secs => %s)")
                            values.append(float(value))
                        else:
                            sets.append(f"{col} = %s")
                            values.append(value)
                    if sets:
                        values.append(key)
                        cur.execute(f"UPDATE {table} SET {', '.join(sets)} "
                                    f"WHERE {pk} = %s", values)

        for table in reversed(WRITE_ORDER):                    # removed rows
            pk, old, new = plan[table]
            for key in old:
                if key not in new:
                    cur.execute(f"DELETE FROM {table} WHERE {pk} = %s", (key,))

        for table in touched:                  # keep the id counters in step
            pk = PKS[table]
            cur.execute(
                f"SELECT setval(pg_get_serial_sequence('{table}', '{pk}'), "
                f"(SELECT COALESCE(MAX({pk}), 1) FROM {table}))")

    # -- things that work differently on a real database -----------------------------------
    def _audit(self, data, action, table, record_id, old, new):
        pass                      # your triggers write audit_log

    def reset_all(self):
        raise StorageError("Resetting is only available for the JSON file.")


# ----------------------------------------------------------------------
# Test:  MCHMS_BACKEND=postgres python mchms_postgres.py
# ----------------------------------------------------------------------
if __name__ == "__main__":
    store = _ms.db
    if store.__class__.__name__ != "PostgresStore":
        print("Run it like this:   MCHMS_BACKEND=postgres python mchms_postgres.py")
    else:
        print("Connected to PostgreSQL")
        data = store._read()
        for name in ("facility", "provider_type", "user_account", "patient",
                     "child", "appointment", "vaccine", "vaccine_schedule",
                     "system_settings"):
            print(f"  {name:20s} {len(data[name])} rows")
        try:
            store.check_password("ADM-000001", "admin123", role="admin")
            print("Password check ADM-000001 / admin123: OK")
        except StorageError as err:
            print("Password check FAILED:", err)
        print("Data version:", store.data_version())