"""Monitoring alert routes: list/detail, acknowledge / assign / note / resolve, rules, maintenance windows, e-mail settings. Every route checks a Monitoring grant on
the server (view / ack / configure); every change is written to the activity log. Nothing here reaches a monitored system."""
import datetime as dt

from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from . import auth, mon_alerts
from .routes_mon import _need
from .web import client_ip, json_response, read, write


def _log(request, action, target, detail=None):
    return run_in_threadpool(auth.log, request.state.user["username"], client_ip(request), action, str(target), detail)


def _when(v, what):
    try:
        d = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        raise auth.AuthError(f"{what} is not a date and time.", 400) from None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


@_need("view")
async def alerts(request):
    q = request.query_params
    return json_response(await run_in_threadpool(mon_alerts.alerts, "all" if q.get("state") == "all" else "open", int(q.get("limit", 100)), int(q.get("offset", 0))))


@_need("view")
async def alert_detail(request):
    return json_response(await run_in_threadpool(mon_alerts.alert_detail, int(request.path_params["alert_id"])))


def _action(name, fn_name, audit):
    @_need("ack")
    async def handler(request):
        u, b, aid = request.state.user["username"], request.state.body, int(request.path_params["alert_id"])
        fn = getattr(mon_alerts, fn_name)
        if name == "assign":
            await run_in_threadpool(fn, aid, u, b.get("assignee"))
        elif name == "note":
            await run_in_threadpool(fn, aid, u, b.get("text"))
        else:
            await run_in_threadpool(fn, aid, u, b.get("note"))
        await _log(request, audit, aid, {k: b.get(k) for k in ("assignee", "note") if b.get(k)})
        return json_response({"ok": True})
    handler.__name__ = "alert_" + name
    return handler


@_need("view")
async def rules(request):
    return json_response({"rules": await run_in_threadpool(mon_alerts.rules), "metrics": mon_alerts.METRICS, "conditions": list(mon_alerts.CONDITIONS)})


@_need("configure")
async def rule_save(request):
    b = request.state.body
    rid = await run_in_threadpool(mon_alerts.save_rule, b, request.state.user["username"])
    await _log(request, "MON_RULE_SAVE", rid, {"name": b.get("name"), "enabled": bool(b.get("enabled")), "email": bool(b.get("email"))})
    return json_response({"rule_id": rid})


@_need("configure")
async def rules_starter(request):
    n = await run_in_threadpool(mon_alerts.install_starter_pack, request.state.user["username"])
    await _log(request, "MON_RULES_STARTER", n)
    return json_response({"added": n, "note": "Added switched OFF. Review each rule and switch on the ones you want."})


@_need("view")
async def windows(request):
    return json_response({"windows": await run_in_threadpool(mon_alerts.windows)})


@_need("configure")
async def window_add(request):
    b = request.state.body
    wid = await run_in_threadpool(mon_alerts.add_window, b.get("name"), b.get("asset_id"), _when(b.get("starts_at"), "Start"), _when(b.get("ends_at"), "End"), b.get("reason"), request.state.user["username"])
    await _log(request, "MON_WINDOW_ADD", wid, {"name": b.get("name"), "asset_id": b.get("asset_id")})
    return json_response({"window_id": wid})


@_need("configure")
async def window_end(request):
    wid = int(request.path_params["window_id"])
    await run_in_threadpool(mon_alerts.end_window, wid)
    await _log(request, "MON_WINDOW_END", wid)
    return json_response({"ok": True})


@_need("configure")
async def email_get(request):
    return json_response(await run_in_threadpool(mon_alerts.email_settings))


@_need("configure")
async def email_save(request):
    b = request.state.body
    out = await run_in_threadpool(mon_alerts.save_email_settings, b.get("enabled"), b.get("to"), b.get("digest_minutes"), request.state.user["username"])
    await _log(request, "MON_EMAIL_SAVE", "alert-email", {"enabled": out["enabled"], "recipients": len(out["to"])})
    return json_response(out)


@_need("configure")
async def email_test(request):
    out = await run_in_threadpool(mon_alerts.send_test, request.state.user["username"])
    await _log(request, "MON_EMAIL_TEST", "alert-email", {"ok": True})
    return json_response(out)


routes = [
    Route("/api/mon/alerts", read(alerts)),
    Route("/api/mon/alerts/{alert_id:int}", read(alert_detail)),
    Route("/api/mon/alerts/{alert_id:int}/ack", write(_action("ack", "acknowledge", "MON_ALERT_ACK")), methods=["POST"]),
    Route("/api/mon/alerts/{alert_id:int}/assign", write(_action("assign", "assign", "MON_ALERT_ASSIGN")), methods=["POST"]),
    Route("/api/mon/alerts/{alert_id:int}/note", write(_action("note", "add_note", "MON_ALERT_NOTE")), methods=["POST"]),
    Route("/api/mon/alerts/{alert_id:int}/resolve", write(_action("resolve", "resolve", "MON_ALERT_RESOLVE")), methods=["POST"]),
    Route("/api/mon/rules", read(rules)),
    Route("/api/mon/rules", write(rule_save), methods=["POST"]),
    Route("/api/mon/rules/starter", write(rules_starter), methods=["POST"]),
    Route("/api/mon/maintenance", read(windows)),
    Route("/api/mon/maintenance", write(window_add), methods=["POST"]),
    Route("/api/mon/maintenance/{window_id:int}/end", write(window_end), methods=["POST"]),
    Route("/api/mon/alert-email", read(email_get)),
    Route("/api/mon/alert-email", write(email_save), methods=["POST"]),
    Route("/api/mon/alert-email/test", write(email_test), methods=["POST"]),
]
