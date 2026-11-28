"""Monitoring dashboard: the must-have KPIs for each category, computed from stored measurements only. Read-only.

Honesty rules (the same as everywhere in monitoring):
  - only FRESH measurements count (newer than 3 x the check's own interval); anything older is "no recent data", never healthy;
  - "no response" is never "down": a silent host may only be dropping pings;
  - a value a device refused or does not have (denied / unsupported) is counted as missing data, never as 0 or OK;
  - every KPI carries its definition, so the page can say exactly how it was counted.
Demo and live are kept apart; retired assets are left out."""
import datetime as dt

from . import db, mon, mon_reports

FRESH_BEATS = 3
WINDOW = "6 hours"            # how far back "latest value" looks; anything older is not fresh for any check we run
LIMITS = {"cpu_pct": 90, "memory_pct": 90, "disk_free_gb": 10, "uptime_days": 90, "time_offset_ms": 5000, "port_util_pct": 80, "device_cpu_pct": 80,
          "checkpoint_days": 30, "forecast_days": 30}
GB = 1024 ** 3


def _k(kid, label, value, definition, tone=None, sub=None, unit=None):
    return {"id": kid, "label": label, "value": value, "unit": unit, "tone": tone, "sub": sub, "definition": definition}


def _tone_bad(n):
    return "bad" if n else "ok"


def _latest(demo, now):
    """Latest OK value per (asset, series) that is still fresh, plus the asset's name. One query."""
    rows = db.query(f"""SELECT DISTINCT ON (s.asset_id, s.metric) s.asset_id, a.hostname, s.metric, s.value, s.quality, s.ts, s.interval_s
                        FROM mon.sample s JOIN mon.asset a USING (asset_id)
                        WHERE a.is_demo = %s AND a.lifecycle = 'ACTIVE' AND s.ts > %s - interval '{WINDOW}'
                        ORDER BY s.asset_id, s.metric, s.ts DESC""", [demo, now])
    fresh = [r for r in rows if (now - r["ts"]).total_seconds() <= FRESH_BEATS * max(r["interval_s"] or 60, 30)]
    return fresh


def _by(rows, name):
    """Fresh OK values of one metric family: [(hostname, instance, value)]."""
    out = []
    for r in rows:
        m, _, inst = r["metric"].partition("@")
        if m == name and r["quality"] == "ok" and r["value"] is not None:
            out.append((r["hostname"], inst, r["value"], r["asset_id"]))
    return out


def _top(items, n=8):
    return [{"label": f"{h}{(' ' + i) if i else ''}", "n": round(v, 1)} for h, i, v, *_ in items[:n]]


def build(demo, now=None):
    now = (now or dt.datetime.now(dt.timezone.utc)).replace(microsecond=0)
    rows = _latest(demo, now)
    out = {"mode": "demo" if demo else "live", "generated_at": now, "limits": LIMITS, "fresh_rule": f"A value counts only if it is newer than {FRESH_BEATS} x its check's interval."}

    # ------------------------------------------------------------ overview + coverage
    inv = db.one("""SELECT COUNT(*) AS assets,
                           COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM mon.target t WHERE t.asset_id = a.asset_id AND t.enabled)) AS on_,
                           COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM mon.target t WHERE t.asset_id = a.asset_id AND t.enabled)
                                            AND NOT EXISTS (SELECT 1 FROM mon.sample s WHERE s.asset_id = a.asset_id AND s.ts > %s - interval '1 hour')) AS on_silent
                    FROM mon.asset a WHERE a.is_demo = %s AND a.lifecycle = 'ACTIVE'""", [now, demo])
    tg = db.one("""SELECT COUNT(*) FILTER (WHERE t.enabled) AS on_, COUNT(*) FILTER (WHERE NOT t.enabled) AS off,
                          COUNT(*) FILTER (WHERE t.enabled AND t.consecutive_failures > 0) AS failing, COUNT(*) FILTER (WHERE t.enabled AND t.last_poll_at IS NULL) AS never
                   FROM mon.target t JOIN mon.asset a USING (asset_id) WHERE a.is_demo = %s AND a.lifecycle = 'ACTIVE'""", [demo])
    coverage = [_k("assets_on", "Assets monitored", inv["on_"], "Active assets with at least one check switched on.", sub=f"of {inv['assets']} in the monitoring inventory"),
                _k("silent", "Switched on, no data for an hour", inv["on_silent"], "Assets with checks on but no measurement stored in the last hour (collector down, check failing or not built yet).",
                   tone="warn" if inv["on_silent"] else "ok"),
                _k("checks_failing", "Checks failing", tg["failing"], "Switched-on checks whose last poll failed.", tone=_tone_bad(tg["failing"]), sub=f"{tg['never']} never polled yet"),
                _k("checks_off", "Checks switched off", tg["off"], "Checks that exist but are off (not ready, or turned off on purpose).")]
    if not demo:
        reg = db.one("""SELECT COUNT(*) AS eligible, COUNT(m.asset_id) AS added FROM asset a LEFT JOIN mon.asset m ON m.itam_asset_key = a.asset_key AND NOT m.is_demo
                        WHERE a.is_current = 1 AND a.asset_status = 'IN_USE' AND ((a.asset_class = 'SERVER' AND a.asset_type IN ('SERVER', 'VM SERVER'))
                              OR (a.asset_class = 'SWITCH' AND a.asset_type IN ('L2 SWITCH', 'L3 SWITCH')) OR a.asset_class = 'ROUTER')""")
        pct = round(100 * reg["added"] / reg["eligible"]) if reg["eligible"] else 0
        coverage.insert(1, _k("register_coverage", "Register coverage", f"{pct}%", "Servers, L2/L3 switches and routers in use in the asset register that are in the monitoring inventory.",
                              sub=f"{reg['added']} of {reg['eligible']}", tone="warn" if pct < 50 else None))
    out["coverage"] = {"kpis": coverage}

    # ------------------------------------------------------------ availability (ping / TCP)
    reach = _by(rows, "reachability")
    reach_on = db.one("""SELECT COUNT(DISTINCT t.asset_id) n FROM mon.target t JOIN mon.asset a USING (asset_id)
                         WHERE t.enabled AND t.adapter = 'icmp_tcp' AND a.is_demo = %s AND a.lifecycle = 'ACTIVE'""", [demo])["n"]
    up = [r for r in reach if r[2] >= 1]
    silent = [r for r in reach if r[2] < 1]
    day = db.query("""SELECT a.hostname, avg(s.value) AS v FROM mon.sample s JOIN mon.asset a USING (asset_id)
                      WHERE a.is_demo = %s AND a.lifecycle = 'ACTIVE' AND s.metric = 'reachability' AND s.quality = 'ok' AND s.ts > %s - interval '24 hours' GROUP BY 1""", [demo, now])
    avail = round(100 * sum(r["v"] for r in day) / len(day), 1) if day else None
    rtts = sorted(r[2] for r in _by(rows, "reach_rtt"))
    out["availability"] = {"kpis": [
        _k("answering", "Answering now", len(up), "Assets whose latest fresh ping/TCP check got an answer (a refused TCP connection also counts: the host replied).", sub=f"of {reach_on} with the check on"),
        _k("no_response", "No response", len(silent), "Assets whose latest fresh check got no answer at all. Not the same as down: a firewall may drop pings.", tone="warn" if silent else "ok"),
        _k("reach_unknown", "No recent result", max(reach_on - len(reach), 0), "Assets with the ping/TCP check on but no fresh result.", tone="warn" if reach_on > len(reach) else None),
        _k("availability_24h", "Answered, last 24 h", f"{avail}%" if avail is not None else "—", "Share of ping/TCP checks in the last 24 hours that got an answer, averaged over assets.",
           tone=None if avail is None else "ok" if avail >= 99 else "warn" if avail >= 95 else "bad"),
        _k("rtt_median", "Median round trip", f"{rtts[len(rtts) // 2]:.1f} ms" if rtts else "—", "Middle value of the latest fastest-answer times.")],
        "list": {"title": "No response (latest check)", "rows": [{"label": h, "n": 0} for h, *_ in silent[:12]]}}

    # ------------------------------------------------------------ servers (Windows)
    cpu = sorted(_by(rows, "cpu_utilisation"), key=lambda r: -r[2])
    totals = {r["asset_id"]: float(r["value"]) for r in db.query("""SELECT DISTINCT ON (asset_id) asset_id, value FROM mon.asset_fact WHERE key = 'memory_total_bytes'
                                                                    ORDER BY asset_id, observed_at DESC""") if (r["value"] or "").isdigit()}
    mem = sorted([(h, i, 100 * v / totals[a], a) for h, i, v, a in _by(rows, "memory_used") if totals.get(a)], key=lambda r: -r[2])
    disks = sorted([(h, i, v / GB, a) for h, i, v, a in _by(rows, "disk_free")], key=lambda r: r[2])
    reboot = [r for r in _by(rows, "pending_reboot") if r[2] >= 1]
    uptime = [r for r in _by(rows, "uptime") if r[2] / 86400 > LIMITS["uptime_days"]]
    svc = [r for r in _by(rows, "service_state") if r[2] < 1]
    skew = [r for r in _by(rows, "time_offset") if abs(r[2]) > LIMITS["time_offset_ms"]]
    missing = sum(1 for r in rows if r["quality"] in ("denied", "unsupported") and r["metric"].split("@")[0] in ("cpu_utilisation", "memory_used", "disk_free", "disk_latency"))
    hot_cpu, hot_mem, low_disk = [r for r in cpu if r[2] > LIMITS["cpu_pct"]], [r for r in mem if r[2] > LIMITS["memory_pct"]], [r for r in disks if r[2] < LIMITS["disk_free_gb"]]
    out["servers"] = {"kpis": [
        _k("servers_reporting", "Servers reporting", len({r[3] for r in cpu} | {r[3] for r in disks}), "Windows servers with fresh CPU or disk figures."),
        _k("cpu_high", f"CPU over {LIMITS['cpu_pct']}%", len(hot_cpu), "Servers whose latest CPU load is above the limit.", tone=_tone_bad(hot_cpu)),
        _k("memory_high", f"Memory over {LIMITS['memory_pct']}%", len(hot_mem), "Servers whose used memory is above the limit of their total.", tone=_tone_bad(hot_mem)),
        _k("disk_low", f"Volumes under {LIMITS['disk_free_gb']} GB free", len(low_disk), "Volumes with less free space than the limit (absolute, so it suits small and large disks alike).", tone=_tone_bad(low_disk)),
        _k("services_stopped", "Watched services stopped", len(svc), "Services you chose to watch that are not running.", tone=_tone_bad(svc)),
        _k("pending_reboot", "Waiting for a reboot", len(reboot), "Servers that report a pending reboot (usually after updates).", tone="warn" if reboot else "ok"),
        _k("uptime_long", f"Up more than {LIMITS['uptime_days']} days", len(uptime), "Long uptime often means updates are not being applied.", tone="warn" if uptime else None),
        _k("clock_skew", "Clock off by over 5 s", len(skew), "Difference between the server's clock and the collector's, including network delay.", tone="warn" if skew else None),
        _k("server_data_missing", "Figures refused or unsupported", missing, "Core figures a server refused (permission) or does not have. Shown as missing, never as zero.", tone="warn" if missing else None)],
        "lists": [{"title": "Highest CPU", "unit": "%", "rows": _top(cpu)}, {"title": "Least free disk", "unit": "GB", "rows": _top(disks)},
                  {"title": "Highest memory use", "unit": "%", "rows": _top(mem)}]}

    # ------------------------------------------------------------ Hyper-V
    vms = _by(rows, "vm_state")
    ckpt = sorted([r for r in _by(rows, "checkpoint_age") if r[2] > LIMITS["checkpoint_days"]], key=lambda r: -r[2])
    repl = [r for r in _by(rows, "replication_health") if r[2] < 1]
    out["hyperv"] = {"kpis": [
        _k("vms_running", "VMs running", sum(1 for r in vms if r[2] >= 1), "Virtual machines reported running by their host.", sub=f"of {len(vms)} reported"),
        _k("vms_off", "VMs not running", sum(1 for r in vms if r[2] < 1), "Off, saved or paused virtual machines (may be intended)."),
        _k("checkpoints_old", f"Checkpoints older than {LIMITS['checkpoint_days']} days", len(ckpt), "Old checkpoints grow and slow the disk; they are rarely meant to stay.", tone="warn" if ckpt else "ok"),
        _k("replication_bad", "Replication not normal", len(repl), "VMs whose replication health is warning or critical (only where replication is set up).", tone=_tone_bad(repl))],
        "lists": [{"title": "Oldest checkpoints", "unit": "days", "rows": _top(ckpt)}]}

    # ------------------------------------------------------------ network (SNMP)
    ports = _by(rows, "interface_state")
    down = [r for r in ports if r[2] == 0]
    util = sorted([r for r in _by(rows, "interface_utilisation")], key=lambda r: -r[2])
    errs = sorted([r for r in _by(rows, "interface_errors") if r[2] > 0], key=lambda r: -r[2])
    dcpu = [r for r in _by(rows, "device_cpu_pct") if r[2] > LIMITS["device_cpu_pct"]]
    hw = [r for r in _by(rows, "device_power_fan_state") if r[2] < 1]
    out["network"] = {"kpis": [
        _k("devices_reporting", "Devices reporting", len({r[3] for r in ports}), "Switches and routers with fresh interface data."),
        _k("ports_up", "Ports up", sum(1 for r in ports if r[2] == 1), "Interfaces switched on and up.", sub=f"{sum(1 for r in ports if r[2] == 2)} switched off by an administrator (not counted as faults)"),
        _k("ports_down", "Ports down (switched on)", len(down), "Interfaces an administrator switched on that are down. Switched-off ports are never counted here.", tone=_tone_bad(down)),
        _k("ports_busy", f"Ports over {LIMITS['port_util_pct']}% busy", sum(1 for r in util if r[2] > LIMITS["port_util_pct"]), "Busiest direction against link speed, from two counter readings.",
           tone="warn" if any(r[2] > LIMITS["port_util_pct"] for r in util) else "ok"),
        _k("ports_errors", "Ports with errors", len(errs), "Interfaces counting input or output errors right now.", tone="warn" if errs else "ok"),
        _k("device_cpu_high", f"Device CPU over {LIMITS['device_cpu_pct']}%", len(dcpu), "Only where the vendor exposes CPU.", tone="warn" if dcpu else None),
        _k("hw_faults", "Power supply or fan faults", len(hw), "Power supplies or fans the device reports as failed (only where exposed).", tone=_tone_bad(hw))],
        "lists": [{"title": "Ports down", "unit": "", "rows": [{"label": f"{h} {i}", "n": 0} for h, i, *_ in down[:12]]}, {"title": "Busiest ports", "unit": "%", "rows": _top(util)},
                  {"title": "Most errors", "unit": "/s", "rows": _top(errs)}]}

    # ------------------------------------------------------------ alerts
    al = db.one("""SELECT COUNT(*) FILTER (WHERE x.state IN ('firing','acknowledged') AND x.severity = 'critical') AS crit,
                          COUNT(*) FILTER (WHERE x.state IN ('firing','acknowledged') AND x.severity = 'warning') AS warn,
                          COUNT(*) FILTER (WHERE x.state = 'firing') AS unacked, COUNT(*) FILTER (WHERE x.state = 'pending') AS pending,
                          EXTRACT(EPOCH FROM (%s - MIN(x.firing_at) FILTER (WHERE x.state = 'firing'))) AS oldest_s,
                          COUNT(*) FILTER (WHERE x.opened_at > %s - interval '24 hours') AS new24,
                          AVG(EXTRACT(EPOCH FROM (x.acked_at - x.firing_at))) FILTER (WHERE x.acked_at IS NOT NULL AND x.firing_at IS NOT NULL AND x.firing_at > %s - interval '7 days') AS mtta,
                          AVG(EXTRACT(EPOCH FROM (x.resolved_at - x.opened_at))) FILTER (WHERE x.resolved_at IS NOT NULL AND x.opened_at > %s - interval '7 days') AS mttr,
                          SUM(x.reopen_count) FILTER (WHERE x.opened_at > %s - interval '7 days') AS reopened
                   FROM mon.alert x JOIN mon.asset a USING (asset_id) WHERE a.is_demo = %s""", [now, now, now, now, now, demo])
    mins = lambda s: "—" if s is None else f"{round(s / 60)} min" if s < 5400 else f"{round(s / 3600, 1)} h"      # noqa: E731
    out["alerts"] = {"kpis": [
        _k("alerts_critical", "Critical open", al["crit"], "Critical alerts firing or acknowledged but not resolved.", tone=_tone_bad(al["crit"])),
        _k("alerts_warning", "Warnings open", al["warn"], "Warning alerts firing or acknowledged but not resolved.", tone="warn" if al["warn"] else "ok"),
        _k("alerts_unacked", "Not acknowledged", al["unacked"], "Firing alerts nobody has acknowledged yet.", tone=_tone_bad(al["unacked"]), sub=f"oldest {mins(al['oldest_s'])}" if al["unacked"] else None),
        _k("alerts_new24", "Opened in 24 h", al["new24"], "Alerts opened in the last 24 hours (including ones already resolved).", sub=f"{al['pending']} pending (waiting out their delay)"),
        _k("mtta", "Mean time to acknowledge", mins(al["mtta"]), "Average time from firing to acknowledgement, alerts that fired in the last 7 days."),
        _k("mttr", "Mean time to resolve", mins(al["mttr"]), "Average time from opening to resolution, alerts opened in the last 7 days."),
        _k("reopened", "Reopened (7 days)", int(al["reopened"] or 0), "Times a cleared alert came back within its reopen window - a sign of a flapping check.", tone="warn" if al["reopened"] else None)]}

    # ------------------------------------------------------------ capacity
    cap = mon_reports.capacity(demo, now)["volumes"]
    soon = [v for v in cap if v["forecast"]["status"] == "ok" and (v["forecast"]["days_soon"] or 1e9) <= LIMITS["forecast_days"]]
    out["capacity"] = {"kpis": [
        _k("disks_forecast_30", f"Disks full within {LIMITS['forecast_days']} days", len(soon), "Volumes whose straight-line trend reaches zero free space within the limit, using the early end of the range.", tone=_tone_bad(soon)),
        _k("disks_forecast_ok", "Disks with a usable trend", sum(1 for v in cap if v["forecast"]["status"] == "ok"), "Volumes with enough history (7 days) and a clear trend to forecast at all.", sub=f"of {len(cap)} volumes"),
        _k("disks_no_history", "Too little history", sum(1 for v in cap if v["forecast"]["status"] == "no_history"), "Volumes with less than 7 days of measurements: no forecast is made.")],
        "lists": [{"title": "Soonest full", "unit": "days", "rows": [{"label": f"{v['hostname']} {v['volume']}", "n": round(v["forecast"]["days_soon"])} for v in sorted(soon, key=lambda v: v["forecast"]["days_soon"])[:8]]}]}

    # ------------------------------------------------------------ monitoring health + discovery
    sc = mon.selfcheck(now)
    cols = sc.get("collectors") or []
    stale = [c for c in cols if c.get("freshness") != "ok"]
    eng = sc.get("engine") or {}
    eng_ok = bool(eng.get("ok")) and (eng.get("age_s") or 1e9) < mon.ENGINE_STALE_S
    last = db.one("""SELECT s.scan_id, s.finished_at, s.cidr::text AS cidr FROM mon.scan s WHERE s.is_demo = %s AND s.state = 'done' ORDER BY s.finished_at DESC NULLS LAST LIMIT 1""", [demo])
    unknown = db.one("""SELECT COUNT(*) n FROM mon.scan_result r WHERE r.scan_id = %s AND r.state IN ('responded','seen')
                        AND NOT EXISTS (SELECT 1 FROM mon.asset a WHERE a.mgmt_addr = host(r.addr) AND a.is_demo = %s)""", [last["scan_id"], demo])["n"] if last else None
    out["health"] = {"kpis": [
        _k("collectors_ok", "Collectors healthy", len(cols) - len(stale), "Collectors that sent a heartbeat within 3 of their own intervals.",
           tone="bad" if stale or not cols else "ok", sub=(f"{len(stale)} silent" if stale else None) if cols else "none has ever reported"),
        _k("engine", "Alert engine", "Running" if eng_ok else "Stalled", "Whether the alert engine has run in the last 5 minutes without an error.", tone="ok" if eng_ok else "bad"),
        _k("samples_hour", "Measurements, last hour", sc["data"]["samples_last_hour"], "Rows stored in the last hour, all assets."),
        _k("email_queue", "E-mails waiting", sc["queue"]["email_pending"], "Alert e-mails not yet sent.", tone="warn" if sc["queue"]["email_pending"] else None, sub=f"{sc['queue']['email_failed_24h']} failed in 24 h"),
        _k("unknown_devices", "Devices not in inventory", "—" if unknown is None else unknown, "Addresses that answered (or were seen in address tables) in the latest finished scan and match no monitored asset.",
           tone="warn" if unknown else None, sub=f"scan of {last['cidr']}" if last else "no finished scan yet")]}
    return out
