"""Monitoring alerts: rules, a state machine with for-duration and hysteresis, de-duplication, maintenance windows, flap suppression, acknowledge /
assign / note / resolve, and a notification outbox (portal always, e-mail only once e-mail is set up AND a test message has succeeded).

Evaluation and sending run in the portal's own scheduler (it holds the SMTP secret; the collector never does). Nothing here changes any monitored system.
Honesty rules: a sample that is missing, refused, unsupported or stale never breaches OR clears a rule (silence is the job of the no-data rule); demo alerts
are never e-mailed; every state change is an append-only event; an e-mail that could not be sent is recorded with the reason, never hidden.
"""
import datetime as dt
import json
import math
import re

from psycopg.rows import dict_row

import time

from . import auth, db, mailer, mon, mon_adapters

CONDITIONS = ("gt", "lt", "eq", "no_data")
SEVERITIES = ("warning", "critical")
STALE_AFTER_BEATS = 3
REOPEN_WINDOW_S = 600          # a cleared alert that breaches again within this time is REOPENED, not a new alert
FLAP_LIMIT, FLAP_WINDOW_S = 3, 3600          # this many firings in an hour = flapping: still shown, no more e-mail
MAX_ATTEMPTS = 5
SETTINGS_KEY = "mon_alert_email"
DEFAULT_EMAIL = {"enabled": False, "to": [], "verified_at": None, "digest_minutes": 60, "last_digest_at": None}
METRICS = sorted({m for _, m, *_ in mon_adapters.CAPABILITIES})
EMAIL_RE = re.compile(r"^[^@\s,;<>]{1,64}@[^@\s,;<>]{1,255}$")

DDL = [
    f"""CREATE TABLE IF NOT EXISTS mon.alert_rule (
          rule_id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL UNIQUE, metric TEXT NOT NULL DEFAULT '',
          condition TEXT NOT NULL CHECK (condition IN ({", ".join(f"'{c}'" for c in CONDITIONS)})), threshold DOUBLE PRECISION, clear_threshold DOUBLE PRECISION,
          for_s INTEGER NOT NULL DEFAULT 0 CHECK (for_s >= 0), severity TEXT NOT NULL CHECK (severity IN ('warning','critical')),
          enabled BOOLEAN NOT NULL DEFAULT FALSE, email BOOLEAN NOT NULL DEFAULT FALSE, runbook TEXT, description TEXT,
          created_by TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          CHECK (condition = 'no_data' OR threshold IS NOT NULL))""",
    """CREATE TABLE IF NOT EXISTS mon.alert (
          alert_id BIGSERIAL PRIMARY KEY, rule_id BIGINT NOT NULL REFERENCES mon.alert_rule (rule_id), asset_id BIGINT NOT NULL REFERENCES mon.asset (asset_id),
          metric_key TEXT NOT NULL DEFAULT '', state TEXT NOT NULL CHECK (state IN ('pending','firing','acknowledged','resolved')), severity TEXT NOT NULL,
          opened_at TIMESTAMPTZ NOT NULL, pending_since TIMESTAMPTZ, firing_at TIMESTAMPTZ, acked_by TEXT, acked_at TIMESTAMPTZ, resolved_at TIMESTAMPTZ,
          assigned_to TEXT, last_value DOUBLE PRECISION, last_eval_at TIMESTAMPTZ, message TEXT NOT NULL, reopen_count INTEGER NOT NULL DEFAULT 0)""",
    # at most ONE open alert per rule + asset + series: that is the de-duplication
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_mon_alert_open ON mon.alert (rule_id, asset_id, metric_key) WHERE state <> 'resolved'",
    "CREATE INDEX IF NOT EXISTS ix_mon_alert_state ON mon.alert (state, opened_at DESC)",
    """CREATE TABLE IF NOT EXISTS mon.alert_event (
          event_id BIGSERIAL PRIMARY KEY, alert_id BIGINT NOT NULL REFERENCES mon.alert (alert_id), ts TIMESTAMPTZ NOT NULL DEFAULT now(),
          kind TEXT NOT NULL, actor TEXT NOT NULL, detail JSONB)""",
    "CREATE INDEX IF NOT EXISTS ix_mon_alert_event ON mon.alert_event (alert_id, event_id)",
    """CREATE OR REPLACE FUNCTION mon.alert_event_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
       BEGIN RAISE EXCEPTION 'mon.alert_event is append-only'; END $$""",
    "DROP TRIGGER IF EXISTS mon_alert_event_no_change ON mon.alert_event",
    "CREATE TRIGGER mon_alert_event_no_change BEFORE UPDATE OR DELETE ON mon.alert_event FOR EACH ROW EXECUTE FUNCTION mon.alert_event_append_only()",
    """CREATE TABLE IF NOT EXISTS mon.maintenance_window (
          window_id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL, asset_id BIGINT REFERENCES mon.asset (asset_id), starts_at TIMESTAMPTZ NOT NULL,
          ends_at TIMESTAMPTZ NOT NULL, reason TEXT, created_by TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), CHECK (ends_at > starts_at))""",
    """CREATE TABLE IF NOT EXISTS mon.notification (
          notif_id BIGSERIAL PRIMARY KEY, alert_id BIGINT NOT NULL REFERENCES mon.alert (alert_id), channel TEXT NOT NULL CHECK (channel IN ('portal','email')),
          kind TEXT NOT NULL, severity TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          status TEXT NOT NULL CHECK (status IN ('pending','sent','failed','skipped')), attempts INTEGER NOT NULL DEFAULT 0, next_attempt_at TIMESTAMPTZ,
          sent_at TIMESTAMPTZ, detail TEXT, subject TEXT, body TEXT)""",
    "CREATE INDEX IF NOT EXISTS ix_mon_notification_pending ON mon.notification (status, channel) WHERE status = 'pending'",
]

STARTER_RULES = [   # all installed DISABLED: an administrator reviews and switches each on
    dict(name="Host sends no data", metric="", condition="no_data", for_s=300, severity="critical", email=True,
         description="A monitored host has not answered successfully for 5 minutes. This is about missing data, not about the host being down: check the host, the network and the collector."),
    dict(name="Disk space low", metric="disk_free", condition="lt", threshold=10 * 1024 ** 3, clear_threshold=12 * 1024 ** 3, for_s=900, severity="warning", email=True,
         description="A volume has under 10 GB free for 15 minutes (clears above 12 GB)."),
    dict(name="CPU high for a long time", metric="cpu_utilisation", condition="gt", threshold=90, clear_threshold=80, for_s=900, severity="warning",
         description="CPU above 90% for 15 minutes (clears below 80%)."),
    dict(name="Clock far from the collector's", metric="time_offset", condition="gt", threshold=60000, clear_threshold=30000, for_s=600, severity="warning",
         description="The host's clock differs from the collector's by over a minute (includes network delay). Wrong time makes logs and certificates unreliable."),
    dict(name="VM checkpoint older than 30 days", metric="checkpoint_age", condition="gt", threshold=30, clear_threshold=29, for_s=0, severity="warning",
         description="An old checkpoint slows the VM and can fill the disk."),
    dict(name="Switch port down (switched on)", metric="interface_state", condition="lt", threshold=1, clear_threshold=1, for_s=120, severity="warning", email=True,
         description="A port that is switched on has had no link for 2 minutes. Ports an administrator switched off are never counted."),
    dict(name="Switch port errors", metric="interface_errors", condition="gt", threshold=10, clear_threshold=2, for_s=600, severity="warning",
         description="More than 10 errors a second for 10 minutes: usually a bad cable, a duplex mismatch or a failing transceiver."),
    dict(name="VM replication unhealthy", metric="replication_health", condition="lt", threshold=1, clear_threshold=1, for_s=600, severity="warning", email=True,
         description="A replicated VM reports a replication health other than Normal for 10 minutes."),
]


def _rows(con, sql, params=None):
    with con.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def _utc():
    return dt.datetime.now(dt.timezone.utc)


# ---------------------------------------------------------------- the pure rules
def breach_clear(condition, value, threshold, clear_threshold):
    """-> (breaching, clearing). Between the two thresholds neither is true: that gap is the hysteresis."""
    ct = threshold if clear_threshold is None else clear_threshold
    if condition == "gt":
        return value > threshold, value <= ct
    if condition == "lt":
        return value < threshold, value >= ct
    if condition == "eq":
        return value == threshold, value != threshold
    raise ValueError(condition)


def decide(state, breaching, clearing, pending_since, now, for_s):
    """Next state of one alert. `state` None = no open alert."""
    if state is None:
        return ("firing" if for_s == 0 else "pending") if breaching else None
    if state == "pending":
        if breaching:
            return "firing" if (now - pending_since).total_seconds() >= for_s else "pending"
        return "resolved" if clearing else "pending"
    return "resolved" if clearing else state            # firing / acknowledged


# ---------------------------------------------------------------- rules
def _num(v, what):
    if v in (None, ""):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise auth.AuthError(f"{what} must be a number.", 400) from None
    if not math.isfinite(f):
        raise auth.AuthError(f"{what} must be a number.", 400)
    return f


def save_rule(f, by):
    name = str(f.get("name") or "").strip()
    cond, sev = f.get("condition"), f.get("severity")
    if not 3 <= len(name) <= 80:
        raise auth.AuthError("Give the rule a name of 3 to 80 characters.", 400)
    if cond not in CONDITIONS or sev not in SEVERITIES:
        raise auth.AuthError("Choose a valid condition and severity.", 400)
    metric = "" if cond == "no_data" else str(f.get("metric") or "")
    if cond != "no_data" and metric not in METRICS:
        raise auth.AuthError("Choose a measurement the portal knows.", 400)
    thr, clr = _num(f.get("threshold"), "Threshold"), _num(f.get("clear_threshold"), "Clear threshold")
    if cond != "no_data" and thr is None:
        raise auth.AuthError("A threshold is needed.", 400)
    if clr is not None and ((cond == "gt" and clr > thr) or (cond == "lt" and clr < thr)):
        raise auth.AuthError("The clear threshold must be on the healthy side of the threshold.", 400)
    for_s = int(_num(f.get("for_s"), "Duration") or 0)
    if not 0 <= for_s <= 7 * 86400:
        raise auth.AuthError("The duration must be between 0 and 7 days.", 400)
    runbook = str(f.get("runbook") or "").strip()
    if runbook and not re.match(r"^https?://\S{1,280}$", runbook):
        raise auth.AuthError("The runbook link must start with http:// or https://.", 400)
    vals = (name, metric, cond, thr, clr, for_s, sev, bool(f.get("enabled")), bool(f.get("email")), runbook or None, str(f.get("description") or "")[:500] or None)
    with db.write() as con:
        if f.get("rule_id"):
            if not con.execute("SELECT 1 FROM mon.alert_rule WHERE rule_id = %s", (int(f["rule_id"]),)).fetchone():
                raise auth.AuthError("No such rule.", 404)
            con.execute("""UPDATE mon.alert_rule SET name=%s, metric=%s, condition=%s, threshold=%s, clear_threshold=%s, for_s=%s, severity=%s, enabled=%s, email=%s,
                           runbook=%s, description=%s, updated_at=now() WHERE rule_id=%s""", (*vals, int(f["rule_id"])))
            return int(f["rule_id"])
        return con.execute("""INSERT INTO mon.alert_rule (name, metric, condition, threshold, clear_threshold, for_s, severity, enabled, email, runbook, description, created_by)
                              VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING rule_id""", (*vals, by)).fetchone()[0]


def install_starter_pack(by):
    n = 0
    with db.write() as con:
        for r in STARTER_RULES:
            n += con.execute("""INSERT INTO mon.alert_rule (name, metric, condition, threshold, clear_threshold, for_s, severity, enabled, email, description, created_by)
                                VALUES (%s,%s,%s,%s,%s,%s,%s,FALSE,%s,%s,%s) ON CONFLICT (name) DO NOTHING""",
                             (r["name"], r["metric"], r["condition"], r.get("threshold"), r.get("clear_threshold"), r["for_s"], r["severity"], r.get("email", False), r["description"], by)).rowcount
    return n


def rules():
    return db.query("SELECT * FROM mon.alert_rule ORDER BY name")


# ---------------------------------------------------------------- evaluation
def _event(con, alert_id, kind, actor, detail, now):
    con.execute("INSERT INTO mon.alert_event (alert_id, ts, kind, actor, detail) VALUES (%s,%s,%s,%s,%s::jsonb)", (alert_id, now, kind, actor, json.dumps(detail or {}, default=str)))


def in_maintenance(con, asset_id, now):
    return bool(con.execute("SELECT 1 FROM mon.maintenance_window WHERE starts_at <= %s AND ends_at > %s AND (asset_id IS NULL OR asset_id = %s) LIMIT 1", (now, now, asset_id)).fetchone())


def _fired(con, alert, rule, asset, now, kind="firing"):
    """An alert has just started firing: record it, always tell the portal, and queue an e-mail unless there is a stated reason not to."""
    con.execute("UPDATE mon.alert SET firing_at = %s WHERE alert_id = %s", (now, alert["alert_id"]))
    _event(con, alert["alert_id"], kind, "system", {"value": alert["last_value"]}, now)
    flaps = con.execute("SELECT COUNT(*) FROM mon.alert_event WHERE alert_id = %s AND kind IN ('firing','reopened') AND ts > %s", (alert["alert_id"], now - dt.timedelta(seconds=FLAP_WINDOW_S))).fetchone()[0]
    reason = None
    if asset["is_demo"]:
        reason = "Demo data is never e-mailed."
    elif in_maintenance(con, asset["asset_id"], now):
        reason = "Asset is in a maintenance window."
        _event(con, alert["alert_id"], "suppressed_maintenance", "system", {}, now)
    elif flaps > FLAP_LIMIT:
        reason = f"Flapping: fired {flaps} times in the last hour."
        _event(con, alert["alert_id"], "suppressed_flapping", "system", {"firings": flaps}, now)
    subject = f"[{rule['severity'].upper()}] {alert['message']}"[:200]
    body = f"{alert['message']}\nRule: {rule['name']}\nSeverity: {rule['severity']}\nOpened: {now:%Y-%m-%d %H:%M} UTC\n" + (f"What to do: {rule['runbook']}\n" if rule["runbook"] else "") + "\nThis is a monitoring alert from the ITAM Portal."
    con.execute("INSERT INTO mon.notification (alert_id, channel, kind, severity, status, sent_at, detail, subject, body) VALUES (%s,'portal',%s,%s,'sent',%s,%s,%s,%s)",
                (alert["alert_id"], kind, rule["severity"], now, "Shown on the Alerts page" + (f" ({reason})" if reason else ""), subject, body))
    if rule["email"]:
        con.execute("""INSERT INTO mon.notification (alert_id, channel, kind, severity, status, next_attempt_at, detail, subject, body)
                       VALUES (%s,'email',%s,%s,%s,%s,%s,%s,%s)""", (alert["alert_id"], kind, rule["severity"], "skipped" if reason else "pending", now, reason, subject, body))


def _apply(con, rule, asset, key, breaching, clearing, value, message, now, for_s):
    cur = _rows(con, "SELECT * FROM mon.alert WHERE rule_id = %s AND asset_id = %s AND metric_key = %s AND state <> 'resolved' FOR UPDATE", (rule["rule_id"], asset["asset_id"], key))
    cur = cur[0] if cur else None
    new = decide(cur["state"] if cur else None, breaching, clearing, cur["pending_since"] if cur else None, now, for_s)
    if cur is None:
        if new is None:
            return
        rec = _rows(con, "SELECT * FROM mon.alert WHERE rule_id=%s AND asset_id=%s AND metric_key=%s AND state='resolved' AND resolved_at > %s ORDER BY resolved_at DESC LIMIT 1",
                    (rule["rule_id"], asset["asset_id"], key, now - dt.timedelta(seconds=REOPEN_WINDOW_S)))
        if rec:
            con.execute("""UPDATE mon.alert SET state=%s, pending_since=%s, resolved_at=NULL, acked_by=NULL, acked_at=NULL, reopen_count=reopen_count+1, last_value=%s, last_eval_at=%s, message=%s
                           WHERE alert_id=%s""", (new, now, value, now, message, rec[0]["alert_id"]))
            a = _rows(con, "SELECT * FROM mon.alert WHERE alert_id = %s", (rec[0]["alert_id"],))[0]
            if new == "firing":
                _fired(con, a, rule, asset, now, "reopened")       # records the 'reopened' event itself
            else:
                _event(con, a["alert_id"], "reopened", "system", {"value": value}, now)
            return
        aid = con.execute("""INSERT INTO mon.alert (rule_id, asset_id, metric_key, state, severity, opened_at, pending_since, last_value, last_eval_at, message)
                             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING alert_id""", (rule["rule_id"], asset["asset_id"], key, new, rule["severity"], now, now, value, now, message)).fetchone()[0]
        a = _rows(con, "SELECT * FROM mon.alert WHERE alert_id = %s", (aid,))[0]
        _event(con, aid, "opened", "system", {"value": value, "state": new}, now)
        if new == "firing":
            _fired(con, a, rule, asset, now)
        return
    con.execute("UPDATE mon.alert SET last_value=%s, last_eval_at=%s, message=%s WHERE alert_id=%s", (value, now, message, cur["alert_id"]))
    if new == cur["state"]:
        return
    if new == "firing":
        a = {**cur, "last_value": value, "message": message}
        con.execute("UPDATE mon.alert SET state='firing' WHERE alert_id=%s", (cur["alert_id"],))
        _fired(con, a, rule, asset, now)
    elif new == "resolved":
        con.execute("UPDATE mon.alert SET state='resolved', resolved_at=%s WHERE alert_id=%s", (now, cur["alert_id"]))
        _event(con, cur["alert_id"], "resolved" if cur["state"] != "pending" else "cleared_before_firing", "system", {"value": value}, now)


def _eval_values(con, rule, now):
    n = 0
    for c in _rows(con, """SELECT DISTINCT ON (s.asset_id, s.metric) s.asset_id, s.metric, s.ts, s.value, s.unit, s.quality, s.interval_s, a.hostname, a.is_demo
                           FROM mon.sample s JOIN mon.asset a USING (asset_id)
                           WHERE split_part(s.metric, '@', 1) = %s AND s.ts > %s ORDER BY s.asset_id, s.metric, s.ts DESC""", (rule["metric"], now - dt.timedelta(days=1))):
        if c["quality"] != "ok" or c["value"] is None or (now - c["ts"]).total_seconds() > STALE_AFTER_BEATS * c["interval_s"]:
            continue          # missing, refused, unsupported or stale: neither breaches nor clears
        b, cl = breach_clear(rule["condition"], c["value"], rule["threshold"], rule["clear_threshold"])
        what = c["metric"].replace("@", " ")
        msg = f"{c['hostname']}: {what} is {c['value']:g} {c['unit']} (limit {rule['threshold']:g})"
        _apply(con, rule, {"asset_id": c["asset_id"], "is_demo": c["is_demo"]}, c["metric"], b, cl, c["value"], msg, now, rule["for_s"])
        n += 1
    return n


def _eval_no_data(con, rule, now):
    n = 0
    for t in _rows(con, "SELECT t.adapter, t.last_ok_at, t.last_poll_at, a.asset_id, a.hostname, a.is_demo FROM mon.target t JOIN mon.asset a USING (asset_id) WHERE t.enabled AND t.last_poll_at IS NOT NULL"):
        age = None if t["last_ok_at"] is None else (now - t["last_ok_at"]).total_seconds()
        b = age is None or age > rule["for_s"]
        last = "never" if t["last_ok_at"] is None else f"{t['last_ok_at']:%Y-%m-%d %H:%M} UTC"
        msg = f"{t['hostname']}: no data from {t['adapter']} for over {rule['for_s'] // 60} min (last success: {last})"
        _apply(con, rule, {"asset_id": t["asset_id"], "is_demo": t["is_demo"]}, t["adapter"], b, not b, age, msg, now, 0)
        n += 1
    return n


def evaluate(now=None):
    now = now or _utc()
    n = 0
    with db.write() as con:
        for rule in _rows(con, "SELECT * FROM mon.alert_rule WHERE enabled ORDER BY rule_id"):
            n += _eval_no_data(con, rule, now) if rule["condition"] == "no_data" else _eval_values(con, rule, now)
    return n


# ---------------------------------------------------------------- people acting on alerts
def _get(con, alert_id):
    a = _rows(con, "SELECT * FROM mon.alert WHERE alert_id = %s FOR UPDATE", (int(alert_id),))
    if not a:
        raise auth.AuthError("No such alert.", 404)
    return a[0]


def acknowledge(alert_id, user, note=None, now=None):
    now = now or _utc()
    with db.write() as con:
        a = _get(con, alert_id)
        if a["state"] != "firing":
            raise auth.AuthError("Only an alert that is firing can be acknowledged.", 409)
        con.execute("UPDATE mon.alert SET state='acknowledged', acked_by=%s, acked_at=%s WHERE alert_id=%s", (user, now, a["alert_id"]))
        _event(con, a["alert_id"], "acknowledged", user, {"note": (note or "")[:500]}, now)


def assign(alert_id, user, assignee, now=None):
    now = now or _utc()
    if not db.one("SELECT 1 FROM portal_user WHERE username = %s AND active", [str(assignee or "").upper()]):
        raise auth.AuthError("Choose an active user.", 400)
    with db.write() as con:
        a = _get(con, alert_id)
        con.execute("UPDATE mon.alert SET assigned_to=%s WHERE alert_id=%s", (str(assignee).upper(), a["alert_id"]))
        _event(con, a["alert_id"], "assigned", user, {"to": str(assignee).upper(), "was": a["assigned_to"]}, now)


def add_note(alert_id, user, text, now=None):
    text = str(text or "").strip()
    if not 1 <= len(text) <= 500:
        raise auth.AuthError("A note must be 1 to 500 characters.", 400)
    with db.write() as con:
        a = _get(con, alert_id)
        _event(con, a["alert_id"], "note", user, {"text": text}, now or _utc())


def resolve(alert_id, user, note=None, now=None):
    """Close an alert by hand. If the condition is still true the next evaluation REOPENS it (within the reopen window) - a person cannot make a real problem go away."""
    now = now or _utc()
    with db.write() as con:
        a = _get(con, alert_id)
        if a["state"] == "resolved":
            raise auth.AuthError("This alert is already resolved.", 409)
        con.execute("UPDATE mon.alert SET state='resolved', resolved_at=%s WHERE alert_id=%s", (now, a["alert_id"]))
        _event(con, a["alert_id"], "resolved_manually", user, {"note": (note or "")[:500]}, now)


# ---------------------------------------------------------------- maintenance windows
def add_window(name, asset_id, starts_at, ends_at, reason, by):
    name = str(name or "").strip()
    if not 3 <= len(name) <= 80 or ends_at <= starts_at:
        raise auth.AuthError("Give the window a name and an end after its start.", 400)
    if asset_id is not None and not db.one("SELECT 1 FROM mon.asset WHERE asset_id = %s", [int(asset_id)]):
        raise auth.AuthError("No such asset.", 404)
    with db.write() as con:
        return con.execute("INSERT INTO mon.maintenance_window (name, asset_id, starts_at, ends_at, reason, created_by) VALUES (%s,%s,%s,%s,%s,%s) RETURNING window_id",
                           (name, asset_id, starts_at, ends_at, str(reason or "")[:300] or None, by)).fetchone()[0]


def end_window(window_id, now=None):
    """Ending a window early sets its end to now (the record stays)."""
    now = now or _utc()
    with db.write() as con:
        r = con.execute("UPDATE mon.maintenance_window SET ends_at = %s WHERE window_id = %s AND ends_at > %s AND starts_at < %s", (now, int(window_id), now, now)).rowcount
    if not r:
        raise auth.AuthError("That window is not running.", 409)


def windows():
    return db.query("""SELECT w.*, a.hostname FROM mon.maintenance_window w LEFT JOIN mon.asset a USING (asset_id) ORDER BY w.ends_at DESC LIMIT 100""")


# ---------------------------------------------------------------- e-mail: settings, test, outbox
def email_settings():
    r = db.one("SELECT value FROM portal_setting WHERE key = %s", [SETTINGS_KEY])
    cfg = {**DEFAULT_EMAIL, **(r["value"] if r else {})}
    smtp = mailer.get_smtp()
    cfg["smtp_enabled"] = bool(smtp["enabled"])
    cfg["ready"] = bool(cfg["enabled"] and cfg["to"] and cfg["verified_at"] and smtp["enabled"])
    cfg["needs"] = [t for ok, t in ((smtp["enabled"], "Switch e-mail on and set the mail server (Administration > E-mail)."), (bool(cfg["to"]), "Add at least one recipient."),
                                    (bool(cfg["verified_at"]), "Send a test message and have it succeed."), (cfg["enabled"], "Switch alert e-mail on.")) if not ok]
    return cfg


def _store(cfg, by):
    keep = {k: cfg[k] for k in DEFAULT_EMAIL}
    with db.write() as con:
        con.execute("INSERT INTO portal_setting (key, value, updated_by) VALUES (%s,%s::jsonb,%s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now(), updated_by = EXCLUDED.updated_by",
                    (SETTINGS_KEY, json.dumps(keep, default=str), by))


def save_email_settings(enabled, to, digest_minutes, by):
    to = [str(a).strip() for a in (to or []) if str(a).strip()]
    if len(to) > 20 or not all(EMAIL_RE.fullmatch(a) for a in to):
        raise auth.AuthError("Enter valid e-mail addresses (at most 20).", 400)
    cur = email_settings()
    verified = cur["verified_at"] if sorted(to) == sorted(cur["to"]) else None      # new recipients must be tested again
    _store({**cur, "enabled": bool(enabled), "to": to, "verified_at": verified, "digest_minutes": max(5, min(1440, int(digest_minutes or 60)))}, by)
    return email_settings()


def send_test(by, now=None):
    cur = email_settings()
    if not cur["to"]:
        raise auth.AuthError("Add a recipient first.", 400)
    try:
        mailer.send(cur["to"], "ITAM Portal monitoring: test message", "This is a test of monitoring alert e-mail. If you can read it, alerts can reach you.")
    except mailer.MailError as e:
        raise auth.AuthError(str(e), 502) from None
    _store({**cur, "verified_at": (now or _utc()).isoformat()}, by)
    return email_settings()


def _mark(con, ids, status, detail, now):
    con.execute("UPDATE mon.notification SET status=%s, detail=%s, sent_at=CASE WHEN %s = 'sent' THEN %s END WHERE notif_id = ANY(%s)", (status, detail, status, now, ids))


def _failed(con, rows, err, now):
    for r in rows:
        n = r["attempts"] + 1
        if n >= MAX_ATTEMPTS:
            con.execute("UPDATE mon.notification SET status='failed', attempts=%s, detail=%s WHERE notif_id=%s", (n, f"Gave up after {n} attempts: {err}"[:300], r["notif_id"]))
        else:
            con.execute("UPDATE mon.notification SET attempts=%s, detail=%s, next_attempt_at=%s WHERE notif_id=%s",
                        (n, f"Attempt {n} failed: {err}"[:300], now + dt.timedelta(seconds=min(3600, 60 * 2 ** n)), r["notif_id"]))


def dispatch(now=None):
    """Send queued e-mail. Critical alerts go one by one; warnings go together in a digest at most every `digest_minutes`. Returns counts."""
    now = now or _utc()
    cfg = email_settings()
    out = {"sent": 0, "failed": 0, "skipped": 0}
    with db.write() as con:
        todo = _rows(con, "SELECT * FROM mon.notification WHERE channel='email' AND status='pending' AND (next_attempt_at IS NULL OR next_attempt_at <= %s) ORDER BY notif_id LIMIT 100", (now,))
        if not todo:
            return out
        if not cfg["ready"]:
            _mark(con, [r["notif_id"] for r in todo], "skipped", "E-mail alerts are not set up yet: " + " ".join(cfg["needs"]), now)
            out["skipped"] = len(todo)
            return out
        for r in [x for x in todo if x["severity"] == "critical"]:
            try:
                mailer.send(cfg["to"], r["subject"], r["body"])
                _mark(con, [r["notif_id"]], "sent", "Sent to " + ", ".join(cfg["to"]), now)
                out["sent"] += 1
            except mailer.MailError as e:
                _failed(con, [r], e, now)
                out["failed"] += 1
        warn = [x for x in todo if x["severity"] != "critical"]
        last = cfg["last_digest_at"] and dt.datetime.fromisoformat(cfg["last_digest_at"])
        if warn and (last is None or (now - last).total_seconds() >= cfg["digest_minutes"] * 60):
            try:
                mailer.send(cfg["to"], f"ITAM Portal monitoring: {len(warn)} warning(s)", "\n\n".join(r["subject"] + "\n" + r["body"] for r in warn))
                _mark(con, [r["notif_id"] for r in warn], "sent", "Sent in a digest to " + ", ".join(cfg["to"]), now)
                out["sent"] += len(warn)
                _store({**cfg, "last_digest_at": now.isoformat()}, "system")
            except mailer.MailError as e:
                _failed(con, warn, e, now)
                out["failed"] += len(warn)
    return out


def tick():
    """The scheduler's one call: evaluate every enabled rule, then send what is queued. Records that it ran (and whether it worked) so a silent engine is noticed."""
    t0, n, err = time.monotonic(), 0, None
    try:
        n = evaluate()
        dispatch()
    except Exception as e:  # noqa: BLE001 - recorded, then re-raised so the scheduler logs it as before
        err = f"{type(e).__name__}: {e}"[:300]
        raise
    finally:
        mon.record_engine(err is None, n, err, (time.monotonic() - t0) * 1000)


# ---------------------------------------------------------------- reading
def alerts(state="open", limit=100, offset=0):
    from . import mon
    demo = mon.mode() == "demo"
    limit, offset = max(1, min(int(limit), 200)), max(0, int(offset))
    where = "al.state <> 'resolved'" if state == "open" else "TRUE"
    rows = db.query(f"""SELECT al.*, r.name AS rule_name, r.runbook, a.hostname FROM mon.alert al JOIN mon.alert_rule r USING (rule_id) JOIN mon.asset a USING (asset_id)
                        WHERE {where} AND a.is_demo = %s ORDER BY (al.state = 'firing') DESC, al.severity = 'critical' DESC, al.opened_at DESC LIMIT %s OFFSET %s""", [demo, limit, offset])
    return {"mode": "demo" if demo else "live", "rows": rows, "limit": limit, "offset": offset}


def alert_detail(alert_id):
    from . import mon
    demo = mon.mode() == "demo"
    a = db.one("""SELECT al.*, r.name AS rule_name, r.runbook, r.description, a.hostname FROM mon.alert al JOIN mon.alert_rule r USING (rule_id) JOIN mon.asset a USING (asset_id)
                  WHERE al.alert_id = %s AND a.is_demo = %s""", [int(alert_id), demo])
    if not a:
        raise auth.AuthError("No such alert in this mode.", 404)
    return {"alert": a, "events": db.query("SELECT ts, kind, actor, detail FROM mon.alert_event WHERE alert_id = %s ORDER BY event_id", [a["alert_id"]]),
            "notifications": db.query("SELECT channel, kind, severity, status, attempts, detail, created_at, sent_at FROM mon.notification WHERE alert_id = %s ORDER BY notif_id", [a["alert_id"]])}
