"""Monitoring data-retention routes. Reading needs `view`; changing the policy needs `admin` and, for switching on or shortening, the typed confirmation phrase.
Nothing here deletes anything: removal is done by mon.apply_retention() in the database, only while the policy is switched on."""
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from . import auth, mon_retention
from .routes_mon import _need
from .web import client_ip, json_response, read, write


@_need("view")
async def overview(request):
    return json_response(await run_in_threadpool(mon_retention.status))


@_need("admin")
async def policy(request):
    out = await run_in_threadpool(mon_retention.set_policy, request.state.body, request.state.user["username"])
    await run_in_threadpool(auth.log, request.state.user["username"], client_ip(request), "MON_RETENTION_SET", "samples", out)
    return json_response(out)


routes = [Route("/api/mon/retention", read(overview)), Route("/api/mon/retention", write(policy), methods=["POST"])]
