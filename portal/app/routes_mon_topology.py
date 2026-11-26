"""Monitoring topology map: read-only, needs the `view` grant. Built from stored evidence only; it sends nothing."""
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from . import mon, mon_topology
from .routes_mon import _need
from .web import json_response, read


@_need("view")
async def topology(request):
    demo = await run_in_threadpool(mon.mode) == "demo"
    return json_response({"mode": "demo" if demo else "live", **await run_in_threadpool(mon_topology.build, demo)})


routes = [Route("/api/mon/topology", read(topology))]
