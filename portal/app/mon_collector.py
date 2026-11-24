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

import psycopg

from . import config, db, mon

log = logging.getLogger("itam.collector")
BEAT_S = int(os.environ.get("MON_HEARTBEAT_S", "30"))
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


def cycle(con, started):
    """One pass. Today: keep partitions ready. Later phases: run due targets through their adapters, each with its own time budget."""
    error = None
    try:
        mon.ensure_sample_partitions(con, dt.datetime.now(dt.timezone.utc).date(), PARTITION_DAYS)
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
