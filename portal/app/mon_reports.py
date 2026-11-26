"""Monitoring audit viewer, capacity trends with an honest forecast, and CSV reports.

Honesty rules:
  - the audit viewer is a READ-ONLY window on the portal's activity log (only MON_* actions); secret-looking keys in the detail are redacted on the way out;
  - a disk forecast is shown only with at least MIN_DAYS of history and MIN_POINTS hourly points and a clear straight-line trend (R2 >= MIN_R2); otherwise it says
    why there is none. It always names its method, shows a range (not a single date) and never predicts further than HORIZON_DAYS;
  - "free space reaches zero" is what is forecast - it needs no disk size, only the measured free bytes; it is a straight-line estimate, not a promise;
  - CSV cells that a spreadsheet could read as a formula are neutralised.
Nothing here writes to monitoring data."""
import datetime as dt
import math
import re

from . import db, export

MIN_DAYS, MIN_POINTS, MIN_R2, HORIZON_DAYS, WINDOW_DAYS = 7, 48, 0.3, 365, 30
SECRET = re.compile(r"pass|secret|community|token|key|hash|credential_value", re.I)


# ---------------------------------------------------------------- audit trail
def redact(v, depth=0):
    if depth > 6:
        return "[deep]"
    if isinstance(v, dict):
        # a true/false/empty value under a secret-looking name (e.g. the safeguard flag community_unique) is not a secret; anything else is hidden
        return {k: ("[redacted]" if SECRET.search(str(k)) and not str(k).endswith("_ref") and not isinstance(x, bool) and x not in (None, "") else redact(x, depth + 1)) for k, x in v.items()}
    if isinstance(v, list):
        return [redact(x, depth + 1) for x in v[:50]]
    return v


def audit(action=None, user=None, q=None, since=None, until=None, limit=100, offset=0):
    limit, offset = max(1, min(int(limit), 500)), max(0, int(offset))
    where, p = ["action LIKE 'MON\\_%%'"], []
    if action:
        where.append("action = %s")
        p.append(action)
    if user:
        where.append("username = %s")
        p.append(user)
    if q:
        where.append("(target ILIKE %s OR detail::text ILIKE %s)")
        p += [f"%{q}%"] * 2
    if since:
        where.append("at >= %s")
        p.append(since)
    if until:
        where.append("at < %s")
        p.append(until)
    w = " AND ".join(where)
    rows = db.query(f"SELECT activity_id, at, username, ip, action, target, detail, ok FROM portal_activity WHERE {w} ORDER BY at DESC, activity_id DESC LIMIT %s OFFSET %s", p + [limit, offset])
    for r in rows:
        r["detail"] = redact(r["detail"])
    return {"rows": rows, "total": db.one(f"SELECT COUNT(*) n FROM portal_activity WHERE {w}", p)["n"],
            "actions": [r["action"] for r in db.query("SELECT DISTINCT action FROM portal_activity WHERE action LIKE 'MON\\_%%' ORDER BY 1")]}


# ---------------------------------------------------------------- capacity forecast
def forecast(points, now=None):
    """points: [(datetime, free_bytes)] oldest first. -> dict with status 'ok' | 'no_history' | 'no_trend' | 'not_shrinking'. Ordinary least squares, in days."""
    now = now or dt.datetime.now(dt.timezone.utc)
    method = "Straight-line trend of free space over the last %d days (hourly averages)" % WINDOW_DAYS
    if len(points) < MIN_POINTS or (points[-1][0] - points[0][0]).total_seconds() < MIN_DAYS * 86400:
        return {"status": "no_history", "method": method, "why": f"Needs at least {MIN_DAYS} days and {MIN_POINTS} hourly points of history; has {len(points)} point(s) over {((points[-1][0] - points[0][0]).total_seconds() / 86400 if points else 0):.1f} days."}
    t0 = points[0][0]
    xs = [(t - t0).total_seconds() / 86400 for t, _ in points]
    ys = [float(v) for _, v in points]
    n, mx, my = len(xs), sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return {"status": "not_shrinking", "method": method, "slope_per_day": 0.0, "why": "Free space has not changed."}
    slope = sxy / sxx
    r2 = (sxy * sxy) / (sxx * syy)
    if r2 < MIN_R2:
        return {"status": "no_trend", "method": method, "r2": r2, "why": f"No clear straight-line trend (fit {r2:.2f}, needs {MIN_R2})."}
    free_now = ys[-1]
    if slope >= 0:
        return {"status": "not_shrinking", "method": method, "slope_per_day": slope, "r2": r2, "why": "Free space is not shrinking over this period."}
    sse = syy * (1 - r2)
    se = math.sqrt(max(sse, 0) / max(n - 2, 1) / sxx)
    soon, late = free_now / -(slope - 2 * se), (free_now / -(slope + 2 * se) if slope + 2 * se < 0 else None)
    cap = lambda d: None if d is None else min(d, HORIZON_DAYS)       # noqa: E731
    mid = free_now / -slope
    return {"status": "ok", "method": method, "slope_per_day": slope, "r2": r2, "days_mid": cap(mid), "days_soon": cap(soon), "days_late": cap(late), "beyond_horizon": mid > HORIZON_DAYS,
            "late_open_ended": late is None, "horizon_days": HORIZON_DAYS,
            "range_text": "Estimated range, not a promise: from about the 'soon' to the 'late' figure; the true date can fall outside it."}


def capacity(demo, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    rows = db.query("""SELECT s.asset_id, a.hostname, s.metric, date_trunc('hour', s.ts) AS h, avg(s.value) AS v FROM mon.sample s JOIN mon.asset a USING (asset_id)
                       WHERE a.is_demo = %s AND s.metric LIKE 'disk\\_free@%%' AND s.quality = 'ok' AND s.value IS NOT NULL AND s.ts > %s - make_interval(days => %s)
                       GROUP BY 1, 2, 3, 4 ORDER BY 1, 3, 4""", [demo, now, WINDOW_DAYS])
    series = {}
    for r in rows:
        series.setdefault((r["asset_id"], r["hostname"], r["metric"]), []).append((r["h"], r["v"]))
    out = []
    for (aid, host, metric), pts in series.items():
        f = forecast(pts, now)
        out.append({"asset_id": aid, "hostname": host, "volume": metric.split("@", 1)[1], "free_now": pts[-1][1], "first_seen": pts[0][0], "last_seen": pts[-1][0], "points": len(pts),
                    "change_bytes": pts[-1][1] - pts[0][1], "forecast": f})
    order = {"ok": 0, "no_trend": 2, "no_history": 3, "not_shrinking": 4}
    out.sort(key=lambda x: (order.get(x["forecast"]["status"], 9), x["forecast"].get("days_mid") or 1e9, x["hostname"], x["volume"]))
    return {"volumes": out, "rules": {"min_days": MIN_DAYS, "min_points": MIN_POINTS, "min_r2": MIN_R2, "horizon_days": HORIZON_DAYS, "window_days": WINDOW_DAYS}}


# ---------------------------------------------------------------- exports
def _safe(v):
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def _clean(rows):
    return [{k: _safe(v) for k, v in r.items()} for r in rows]


def build(kind, demo, days=90, now=None):
    """-> (table for export.csv_bytes, row count). kind: assets | alerts | capacity | audit."""
    now = now or dt.datetime.now(dt.timezone.utc)
    if kind == "assets":
        rows = db.query("""SELECT a.hostname, a.asset_type, a.mgmt_addr, COALESCE(si.name, '') AS site, a.lifecycle, a.origin,
                                  (SELECT COUNT(*) FROM mon.target t WHERE t.asset_id = a.asset_id AND t.enabled) AS targets_on,
                                  (SELECT MAX(ts) FROM mon.sample m WHERE m.asset_id = a.asset_id) AS last_sample
                           FROM mon.asset a LEFT JOIN mon.site si USING (site_id) WHERE a.is_demo = %s ORDER BY a.hostname""", [demo])
        cols = [("hostname", "Host"), ("asset_type", "Type"), ("mgmt_addr", "Management address"), ("site", "Site"), ("lifecycle", "Lifecycle"), ("origin", "Origin"), ("targets_on", "Monitoring targets on"), ("last_sample", "Last measurement")]
    elif kind == "alerts":
        days = max(1, min(int(days), 365))
        rows = db.query("""SELECT r.name AS rule, a.hostname, x.metric_key, x.severity, x.state, x.opened_at, x.resolved_at, x.acked_by, x.assigned_to, x.last_value, x.message, x.reopen_count
                           FROM mon.alert x JOIN mon.alert_rule r USING (rule_id) JOIN mon.asset a USING (asset_id) WHERE a.is_demo = %s AND x.opened_at > %s - make_interval(days => %s) ORDER BY x.opened_at DESC""", [demo, now, days])
        cols = [("rule", "Rule"), ("hostname", "Host"), ("metric_key", "Series"), ("severity", "Severity"), ("state", "State"), ("opened_at", "Opened"), ("resolved_at", "Resolved"), ("acked_by", "Acknowledged by"),
                ("assigned_to", "Assigned to"), ("last_value", "Last value"), ("message", "Message"), ("reopen_count", "Reopened")]
    elif kind == "capacity":
        rows = [{"hostname": v["hostname"], "volume": v["volume"], "free_gb": round(v["free_now"] / 1024 ** 3, 2), "history_days": round((v["last_seen"] - v["first_seen"]).total_seconds() / 86400, 1),
                 "forecast": v["forecast"]["status"], "days_soon": _r(v["forecast"].get("days_soon")), "days_mid": _r(v["forecast"].get("days_mid")), "days_late": _r(v["forecast"].get("days_late")),
                 "note": v["forecast"].get("why") or v["forecast"]["method"]} for v in capacity(demo, now)["volumes"]]
        cols = [("hostname", "Host"), ("volume", "Volume"), ("free_gb", "Free now (GB)"), ("history_days", "History (days)"), ("forecast", "Forecast status"), ("days_soon", "Days to full - soon estimate"),
                ("days_mid", "Days to full - middle estimate"), ("days_late", "Days to full - late estimate"), ("note", "Method / reason")]
    elif kind == "audit":
        rows = [{**r, "detail": str(r["detail"] or "")} for r in audit(limit=500)["rows"]]
        cols = [("at", "When"), ("username", "User"), ("ip", "From"), ("action", "Action"), ("target", "Target"), ("detail", "Detail"), ("ok", "Succeeded")]
    else:
        raise ValueError(kind)
    return {"columns": cols, "rows": _clean(rows)}, len(rows)


def _r(v):
    return None if v is None else round(v, 1)


def csv_for(table):
    return export.csv_bytes(table)
