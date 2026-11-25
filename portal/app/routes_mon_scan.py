"""Monitoring subnet-scanner routes. The allowlist and exclusions need the `admin` grant; dry-run, launch, pause/resume/cancel need `scan`; reading needs `view`.
All rules are enforced in mon_scan (on the server); every change and every launch is written to the activity log. Nothing here sends a packet:
a launched scan is carried out later by the collector."""
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from . import auth, mon, mon_scan as sc
from .routes_mon import _need
from .web import client_ip, json_response, read, write


def _log(request, action, target, detail=None):
    return run_in_threadpool(auth.log, request.state.user["username"], client_ip(request), action, str(target), detail)


def _who(request):
    return request.state.user["username"]


@_need("view")
async def overview(request):
    demo = await run_in_threadpool(mon.mode) == "demo"
    return json_response({"mode": "demo" if demo else "live", "subnets": await run_in_threadpool(sc.subnets, demo), "exclusions": await run_in_threadpool(sc.exclusions),
                          "scans": await run_in_threadpool(sc.scans, demo), "limits": {"max_hosts": sc.MAX_HOSTS, "min_rate": sc.MIN_RATE, "max_rate": sc.MAX_RATE, "default_rate": sc.DEFAULT_RATE},
                          "methods": {"evidence": "Reads address tables (ARP/MAC) other devices already reported. Sends nothing.", "active": "Probes each address. Not implemented for real networks yet."}})


@_need("admin")
async def subnet_add(request):
    sid = await run_in_threadpool(sc.add_subnet, request.state.body, _who(request))
    await _log(request, "MON_SUBNET_ADD", sid, {"cidr": request.state.body.get("cidr")})
    return json_response({"subnet_id": sid, "scan_allowed": False, "note": "Added NOT allowed for scanning. Allow it explicitly when you are ready."})


@_need("admin")
async def subnet_allow(request):
    sid = int(request.path_params["subnet_id"])
    out = await run_in_threadpool(sc.set_allowed, sid, bool(request.state.body.get("allowed")), _who(request))
    await _log(request, "MON_SUBNET_ALLOW" if out["after"] else "MON_SUBNET_DISALLOW", sid, out)
    return json_response(out)


@_need("admin")
async def exclusion_add(request):
    eid = await run_in_threadpool(sc.add_exclusion, request.state.body, _who(request))
    await _log(request, "MON_EXCLUSION_ADD", eid, {"cidr": request.state.body.get("cidr"), "reason": request.state.body.get("reason")})
    return json_response({"exclusion_id": eid})


@_need("admin")
async def exclusion_toggle(request):
    eid = int(request.path_params["exclusion_id"])
    out = await run_in_threadpool(sc.set_exclusion_active, eid, bool(request.state.body.get("active")), _who(request))
    await _log(request, "MON_EXCLUSION_ON" if out["active"] else "MON_EXCLUSION_OFF", eid, out)
    return json_response(out)


@_need("scan")
async def scan_plan(request):
    p = await run_in_threadpool(sc.plan, request.state.body)
    await _log(request, "MON_SCAN_DRYRUN", p["cidr"], p)
    return json_response(p)


@_need("scan")
async def scan_launch(request):
    sid, p = await run_in_threadpool(sc.launch, request.state.body, _who(request))
    await _log(request, "MON_SCAN_LAUNCH", sid, p)
    return json_response({"scan_id": sid, "plan": p, "note": "Queued. The collector carries it out; progress shows on this page."})


def _control(action):
    @_need("scan")
    async def handler(request):
        sid = int(request.path_params["scan_id"])
        out = await run_in_threadpool(sc.control, sid, action, _who(request))
        await _log(request, "MON_SCAN_" + action.upper(), sid, out)
        return json_response(out)
    handler.__name__ = "scan_" + action
    return handler


scan_pause, scan_resume, scan_cancel = _control("pause"), _control("resume"), _control("cancel")


@_need("view")
async def scan_detail(request):
    return json_response(await run_in_threadpool(sc.detail, int(request.path_params["scan_id"])))


@_need("view")
async def scan_results(request):
    q = request.query_params
    rows = await run_in_threadpool(sc.results, int(request.path_params["scan_id"]), q.get("state") or None, q.get("unmanaged") == "1", int(q.get("limit", 300)), int(q.get("offset", 0)))
    return json_response({"rows": rows})


routes = [
    Route("/api/mon/scanner", read(overview)),
    Route("/api/mon/subnets", write(subnet_add), methods=["POST"]),
    Route("/api/mon/subnets/{subnet_id:int}/allow", write(subnet_allow), methods=["POST"]),
    Route("/api/mon/exclusions", write(exclusion_add), methods=["POST"]),
    Route("/api/mon/exclusions/{exclusion_id:int}/active", write(exclusion_toggle), methods=["POST"]),
    Route("/api/mon/scans/plan", write(scan_plan), methods=["POST"]),
    Route("/api/mon/scans", write(scan_launch), methods=["POST"]),
    Route("/api/mon/scans/{scan_id:int}", read(scan_detail)),
    Route("/api/mon/scans/{scan_id:int}/results", read(scan_results)),
    Route("/api/mon/scans/{scan_id:int}/pause", write(scan_pause), methods=["POST"]),
    Route("/api/mon/scans/{scan_id:int}/resume", write(scan_resume), methods=["POST"]),
    Route("/api/mon/scans/{scan_id:int}/cancel", write(scan_cancel), methods=["POST"]),
]
