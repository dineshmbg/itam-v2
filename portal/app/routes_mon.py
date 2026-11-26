"""Monitoring routes (Phase 1): who am I here, status, coverage matrix, access grants, live/demo mode. Every route checks a Monitoring grant on the server;
changes are audited in the activity log. Nothing here reaches a monitored system."""
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from . import auth, mon
from .web import client_ip, guarded, json_response, read, write


def _need(grant):
    """Wrap a read handler so the signed-in user must hold `grant` (administrators hold all)."""
    def deco(fn):
        async def handler(request):
            await run_in_threadpool(mon.require, request.state.user, grant)
            return await fn(request)
        handler.__name__ = fn.__name__
        return handler
    return deco


async def me(request):
    u = request.state.user
    return json_response({"grants": sorted(await run_in_threadpool(mon.effective_grants, u)), "mode": await run_in_threadpool(mon.mode)})


@_need("view")
async def status(request):
    return json_response(await run_in_threadpool(mon.status))


@_need("view")
async def capabilities(request):
    return json_response({"status_note": "Declared by the adapter code. 'simulated' = built and tested on synthetic data only, not yet validated against a real system. 'planned' = not built yet. Nothing is validated against real equipment yet.", "rows": mon.capabilities()})


@_need("view")
async def assets(request):
    q = request.query_params
    return json_response(await run_in_threadpool(mon.assets, int(q.get("limit", 100)), int(q.get("offset", 0))))


@_need("view")
async def asset_detail(request):
    return json_response(await run_in_threadpool(mon.asset_detail, int(request.path_params["asset_id"])))


@guarded
async def pulse(request):
    """Public on purpose (like /api/health): an outside check has no login. Says only whether monitoring is alive - no names, no numbers. 503 when it is not, or when the database cannot be reached."""
    out = await run_in_threadpool(mon.pulse)
    await run_in_threadpool(mon.record_pulse_seen, client_ip(request))
    return json_response(out, 200 if out["ok"] else 503)


@_need("view")
async def selfcheck(request):
    return json_response(await run_in_threadpool(mon.selfcheck))


async def grants_list(request):
    return json_response({"grants": list(mon.GRANTS), "people": await run_in_threadpool(mon.grants_overview)})


async def grants_set(request):
    u, b = request.state.user, request.state.body
    username = str(b.get("username") or "").upper()
    grants = b.get("grants")
    if not isinstance(grants, list):
        return json_response({"error": "Send the access as a list."}, 400)
    before, after = await run_in_threadpool(mon.set_grants, username, [str(g) for g in grants], u["username"])
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "MON_GRANTS_SET", username, {"before": before, "after": after})
    return json_response({"username": username, "grants": after})


async def mode_set(request):
    u = request.state.user
    old, new = await run_in_threadpool(mon.set_mode, str(request.state.body.get("mode") or ""), u["username"])
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "MON_MODE_SET", new, {"before": old, "after": new})
    return json_response({"mode": new})


routes = [
    Route("/api/mon/pulse", pulse),
    Route("/api/mon/selfcheck", read(selfcheck)),
    Route("/api/mon/me", read(me)),
    Route("/api/mon/status", read(status)),
    Route("/api/mon/capabilities", read(capabilities)),
    Route("/api/mon/assets", read(assets)),
    Route("/api/mon/assets/{asset_id:int}", read(asset_detail)),
    Route("/api/mon/grants", read(grants_list, admin="strict")),
    Route("/api/mon/grants", write(grants_set, admin="strict"), methods=["POST"]),
    Route("/api/mon/mode", write(mode_set, admin="strict"), methods=["POST"]),
]
