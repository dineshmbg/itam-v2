"""Monitoring audit viewer (`audit` grant), capacity (`view`), and CSV exports (`export`; the audit export also needs `audit`). Every export is written to the activity log."""
from starlette.concurrency import run_in_threadpool
from starlette.responses import Response
from starlette.routing import Route

from . import auth, mon, mon_reports as rep
from .routes_mon import _need
from .web import client_ip, error, json_response, read

KINDS = ("assets", "alerts", "capacity", "audit")


@_need("audit")
async def audit(request):
    q = request.query_params
    return json_response(await run_in_threadpool(rep.audit, q.get("action") or None, q.get("user") or None, q.get("q") or None, q.get("since") or None, q.get("until") or None,
                                                   int(q.get("limit", 100)), int(q.get("offset", 0))))


@_need("view")
async def capacity(request):
    demo = await run_in_threadpool(mon.mode) == "demo"
    return json_response({"mode": "demo" if demo else "live", **await run_in_threadpool(rep.capacity, demo)})


@_need("export")
async def export_csv(request):
    kind, user = request.path_params["kind"], request.state.user
    if kind not in KINDS:
        return error(404, "not found")
    if kind == "audit":
        await run_in_threadpool(mon.require, user, "audit")
    demo = await run_in_threadpool(mon.mode) == "demo"
    table, n = await run_in_threadpool(rep.build, kind, demo, int(request.query_params.get("days", 90)))
    await run_in_threadpool(auth.log, user["username"], client_ip(request), "MON_EXPORT", kind, {"rows": n, "mode": "demo" if demo else "live"})
    return Response(rep.csv_for(table), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="monitoring_{kind}.csv"', "Cache-Control": "no-store"})


routes = [Route("/api/mon/audit", read(audit)), Route("/api/mon/capacity", read(capacity)), Route("/api/mon/export/{kind}", read(export_csv))]
