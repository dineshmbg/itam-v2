"""Synthetic-scale check for monitoring: how fast are the heavy paths with a few hundred assets and a week of measurements?

Everything happens inside ONE transaction that is ROLLED BACK at the end - nothing is committed, the real data is never changed. The synthetic rows go into daily
partitions dated in 2030, which are created inside the transaction too, so nothing is left behind (no bloat, no leftover tables).

  python portal/db/mon_scale_test.py                 # 200 assets, 10 series each, 8 days at one measurement every 10 minutes (about 2.3 million rows)
  python portal/db/mon_scale_test.py --assets 400

It prints timings only; it makes no pass/fail claim about hardware it has not seen. The numbers are for THIS machine and database.
"""
import argparse
import datetime as dt
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import psycopg  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402

from portal.app import config, db, mon, mon_reports, mon_topology  # noqa: E402

START = dt.datetime(2030, 1, 1, tzinfo=dt.timezone.utc)
DAYS, STEP_MIN = 8, 10
GB = 1024 ** 3


def timed(label, fn, out):
    t = time.perf_counter()
    r = fn()
    out.append((label, time.perf_counter() - t))
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", type=int, default=200)
    a = ap.parse_args()
    if not 1 <= a.assets <= 2000:
        print("--assets must be between 1 and 2000")
        return 2
    con = psycopg.connect(psycopg.conninfo.make_conninfo(**config.PG, password=db.password(), connect_timeout=8), row_factory=dict_row)
    out = []
    try:
        con.execute("SELECT 1")
        timed("create the synthetic assets", lambda: con.execute(
            """INSERT INTO mon.asset (hostname, asset_type, mgmt_addr, origin, is_demo)
               SELECT 'SCALE-' || g, 'PHYSICAL_SERVER', '10.' || (g / 250) || '.' || (g %% 250 + 1) || '.1', 'DEMO', TRUE FROM generate_series(1, %s) g""", (a.assets,)), out)
        timed("create the daily partitions", lambda: con.execute("SELECT mon.ensure_sample_partitions(%s, %s)", (START.date(), DAYS + 1)), out)
        # per asset: 2 disks losing space (so a forecast exists), 8 flat-ish series
        rows = a.assets * 10 * (DAYS * 24 * 60 // STEP_MIN)
        timed(f"insert {rows:,} measurements", lambda: con.execute(
            """INSERT INTO mon.sample (asset_id, metric, ts, value, unit, quality, source, interval_s)
               SELECT x.asset_id, m.metric, t.ts, CASE WHEN m.metric LIKE 'disk_free@%%' THEN (500 - 3 * extract(epoch FROM t.ts - %s) / 86400 + random()) * 1073741824.0
                                                       ELSE 20 + 10 * random() END, 'x', 'ok', 'synthetic', %s
               FROM mon.asset x CROSS JOIN (VALUES ('disk_free@C:'), ('disk_free@D:'), ('cpu_utilisation'), ('memory_used'), ('uptime'), ('time_offset'), ('disk_latency'),
                                                   ('pending_reboot'), ('service_state@W32Time'), ('service_state@EventLog')) AS m(metric)
               CROSS JOIN generate_series(%s::timestamptz, %s::timestamptz - interval '1 minute', make_interval(mins => %s)) AS t(ts) WHERE x.hostname LIKE 'SCALE-%%'""",
            (START, STEP_MIN * 60, START, START + dt.timedelta(days=DAYS), STEP_MIN)), out)
        timed("analyse the new data", lambda: con.execute("ANALYZE mon.sample"), out)

        # the reads run on THIS connection so they see the uncommitted rows
        db.query = lambda sql, params=None: con.execute(sql, params).fetchall()
        db.one = lambda sql, params=None: con.execute(sql, params).fetchone()
        now = START + dt.timedelta(days=DAYS)
        cap = timed("capacity + forecast for every disk", lambda: mon_reports.capacity(True, now), out)
        timed("latest value of every series for one asset (asset detail shape)", lambda: db.query(
            "SELECT DISTINCT ON (metric) metric, ts, value FROM mon.sample WHERE asset_id = (SELECT min(asset_id) FROM mon.asset WHERE hostname LIKE 'SCALE-%%') ORDER BY metric, ts DESC"), out)
        timed("the last hour of one series (a chart)", lambda: db.query(
            "SELECT ts, value FROM mon.sample WHERE asset_id = (SELECT min(asset_id) FROM mon.asset WHERE hostname LIKE 'SCALE-%%') AND metric = 'cpu_utilisation' AND ts > %s - interval '1 hour' ORDER BY ts", (now,)), out)
        timed("topology map", lambda: mon_topology.build(True, now), out)
        timed("export: capacity table as CSV", lambda: mon_reports.csv_for(mon_reports.build("capacity", True, 30, now)[0]), out)
        ok = sum(1 for v in cap["volumes"] if v["forecast"]["status"] == "ok")
        print(f"\n{a.assets} assets, {rows:,} measurements, {len(cap['volumes'])} disks forecast ({ok} with a usable trend)\n")
        for label, s in out:
            print(f"  {s:8.2f} s   {label}")
    finally:
        con.rollback()
        left = con.execute("SELECT count(*) AS n FROM mon.asset WHERE hostname LIKE 'SCALE-%%'").fetchone()["n"]
        parts = con.execute("SELECT count(*) AS n FROM pg_class WHERE relname LIKE 'sample_2030%%'").fetchone()["n"]
        con.close()
        print(f"\nRolled back. Synthetic assets left behind: {left}. Synthetic partitions left behind: {parts}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
