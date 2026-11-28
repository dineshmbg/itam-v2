"""The monitoring collector: a separate process (own container, own database role) so a stuck poll can never freeze the portal.

  python -m portal.app.mon_collector            run forever
  python -m portal.app.mon_collector --once     one cycle, for a health test

Phase 1 skeleton: it proves the plumbing - connects with its own role, keeps tomorrow's sample partitions ready, and sends a heartbeat the portal
shows. It reads nothing from any server or device yet; adapters arrive in later phases (mon_adapters.py lists them as "planned").
Settings come from the environment; the password from a Podman secret FILE (MON_PGPASSWORD_FILE) - never from the command line or the database.
"""
import argparse
import datetime as dt
import logging
import os
import random
import signal
import socket
import threading

import json

import psycopg
from psycopg.rows import dict_row

from . import config, db, mon, mon_hyperv, mon_reach, mon_scan, mon_snmp, mon_transport, mon_windows

log = logging.getLogger("itam.collector")
BEAT_S = int(os.environ.get("MON_HEARTBEAT_S", "30"))
ADAPTER_MODULES = {"windows": mon_windows, "hyperv": mon_hyperv, "snmp": mon_snmp, "icmp_tcp": mon_reach}
PARTITION_DAYS = 7           # how many days ahead the sample table is kept ready
MAX_BACKOFF_S = 120


def collector_id():
    return os.environ.get("MON_COLLECTOR_ID") or f"collector-{socket.gethostname()}"


def _password():
    f = os.environ.get("MON_PGPASSWORD_FILE")
    if f:
        with open(f, encoding="utf-8") as fh:
            return fh.read().strip()
    return os.environ.get("MON_PGPASSWORD") or db.password()


def connect():
    pg = {**config.PG, "user": os.environ.get("MON_PGUSER") or config.PG["user"]}
    return psycopg.connect(psycopg.conninfo.make_conninfo(**pg, password=_password(), connect_timeout=8,
                                                          options="-c statement_timeout=15000 -c application_name=itam-collector"), autocommit=True)


def heartbeat(con, started, error=None, version=None):
    """Always records that the collector is alive; records success only when this cycle's work succeeded, and keeps the last error visible."""
    ok = error is None
    con.execute(
        """INSERT INTO mon.collector (collector_id, name, version, host, started_at, last_heartbeat_at, last_success_at, last_error, last_error_at, interval_s)
           VALUES (%(id)s, %(id)s, %(v)s, %(host)s, %(st)s, now(), CASE WHEN %(ok)s THEN now() END, %(err)s, CASE WHEN %(ok)s THEN NULL ELSE now() END, %(iv)s)
           ON CONFLICT (collector_id) DO UPDATE SET version = EXCLUDED.version, host = EXCLUDED.host, started_at = EXCLUDED.started_at, interval_s = EXCLUDED.interval_s,
             last_heartbeat_at = now(),
             last_success_at = CASE WHEN %(ok)s THEN now() ELSE mon.collector.last_success_at END,
             last_error = CASE WHEN %(ok)s THEN mon.collector.last_error ELSE EXCLUDED.last_error END,
             last_error_at = CASE WHEN %(ok)s THEN mon.collector.last_error_at ELSE now() END""",
        {"id": collector_id(), "v": version or os.environ.get("ITAM_VERSION") or "dev", "host": socket.gethostname(), "st": started, "ok": ok,
         "err": None if ok else str(error)[:300], "iv": BEAT_S})


def due_targets(con):
    """Enabled targets (Windows, Hyper-V, SNMP) whose turn has come. A failing target waits longer each time (interval x 2^failures, at most an hour) so one dead host never eats the cycle."""
    with con.cursor(row_factory=dict_row) as cur:
        cur.execute("""SELECT t.target_id, t.asset_id, t.adapter, t.interval_s, t.options, t.state, t.safeguards, t.credential_ref, a.hostname, a.is_demo FROM mon.target t JOIN mon.asset a USING (asset_id)
                       WHERE t.enabled AND t.adapter = ANY(%s)
                         AND (t.last_poll_at IS NULL OR now() >= t.last_poll_at + make_interval(secs => LEAST(3600, t.interval_s * power(2, LEAST(t.consecutive_failures, 6)))))
                       ORDER BY t.last_poll_at NULLS FIRST LIMIT 200""", (list(ADAPTER_MODULES),))
        return cur.fetchall()


def poll_target(con, t, now=None):
    """Read one host and store what it said, in ONE transaction: all of it or none of it. Returns True on success; a failure is recorded on the target, never raised."""
    now = (now or dt.datetime.now(dt.timezone.utc)).replace(microsecond=0)
    transport = mon_transport.for_target(t)
    try:
        mod = ADAPTER_MODULES[t["adapter"]]
        if t["adapter"] == "snmp":
            missing = mon_snmp.missing_safeguards(t.get("safeguards"))
            if missing:      # the database refuses to enable such a target; checked again so that NOTHING is sent if one somehow is
                raise PermissionError("SNMP safeguards not confirmed: " + ", ".join(missing))
        doc = transport.run(t, mod.script_for(t["options"]), now)
        if hasattr(mod, "process"):
            facts, samples, evidence, new_state = mod.process(doc, now, t.get("state"), t["interval_s"])
        else:
            (facts, samples), evidence, new_state = mod.parse(doc, now), [], None
        with con.transaction():
            for metric, instance, value, unit, quality in samples:
                con.execute("""INSERT INTO mon.sample (asset_id, metric, ts, value, unit, quality, source, interval_s) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                               ON CONFLICT DO NOTHING""", (t["asset_id"], mon.metric_key(metric, instance), now, value, unit, quality, transport.source, t["interval_s"]))
            for k, v in facts.items():
                con.execute("""INSERT INTO mon.asset_fact (asset_id, key, value, source, observed_at) VALUES (%s,%s,%s,%s,%s)
                               ON CONFLICT (asset_id, key, source) DO UPDATE SET value = EXCLUDED.value, observed_at = EXCLUDED.observed_at""", (t["asset_id"], k, v, transport.source, now))
            for e in evidence:
                con.execute("""INSERT INTO mon.evidence (asset_id, kind, key, local_if, remote, detail, source, first_seen, last_seen) VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s)
                               ON CONFLICT (asset_id, kind, key) DO UPDATE SET local_if = EXCLUDED.local_if, remote = EXCLUDED.remote, detail = EXCLUDED.detail,
                                 source = EXCLUDED.source, last_seen = EXCLUDED.last_seen""",
                            (t["asset_id"], e["kind"], e["key"], e["local_if"], e["remote"], json.dumps(e["detail"]), transport.source, now, now))
            con.execute("UPDATE mon.target SET last_poll_at = %s, last_ok_at = %s, last_error = NULL, consecutive_failures = 0, state = COALESCE(%s::jsonb, state) WHERE target_id = %s",
                        (now, now, None if new_state is None else json.dumps(new_state), t["target_id"]))
        return True
    except Exception as e:  # noqa: BLE001 - one bad host must never stop the others
        msg = f"{type(e).__name__}: {e}"
        con.execute("UPDATE mon.target SET last_poll_at = %s, last_error = %s, consecutive_failures = consecutive_failures + 1 WHERE target_id = %s",
                    (now, (mon_snmp.scrub(msg) if t["adapter"] == "snmp" else msg)[:300], t["target_id"]))
        log.warning("poll of %s failed: %s", t["hostname"], type(e).__name__)
        return False


def cycle(con, started):
    """One pass: keep partitions ready, then poll every target whose turn has come. A target that fails is recorded on the target; only infrastructure trouble marks the collector itself as failing."""
    error = None
    try:
        mon.ensure_sample_partitions(con, dt.datetime.now(dt.timezone.utc).date(), PARTITION_DAYS)
        for t in due_targets(con):
            poll_target(con, t)
        con.execute("SELECT mon.apply_retention()")      # does nothing unless an administrator switched retention on (the policy lives in the database)
        mon_scan.work(con, collector=collector_id())      # advances a running scan, if any (allowlist and active-probe permission re-checked inside)
    except Exception as e:  # noqa: BLE001 - a failed cycle is reported in the heartbeat, never fatal
        error = e
        log.exception("collector cycle failed")
    heartbeat(con, started, error)
    return error is None


def run(once=False, stop=None):
    stop = stop or threading.Event()
    started = dt.datetime.now(dt.timezone.utc)
    failures = 0
    while not stop.is_set():
        try:
            with connect() as con:
                failures = 0
                while not stop.is_set():
                    cycle(con, started)
                    if once or stop.wait(BEAT_S):
                        return
        except Exception as e:  # noqa: BLE001 - database unreachable: back off with jitter, bounded
            failures += 1
            wait = min(MAX_BACKOFF_S, 2 ** min(failures, 7)) * random.uniform(0.7, 1.3)
            log.error("collector cannot reach the database (%s); retry in %.0fs", type(e).__name__, wait)
            if once or stop.wait(wait):
                return


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    ev = threading.Event()
    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, lambda *_: ev.set())
    run(once=a.once, stop=ev)
